"""Edu-Bora API and web app. Run: uvicorn app.main:app --reload (from backend/)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import auth, config, evidence, learner_model, learning, study
from .ai import bank, signready
from .ai.generator import JSON_FIELDS, create_resource, generate_pack, get_lesson, personalisation_key
from .ai.prompts import INTERESTS
from .ai.providers import provider_status
from .ai.validator import validate_pack
from .agent import orchestrator, policy
from .curriculum import get_kb
from .db import get_conn, now, row_to_dict

STATIC = Path(__file__).resolve().parents[1] / "static"
SIMS = json.loads((config.REPO_ROOT / "curriculum/kenya-cbc/integrated-science/annotations/simulations.json")
                  .read_text(encoding="utf-8"))


def _simulation(sub_strand_id: str) -> dict | None:
    sim = SIMS["simulations"].get(sub_strand_id)
    if not sim:
        return None
    slug = sim["slug"]
    return sim | {"embed_url": f"https://phet.colorado.edu/sims/html/{slug}/latest/{slug}_all.html?locale=en",
                  "page_url": f"https://phet.colorado.edu/en/simulations/{slug}", "attribution": SIMS["attribution"]}
app = FastAPI(title="Edu-Bora", version="0.1.0")


# ---------- models ----------
class LoginIn(BaseModel):
    username: str
    password: str


AVATARS = ["lion", "elephant", "giraffe", "zebra", "cheetah", "rhino", "hippo", "monkey", "owl", "flamingo",
           "robot", "astronaut"]


class ProfileIn(BaseModel):
    grade: int = Field(ge=7, le=9)
    interests: list[str] = []          # 1 to 3; the first is the default for lessons
    interest: str | None = None        # older clients send a single interest
    avatar: str | None = None
    language: str = "en"
    difficult_topics: list[str] = []


class StudyStartIn(BaseModel):
    sub_strand_id: str
    resource_id: int | None = None


class PracticeIn(BaseModel):
    step: int = Field(ge=0, le=20)
    attempts: int = Field(ge=1, le=6)
    wrong_options: list[int] = []   # options tried before the right one, in order


class CompanionIn(BaseModel):
    step: int | None = None
    event: dict


class ConsentIn(BaseModel):
    given: bool
    note: str | None = Field(default=None, max_length=200)


class StudyTickIn(BaseModel):
    seconds: int


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)


class AnswersIn(BaseModel):
    answers: list[int | None]


class DiagnosticIn(BaseModel):
    answers: dict[str, int | None]


class ReviewIn(BaseModel):
    action: str  # approve | reject
    note: str | None = None


class EditIn(BaseModel):
    content: dict
    note: str | None = None


class GenerateIn(BaseModel):
    sub_strand_id: str
    language: str = "en"


class AssignIn(BaseModel):
    student_id: int
    sub_strand_id: str
    note: str | None = None


# ---------- helpers ----------
def _profile(user_id: int) -> dict | None:
    return row_to_dict(get_conn().execute("SELECT * FROM student_profiles WHERE user_id=?", (user_id,)).fetchone(),
                       ("difficult_topics", "interests"))


def _require_profile(user: dict) -> dict:
    p = _profile(user["id"])
    if p is None:
        raise HTTPException(status_code=409, detail="Complete onboarding first")
    return p


def _resource(resource_id: int) -> dict:
    r = row_to_dict(get_conn().execute("SELECT * FROM resources WHERE id=?", (resource_id,)).fetchone(), JSON_FIELDS)
    if r is None:
        raise HTTPException(status_code=404, detail="Resource not found")
    return r


def _public_pack(pack: dict) -> dict:
    """Pack as shown to students: quiz answers removed."""
    out = dict(pack)
    out["quiz"] = [{"question": q["question"], "options": q["options"], "outcome_id": q["outcome_id"]}
                   for q in pack.get("quiz", [])]
    return out


SIGN_PREFIX = "sign_ready|"


def _is_sign_ready(r: dict) -> bool:
    return r["personalisation_key"].startswith(SIGN_PREFIX)


def _approved_sign_ready(lesson_id: int) -> int | None:
    row = get_conn().execute("SELECT id FROM resources WHERE parent_id=? AND personalisation_key LIKE ? "
                             "AND status='approved' ORDER BY id DESC LIMIT 1", (lesson_id, SIGN_PREFIX + "%")).fetchone()
    return row["id"] if row else None


def _resource_summary(r: dict) -> dict:
    s = get_kb().get(r["sub_strand_id"])
    return {k: r[k] for k in ("id", "sub_strand_id", "personalisation_key", "status", "source", "version",
                              "warnings", "created_at", "reviewed_at", "review_note", "parent_id")} | {
        "title": r["content"].get("title", s.title), "sub_strand_title": s.title, "grade": s.grade,
        "restricted": get_kb().is_restricted(s.id), "kind": r["content"].get("kind", "lesson")}


# ---------- public ----------
@app.get("/api/health")
def health():
    return {"ok": True, "ai": provider_status()}


@app.post("/api/auth/login")
def login(body: LoginIn):
    return auth.login(body.username, body.password)


@app.get("/api/me")
def me(user: dict = Depends(auth.current_user)):
    out = {k: user[k] for k in ("id", "username", "role", "display_name", "is_simulated")}
    if user["role"] == "student":
        out["profile"] = _profile(user["id"])
    return out


@app.get("/api/options")
def options():
    return {"interests": {k: v.split(" such as")[0].capitalize() for k, v in INTERESTS.items()},
            "languages": {"en": "English", "sw": "Kiswahili"}, "avatars": AVATARS}


@app.get("/api/curriculum/{grade}")
def curriculum(grade: int):
    kb = get_kb()
    if grade not in (7, 8, 9):
        raise HTTPException(status_code=404, detail="Grade must be 7, 8 or 9")
    return [{"id": s.id, "title": s.title, "strand": s.strand_title, "lessons": s.suggested_lessons,
             "restricted": kb.is_restricted(s.id), "outcomes": list(s.learning_outcomes),
             "key_inquiry_questions": list(s.key_inquiry_questions),
             "sdg12": kb.sdg12.get(s.id, {}).get("hook")} for s in sorted(kb.by_grade(grade), key=lambda s: s.id)]


@app.get("/api/analytics")
def analytics():
    if not config.ANALYTICS_PATH.exists():
        raise HTTPException(status_code=503, detail="Run data-science/src/pipeline.py first")
    return json.loads(config.ANALYTICS_PATH.read_text(encoding="utf-8"))


# ---------- funder (public) ----------
@app.post("/api/funder/brief/{code}")
def funder_brief(code: str, request: Request):
    if code.upper() not in evidence.countries():
        raise HTTPException(status_code=404, detail="Unknown country")
    if evidence.rate_limited("brief:" + (request.client.host if request.client else "?"), limit=20):
        raise HTTPException(status_code=429, detail="Too many requests, try again in a minute")
    return evidence.brief(code.upper())


@app.post("/api/funder/insight")
def funder_insight(request: Request):
    if evidence.rate_limited("insight:" + (request.client.host if request.client else "?"), limit=10):
        raise HTTPException(status_code=429, detail="Too many requests, try again in a minute")
    return evidence.explain_check()


@app.post("/api/funder/ask")
def funder_ask(body: AskIn, request: Request):
    if evidence.rate_limited("ask:" + (request.client.host if request.client else "?")):
        raise HTTPException(status_code=429, detail="Too many questions, try again in a minute")
    return evidence.ask(body.question)


# ---------- student ----------
@app.post("/api/student/profile")
def save_profile(body: ProfileIn, user: dict = Depends(auth.require_student)):
    interests = list(dict.fromkeys(body.interests or ([body.interest] if body.interest else [])))
    if not 1 <= len(interests) <= 3 or any(i not in INTERESTS for i in interests):
        raise HTTPException(status_code=422, detail="Choose 1 to 3 interests from the list")
    if body.avatar is not None and body.avatar not in AVATARS:
        raise HTTPException(status_code=422, detail="Unknown avatar")
    if body.language not in ("en", "sw"):
        raise HTTPException(status_code=422, detail="Language must be en or sw")
    conn = get_conn()
    conn.execute(
        """INSERT INTO student_profiles (user_id, grade, interest, interests, avatar, language, difficult_topics, updated_at)
           VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET grade=excluded.grade,
           interest=excluded.interest, interests=excluded.interests, avatar=excluded.avatar, language=excluded.language,
           difficult_topics=excluded.difficult_topics, updated_at=excluded.updated_at""",
        (user["id"], body.grade, interests[0], json.dumps(interests), body.avatar, body.language,
         json.dumps(body.difficult_topics), now()))
    conn.commit()
    return _profile(user["id"])


@app.get("/api/student/diagnostic")
def diagnostic(user: dict = Depends(auth.require_student)):
    p = _require_profile(user)
    restricted = {r["sub_strand"] for r in get_kb().policy["restricted_sub_strands"]}
    items = bank.diagnostic_for_grade(p["grade"], restricted)
    return [{"id": q["id"], "question": q["question"], "options": q["options"],
             "topic": get_kb().get(q["sub_strand_id"]).title} for q in items]


@app.post("/api/student/diagnostic")
def submit_diagnostic(body: DiagnosticIn, user: dict = Depends(auth.require_student)):
    p = _require_profile(user)
    qs = [bank.by_id(qid) for qid in body.answers]
    if any(q is None for q in qs):
        raise HTTPException(status_code=422, detail="Unknown question id")
    results = learning.score(qs, list(body.answers.values()))
    learning.update_mastery(user["id"], results, diagnostic=True)
    for q, res in zip(qs, results):
        learner_model.observe_answer(user["id"], q["sub_strand_id"], q["outcome_id"], q["question"], q["options"],
                                     res["given"], q["answer_index"], "diagnostic")
    learning.save_attempt(user["id"], "diagnostic", results)
    conn = get_conn()
    conn.execute("UPDATE student_profiles SET diagnostic_done=1 WHERE user_id=?", (user["id"],))
    conn.commit()
    return {"score": sum(r["correct"] for r in results), "total": len(results),
            "results": [r | {"topic": get_kb().get(r["outcome_id"].rsplit("-", 1)[0]).title} for r in results],
            "recommendation": learning.recommend(user["id"], p["grade"], p["difficult_topics"]),
            "plan": learning.plan(user["id"], p["grade"], p["difficult_topics"]),
            "pattern": learning.learning_pattern(user["id"])}


@app.get("/api/student/progress")
def progress(user: dict = Depends(auth.require_student)):
    p = _require_profile(user)
    kb = get_kb()
    mastery = learning.sub_strand_mastery(user["id"])
    topics = []
    for s in sorted(kb.by_grade(p["grade"]), key=lambda s: s.id):
        m = mastery.get(s.id)
        topics.append({"id": s.id, "number": s.number, "title": s.title, "strand": s.strand_title,
                       "mastery": m, "band": learning.band(m), "restricted": kb.is_restricted(s.id)})
    attempts = [dict(r) for r in get_conn().execute(
        "SELECT id, sub_strand_id, kind, score, total, created_at FROM attempts WHERE user_id=? ORDER BY id DESC LIMIT 10",
        (user["id"],))]
    return {"profile": p, "topics": topics, "recent_attempts": attempts, "study": study.summary(user["id"]),
            "recommendation": learning.recommend(user["id"], p["grade"], p["difficult_topics"]),
            "plan": learning.plan(user["id"], p["grade"], p["difficult_topics"]),
            "pattern": learning.learning_pattern(user["id"])}


@app.get("/api/student/lesson/{sub_strand_id}")
def lesson(sub_strand_id: str, level: str | None = None, interest: str | None = None,
           user: dict = Depends(auth.require_student)):
    p = _require_profile(user)
    kb = get_kb()
    try:
        s = kb.get(sub_strand_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown topic")
    lvl = level if level in ("foundation", "core", "stretch") else \
        learning.personal_level(user["id"], learning.sub_strand_mastery(user["id"]).get(sub_strand_id))
    chosen = p.get("interests") or [p["interest"]]
    use_interest = interest if interest in chosen else chosen[0]
    out = get_lesson(user["id"], sub_strand_id, use_interest, lvl, p["language"])
    out["interest"], out["interests"] = use_interest, chosen
    out["topic"] = {"id": s.id, "title": s.title, "grade": s.grade, "strand": s.strand_title,
                    "outcomes": list(s.learning_outcomes)}
    out["level"] = lvl
    out["simulation"] = _simulation(sub_strand_id)
    if out.get("resource"):
        r = out["resource"]
        out["resource"] = {"id": r["id"], "status": r["status"], "source": r["source"], "version": r["version"],
                           "personalisation_key": r["personalisation_key"], "content": _public_pack(r["content"])}
        out["sign_ready_id"] = _approved_sign_ready(r["id"])
    return out


@app.get("/api/student/sign-ready/{resource_id}")
def student_sign_ready(resource_id: int, user: dict = Depends(auth.require_student)):
    """The plain-language + pictures version. Students only see it once a teacher has approved it."""
    _require_profile(user)
    r = _resource(resource_id)
    if not _is_sign_ready(r) or r["status"] != "approved":
        raise HTTPException(status_code=404, detail="Not available yet")
    return {"id": r["id"], "lesson_id": r["parent_id"], "sub_strand_id": r["sub_strand_id"], "content": r["content"]}


@app.post("/api/student/practice/{resource_id}")
def practice(resource_id: int, body: PracticeIn, user: dict = Depends(auth.require_student)):
    """A quick check answered inside a lesson: updates mastery a little, with partial credit."""
    _require_profile(user)
    r = _resource(resource_id)
    sections = r["content"].get("sections", [])
    if body.step >= len(sections) or not sections[body.step].get("try_it"):
        raise HTTPException(status_code=422, detail="No quick check in that step")
    outcomes = sections[body.step].get("outcome_ids") or []
    learning.record_practice(user["id"], resource_id, r["sub_strand_id"], body.step, outcomes, body.attempts)
    t = sections[body.step]["try_it"]
    found = None
    for oid in outcomes[:1]:
        for wrong in body.wrong_options[:3]:   # each wrong try is evidence about a possible misconception
            obs = learner_model.observe_answer(user["id"], r["sub_strand_id"], oid, t["question"], t["options"],
                                               wrong, t["answer_index"], "practice", score=0.0)
            found = found or obs["misconception"]
        # right after at most one clue counts as a right answer; after the answer was shown it does not
        learner_model.observe_answer(user["id"], r["sub_strand_id"], oid, t["question"], t["options"],
                                     t["answer_index"] if body.attempts <= 2 else None, t["answer_index"], "practice",
                                     score=learning.PRACTICE_SCORE.get(body.attempts, 0.25))
    return {"pattern": learning.learning_pattern(user["id"]), "misconception": found}


@app.post("/api/student/quiz/{resource_id}")
def submit_quiz(resource_id: int, body: AnswersIn, user: dict = Depends(auth.require_student)):
    p = _require_profile(user)
    r = _resource(resource_id)
    if r["status"] == "rejected":
        raise HTTPException(status_code=409, detail="This resource was withdrawn by a teacher")
    if _is_sign_ready(r):
        raise HTTPException(status_code=422, detail="Take the quiz on the full lesson")
    quiz = r["content"].get("quiz", [])
    results = learning.score(quiz, body.answers)
    for res, q in zip(results, quiz):
        obs = learner_model.observe_answer(user["id"], r["sub_strand_id"], q["outcome_id"], q["question"], q["options"],
                                           res["given"], q["answer_index"], "quiz")
        if obs["misconception"]:
            res["misconception"] = obs["misconception"]
        fb = q.get("option_feedback")
        if not res["correct"] and isinstance(fb, list) and isinstance(res["given"], int) and res["given"] < len(fb):
            res["why_not"] = fb[res["given"]]
    before = learning.sub_strand_mastery(user["id"]).get(r["sub_strand_id"])
    learning.update_mastery(user["id"], results)
    learning.save_attempt(user["id"], "quiz", results, r["sub_strand_id"], resource_id)
    conn = get_conn()
    conn.execute("UPDATE assignments SET status='done' WHERE student_id=? AND sub_strand_id=? AND status='open'",
                 (user["id"], r["sub_strand_id"]))
    conn.commit()
    after = learning.sub_strand_mastery(user["id"]).get(r["sub_strand_id"])
    return {"score": sum(x["correct"] for x in results), "total": len(results), "results": results,
            "mastery_before": before, "mastery_after": after, "band": learning.band(after),
            "recommendation": learning.recommend(user["id"], p["grade"], p["difficult_topics"]),
            "plan": learning.plan(user["id"], p["grade"], p["difficult_topics"]),
            "pattern": learning.learning_pattern(user["id"])}


@app.post("/api/student/study/start")
def study_start(body: StudyStartIn, user: dict = Depends(auth.require_student)):
    try:
        get_kb().get(body.sub_strand_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown topic")
    return {"session_id": study.start(user["id"], body.sub_strand_id, body.resource_id)}


@app.post("/api/student/study/{session_id}")
def study_tick(session_id: int, body: StudyTickIn, user: dict = Depends(auth.require_student)):
    total = study.add_seconds(user["id"], session_id, body.seconds)
    if total is None:
        raise HTTPException(status_code=404, detail="Study session not found")
    return {"seconds": total}


# ---------- teacher ----------
@app.get("/api/teacher/overview")
def teacher_overview(user: dict = Depends(auth.require_teacher)):
    conn, kb = get_conn(), get_kb()
    students = []
    minutes = {r["user_id"]: round(r["s"] / 60, 1) for r in conn.execute(
        "SELECT user_id, SUM(seconds) AS s FROM study_sessions GROUP BY user_id")}
    for s in conn.execute("""SELECT u.id, u.display_name, u.is_simulated, p.grade, p.interest, p.avatar, p.language
                             FROM users u LEFT JOIN student_profiles p ON p.user_id = u.id
                             WHERE u.role='student' ORDER BY u.display_name"""):
        m = learning.sub_strand_mastery(s["id"])
        avg = round(sum(m.values()) / len(m), 3) if m else None
        weak = [kb.get(k).title for k, v in m.items() if v < 0.4]
        last = conn.execute("SELECT MAX(created_at) AS t FROM attempts WHERE user_id=?", (s["id"],)).fetchone()["t"]
        students.append(dict(s) | {"avg_mastery": avg, "band": learning.band(avg), "topics_started": len(m),
                                   "below_expectations": weak,
                                   # flag: overall below 50%, or two or more topics below expectations
                                   "needs_support": (avg is not None and avg < 0.5) or len(weak) >= 2,
                                   "last_active": last, "study_minutes": minutes.get(s["id"], 0),
                                   "improvement": _improvement(s["id"])})
    topics = []
    for r in conn.execute("""SELECT sub_strand_id, AVG(m) AS avg_m, COUNT(*) AS n,
                             SUM(CASE WHEN m < 0.6 THEN 1 ELSE 0 END) AS struggling
                             FROM (SELECT user_id, sub_strand_id, AVG(mastery) AS m FROM outcome_mastery
                                   GROUP BY user_id, sub_strand_id) GROUP BY sub_strand_id ORDER BY avg_m"""):
        s = kb.get(r["sub_strand_id"])
        topics.append({"id": s.id, "title": s.title, "grade": s.grade, "avg_mastery": round(r["avg_m"], 3),
                       "students": r["n"], "struggling": r["struggling"], "band": learning.band(r["avg_m"])})
    ev = conn.execute("""SELECT SUM(event='generated') AS generated, SUM(event='reused') AS reused,
                         SUM(is_simulated) AS simulated FROM resource_events""").fetchone()
    generated, reused = ev["generated"] or 0, ev["reused"] or 0
    st = {r["status"]: r["n"] for r in conn.execute("SELECT status, COUNT(*) AS n FROM resources GROUP BY status")}
    return {
        "students": students, "difficult_topics": topics,
        "resource_efficiency": {
            "lessons_served": generated + reused, "generated": generated, "reused": reused,
            "reuse_rate": round(reused / (generated + reused), 3) if generated + reused else None,
            "generations_avoided": reused, "simulated_events": ev["simulated"] or 0,
            "approved": st.get("approved", 0), "awaiting_review": st.get("draft", 0), "rejected": st.get("rejected", 0),
        },
        "ai": provider_status(),
        "class": _class_stats(students),
    }


def _improvement(user_id: int) -> float | None:
    """Average change in quiz score (first vs latest attempt) across topics tried at least twice."""
    by_topic: dict[str, list[float]] = {}
    for r in get_conn().execute("SELECT sub_strand_id, score, total FROM attempts WHERE user_id=? AND kind='quiz' "
                                "AND total > 0 ORDER BY id", (user_id,)):
        by_topic.setdefault(r["sub_strand_id"], []).append(r["score"] / r["total"])
    deltas = [v[-1] - v[0] for v in by_topic.values() if len(v) >= 2]
    return round(sum(deltas) / len(deltas), 3) if deltas else None


def _class_stats(students: list[dict]) -> dict:
    conn, kb = get_conn(), get_kb()
    grades: dict[str, int] = {}
    for st in students:
        key = f"Grade {st['grade']}" if st["grade"] else "Not set up"
        grades[key] = grades.get(key, 0) + 1
    strand_results: dict[str, dict] = {}
    for r in conn.execute("SELECT sub_strand_id, score, total FROM attempts WHERE kind='quiz' AND total > 0"):
        strand = kb.get(r["sub_strand_id"]).strand_title
        ratio = r["score"] / r["total"]
        b = strand_results.setdefault(strand, {"mastered": 0, "getting_there": 0, "needs_help": 0})
        b["mastered" if ratio >= 0.8 else "getting_there" if ratio >= 0.5 else "needs_help"] += 1
    strand_mastery: dict[str, list[float]] = {}
    for r in conn.execute("SELECT sub_strand_id, AVG(mastery) AS m FROM outcome_mastery GROUP BY user_id, sub_strand_id"):
        strand_mastery.setdefault(kb.get(r["sub_strand_id"]).strand_title, []).append(r["m"])
    scored = [s for s in students if s["avg_mastery"] is not None]

    def pick(key, reverse=True, cond=lambda s: True):
        pool = [s for s in students if s.get(key) is not None and cond(s)]
        return max(pool, key=lambda s: s[key]) if reverse and pool else (min(pool, key=lambda s: s[key]) if pool else None)

    week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    active = {r["user_id"] for r in conn.execute(
        "SELECT user_id FROM attempts WHERE created_at >= ? UNION SELECT user_id FROM study_sessions WHERE started_at >= ?",
        (week_ago, week_ago))}
    card = lambda s, key: s and {"id": s["id"], "name": s["display_name"], "avatar": s["avatar"], "grade": s["grade"],
                                 "value": s[key], "is_simulated": s["is_simulated"]}
    return {
        "avg_mastery": round(sum(s["avg_mastery"] for s in scored) / len(scored), 3) if scored else None,
        "minutes_this_week": study.minutes_since(None, 7),
        "active_this_week": len(active),
        "grades": grades,
        "strand_results": strand_results,
        "strand_mastery": {k: round(sum(v) / len(v), 3) for k, v in strand_mastery.items()},
        "spotlight": {
            "top_mastery": card(pick("avg_mastery"), "avg_mastery"),
            "most_improved": card(pick("improvement", cond=lambda s: s["improvement"] > 0), "improvement"),
            "most_time": card(pick("study_minutes", cond=lambda s: s["study_minutes"] > 0), "study_minutes"),
            "needs_most": card(pick("avg_mastery", reverse=False), "avg_mastery"),
        },
    }


@app.get("/api/teacher/students/{student_id}")
def teacher_student(student_id: int, user: dict = Depends(auth.require_teacher)):
    conn, kb = get_conn(), get_kb()
    u = conn.execute("SELECT id, display_name, is_simulated FROM users WHERE id=? AND role='student'",
                     (student_id,)).fetchone()
    if u is None:
        raise HTTPException(status_code=404, detail="Student not found")
    p = _profile(student_id)
    m = learning.sub_strand_mastery(student_id)
    grade = p["grade"] if p else 7
    topics = [{"id": s.id, "title": s.title, "mastery": m.get(s.id), "band": learning.band(m.get(s.id)),
               "weakest_outcomes": learning.weakest_outcomes(student_id, s.id) if s.id in m else []}
              for s in sorted(kb.by_grade(grade), key=lambda s: s.id)]
    attempts = [dict(r) for r in conn.execute(
        "SELECT id, sub_strand_id, kind, score, total, is_simulated, created_at FROM attempts WHERE user_id=? ORDER BY id DESC LIMIT 15",
        (student_id,))]
    assignments = [dict(r) for r in conn.execute("SELECT * FROM assignments WHERE student_id=? ORDER BY id DESC",
                                                 (student_id,))]
    return {"student": dict(u), "profile": p, "topics": topics, "attempts": attempts, "assignments": assignments,
            "study": study.summary(student_id),
            "recommendation": learning.recommend(student_id, grade, p["difficult_topics"] if p else [])}


@app.get("/api/teacher/resources")
def teacher_resources(status: str | None = None, user: dict = Depends(auth.require_teacher)):
    conn = get_conn()
    q, args = "SELECT * FROM resources", ()
    if status in ("draft", "approved", "rejected"):
        q, args = q + " WHERE status=?", (status,)
    rows = [row_to_dict(r, JSON_FIELDS) for r in conn.execute(q + " ORDER BY id DESC", args)]
    served = {r["resource_id"]: r["n"] for r in conn.execute(
        "SELECT resource_id, COUNT(*) AS n FROM resource_events GROUP BY resource_id")}
    return [_resource_summary(r) | {"times_served": served.get(r["id"], 0)} for r in rows]


@app.get("/api/teacher/resources/{resource_id}")
def teacher_resource(resource_id: int, user: dict = Depends(auth.require_teacher)):
    r = _resource(resource_id)
    child = get_conn().execute("SELECT id, status FROM resources WHERE parent_id=? AND personalisation_key LIKE ? "
                               "ORDER BY id DESC LIMIT 1", (resource_id, SIGN_PREFIX + "%")).fetchone()
    return _resource_summary(r) | {"content": r["content"], "outcome_ids": r["outcome_ids"],
                                   "sign_ready": dict(child) if child else None}


@app.post("/api/teacher/resources/{resource_id}/review")
def review(resource_id: int, body: ReviewIn, user: dict = Depends(auth.require_teacher)):
    if body.action not in ("approve", "reject"):
        raise HTTPException(status_code=422, detail="action must be approve or reject")
    _resource(resource_id)
    conn = get_conn()
    conn.execute("UPDATE resources SET status=?, reviewed_by=?, review_note=?, reviewed_at=? WHERE id=?",
                 ("approved" if body.action == "approve" else "rejected", user["id"], body.note, now(), resource_id))
    conn.commit()
    return _resource_summary(_resource(resource_id))


@app.post("/api/teacher/resources/{resource_id}/edit")
def edit_resource(resource_id: int, body: EditIn, user: dict = Depends(auth.require_teacher)):
    """A teacher's edit becomes a new approved version; the old version is kept as history."""
    old = _resource(resource_id)
    if _is_sign_ready(old):
        raise HTTPException(status_code=422, detail="Sign-ready versions are approved or rejected, not edited. "
                                                    "Edit the full lesson, then make a new sign-ready version.")
    errors, warnings = validate_pack(body.content, old["sub_strand_id"])
    if errors:
        raise HTTPException(status_code=422, detail={"errors": errors})
    new = create_resource(old["sub_strand_id"], old["personalisation_key"], body.content,
                          f"teacher-edit of #{resource_id}", warnings, user["id"],
                          parent_id=resource_id, version=old["version"] + 1)
    conn = get_conn()
    conn.execute("UPDATE resources SET status='approved', reviewed_by=?, review_note=?, reviewed_at=? WHERE id=?",
                 (user["id"], body.note, now(), new["id"]))
    conn.execute("UPDATE resources SET status='rejected', review_note=? WHERE id=?",
                 (f"Superseded by version {new['version']} (#{new['id']})", resource_id))
    conn.commit()
    return _resource_summary(_resource(new["id"]))


@app.post("/api/teacher/resources/{resource_id}/sign-ready")
def make_sign_ready(resource_id: int, user: dict = Depends(auth.require_teacher)):
    """Plain language + picture cues + flagged science words, made from an existing lesson.
    Reuses an existing draft or approved version instead of calling the AI again."""
    lesson_res = _resource(resource_id)
    if _is_sign_ready(lesson_res):
        raise HTTPException(status_code=422, detail="This is already a sign-ready version")
    if lesson_res["status"] == "rejected":
        raise HTTPException(status_code=409, detail="This lesson was rejected; use the current version")
    conn = get_conn()
    row = conn.execute("SELECT id FROM resources WHERE parent_id=? AND personalisation_key LIKE ? "
                       "AND status IN ('approved','draft') ORDER BY id DESC LIMIT 1",
                       (resource_id, SIGN_PREFIX + "%")).fetchone()
    if row:
        return _resource_summary(_resource(row["id"])) | {"reused": True}
    content, source, warnings = signready.build(lesson_res["sub_strand_id"], lesson_res["content"])
    outcome_ids = sorted({o for s in content["sections"] for o in s.get("outcome_ids", [])})
    cur = conn.execute(
        """INSERT INTO resources (sub_strand_id, personalisation_key, content, outcome_ids, status, source,
           prompt_version, version, parent_id, warnings, created_by, created_at)
           VALUES (?,?,?,?, 'draft', ?,?,1,?,?,?,?)""",
        (lesson_res["sub_strand_id"], SIGN_PREFIX + lesson_res["personalisation_key"],
         json.dumps(content, ensure_ascii=False), json.dumps(outcome_ids), source, signready.PROMPT_VERSION,
         resource_id, json.dumps(warnings), user["id"], now()))
    conn.commit()
    return _resource_summary(_resource(cur.lastrowid)) | {"reused": False}


@app.post("/api/teacher/resources/generate")
def teacher_generate(body: GenerateIn, user: dict = Depends(auth.require_teacher)):
    kb = get_kb()
    try:
        kb.get(body.sub_strand_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown topic")
    key = personalisation_key(body.sub_strand_id, "general", "core", body.language)
    pack, source, warnings = generate_pack(body.sub_strand_id, key.split("|")[0], "core", body.language)
    res = create_resource(body.sub_strand_id, key, pack, source, warnings, user["id"])
    return _resource_summary(res)


@app.post("/api/teacher/assignments")
def assign(body: AssignIn, user: dict = Depends(auth.require_teacher)):
    try:
        get_kb().get(body.sub_strand_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown topic")
    conn = get_conn()
    cur = conn.execute("INSERT INTO assignments (teacher_id, student_id, sub_strand_id, note, created_at) VALUES (?,?,?,?,?)",
                       (user["id"], body.student_id, body.sub_strand_id, body.note, now()))
    conn.commit()
    return dict(conn.execute("SELECT * FROM assignments WHERE id=?", (cur.lastrowid,)).fetchone())


# ---------- web app ----------
if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")


# ---------- learning companion (agent) ----------
@app.post("/api/student/companion/{resource_id}")
def companion_turn(resource_id: int, body: CompanionIn, user: dict = Depends(auth.require_student)):
    _require_profile(user)
    policy.purge_expired()
    try:
        return orchestrator.handle_turn(user["id"], resource_id, body.step, body.event)
    except orchestrator.CompanionError as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


@app.get("/api/student/companion/{resource_id}/history")
def companion_history(resource_id: int, user: dict = Depends(auth.require_student)):
    rows = get_conn().execute("SELECT id, role, text, meta, created_at FROM companion_messages WHERE user_id=? AND resource_id=? "
                              "ORDER BY id DESC LIMIT 30", (user["id"], resource_id)).fetchall()
    out = []
    for r in rows[::-1]:
        meta = json.loads(r["meta"])
        out.append({"id": r["id"], "role": r["role"], "text": r["text"], "reason": meta.get("reason"),
                    "sources": meta.get("sources", []), "action": meta.get("action")})
    return {"messages": out, "consent": policy.has_consent(user["id"])}


@app.get("/api/student/learner-model")
def my_learner_model(user: dict = Depends(auth.require_student)):
    """Everything Edu-Bora believes about this learner, so they can check and correct it."""
    _require_profile(user)
    return learner_model.learner_view(user["id"]) | {"consent": policy.has_consent(user["id"])}


@app.post("/api/student/learner-model/hypotheses/{hid}/reject")
def reject_my_hypothesis(hid: int, user: dict = Depends(auth.require_student)):
    if not learner_model.reject_hypothesis(user["id"], hid):
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}


def _real_students() -> list[dict]:
    return [dict(r) for r in get_conn().execute(
        "SELECT u.id, u.display_name FROM users u WHERE u.role='student' AND u.is_simulated=0 ORDER BY u.display_name")]


@app.get("/api/teacher/insights")
def teacher_insights(user: dict = Depends(auth.require_teacher)):
    """Evidence only: misconceptions, what teaching approaches worked, who needs a person. No inferred profiles."""
    conn, kb = get_conn(), get_kb()
    mis = [dict(r) for r in conn.execute(
        """SELECT c.id, c.description, c.sub_strand_id, lm.status, COUNT(*) n FROM learner_misconceptions lm
           JOIN misconception_catalogue c ON c.id = lm.misconception_id WHERE lm.signals > 0
           GROUP BY c.id, lm.status ORDER BY n DESC""")]
    by_m: dict = {}
    for r in mis:
        m = by_m.setdefault(r["id"], {"id": r["id"], "description": r["description"], "topic": kb.get(r["sub_strand_id"]).title,
                                      "suspected": 0, "confirmed": 0, "resolved": 0})
        m[r["status"]] = r["n"]
    approaches = [dict(r) for r in conn.execute(
        """SELECT sub_strand_id, approach, SUM(status='helped') helped, SUM(status='no_change') no_change,
           SUM(status='unclear') unclear FROM interventions WHERE status != 'open' AND approach IS NOT NULL
           GROUP BY sub_strand_id, approach""")]
    for a in approaches:
        a["topic"] = kb.get(a["sub_strand_id"]).title
    attention = [dict(r) for r in conn.execute(
        """SELECT u.id, u.display_name, c.description, i.outcome_id, COUNT(*) failed FROM interventions i
           JOIN users u ON u.id = i.user_id LEFT JOIN learner_misconceptions lm ON lm.user_id = i.user_id
           AND lm.status != 'resolved' LEFT JOIN misconception_catalogue c ON c.id = lm.misconception_id
           AND c.outcome_id = i.outcome_id WHERE i.status='no_change' GROUP BY u.id, i.outcome_id HAVING failed >= 2""")]
    proposed = [dict(r) for r in conn.execute("SELECT id, description, sub_strand_id, outcome_id FROM misconception_catalogue "
                                               "WHERE status='proposed'")]
    consent = {r["user_id"] for r in conn.execute("SELECT user_id FROM guardian_consent")}
    alerts = conn.execute("SELECT COUNT(*) FROM safeguarding_alerts WHERE status='open'").fetchone()[0]
    return {"misconceptions": sorted(by_m.values(), key=lambda m: -(m["suspected"] + m["confirmed"])),
            "approaches": approaches, "attention": attention, "proposed_misconceptions": proposed,
            "students": [s | {"consent": s["id"] in consent} for s in _real_students()],
            "safeguarding": {"is_lead": bool(user.get("safeguarding_lead")), "open_alerts": alerts if user.get("safeguarding_lead") else None}}


@app.post("/api/teacher/misconceptions/{mid}/review")
def review_misconception(mid: str, body: ReviewIn, user: dict = Depends(auth.require_teacher)):
    if body.action not in ("approve", "reject"):
        raise HTTPException(status_code=422, detail="action must be approve or reject")
    cur = get_conn().execute("UPDATE misconception_catalogue SET status=? WHERE id=? AND status='proposed'",
                             ("approved" if body.action == "approve" else "rejected", mid))
    policy.audit(user["id"], f"misconception_{body.action}", mid)
    get_conn().commit()
    if cur.rowcount != 1:
        raise HTTPException(status_code=404, detail="No proposed misconception with that id")
    return {"ok": True}


@app.post("/api/teacher/students/{student_id}/consent")
def record_consent(student_id: int, body: ConsentIn, user: dict = Depends(auth.require_teacher)):
    row = get_conn().execute("SELECT 1 FROM users WHERE id=? AND role='student'", (student_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Student not found")
    policy.set_consent(student_id, user["id"], body.given, body.note)
    return {"consent": body.given}


def _require_lead(user: dict) -> None:
    if not user.get("safeguarding_lead"):
        raise HTTPException(status_code=403, detail="Safeguarding lead only")


@app.get("/api/teacher/safeguarding")
def safeguarding_alerts(user: dict = Depends(auth.require_teacher)):
    _require_lead(user)
    return [dict(r) for r in get_conn().execute(
        """SELECT a.id, a.category, a.status, a.created_at, u.display_name FROM safeguarding_alerts a
           JOIN users u ON u.id = a.user_id ORDER BY a.id DESC LIMIT 50""")]


@app.get("/api/teacher/safeguarding/{alert_id}/transcript")
def safeguarding_transcript(alert_id: int, user: dict = Depends(auth.require_teacher)):
    """Only the safeguarding lead, only while the 14-day transcript exists, and every look is logged."""
    _require_lead(user)
    a = get_conn().execute("SELECT * FROM safeguarding_alerts WHERE id=?", (alert_id,)).fetchone()
    if a is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    policy.audit(user["id"], "viewed_transcript", f"alert:{alert_id}")
    get_conn().commit()
    since = (datetime.fromisoformat(a["created_at"]) - timedelta(days=1)).isoformat(timespec="seconds")
    rows = get_conn().execute("SELECT role, text, created_at FROM companion_messages WHERE user_id=? AND created_at >= ? "
                              "ORDER BY id LIMIT 40", (a["user_id"], since)).fetchall()
    return {"alert": dict(a), "messages": [dict(r) for r in rows]}


@app.post("/api/teacher/safeguarding/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int, user: dict = Depends(auth.require_teacher)):
    _require_lead(user)
    get_conn().execute("UPDATE safeguarding_alerts SET status='acknowledged', acknowledged_by=?, acknowledged_at=? WHERE id=?",
                       (user["id"], now(), alert_id))
    policy.audit(user["id"], "acknowledged_alert", f"alert:{alert_id}")
    get_conn().commit()
    return {"ok": True}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")
