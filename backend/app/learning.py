"""The adaptive loop: score answers, update mastery, recommend the next activity.

Deliberately rule-based and explainable: every recommendation carries a plain-language reason
a teacher can check. Mastery bands reuse the CBC rubric levels teachers already know.
"""
from __future__ import annotations

import json

from .curriculum import get_kb
from .db import get_conn, now

DIAGNOSTIC_RIGHT, DIAGNOSTIC_WRONG = 0.75, 0.25  # one question is only a starting estimate
NEW_WEIGHT = 0.4  # how much the latest quiz moves mastery: new = 0.6 * old + 0.4 * score

BANDS = [
    (0.8, "EE", "Exceeds expectations"),
    (0.6, "ME", "Meets expectations"),
    (0.4, "AE", "Approaches expectations"),
    (0.0, "BE", "Below expectations"),
]


def band(mastery: float | None) -> dict:
    if mastery is None:
        return {"code": "NS", "label": "Not started"}
    for threshold, code, label in BANDS:
        if mastery >= threshold:
            return {"code": code, "label": label}
    return {"code": "BE", "label": "Below expectations"}


def level_for(mastery: float | None) -> str:
    if mastery is None:
        return "core"
    if mastery < 0.5:
        return "foundation"
    if mastery < 0.8:
        return "core"
    return "stretch"


def score(questions: list[dict], answers: list[int | None]) -> list[dict]:
    results = []
    for i, q in enumerate(questions):
        given = answers[i] if i < len(answers) else None
        results.append({
            "index": i,
            "outcome_id": q["outcome_id"],
            "given": given,
            "correct_index": q["answer_index"],
            "correct": given == q["answer_index"],
            "explanation": q.get("explanation", ""),
        })
    return results


def update_mastery(user_id: int, results: list[dict], diagnostic: bool = False) -> None:
    conn = get_conn()
    by_outcome: dict[str, list[bool]] = {}
    for r in results:
        by_outcome.setdefault(r["outcome_id"], []).append(r["correct"])
    for outcome_id, marks in by_outcome.items():
        sub_strand = outcome_id.rsplit("-", 1)[0]
        frac = sum(marks) / len(marks)
        row = conn.execute("SELECT mastery, correct, answered FROM outcome_mastery WHERE user_id=? AND outcome_id=?",
                           (user_id, outcome_id)).fetchone()
        if diagnostic:
            new = DIAGNOSTIC_RIGHT if frac >= 0.5 else DIAGNOSTIC_WRONG
            if row is not None:
                new = (1 - NEW_WEIGHT) * row["mastery"] + NEW_WEIGHT * new
        else:
            new = frac if row is None else (1 - NEW_WEIGHT) * row["mastery"] + NEW_WEIGHT * frac
        conn.execute(
            """INSERT INTO outcome_mastery (user_id, outcome_id, sub_strand_id, mastery, correct, answered, updated_at)
               VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(user_id, outcome_id) DO UPDATE SET mastery=excluded.mastery,
                 correct = outcome_mastery.correct + excluded.correct,
                 answered = outcome_mastery.answered + excluded.answered, updated_at=excluded.updated_at""",
            (user_id, outcome_id, sub_strand, round(new, 3), sum(marks), len(marks), now()),
        )


def outcome_mastery(user_id: int) -> dict[str, float]:
    rows = get_conn().execute("SELECT outcome_id, mastery FROM outcome_mastery WHERE user_id=?", (user_id,))
    return {r["outcome_id"]: r["mastery"] for r in rows}


def sub_strand_mastery(user_id: int) -> dict[str, float]:
    rows = get_conn().execute(
        "SELECT sub_strand_id, AVG(mastery) AS m FROM outcome_mastery WHERE user_id=? GROUP BY sub_strand_id",
        (user_id,))
    return {r["sub_strand_id"]: round(r["m"], 3) for r in rows}


def weakest_outcomes(user_id: int, sub_strand_id: str, n: int = 2) -> list[dict]:
    kb = get_kb()
    om = outcome_mastery(user_id)
    scored = [(om[o["id"]], o) for o in kb.get(sub_strand_id).learning_outcomes if o["id"] in om]
    return [{"id": o["id"], "text": o["text"], "mastery": m} for m, o in sorted(scored, key=lambda x: x[0])[:n]]


def plan(user_id: int, grade: int, difficult_topics: list[str] | None = None, limit: int = 12) -> list[dict]:
    """Every topic that needs work, in the order to study it:
    teacher assignments, then weak topics (weakest first, each preceded by a weak foundation topic it
    builds on), then topics to practise, then topics the learner finds hard, then new topics."""
    kb = get_kb()
    conn = get_conn()
    mastery = sub_strand_mastery(user_id)
    in_grade = sorted(kb.by_grade(grade), key=lambda s: s.id)
    items: list[dict] = []
    seen: set[str] = set()

    def add(item: dict) -> None:
        if item["sub_strand_id"] not in seen:
            seen.add(item["sub_strand_id"])
            items.append(item)

    for a in conn.execute("SELECT * FROM assignments WHERE student_id=? AND status='open' ORDER BY id DESC", (user_id,)):
        s = kb.get(a["sub_strand_id"])
        add(_rec("assigned", s, "Your teacher assigned this" + (f": {a['note']}" if a["note"] else "."),
                 level_for(mastery.get(s.id)), assignment_id=a["id"]))

    started = [(mastery[s.id], s) for s in in_grade if s.id in mastery]
    for m, s in sorted([x for x in started if x[0] < 0.6], key=lambda x: x[0]):
        for pre_id in kb.prerequisites_of(s.id, hard_only=True):
            pm = mastery.get(pre_id)
            if pm is None or pm < 0.6:
                pre = kb.get(pre_id)
                add(_rec("review_prerequisite", pre,
                         f"You are at {band(m)['label'].lower()} on {s.title}. It builds on "
                         f"{pre.title} (Grade {pre.grade}), so strengthening that first will help.",
                         level_for(pm), for_topic=s.title))
        add(_rec("restudy", s, f"You are at {band(m)['label'].lower()} on this topic. "
                 "Here is a simpler version with new examples.", "foundation",
                 focus=weakest_outcomes(user_id, s.id)))
    for m, s in sorted([x for x in started if 0.6 <= x[0] < 0.8], key=lambda x: x[0]):
        add(_rec("practise", s, "You meet expectations here. One more round will push you to exceeding.",
                 "core", focus=weakest_outcomes(user_id, s.id)))
    for s in in_grade:
        if s.id not in mastery and s.id in (difficult_topics or []) and not kb.is_restricted(s.id):
            add(_rec("start", s, "You said you find this topic hard, so let's tackle it with support.", "foundation"))
    for s in in_grade:
        if s.id not in mastery and not kb.is_restricted(s.id):
            add(_rec("start", s, "Next topic in your Grade %d plan." % grade, "core"))
    return items[:limit]


def recommend(user_id: int, grade: int, difficult_topics: list[str] | None = None) -> dict:
    """The single next step: the first item of the plan."""
    items = plan(user_id, grade, difficult_topics, limit=1)
    if items:
        return items[0]
    return {"action": "complete", "reason": f"You have worked through all Grade {grade} topics. Great work!"}


def _rec(action: str, s, reason: str, level: str, **extra) -> dict:
    return {"action": action, "sub_strand_id": s.id, "title": s.title, "grade": s.grade,
            "reason": reason, "level": level, **extra}


# ---------- learning from every quick check, not only quizzes ----------
PRACTICE_WEIGHT = 0.15          # one quick check moves mastery a little; a quiz moves it more
PRACTICE_SCORE = {1: 1.0, 2: 0.5}  # right first time = full credit, after one clue = half, after the answer = a little


def record_practice(user_id: int, resource_id: int, sub_strand_id: str, step: int,
                    outcome_ids: list[str], attempts: int) -> None:
    """A quick check inside a lesson. Partial credit: a slip followed by a fix still counts for something,
    so one wrong answer never sends the learner back to the start."""
    conn = get_conn()
    conn.execute("INSERT INTO practice_events (user_id, resource_id, sub_strand_id, step, attempts, created_at) "
                 "VALUES (?,?,?,?,?,?)", (user_id, resource_id, sub_strand_id, step, attempts, now()))
    score_ = PRACTICE_SCORE.get(attempts, 0.25)
    for oid in outcome_ids:
        row = conn.execute("SELECT mastery FROM outcome_mastery WHERE user_id=? AND outcome_id=?",
                           (user_id, oid)).fetchone()
        old = row["mastery"] if row else 0.5
        new = old + PRACTICE_WEIGHT * (score_ - old)
        conn.execute(
            """INSERT INTO outcome_mastery (user_id, outcome_id, sub_strand_id, mastery, correct, answered, updated_at)
               VALUES (?,?,?,?,0,0,?)
               ON CONFLICT(user_id, outcome_id) DO UPDATE SET mastery=excluded.mastery, updated_at=excluded.updated_at""",
            (user_id, oid, oid.rsplit("-", 1)[0], new, now()))
    conn.commit()


def nudge_mastery(user_id: int, outcome_id: str, score_: float) -> None:
    """A companion answer moves the existing mastery figure a little (same weight as a quick check)."""
    conn = get_conn()
    row = conn.execute("SELECT mastery FROM outcome_mastery WHERE user_id=? AND outcome_id=?", (user_id, outcome_id)).fetchone()
    old = row["mastery"] if row else 0.5
    conn.execute(
        """INSERT INTO outcome_mastery (user_id, outcome_id, sub_strand_id, mastery, correct, answered, updated_at)
           VALUES (?,?,?,?,0,0,?) ON CONFLICT(user_id, outcome_id) DO UPDATE SET mastery=excluded.mastery,
           updated_at=excluded.updated_at""",
        (user_id, outcome_id, outcome_id.rsplit("-", 1)[0], old + PRACTICE_WEIGHT * (score_ - old), now()))


def learning_pattern(user_id: int, recent: int = 20) -> dict:
    """How this learner learns, from their last quick checks: how often right first time, how many tries."""
    rows = get_conn().execute("SELECT attempts FROM practice_events WHERE user_id=? ORDER BY id DESC LIMIT ?",
                              (user_id, recent)).fetchall()
    n = len(rows)
    if n == 0:
        return {"checks": 0, "first_try_rate": None, "avg_attempts": None, "style": "new"}
    first = sum(1 for r in rows if r["attempts"] == 1) / n
    avg = sum(r["attempts"] for r in rows) / n
    style = "new" if n < 4 else "needs_support" if first < 0.5 else "flying" if first >= 0.85 else "steady"
    return {"checks": n, "first_try_rate": round(first, 2), "avg_attempts": round(avg, 2), "style": style}


def personal_level(user_id: int, mastery: float | None) -> str:
    """Lesson level from mastery, then adjusted by how the learner is actually doing on quick checks."""
    base = level_for(mastery)
    style = learning_pattern(user_id)["style"]
    if style == "needs_support" and base != "foundation":
        return "foundation" if base == "core" else "core"
    if style == "flying" and base == "core" and (mastery or 0) >= 0.7:
        return "stretch"
    return base


def save_attempt(user_id: int, kind: str, results: list[dict], sub_strand_id: str | None = None,
                 resource_id: int | None = None, simulated: bool = False) -> int:
    cur = get_conn().execute(
        """INSERT INTO attempts (user_id, sub_strand_id, resource_id, kind, score, total, detail, is_simulated, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (user_id, sub_strand_id, resource_id, kind, sum(r["correct"] for r in results), len(results),
         json.dumps(results), int(simulated), now()),
    )
    return cur.lastrowid
