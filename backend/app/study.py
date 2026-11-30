"""Study time: sessions recorded while a lesson is open, and summaries for students and teachers.

A session starts when a lesson opens. The page reports visible time in small steps
(at most MAX_STEP seconds per report), so a tab left open in the background is not counted.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from .curriculum import get_kb
from .db import get_conn, now

MAX_STEP = 120          # seconds accepted per report
MAX_SESSION = 3 * 3600  # a single session never counts for more than 3 hours
CALENDAR_DAYS = 112     # 16 weeks shown on the calendar


def start(user_id: int, sub_strand_id: str, resource_id: int | None) -> int:
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO study_sessions (user_id, sub_strand_id, resource_id, started_at) VALUES (?,?,?,?)",
        (user_id, sub_strand_id, resource_id, now()))
    conn.commit()
    return cur.lastrowid


def add_seconds(user_id: int, session_id: int, seconds: int) -> int | None:
    seconds = max(0, min(int(seconds), MAX_STEP))
    conn = get_conn()
    row = conn.execute("SELECT seconds FROM study_sessions WHERE id=? AND user_id=?", (session_id, user_id)).fetchone()
    if row is None:
        return None
    total = min(row["seconds"] + seconds, MAX_SESSION)
    conn.execute("UPDATE study_sessions SET seconds=? WHERE id=?", (total, session_id))
    conn.commit()
    return total


def _local_day(iso: str) -> str:
    # Sessions are stored in UTC; the app is used in Kenya (UTC+3).
    return (datetime.fromisoformat(iso) + timedelta(hours=3)).date().isoformat()


def summary(user_id: int) -> dict:
    kb = get_kb()
    rows = get_conn().execute(
        "SELECT sub_strand_id, started_at, seconds FROM study_sessions WHERE user_id=? AND seconds > 0", (user_id,)
    ).fetchall()
    by_strand: dict[str, int] = defaultdict(int)
    by_topic: dict[str, int] = defaultdict(int)
    days: dict[str, dict] = defaultdict(lambda: {"sessions": 0, "minutes": 0})
    for r in rows:
        try:
            s = kb.get(r["sub_strand_id"])
        except KeyError:
            continue
        by_strand[s.strand_title] += r["seconds"]
        by_topic[s.id] += r["seconds"]
        d = days[_local_day(r["started_at"])]
        d["sessions"] += 1
        d["minutes"] += round(r["seconds"] / 60, 1)

    today = (datetime.now(timezone.utc) + timedelta(hours=3)).date()
    streak, cursor = 0, today
    if cursor.isoformat() not in days:
        cursor -= timedelta(days=1)          # a streak is still alive if you studied yesterday
    while cursor.isoformat() in days:
        streak += 1
        cursor -= timedelta(days=1)
    start_day = today - timedelta(days=CALENDAR_DAYS - 1)
    month_start = today.replace(day=1)
    return {
        "total_minutes": round(sum(by_strand.values()) / 60),
        "by_strand": [{"strand": k, "minutes": round(v / 60, 1)} for k, v in sorted(by_strand.items(), key=lambda x: -x[1])],
        "top_topics": [{"id": k, "title": kb.get(k).title, "minutes": round(v / 60, 1)}
                       for k, v in sorted(by_topic.items(), key=lambda x: -x[1])[:5]],
        "calendar": {"start": start_day.isoformat(), "today": today.isoformat(),
                     "days": {k: v for k, v in days.items() if k >= start_day.isoformat()}},
        "sessions_this_month": sum(v["sessions"] for k, v in days.items() if k >= month_start.isoformat()),
        "streak_days": streak,
    }


def minutes_since(user_id: int | None, days_back: int) -> float:
    since = (datetime.now(timezone.utc) - timedelta(days=days_back)).isoformat(timespec="seconds")
    q, args = "SELECT COALESCE(SUM(seconds),0) AS s FROM study_sessions WHERE started_at >= ?", [since]
    if user_id is not None:
        q += " AND user_id=?"
        args.append(user_id)
    return round(get_conn().execute(q, args).fetchone()["s"] / 60, 1)


def add_simulated(user_id: int, sub_strand_id: str, when: date, seconds: int) -> None:
    get_conn().execute(
        "INSERT INTO study_sessions (user_id, sub_strand_id, started_at, seconds, is_simulated) VALUES (?,?,?,?,1)",
        (user_id, sub_strand_id, datetime(when.year, when.month, when.day, 12, tzinfo=timezone.utc).isoformat(), seconds))
