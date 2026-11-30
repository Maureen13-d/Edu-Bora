"""Lesson format v2: steps with pictures and quick checks, hand-written fallback lessons, simulations."""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app import config, db  # noqa: E402
from app.ai import providers  # noqa: E402
from app.ai.generator import generate_pack  # noqa: E402
from app.ai.validator import tidy_steps, validate_pack  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402

DEMO = ["IS-G7-2.1", "IS-G7-2.2", "IS-G8-3.1", "IS-G9-1.1"]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "LLM_PROVIDER", "mock")
    db.use_connection(sqlite3.connect(tmp_path / "test.db", check_same_thread=False))
    db.get_conn().row_factory = sqlite3.Row
    seed()
    return TestClient(app)


@pytest.mark.parametrize("sid", DEMO)
def test_hand_written_lessons_pass_every_check(sid):
    pack, source, warnings = generate_pack(sid, "sports", "core", "en")
    errors, _ = validate_pack(pack, sid)
    assert source == "authored" and not errors
    assert not any("removed" in w for w in warnings)  # every picture and check is well formed
    assert all(s.get("picture") and s.get("try_it") for s in pack["sections"])
    assert "In this part we look at" not in str(pack)


def test_right_answer_is_not_always_first():
    positions = [q["answer_index"] for sid in DEMO for q in generate_pack(sid, "sports", "core", "en")[0]["quiz"]]
    assert len(set(positions)) > 1


def test_bad_picture_or_check_is_removed_not_fatal():
    sections = [{"heading": "a", "body": "b", "picture": {"kind": "spiral", "items": ["x"]},
                 "try_it": {"question": "q", "options": ["same", "same"], "answer_index": 0}},
                {"heading": "c", "body": "d", "picture": {"kind": "flow", "items": ["one", "two", "three"]},
                 "try_it": {"question": "q", "options": ["yes", "no", "maybe"], "answer_index": 2}}]
    warnings = tidy_steps(sections)
    assert "picture" not in sections[0] and "try_it" not in sections[0]
    assert sections[1]["picture"] and sections[1]["try_it"] and len(warnings) == 2


def test_other_topics_still_get_sample_content_with_pictures():
    pack, source, _ = generate_pack("IS-G9-1.3", "sports", "core", "en")
    assert source == "mock" and any(s.get("picture") for s in pack["sections"])


def test_lesson_includes_simulation_only_where_one_fits(client):
    t = client.post("/api/auth/login", json={"username": "amina", "password": "demo1234"}).json()["token"]
    h = {"Authorization": f"Bearer {t}"}
    client.post("/api/student/profile", json={"grade": 8, "interest": "sports"}, headers=h)
    sim = client.get("/api/student/lesson/IS-G8-3.1", headers=h).json()["simulation"]
    assert sim["slug"] == "energy-forms-and-changes" and "CC BY 4.0" in sim["attribution"]
    assert client.get("/api/student/lesson/IS-G8-1.3", headers=h).json()["simulation"] is None


def test_try_it_answers_reach_the_student_but_quiz_answers_do_not(client):
    t = client.post("/api/auth/login", json={"username": "amina", "password": "demo1234"}).json()["token"]
    h = {"Authorization": f"Bearer {t}"}
    client.post("/api/student/profile", json={"grade": 7, "interest": "sports"}, headers=h)
    c = client.get("/api/student/lesson/IS-G7-2.1", headers=h).json()["resource"]["content"]
    assert "answer_index" in c["sections"][0]["try_it"]  # practice checks are marked in the browser
    assert all("answer_index" not in q for q in c["quiz"])  # the graded quiz is marked on the server
