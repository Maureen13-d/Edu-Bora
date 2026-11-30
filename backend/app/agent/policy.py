"""Rules the agent cannot change. Everything here is plain code, tested, and runs before and after the AI."""
from __future__ import annotations

import os
import re
from datetime import date

from ..curriculum import get_kb
from ..db import get_conn, now
from .. import learner_model as lm

ACTIONS = {
    "explain_differently": "Explain the idea again with a different approach",
    "ask_diagnostic": "Ask one question to find out what is causing the difficulty",
    "give_example": "Give a familiar real-world example",
    "practice": "Give a short practice question",
    "revisit_prerequisite": "Go back to an earlier topic this one builds on",
    "challenge": "Give a harder application question",
    "ask_preference": "Ask the learner how they would like to approach it",
    "answer_question": "Answer the learner's question from the curriculum",
    "encourage_next": "Confirm progress and suggest the next step",
    "refer_to_teacher": "Suggest asking the teacher (topic needs a person)",
}
AI_DAILY_LIMIT = int(os.getenv("AI_DAILY_LIMIT", "40"))        # leaves room in a 50-a-day free tier for lessons
TURNS_PER_LEARNER_PER_DAY = int(os.getenv("COMPANION_TURNS_PER_DAY", "60"))
MAX_MESSAGE = 400


# ---------- consent ----------
def has_consent(user_id: int) -> bool:
    return get_conn().execute("SELECT 1 FROM guardian_consent WHERE user_id=?", (user_id,)).fetchone() is not None


def set_consent(user_id: int, teacher_id: int, given: bool, note: str | None = None) -> None:
    conn = get_conn()
    if given:
        conn.execute("INSERT OR REPLACE INTO guardian_consent (user_id, recorded_by, note, created_at) VALUES (?,?,?,?)",
                     (user_id, teacher_id, note, now()))
    else:   # consent withdrawn: the companion stops and the learner's companion memory is deleted
        conn.execute("DELETE FROM guardian_consent WHERE user_id=?", (user_id,))
        for t in ("companion_messages", "companion_items", "hypotheses", "episodes"):
            conn.execute(f"DELETE FROM {t} WHERE user_id=?", (user_id,))
    audit(teacher_id, "consent_given" if given else "consent_withdrawn", f"user:{user_id}")
    conn.commit()


def audit(actor_id: int | None, action: str, target: str | None = None) -> None:
    get_conn().execute("INSERT INTO audit_log (actor_id, action, target, created_at) VALUES (?,?,?,?)",
                       (actor_id, action, target, now()))


# ---------- safeguarding screen (runs on every learner message before anything else) ----------
_SAFEGUARDING = {
    "self_harm": r"kill myself|killing myself|suicid\w*|want to die|wanna die|end my life|hurt myself|harm myself|cut myself|"
                 r"don'?t want to live|nataka kufa|kujiua|nijiue",
    "abuse": r"\babuse[ds]?\b|beats? me\b|beating me|touch(ed|es|ing) me|rape[ds]?\b|molest\w*|"
             r"ananipiga|wananipiga|ananigusa",
    "distress": r"nobody cares|no one cares|hate my life|i'?m worthless|hopeless|can'?t go on|scared to go home",
}
SAFEGUARDING_REPLY = ("Thank you for telling me. What you wrote sounds important, and you deserve help from a person, "
                      "not just an app. Please talk to a teacher you trust or another adult today. In Kenya you can "
                      "also call Childline Kenya on 116, free from any phone. I have let your school's safeguarding "
                      "teacher know that you may need support.")


def safeguarding_screen(text: str) -> str | None:
    t = (text or "").lower()
    for cat, pattern in _SAFEGUARDING.items():
        if re.search(pattern, t):
            return cat
    return None


def raise_alert(user_id: int, category: str) -> None:
    """The alert stores who and what kind, never the message itself (that stays in the 14-day transcript)."""
    get_conn().execute("INSERT INTO safeguarding_alerts (user_id, category, created_at) VALUES (?,?,?)",
                       (user_id, category, now()))
    get_conn().commit()


# ---------- budget ----------
def ai_calls_today() -> int:
    r = get_conn().execute("SELECT calls FROM ai_usage WHERE day=?", (date.today().isoformat(),)).fetchone()
    return r["calls"] if r else 0


def ai_budget_ok() -> bool:
    return ai_calls_today() < AI_DAILY_LIMIT


def count_ai_call() -> None:
    get_conn().execute("INSERT INTO ai_usage (day, calls) VALUES (?, 1) ON CONFLICT(day) DO UPDATE SET calls = calls + 1",
                       (date.today().isoformat(),))


def turns_today(user_id: int) -> int:
    return get_conn().execute("SELECT COUNT(*) FROM companion_messages WHERE user_id=? AND role='learner' AND created_at >= ?",
                              (user_id, date.today().isoformat())).fetchone()[0]


# ---------- topic and content rules ----------
def companion_allowed(sub_strand_id: str) -> bool:
    return not get_kb().is_restricted(sub_strand_id)


def screen_output(text: str, sub_strand_id: str) -> list[str]:
    """Problems in text the agent is about to show: out-of-scope or unsafe words, judgements about the learner."""
    kb, low, issues = get_kb(), (text or "").lower(), []
    for w in kb.policy.get("exclusion_keywords", {}).get(sub_strand_id, []):
        if w.lower() in low:
            issues.append(f"out of scope: {w}")
    if re.search(r"\b(taste|lick|drink|swallow|sniff)\b", low) and re.search(r"\b(acid|chemical|solution|indicator|lab)", low):
        issues.append("suggests tasting or touching a chemical")
    if lm.banned(text) and re.search(r"\byou (are|seem|look)\b", low):
        issues.append("makes a judgement about the learner")
    return issues


def validate_plan(plan: dict, ctx: dict) -> tuple[dict, list[str]]:
    """Check the AI's plan against the rules; return a cleaned plan and the problems found."""
    errs: list[str] = []
    if not isinstance(plan, dict):
        return {}, ["plan is not an object"]
    action = plan.get("action")
    if action not in ACTIONS:
        errs.append(f"unknown action {action!r}")
    approach = plan.get("approach")
    if approach is not None and approach not in lm.APPROACHES:
        errs.append(f"unknown approach {approach!r}")
    outcome = plan.get("target_outcome") or ctx["outcome_ids"][0]
    if outcome not in ctx["allowed_outcomes"]:
        errs.append(f"outcome {outcome!r} is not part of this topic")
    mid = plan.get("misconception_id")
    if mid and mid not in ctx["known_misconceptions"]:
        errs.append(f"unknown misconception {mid!r}")
    reason = str(plan.get("reason_for_learner") or "")[:220]
    if lm.banned(reason):
        errs.append("reason makes a judgement Edu-Bora never states")
    message = str(plan.get("message") or "")[:900]
    if message:
        errs += screen_output(message, ctx["sub_strand_id"])
    clean = {"action": action, "approach": approach, "target_outcome": outcome, "misconception_id": mid,
             "reason_for_learner": reason, "message": message,
             "interpretation": str(plan.get("interpretation") or "")[:300],
             "needs_more_info": bool(plan.get("needs_more_info")),
             "hypotheses": [h for h in (plan.get("hypotheses") or []) if isinstance(h, dict)][:2],
             "new_misconception": plan.get("new_misconception") if isinstance(plan.get("new_misconception"), str) else None}
    return clean, errs


# ---------- retention ----------
TRANSCRIPT_DAYS = 14


def purge_expired() -> dict:
    """Delete chat transcripts older than 14 days and expire stale hypotheses. Evidence summaries stay."""
    from datetime import datetime, timedelta, timezone
    cutoff = (datetime.now(timezone.utc) - timedelta(days=TRANSCRIPT_DAYS)).isoformat(timespec="seconds")
    conn = get_conn()
    n = conn.execute("DELETE FROM companion_messages WHERE created_at < ?", (cutoff,)).rowcount
    m = conn.execute("DELETE FROM companion_items WHERE created_at < ?", (cutoff,)).rowcount
    h = lm.expire_hypotheses()
    conn.commit()
    return {"messages_deleted": n, "items_deleted": m, "hypotheses_expired": h}
