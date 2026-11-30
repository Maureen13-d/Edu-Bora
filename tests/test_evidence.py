"""RAG for funders: retrieval, citation checks, number checks, caching and fallbacks.

A fake AI provider stands in for OpenRouter so each failure mode can be tested offline.
"""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app import config, db, evidence  # noqa: E402
from app.main import app  # noqa: E402


class FakeAI:
    name, model = "fake", "test"

    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def generate(self, system, user):
        self.calls += 1
        return self.reply(user) if callable(self.reply) else self.reply


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "t.db")
    monkeypatch.setattr(config, "LLM_PROVIDER", "mock")
    conn = sqlite3.connect(tmp_path / "t.db", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    db.use_connection(conn)
    evidence._recent.clear()
    return TestClient(app)


def use_ai(monkeypatch, reply):
    fake = FakeAI(reply)
    monkeypatch.setattr(evidence, "get_provider", lambda: fake)
    return fake


GOOD = {"summary": "Children leave before secondary and learn little. Fund teaching and access together.",
        "recommendations": [{"title": "Structured lessons", "why": "Great buy.", "card_ids": ["E01"], "priority": "first"},
                            {"title": "Shorter journeys", "why": "Good buy.", "card_ids": ["E04"], "priority": "next"}],
        "cautions": [{"text": "Books alone rarely work.", "card_ids": ["E10"]}], "data_gaps": []}


def test_search_finds_relevant_cards_and_rejects_off_topic():
    assert evidence.search("textbooks")[0][0]["id"] in ("E10", "E11")
    assert evidence.search("deaf sign language")[0][0]["package"] == "deaf"
    assert evidence.search("best pizza in nairobi") == []


def test_country_retrieval_always_keeps_the_cautions():
    ids = [c["id"] for c in evidence.retrieve_for_country(evidence.countries()["NER"])]
    assert {"E10", "E11"} <= set(ids)
    assert not any(i.startswith("D") for i in ids)  # deaf cards have their own section


def test_brief_without_ai_is_built_from_cards(client):
    r = client.post("/api/funder/brief/NER").json()
    assert r["source"] == "template" and r["brief"]["recommendations"]
    assert all(rec["card_ids"] for rec in r["brief"]["recommendations"])


def test_good_ai_brief_is_accepted_and_cached(client, monkeypatch):
    fake = use_ai(monkeypatch, GOOD)
    first = client.post("/api/funder/brief/NER").json()
    second = client.post("/api/funder/brief/NER").json()
    assert first["source"] == "fake:test" and not first["cached"]
    assert second["cached"] and fake.calls == 1  # generated once, then reused


def test_brief_citing_unretrieved_card_is_rejected(client, monkeypatch):
    bad = {**GOOD, "recommendations": [{"title": "X", "why": "Y", "card_ids": ["E99"], "priority": "first"},
                                       {"title": "Z", "why": "W", "card_ids": ["E01"], "priority": "next"}]}
    use_ai(monkeypatch, bad)
    r = client.post("/api/funder/brief/NER").json()
    assert r["source"] == "template" and "not retrieved" in r["brief"]["ai_note"]


def test_brief_with_invented_number_is_rejected(client, monkeypatch):
    use_ai(monkeypatch, {**GOOD, "summary": "Enrolment rose by 37% last year."})
    r = client.post("/api/funder/brief/NER").json()
    assert r["source"] == "template" and "numbers not found" in r["brief"]["ai_note"]


def test_brief_may_use_numbers_from_country_data(client, monkeypatch):
    c = evidence.countries()["NER"]
    use_ai(monkeypatch, {**GOOD, "summary": f"Secondary enrolment is {round(c['secondary_enrolment'])}% ({c['secondary_year']})."})
    assert client.post("/api/funder/brief/NER").json()["source"] == "fake:test"


def test_uncited_recommendation_is_rejected():
    c = evidence.countries()["NER"]
    errs = evidence.validate_brief({**GOOD, "recommendations": [{"title": "a", "why": "b", "card_ids": []}] * 2},
                                   {"E01", "E04", "E10"}, c)
    assert any("cites no evidence" in e for e in errs)


def test_unknown_country(client):
    assert client.post("/api/funder/brief/XXX").status_code == 404


def test_ask_off_topic_says_so(client, monkeypatch):
    fake = use_ai(monkeypatch, {"answer": "x", "card_ids": []})
    r = client.post("/api/funder/ask", json={"question": "best pizza in nairobi"}).json()
    assert r["answer"] is None and r["cards"] == [] and fake.calls == 0  # no AI call when nothing is relevant


def test_ask_answer_must_cite_retrieved_cards(client, monkeypatch):
    use_ai(monkeypatch, {"answer": "Scholarships help girls [E06].", "card_ids": ["E06"]})
    ok = client.post("/api/funder/ask", json={"question": "what works for girls in secondary school"}).json()
    assert ok["answer"] and [c["id"] for c in ok["cards"]] == ["E06"]
    use_ai(monkeypatch, {"answer": "Invented study says so [E77].", "card_ids": ["E77"]})
    bad = client.post("/api/funder/ask", json={"question": "what works for girls in secondary school"}).json()
    assert bad["answer"] is None and bad["source"] == "search" and bad["cards"]


def test_ask_validation_and_rate_limit(client):
    assert client.post("/api/funder/ask", json={"question": "x" * 301}).status_code == 422
    codes = [client.post("/api/funder/ask", json={"question": "do textbooks help"}).status_code for _ in range(12)]
    assert 429 in codes
