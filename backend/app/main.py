"""Edu-Bora API and web app. Run: uvicorn app.main:app --reload (from backend/)."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import auth, config, learning
from .ai import bank
from .ai.generator import JSON_FIELDS, create_resource, generate_pack, get_lesson, personalisation_key
from .ai.prompts import INTERESTS
from .ai.providers import provider_status
from .ai.validator import validate_pack
from .curriculum import get_kb
from .db import get_conn, now, row_to_dict

STATIC = Path(__file__).resolve().parents[1] / "static"
app = FastAPI(title="Edu-Bora", version="0.1.0")


# ---------- models ----------
class LoginIn(BaseModel):
    username: str
    password: str


class ProfileIn(BaseModel):
    grade: int = Field(ge=7, le=9)
    interest: str
    language: str = "en"
    difficult_topics: list[str] = []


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
                       ("difficult_topics",))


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


def _resource_summary(r: dict) -> dict:
    s = get_kb().get(r["sub_strand_id"])
    return {k: r[k] for k in ("id", "sub_strand_id", "personalisation_key", "status", "source", "version",
                              "warnings", "created_at", "reviewed_at", "review_note", "parent_id")} | {
        "title": r["content"].get("title", s.title), "sub_strand_title": s.title, "grade": s.grade,
        "restricted": get_kb().is_restricted(s.id)}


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
            "languages": {"en": "English", "sw": "Kiswahili"}}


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


# ---------- student ----------
@app.post("/api/student/profile")
def save_profile(body: ProfileIn, user: dict = Depends(auth.require_student)):
    if body.interest not in INTERESTS:
        raise HTTPException(status_code=422, detail="Unknown interest")
    if body.language not in ("en", "sw"):
        raise HTTPException(status_code=422, detail="Language must be en or sw")
    conn = get_conn()
    conn.execute(
        """INSERT INTO student_profiles (user_id, grade, interest, language, difficult_topics, updated_at)
           VALUES (?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET grade=excluded.grade,
           interest=excluded.interest, language=excluded.language,
           difficult_topics=excluded.difficult_topics, updated_at=excluded.updated_at""",
        (user["id"], body.grade, body.interest, body.language, json.dumps(body.difficult_topics), now()))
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
    learning.save_attempt(user["id"], "diagnostic", results)
    conn = get_conn()
    conn.execute("UPDATE student_profiles SET diagnostic_done=1 WHERE user_id=?", (user["id"],))
    conn.commit()
    return {"score": sum(r["correct"] for r in results), "total": len(results),
            "results": [r | {"topic": get_kb().get(r["outcome_id"].rsplit("-", 1)[0]).title} for r in results],
            "recommendation": learning.recommend(user["id"], p["grade"], p["difficult_topics"])}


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
    return {"profile": p, "topics": topics, "recent_attempts": attempts,
            "recommendation": learning.recommend(user["id"], p["grade"], p["difficult_topics"])}


@app.get("/api/student/lesson/{sub_strand_id}")
def lesson(sub_strand_id: str, level: str | None = None, user: dict = Depends(auth.require_student)):
    p = _require_profile(user)
    kb = get_kb()
    try:
        s = kb.get(sub_strand_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown topic")
    lvl = level if level in ("foundation", "core", "stretch") else \
        learning.level_for(learning.sub_strand_mastery(user["id"]).get(sub_strand_id))
    out = get_lesson(user["id"], sub_strand_id, p["interest"], lvl, p["language"])
    out["topic"] = {"id": s.id, "title": s.title, "grade": s.grade, "strand": s.strand_title,
                    "outcomes": list(s.learning_outcomes)}
    out["level"] = lvl
    if out.get("resource"):
        r = out["resource"]
        out["resource"] = {"id": r["id"], "status": r["status"], "source": r["source"], "version": r["version"],
                           "personalisation_key": r["personalisation_key"], "content": _public_pack(r["content"])}
    return out


@app.post("/api/student/quiz/{resource_id}")
def submit_quiz(resource_id: int, body: AnswersIn, user: dict = Depends(auth.require_student)):
    p = _require_profile(user)
    r = _resource(resource_id)
    if r["status"] == "rejected":
        raise HTTPException(status_code=409, detail="This resource was withdrawn by a teacher")
    quiz = r["content"].get("quiz", [])
    results = learning.score(quiz, body.answers)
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
            "recommendation": learning.recommend(user["id"], p["grade"], p["difficult_topics"])}


# ---------- teacher ----------
@app.get("/api/teacher/overview")
def teacher_overview(user: dict = Depends(auth.require_teacher)):
    conn, kb = get_conn(), get_kb()
    students = []
    for s in conn.execute("""SELECT u.id, u.display_name, u.is_simulated, p.grade, p.interest, p.language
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
                                   "last_active": last})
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
    return _resource_summary(r) | {"content": r["content"], "outcome_ids": r["outcome_ids"]}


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


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")
