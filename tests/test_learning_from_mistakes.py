"""Learning from every quick check: partial credit, the learner's pattern, and explanations of wrong answers."""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app import config, db, learning  # noqa: E402
from app.ai.validator import tidy_steps  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "test.db")
    db.use_connection(sqlite3.connect(tmp_path / "test.db", check_same_thread=False))
    db.get_conn().row_factory = sqlite3.Row
    seed()
    return TestClient(app)


def student(client, grade=7):
    t = client.post("/api/auth/login", json={"username": "amina", "password": "demo1234"}).json()["token"]
    h = {"Authorization": f"Bearer {t}"}
    client.post("/api/student/profile", json={"grade": grade, "interest": "sports"}, headers=h)
    return h


def mastery(uid, oid):
    row = db.get_conn().execute("SELECT mastery FROM outcome_mastery WHERE user_id=? AND outcome_id=?", (uid, oid)).fetchone()
    return row["mastery"] if row else None


def test_a_slip_gives_partial_credit_not_a_reset(client):
    h = student(client)
    uid = client.get("/api/me", headers=h).json()["id"] if "id" in client.get("/api/me", headers=h).json() else \
        client.get("/api/me", headers=h).json()["user_id"]
    rid = client.get("/api/student/lesson/IS-G7-2.1", headers=h).json()["resource"]["id"]
    client.post(f"/api/student/practice/{rid}", json={"step": 0, "attempts": 1}, headers=h)
    after_first_try = mastery(uid, "IS-G7-2.1-a")
    client.post(f"/api/student/practice/{rid}", json={"step": 0, "attempts": 2}, headers=h)
    after_slip = mastery(uid, "IS-G7-2.1-a")
    assert after_first_try > 0.5                      # right first time raises mastery
    assert after_first_try - 0.1 < after_slip < after_first_try  # a slip nudges it down a little, never resets it


def test_pattern_changes_the_lesson_level(client):
    h = student(client)
    rid = client.get("/api/student/lesson/IS-G7-2.1", headers=h).json()["resource"]["id"]
    for _ in range(6):
        client.post(f"/api/student/practice/{rid}", json={"step": 1, "attempts": 3}, headers=h)
    p = client.get("/api/student/progress", headers=h).json()["pattern"]
    assert p["style"] == "needs_support" and p["first_try_rate"] == 0
    assert client.get("/api/student/lesson/IS-G7-2.2", headers=h).json()["level"] == "foundation"


def test_practice_needs_a_real_quick_check(client):
    h = student(client)
    rid = client.get("/api/student/lesson/IS-G7-2.1", headers=h).json()["resource"]["id"]
    assert client.post(f"/api/student/practice/{rid}", json={"step": 15, "attempts": 1}, headers=h).status_code == 422


def test_wrong_quiz_answer_explains_that_option(client):
    h = student(client)
    lesson = client.get("/api/student/lesson/IS-G7-2.1", headers=h).json()["resource"]
    rid = lesson["id"]
    # give the first quiz question per-option feedback, as the AI now writes it
    conn = db.get_conn()
    import json
    content = json.loads(conn.execute("SELECT content FROM resources WHERE id=?", (rid,)).fetchone()["content"])
    q = content["quiz"][0]
    wrong = (q["answer_index"] + 1) % 4
    q["option_feedback"] = ["" if i == q["answer_index"] else f"why not option {i}" for i in range(4)]
    conn.execute("UPDATE resources SET content=? WHERE id=?", (json.dumps(content), rid)); conn.commit()
    assert "option_feedback" not in client.get("/api/student/lesson/IS-G7-2.1", headers=h).json()["resource"]["content"]["quiz"][0]
    r = client.post(f"/api/student/quiz/{rid}", json={"answers": [wrong]}, headers=h).json()
    assert r["results"][0]["why_not"] == f"why not option {wrong}"


def test_malformed_feedback_is_dropped():
    sections = [{"heading": "a", "body": "b", "try_it": {"question": "q", "options": ["x", "y", "z"], "answer_index": 0,
                                                          "feedback": ["only one"]}}]
    tidy_steps(sections)
    assert "feedback" not in sections[0]["try_it"] and sections[0]["try_it"]["options"]


def test_pattern_for_a_new_learner_is_neutral(client):
    assert learning.learning_pattern(999)["style"] == "new"
