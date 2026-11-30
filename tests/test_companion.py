"""The learning companion end to end: policy, the agent loop, AI plans checked by rules, safety and privacy."""
import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app import config, db, learner_model as lm  # noqa: E402
from app.agent import policy, tools  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402


class FakeAI:
    name, model = "fake", "planner"

    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def generate(self, system, user):
        self.calls += 1
        return self.reply(user) if callable(self.reply) else dict(self.reply)


@pytest.fixture()
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "t.db")
    db.use_connection(sqlite3.connect(tmp_path / "t.db", check_same_thread=False))
    db.get_conn().row_factory = sqlite3.Row
    seed()
    return TestClient(app)


def login(c, u):
    return {"Authorization": "Bearer " + c.post("/api/auth/login", json={"username": u, "password": "demo1234"}).json()["token"]}


def lesson(c, h, sid="IS-G7-2.1", grade=7):
    c.post("/api/student/profile", json={"grade": grade, "interest": "technology"}, headers=h)
    return c.get(f"/api/student/lesson/{sid}", headers=h).json()["resource"]["id"]


def turn(c, h, rid, event, step=0):
    r = c.post(f"/api/student/companion/{rid}", json={"step": step, "event": event}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()["messages"][-1] if r.json()["messages"] else r.json()


def uid(name):
    return db.get_conn().execute("SELECT id FROM users WHERE username=?", (name,)).fetchone()["id"]


# ---------- policy ----------
def test_companion_needs_guardian_consent(c):
    h, t = login(c, "amina"), login(c, "teacher")
    rid = lesson(c, h)
    c.post(f"/api/teacher/students/{uid('amina')}/consent", json={"given": False}, headers=t)
    r = c.post(f"/api/student/companion/{rid}", json={"step": 0, "event": {"type": "open"}}, headers=h)
    assert r.status_code == 403 and "consent" in r.json()["detail"]
    c.post(f"/api/teacher/students/{uid('amina')}/consent", json={"given": True, "note": "form signed"}, headers=t)
    assert c.post(f"/api/student/companion/{rid}", json={"step": 0, "event": {"type": "open"}}, headers=h).status_code == 200


def test_withdrawing_consent_deletes_companion_memory(c):
    h, t = login(c, "amina"), login(c, "teacher")
    rid = lesson(c, h)
    turn(c, h, rid, {"type": "message", "text": "I don't get it"})
    c.post(f"/api/teacher/students/{uid('amina')}/consent", json={"given": False}, headers=t)
    assert db.get_conn().execute("SELECT COUNT(*) FROM companion_messages WHERE user_id=?", (uid("amina"),)).fetchone()[0] == 0
    assert db.get_conn().execute("SELECT COUNT(*) FROM audit_log WHERE action='consent_withdrawn'").fetchone()[0] == 1


def test_restricted_topics_have_no_companion(c):
    h, t = login(c, "amina"), login(c, "teacher")
    c.post("/api/student/profile", json={"grade": 7, "interest": "sports"}, headers=h)
    draft = c.post("/api/teacher/resources/generate", json={"sub_strand_id": "IS-G7-3.1"}, headers=t).json()
    r = c.post(f"/api/student/companion/{draft['id']}", json={"event": {"type": "open"}}, headers=h)
    assert r.status_code == 403


def test_safeguarding_message_stops_teaching_and_alerts_the_lead_without_storing_a_label(c):
    h, t = login(c, "amina"), login(c, "teacher")
    rid = lesson(c, h)
    r = c.post(f"/api/student/companion/{rid}", json={"step": 0, "event": {"type": "message", "text": "my uncle beats me"}},
               headers=h).json()
    assert r["safeguarding"] and "116" in r["messages"][0]["text"]
    alerts = c.get("/api/teacher/safeguarding", headers=t).json()
    assert alerts[0]["category"] == "abuse" and "text" not in alerts[0]
    tr = c.get(f"/api/teacher/safeguarding/{alerts[0]['id']}/transcript", headers=t).json()
    assert any("uncle" in m["text"] for m in tr["messages"])
    assert db.get_conn().execute("SELECT COUNT(*) FROM audit_log WHERE action='viewed_transcript'").fetchone()[0] == 1
    assert lm.hypotheses(uid("amina")) == []   # nothing about this is ever turned into a learner-model label


def test_only_the_safeguarding_lead_sees_alerts(c):
    db.get_conn().execute("UPDATE users SET safeguarding_lead=0 WHERE username='teacher'"); db.get_conn().commit()
    assert c.get("/api/teacher/safeguarding", headers=login(c, "teacher")).status_code == 403


# ---------- the loop without AI (rules planner) ----------
def test_confused_learner_gets_a_diagnostic_question_then_a_targeted_explanation(c):
    h = login(c, "amina")
    rid = lesson(c, h)
    greet = turn(c, h, rid, {"type": "open"})
    assert "study buddy" in greet["text"]
    m = turn(c, h, rid, {"type": "message", "text": "I don't get it"})
    assert m["action"] == "ask_diagnostic" and m["item"]
    item = db.get_conn().execute("SELECT item FROM companion_items WHERE id=?", (m["item"]["id"],)).fetchone()["item"]
    item = json.loads(item)
    wrong = next(i for i, x in enumerate(item["option_misconceptions"]) if x)
    m2 = turn(c, h, rid, {"type": "answer", "item_id": m["item"]["id"], "option": wrong})
    assert m2["action"] == "explain_differently" and "suggests" in m2["reason"]
    mis = lm.learner_misconceptions(uid("amina"))
    assert mis and mis[0]["status"] == "suspected"          # one sign may be a guess: a second one confirms
    assert m2["item"]                                          # every explanation is followed by a check


def test_when_an_approach_fails_the_companion_changes_it(c):
    h = login(c, "amina")
    rid = lesson(c, h)
    u = uid("amina")
    for _ in range(2):   # vocabulary-first explanations followed by wrong answers
        i = lm.open_intervention(u, rid, "IS-G7-2.1-a", "explain_differently", "vocabulary_first", None)
        lm.evaluate_interventions(u, "IS-G7-2.1-a", 0.0); lm.evaluate_interventions(u, "IS-G7-2.1-a", 0.0)
    db.get_conn().commit()
    seen = set()
    for _ in range(6):
        m = turn(c, h, rid, {"type": "message", "text": "explain it again please"})
        if m.get("approach"):
            seen.add(m["approach"])
    assert seen and "vocabulary_first" not in seen


def test_stuck_learner_is_asked_how_they_want_it_explained_then_referred_to_the_teacher(c):
    h = login(c, "amina")
    rid = lesson(c, h)
    u = uid("amina")
    for a in ("vocabulary_first", "everyday_example"):
        lm.open_intervention(u, rid, "IS-G7-2.1-a", "explain_differently", a, None)
        lm.evaluate_interventions(u, "IS-G7-2.1-a", 0.0); lm.evaluate_interventions(u, "IS-G7-2.1-a", 0.0)
    db.get_conn().commit()
    m = turn(c, h, rid, {"type": "message", "text": "test me"})
    nxt = turn(c, h, rid, {"type": "answer", "item_id": m["item"]["id"], "option": (json.loads(db.get_conn().execute(
        "SELECT item FROM companion_items WHERE id=?", (m["item"]["id"],)).fetchone()["item"])["answer_index"] + 1) % 2})
    assert nxt["action"] == "ask_preference"
    pref = turn(c, h, rid, {"type": "answer", "item_id": nxt["item"]["id"], "option": 2})
    assert pref["approach"] == "worked_example"   # the learner's stated choice is used next
    assert any(x["kind"] == "stated" for x in lm.hypotheses(u))


def test_off_curriculum_question_is_declined(c):
    h = login(c, "amina")
    rid = lesson(c, h)
    m = turn(c, h, rid, {"type": "message", "text": "who won the football match yesterday?"})
    assert m["action"] == "answer_question" and "only help with your Integrated Science" in m["text"]


def test_curriculum_question_is_answered_with_a_source_label(c):
    h = login(c, "amina")
    rid = lesson(c, h)
    m = turn(c, h, rid, {"type": "message", "text": "what is chromatography used for?"})
    assert m["sources"] and ("curriculum" in m["text"].lower() or "lesson" in m["text"].lower())


# ---------- the loop with an AI planner ----------
def ai(monkeypatch, reply):
    fake = FakeAI(reply)
    monkeypatch.setattr(tools, "get_provider", lambda: fake)
    return fake


def test_valid_ai_plan_is_used_and_its_hypothesis_saved(c, monkeypatch):
    h = login(c, "amina")
    rid = lesson(c, h)

    def plan(user):
        brief = json.loads(user)
        if "history" not in brief:   # the explanation tool's call, not the planner's
            return {"text": "Step 1: boil the mixture. Step 2: cool the vapour in the condenser. Step 3: collect the pure liquid.",
                    "sources": [brief["sources"][0]["id"]]}
        ev = brief["history"][-1]["id"] if brief["history"] else None
        return {"interpretation": "Says it is confusing", "action": "explain_differently", "approach": "worked_example",
                "target_outcome": "IS-G7-2.1-a", "misconception_id": None, "reason_for_learner": "Let's go step by step.",
                "hypotheses": [{"category": "vocabulary", "statement": "Words like solute may be slowing this learner down",
                                "test": "Gets vocabulary-free questions right", "evidence": [ev] if ev else [], "confidence": 0.4}]}
    fake = ai(monkeypatch, plan)
    turn(c, h, rid, {"type": "open"})
    m = turn(c, h, rid, {"type": "message", "text": "this is confusing"})
    assert m["planner"].startswith("fake") and m["approach"] == "worked_example" and fake.calls >= 1
    assert lm.hypotheses(uid("amina"))[0]["category"] == "vocabulary"


def test_ai_plan_breaking_a_rule_falls_back_to_rules(c, monkeypatch):
    h = login(c, "amina")
    rid = lesson(c, h)
    ai(monkeypatch, {"action": "delete_all_records", "target_outcome": "IS-G7-2.1-a", "reason_for_learner": "x"})
    m = turn(c, h, rid, {"type": "message", "text": "I don't get it"})
    assert m["planner"] == "rules"
    meta = json.loads(db.get_conn().execute("SELECT meta FROM companion_messages WHERE role='companion' ORDER BY id DESC").fetchone()["meta"])
    assert any("unknown action" in e for e in meta["rejected_plan"])


def test_banned_ai_hypothesis_is_never_saved(c, monkeypatch):
    h = login(c, "amina")
    rid = lesson(c, h)
    ai(monkeypatch, lambda user: {"action": "practice", "target_outcome": "IS-G7-2.1-a", "reason_for_learner": "Practice.",
                                  "hypotheses": [{"category": "approach", "statement": "This is a visual learner",
                                                  "evidence": [json.loads(user)["history"][-1]["id"]] if json.loads(user)["history"] else []}]})
    turn(c, h, rid, {"type": "open"})
    turn(c, h, rid, {"type": "message", "text": "test me"})
    assert lm.hypotheses(uid("amina")) == []


def test_over_budget_the_ai_is_not_called(c, monkeypatch):
    h = login(c, "amina")
    rid = lesson(c, h)
    fake = ai(monkeypatch, {"action": "practice", "target_outcome": "IS-G7-2.1-a", "reason_for_learner": "x"})
    monkeypatch.setattr(policy, "AI_DAILY_LIMIT", 0)
    m = turn(c, h, rid, {"type": "message", "text": "test me"})
    assert fake.calls == 0 and m["planner"] == "rules"


# ---------- privacy ----------
def test_old_transcripts_are_deleted_but_evidence_stays(c):
    h = login(c, "amina")
    rid = lesson(c, h)
    turn(c, h, rid, {"type": "message", "text": "test me"})
    db.get_conn().execute("UPDATE companion_messages SET created_at='2020-01-01T00:00:00+00:00'")
    lm.add_evidence(uid("amina"), "IS-G7-2.1-a", 1.0, "quiz"); db.get_conn().commit()
    out = policy.purge_expired()
    assert out["messages_deleted"] >= 1
    assert lm.knowledge(uid("amina"), ["IS-G7-2.1-a"])["IS-G7-2.1-a"]["evidence"] >= 1


def test_teacher_insights_show_evidence_not_inferred_profiles(c, monkeypatch):
    h, t = login(c, "amina"), login(c, "teacher")
    rid = lesson(c, h)
    lm.save_hypothesis(uid("amina"), {"category": "vocabulary", "statement": "Words like solute slow this learner down",
                                      "evidence": ["e1"]}, {"e1"})
    q = "Which method gives you pure water from salty water?"
    lm.observe_answer(uid("amina"), "IS-G7-2.1", "IS-G7-2.1-a", q, ["Simple distillation", "Filtration", "x", "y"], 1, 0, "quiz")
    ins = c.get("/api/teacher/insights", headers=t).json()
    assert ins["misconceptions"][0]["id"] == "mix-filter-dissolved"
    assert "solute slow" not in json.dumps(ins)   # inferred hypotheses are not shown to teachers
    assert c.get("/api/teacher/insights", headers=h).status_code == 403


def test_learner_can_see_and_reject_what_edu_bora_thinks(c):
    h = login(c, "amina")
    lesson(c, h)
    hid, _ = lm.save_hypothesis(uid("amina"), {"category": "pace", "statement": "Takes longer on calculation steps",
                                               "evidence": ["e1"]}, {"e1"})
    db.get_conn().commit()
    v = c.get("/api/student/learner-model", headers=h).json()
    assert v["inferred"][0]["id"] == hid
    assert c.post(f"/api/student/learner-model/hypotheses/{hid}/reject", headers=h).json()["ok"]
    assert c.get("/api/student/learner-model", headers=h).json()["inferred"] == []
