"""The learner model: evidence with confidence, misconceptions, hypotheses, interventions, approaches."""
import random
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app import config, db, learner_model as lm  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture()
def uid(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "t.db")
    db.use_connection(sqlite3.connect(tmp_path / "t.db", check_same_thread=False))
    db.get_conn().row_factory = sqlite3.Row
    seed()
    return db.get_conn().execute("SELECT id FROM users WHERE username='amina'").fetchone()["id"]


def test_confidence_grows_with_evidence_and_mastery_follows_answers(uid):
    oid = "IS-G7-2.1-a"
    first = lm.add_evidence(uid, oid, 1.0, "quiz")
    assert first["confidence"] == "low"
    for _ in range(8):
        last = lm.add_evidence(uid, oid, 1.0, "quiz")
    assert last["confidence"] == "high" and last["mastery"] > 0.8
    for _ in range(6):
        last = lm.add_evidence(uid, oid, 0.0, "quiz")
    assert last["mastery"] < 0.5  # recent evidence counts more: a learner who slips back is noticed


def test_wrong_option_signals_a_misconception_and_two_signals_confirm_it(uid):
    q = "Which method gives you pure water from salty water?"
    opts = ["Simple distillation", "Filtration", "Chromatography", "Sublimation"]
    o1 = lm.observe_answer(uid, "IS-G7-2.1", "IS-G7-2.1-a", q, opts, 1, 0, "quiz")
    assert o1["misconception"] == "mix-filter-dissolved"
    assert lm.learner_misconceptions(uid)[0]["status"] == "suspected"
    lm.observe_answer(uid, "IS-G7-2.1", "IS-G7-2.1-a", q, opts, 1, 0, "quiz")
    assert lm.learner_misconceptions(uid)[0]["status"] == "confirmed"
    # two right answers on that outcome resolve it
    lm.observe_answer(uid, "IS-G7-2.1", "IS-G7-2.1-a", q, opts, 0, 0, "quiz")
    lm.observe_answer(uid, "IS-G7-2.1", "IS-G7-2.1-a", q, opts, 0, 0, "quiz")
    assert lm.learner_misconceptions(uid) == []


def test_unrelated_wrong_option_is_not_called_a_misconception(uid):
    o = lm.observe_answer(uid, "IS-G7-2.1", "IS-G7-2.1-a", "Which method gives you pure water from salty water?",
                          ["Simple distillation", "Filtration", "Chromatography", "Sublimation"], 2, 0, "quiz")
    assert o["misconception"] is None  # no evidence, no label


@pytest.mark.parametrize("statement", [
    "Is a visual learner", "Seems less intelligent than classmates", "Might have ADHD",
    "Family problems affect focus", "Gets anxious during quizzes"])
def test_banned_hypotheses_are_never_stored(uid, statement):
    hid, errs = lm.save_hypothesis(uid, {"category": "approach", "statement": statement, "evidence": ["e1"]}, {"e1"})
    assert hid is None and any("never stores" in e for e in errs)


def test_hypothesis_needs_evidence_and_can_be_rejected_by_the_learner(uid):
    h = {"category": "vocabulary", "statement": "Textbook words like solute slow this learner down", "evidence": ["e9"]}
    assert lm.save_hypothesis(uid, h, {"e1"})[0] is None  # cites evidence that does not exist
    hid, errs = lm.save_hypothesis(uid, h | {"evidence": ["e1"]}, {"e1"})
    assert hid and not errs
    assert lm.reject_hypothesis(uid, hid)
    assert lm.hypotheses(uid) == []


def test_intervention_closes_after_two_answers(uid):
    iid = lm.open_intervention(uid, None, "IS-G7-2.1-a", "explain", "vocabulary_first", None)
    assert lm.evaluate_interventions(uid, "IS-G7-2.1-a", 1.0) == []
    closed = lm.evaluate_interventions(uid, "IS-G7-2.1-a", 1.0)
    assert closed == [{"id": iid, "approach": "vocabulary_first", "action": "explain", "status": "helped"}]


def test_approach_choice_learns_what_works_for_this_learner(uid):
    for _ in range(6):   # vocabulary-first keeps helping, everyday examples keep failing
        i = lm.open_intervention(uid, None, "IS-G7-2.1-a", "explain", "vocabulary_first", None)
        lm.evaluate_interventions(uid, "IS-G7-2.1-a", 1.0); lm.evaluate_interventions(uid, "IS-G7-2.1-a", 1.0)
        i = lm.open_intervention(uid, None, "IS-G7-2.1-a", "explain", "everyday_example", None)
        lm.evaluate_interventions(uid, "IS-G7-2.1-a", 0.0); lm.evaluate_interventions(uid, "IS-G7-2.1-a", 0.0)
    rng = random.Random(1)
    picks = [lm.choose_approach(uid, "IS-G7-2.1", rng)[0] for _ in range(200)]
    assert picks.count("vocabulary_first") > 120 and picks.count("everyday_example") < 10


def test_learner_view_separates_stated_observed_and_inferred(uid):
    c = TestClient(app)
    t = c.post("/api/auth/login", json={"username": "amina", "password": "demo1234"}).json()["token"]
    c.post("/api/student/profile", json={"grade": 7, "interest": "sports"}, headers={"Authorization": f"Bearer {t}"})
    lm.add_evidence(uid, "IS-G7-2.1-a", 1.0, "quiz")
    v = lm.learner_view(uid)
    assert v["stated"] and v["knowledge"][0]["outcomes"][0]["confidence"] == "low"
    assert set(v) == {"stated", "observed", "knowledge", "misconceptions", "inferred"}
