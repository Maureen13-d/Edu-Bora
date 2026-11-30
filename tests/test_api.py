"""End-to-end tests of the learning loop, reuse, teacher review and safety rules (mock AI, temp DB)."""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app import config, db  # noqa: E402
from app.ai import bank  # noqa: E402
from app.ai.validator import validate_pack  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402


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


def onboard(c, h, grade=7, interest="sports"):
    assert c.post("/api/student/profile", json={"grade": grade, "interest": interest}, headers=h).status_code == 200


def test_wrong_password_rejected(client):
    assert client.post("/api/auth/login", json={"username": "amina", "password": "nope"}).status_code == 401


def test_roles_enforced(client):
    assert client.get("/api/teacher/overview", headers=login(client, "amina")).status_code == 403
    assert client.get("/api/student/progress", headers=login(client, "teacher")).status_code == 403


def test_diagnostic_sets_mastery_and_recommends(client):
    h = login(client, "amina")
    onboard(client, h)
    qs = client.get("/api/student/diagnostic", headers=h).json()
    assert qs and all("answer_index" not in q for q in qs)  # answers never sent to students
    assert not any(q["id"].startswith("IS-G7-3.1") for q in qs)  # restricted topic excluded
    r = client.post("/api/student/diagnostic", json={"answers": {q["id"]: None for q in qs}}, headers=h).json()
    assert r["score"] == 0 and r["recommendation"]["action"] in ("restudy", "review_prerequisite")


def test_lesson_generated_once_then_reused(client):
    a, b = login(client, "amina"), login(client, "brian")
    onboard(client, a)
    onboard(client, b)
    first = client.get("/api/student/lesson/IS-G7-2.1", headers=a).json()
    second = client.get("/api/student/lesson/IS-G7-2.1", headers=b).json()
    assert first["reused"] is False and second["reused"] is True
    assert first["resource"]["id"] == second["resource"]["id"]
    assert all("answer_index" not in q for q in first["resource"]["content"]["quiz"])
    eff = client.get("/api/teacher/overview", headers=login(client, "teacher")).json()["resource_efficiency"]
    assert eff["generated"] == 1 and eff["reused"] == 1 and eff["reuse_rate"] == 0.5


def test_different_interest_gets_different_lesson(client):
    a, b = login(client, "amina"), login(client, "brian")
    onboard(client, a, interest="sports")
    onboard(client, b, interest="technology")
    ra = client.get("/api/student/lesson/IS-G7-2.1", headers=a).json()["resource"]
    rb = client.get("/api/student/lesson/IS-G7-2.1", headers=b).json()["resource"]
    assert ra["id"] != rb["id"]


def test_quiz_updates_mastery(client):
    h = login(client, "amina")
    onboard(client, h)
    lesson = client.get("/api/student/lesson/IS-G7-2.1", headers=h).json()["resource"]
    rid = lesson["id"]
    full = client.get(f"/api/teacher/resources/{rid}", headers=login(client, "teacher")).json()["content"]
    correct = [q["answer_index"] for q in full["quiz"]]
    r = client.post(f"/api/student/quiz/{rid}", json={"answers": correct}, headers=h).json()
    assert r["score"] == r["total"] and r["mastery_after"] == 1.0
    r2 = client.post(f"/api/student/quiz/{rid}", json={"answers": [None] * len(correct)}, headers=h).json()
    assert r2["mastery_after"] == pytest.approx(0.6)  # 0.6 * 1.0 + 0.4 * 0


def test_restricted_topic_needs_teacher_approval(client):
    s, t = login(client, "amina"), login(client, "teacher")
    onboard(client, s)
    assert client.get("/api/student/lesson/IS-G7-3.1", headers=s).json()["available"] is False
    draft = client.post("/api/teacher/resources/generate", json={"sub_strand_id": "IS-G7-3.1"}, headers=t).json()
    assert draft["personalisation_key"].startswith("neutral")
    assert client.get("/api/student/lesson/IS-G7-3.1", headers=s).json()["available"] is False  # draft not shown
    client.post(f"/api/teacher/resources/{draft['id']}/review", json={"action": "approve"}, headers=t)
    assert client.get("/api/student/lesson/IS-G7-3.1", headers=s).json()["available"] is True


def test_teacher_edit_creates_new_version(client):
    s, t = login(client, "amina"), login(client, "teacher")
    onboard(client, s)
    rid = client.get("/api/student/lesson/IS-G7-2.1", headers=s).json()["resource"]["id"]
    content = client.get(f"/api/teacher/resources/{rid}", headers=t).json()["content"]
    content["title"] = "Separating mixtures (edited)"
    new = client.post(f"/api/teacher/resources/{rid}/edit", json={"content": content}, headers=t).json()
    assert new["version"] == 2 and new["status"] == "approved" and new["parent_id"] == rid
    assert client.get(f"/api/teacher/resources/{rid}", headers=t).json()["status"] == "rejected"
    served = client.get("/api/student/lesson/IS-G7-2.1", headers=s).json()["resource"]
    assert served["id"] == new["id"]


def test_assignment_overrides_recommendation(client):
    s, t = login(client, "amina"), login(client, "teacher")
    onboard(client, s)
    sid = client.get("/api/me", headers=s).json()["id"]
    client.post("/api/teacher/assignments", json={"student_id": sid, "sub_strand_id": "IS-G7-4.2"}, headers=t)
    rec = client.get("/api/student/progress", headers=s).json()["recommendation"]
    assert rec["action"] == "assigned" and rec["sub_strand_id"] == "IS-G7-4.2"


def test_validator_rejects_bad_pack():
    errors, _ = validate_pack({"title": "x", "hook": "y", "sections": [], "quiz": [], "key_points": [],
                               "flashcards": []}, "IS-G7-2.1")
    assert errors
    pack = {"title": "x", "hook": "y", "sections": [{"heading": "h", "body": "b", "outcome_ids": ["IS-G9-1.1-a"]}],
            "quiz": [{"question": "q", "options": ["a", "b", "c", "d"], "answer_index": 0, "explanation": "e",
                      "outcome_id": "IS-G7-2.1-a"}] * 3, "key_points": [], "flashcards": []}
    errors, _ = validate_pack(pack, "IS-G7-2.1")
    assert any("unknown outcomes" in e for e in errors)


def test_validator_warns_on_excluded_content():
    pack = {"title": "x", "hook": "The nephron filters blood", "sections": [{"heading": "h", "body": "b", "outcome_ids": []}],
            "quiz": [{"question": "q", "options": ["a", "b", "c", "d"], "answer_index": 0, "explanation": "e",
                      "outcome_id": "IS-G7-3.2-a"}] * 3, "key_points": [], "flashcards": []}
    errors, warnings = validate_pack(pack, "IS-G7-3.2")
    assert not errors and any("nephron" in w for w in warnings)


def test_missing_key_falls_back_to_sample_content(client, monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    h = login(client, "amina")
    onboard(client, h)
    r = client.get("/api/student/lesson/IS-G7-4.1", headers=h).json()
    assert r["available"] and r["resource"]["source"] == "mock"


def test_question_bank_covers_every_sub_strand():
    from app.curriculum import get_kb
    kb = get_kb()
    for sid, s in kb.sub_strands.items():
        items = bank.for_sub_strand(sid)
        assert len(items) >= 3, sid
        assert all(q["outcome_id"] in s.outcome_ids for q in items), sid


def test_analytics_available(client):
    a = client.get("/api/analytics").json()
    assert [x["id"] for x in a["analyses"]] == ["out_of_school", "learning_adjusted_years", "gender_parity"]


def test_multiple_interests_and_switching(client):
    h = login(client, "amina")
    r = client.post("/api/student/profile", json={"grade": 7, "interests": ["sports", "technology"], "avatar": "lion"}, headers=h)
    assert r.status_code == 200 and r.json()["interests"] == ["sports", "technology"] and r.json()["avatar"] == "lion"
    default = client.get("/api/student/lesson/IS-G7-2.1", headers=h).json()
    switched = client.get("/api/student/lesson/IS-G7-2.1?interest=technology", headers=h).json()
    assert default["interest"] == "sports" and switched["interest"] == "technology"
    assert default["resource"]["id"] != switched["resource"]["id"]
    # an interest the learner did not choose falls back to their first one
    assert client.get("/api/student/lesson/IS-G7-2.1?interest=business", headers=h).json()["interest"] == "sports"


def test_profile_rejects_bad_choices(client):
    h = login(client, "amina")
    assert client.post("/api/student/profile", json={"grade": 7, "interests": []}, headers=h).status_code == 422
    assert client.post("/api/student/profile", json={"grade": 7, "interests": ["a", "b", "c", "d"]}, headers=h).status_code == 422
    assert client.post("/api/student/profile", json={"grade": 7, "interests": ["sports"], "avatar": "mickey"}, headers=h).status_code == 422


def test_study_time_is_capped_and_summarised(client):
    h = login(client, "amina")
    onboard(client, h)
    sid = client.post("/api/student/study/start", json={"sub_strand_id": "IS-G7-2.1"}, headers=h).json()["session_id"]
    assert client.post(f"/api/student/study/{sid}", json={"seconds": 9999}, headers=h).json()["seconds"] == 120
    client.post(f"/api/student/study/{sid}", json={"seconds": 60}, headers=h)
    st = client.get("/api/student/progress", headers=h).json()["study"]
    assert st["total_minutes"] == 3 and st["by_strand"][0]["strand"] == "Mixtures, Elements and Compounds"
    assert st["streak_days"] == 1 and st["calendar"]["today"] in st["calendar"]["days"]
    # another student cannot add time to this session
    assert client.post(f"/api/student/study/{sid}", json={"seconds": 60}, headers=login(client, "brian")).status_code == 404


def test_teacher_class_stats(client):
    k = client.get("/api/teacher/overview", headers=login(client, "teacher")).json()["class"]
    assert sum(k["grades"].values()) == 14
    assert k["spotlight"]["top_mastery"]["is_simulated"] == 1
    assert set(k["strand_mastery"]) <= {"Scientific Investigation", "Mixtures, Elements and Compounds",
                                        "Living Things and their Environment", "Force and Energy"}


def test_plan_lists_every_weak_topic_not_just_one(client):
    h = login(client, "brian")
    onboard(client, h, grade=7)
    qs = client.get("/api/student/diagnostic", headers=h).json()
    r = client.post("/api/student/diagnostic", json={"answers": {q["id"]: None for q in qs}}, headers=h).json()
    weak = {x["outcome_id"].rsplit("-", 1)[0] for x in r["results"] if not x["correct"]}
    planned = {p["sub_strand_id"] for p in r["plan"]}
    assert len(weak) > 1 and len(r["plan"]) > 1
    assert r["plan"][0]["sub_strand_id"] == r["recommendation"]["sub_strand_id"]
    assert weak <= planned  # every topic the learner missed is in the plan
