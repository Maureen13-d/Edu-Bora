"""Sign-ready lessons for deaf learners: checks on the AI output, the no-AI fallback, and teacher approval."""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app import config, db  # noqa: E402
from app.ai import signready  # noqa: E402
from app.ai.generator import generate_pack  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402

SID = "IS-G7-2.2"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "LLM_PROVIDER", "mock")
    db.use_connection(sqlite3.connect(tmp_path / "test.db", check_same_thread=False))
    db.get_conn().row_factory = sqlite3.Row
    seed()
    return TestClient(app)


def login(c, user):
    t = c.post("/api/auth/login", json={"username": user, "password": "demo1234"}).json()["token"]
    return {"Authorization": f"Bearer {t}"}


class FakeAI:
    name, model = "fake", "test"

    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def generate(self, system, user):
        self.calls += 1
        return self.reply


def pack():
    return generate_pack(SID, "sports", "core", "en")[0]


def good_reply(p):
    terms = signready.key_terms(SID, p)
    oid = p["sections"][0]["outcome_ids"]
    return {"sections": [{"heading": "Acids", "outcome_ids": oid,
                          "sentences": [{"text": "Lemons taste sour because they have acid.", "emoji": "🧪", "draw": "a lemon"}]}],
            "terms": [{"term": terms[0], "meaning": "Paper that changes colour.", "emoji": "🧪"}]}


def test_key_terms_come_from_curriculum_and_lesson():
    p = pack()
    terms = signready.key_terms(SID, p)
    text = signready.lesson_text(p).lower()
    assert terms and all(t in text for t in terms)
    assert "identify" not in terms and "describe" not in terms  # verbs are not science words


def test_automatic_version_has_short_sentences_and_allowed_pictures():
    p = pack()
    content, source, _ = signready.build(SID, p)
    assert source == "automatic" and content["kind"] == "sign_ready"
    for s in content["sections"]:
        for t in s["sentences"]:
            assert len(t["text"].split()) <= signready.MAX_WORDS and t["emoji"] in signready.EMOJI
    assert "Deaf educators" in content["limits"]


def test_validator_rejects_long_sentences_bad_emoji_and_invented_terms():
    p = pack()
    terms = signready.key_terms(SID, p)
    bad = good_reply(p)
    bad["sections"][0]["sentences"].append({"text": " ".join(["word"] * 20), "emoji": "🦄", "draw": ""})
    bad["terms"].append({"term": "quantum entanglement", "meaning": "x", "emoji": "🧪"})
    bad["sections"][0]["outcome_ids"] = ["IS-G9-9.9-LO1"]
    errs = " | ".join(signready.validate(bad, p, terms))
    assert "over 15 words" in errs and "allowed list" in errs and "not taken from the lesson" in errs
    assert "adds outcome ids" in errs
    assert signready.validate(good_reply(p), p, terms) == []


def test_good_ai_output_is_used_and_every_term_still_listed(monkeypatch):
    p = pack()
    fake = FakeAI(good_reply(p))
    monkeypatch.setattr(signready, "get_provider", lambda: fake)
    content, source, warnings = signready.build(SID, p)
    assert source == "fake:test" and not warnings
    assert {t["term"] for t in content["terms"]} >= set(signready.key_terms(SID, p))


def test_bad_ai_output_falls_back_to_automatic(monkeypatch):
    p = pack()
    reply = good_reply(p)
    reply["sections"][0]["sentences"][0]["emoji"] = "🦄"
    fake = FakeAI(reply)
    monkeypatch.setattr(signready, "get_provider", lambda: fake)
    content, source, warnings = signready.build(SID, p)
    assert source == "automatic" and fake.calls == 2 and "failed checks" in warnings[0]


def test_teacher_makes_and_approves_then_student_sees_it(client):
    t, s = login(client, "teacher"), login(client, "amina")
    assert client.post("/api/student/profile", json={"grade": 7, "interest": "sports"}, headers=s).status_code == 200
    lesson = client.get(f"/api/student/lesson/{SID}", headers=s).json()
    lid = lesson["resource"]["id"]
    assert lesson["sign_ready_id"] is None

    made = client.post(f"/api/teacher/resources/{lid}/sign-ready", headers=t).json()
    assert made["status"] == "draft" and made["kind"] == "sign_ready" and not made["reused"]
    again = client.post(f"/api/teacher/resources/{lid}/sign-ready", headers=t).json()
    assert again["id"] == made["id"] and again["reused"]  # made once, then reused

    # a draft is never shown to students
    assert client.get(f"/api/student/sign-ready/{made['id']}", headers=s).status_code == 404
    assert client.get(f"/api/student/lesson/{SID}", headers=s).json()["sign_ready_id"] is None

    client.post(f"/api/teacher/resources/{made['id']}/review", json={"action": "approve"}, headers=t)
    lesson = client.get(f"/api/student/lesson/{SID}", headers=s).json()
    assert lesson["sign_ready_id"] == made["id"] and lesson["resource"]["id"] == lid  # the full lesson is still served
    got = client.get(f"/api/student/sign-ready/{made['id']}", headers=s).json()
    assert got["content"]["kind"] == "sign_ready" and got["lesson_id"] == lid


def test_sign_ready_cannot_be_edited_quizzed_or_remade(client):
    t, s = login(client, "teacher"), login(client, "amina")
    client.post("/api/student/profile", json={"grade": 7, "interest": "sports"}, headers=s)
    lid = client.get(f"/api/student/lesson/{SID}", headers=s).json()["resource"]["id"]
    sr = client.post(f"/api/teacher/resources/{lid}/sign-ready", headers=t).json()["id"]
    assert client.post(f"/api/teacher/resources/{sr}/edit", json={"content": {}}, headers=t).status_code == 422
    assert client.post(f"/api/teacher/resources/{sr}/sign-ready", headers=t).status_code == 422
    assert client.post(f"/api/student/quiz/{sr}", json={"answers": []}, headers=s).status_code == 422
    assert client.get(f"/api/teacher/resources/{lid}", headers=t).json()["sign_ready"]["id"] == sr
    assert client.post("/api/teacher/resources/999999/sign-ready", headers=t).status_code == 404
