"""Create demo accounts and a simulated class.

Run from backend/:  python -m app.seed  (add --reset to wipe the database first)

- Live demo accounts start empty, so the demo shows onboarding and the real loop.
- Simulated students exist only so the teacher dashboard has a class to show.
  They are flagged is_simulated in the database and labelled 'Simulated' in the UI.
  No resource usage is simulated, so the reuse figures always come from real use.
"""
from __future__ import annotations

import json
import random
import sys

from datetime import date, timedelta

from . import config, learner_model, learning, study
from .ai import bank
from .auth import hash_password
from .curriculum import get_kb
from .db import get_conn, now

DEMO_PASSWORD = "demo1234"
LIVE_ACCOUNTS = [
    ("teacher", "teacher", "Mrs. Achieng (Teacher)"),
    ("amina", "student", "Amina"),
    ("brian", "student", "Brian"),
]
SIMULATED = [  # name, grade, interests, ability, avatar
    ("Kevin", 7, ["sports", "technology"], 0.85, "cheetah"), ("Faith", 7, ["music_arts", "health"], 0.7, "flamingo"),
    ("Collins", 7, ["technology"], 0.45, "robot"), ("Mercy", 7, ["farming_nature", "business"], 0.3, "giraffe"),
    ("Dennis", 7, ["business", "sports"], 0.6, "lion"), ("Joy", 7, ["health"], 0.75, "owl"),
    ("Ian", 7, ["sports"], 0.35, "zebra"), ("Grace", 7, ["technology", "music_arts"], 0.9, "astronaut"),
    ("Halima", 8, ["health", "farming_nature"], 0.55, "elephant"), ("Tony", 8, ["sports"], 0.4, "rhino"),
    ("Purity", 9, ["farming_nature"], 0.65, "monkey"), ("Samuel", 9, ["technology", "sports"], 0.5, "hippo"),
]


def _user(conn, username, role, name, simulated=False):
    row = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
    if row:
        return row["id"]
    cur = conn.execute(
        "INSERT INTO users (username, password_hash, role, display_name, is_simulated, created_at) VALUES (?,?,?,?,?,?)",
        (username, hash_password(DEMO_PASSWORD), role, name, int(simulated), now()))
    return cur.lastrowid


def seed(reset: bool = False) -> None:
    if reset and config.DATABASE_PATH.exists():
        config.DATABASE_PATH.unlink()
    conn = get_conn()
    for username, role, name in LIVE_ACCOUNTS:
        _user(conn, username, role, name)
    learner_model.load_catalogue()
    # demo set-up: the teacher is the school's safeguarding lead, and the two live demo students have a
    # (simulated) guardian consent on file so the learning companion can be shown. Real schools record it.
    conn.execute("UPDATE users SET safeguarding_lead=1 WHERE username='teacher'")
    for u in ("amina", "brian"):
        conn.execute("INSERT OR IGNORE INTO guardian_consent (user_id, recorded_by, note, created_at) "
                     "SELECT id, NULL, 'demo account', ? FROM users WHERE username=?", (now(), u))

    kb = get_kb()
    rng = random.Random(2026)
    restricted = {r["sub_strand"] for r in kb.policy["restricted_sub_strands"]}
    for name, grade, interests, ability, avatar in SIMULATED:
        username = f"sim_{name.lower()}"
        if conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            continue
        uid = _user(conn, username, "student", name, simulated=True)
        conn.execute("INSERT INTO student_profiles (user_id, grade, interest, interests, avatar, language, difficult_topics,"
                     " diagnostic_done, updated_at) VALUES (?,?,?,?,?,?,?,1,?)",
                     (uid, grade, interests[0], json.dumps(interests), avatar, "en", "[]", now()))
        topics = [s.id for s in sorted(kb.by_grade(grade), key=lambda s: s.id) if s.id not in restricted]
        for ss in topics[: rng.randint(3, len(topics))]:
            # topic difficulty varies so the dashboard shows real-looking spread
            p = max(0.05, min(0.95, ability + rng.uniform(-0.25, 0.15)))
            for _ in range(rng.randint(1, 2)):
                qs = bank.for_sub_strand(ss)
                results = learning.score(qs, [q["answer_index"] if rng.random() < p else (q["answer_index"] + 1) % 4
                                              for q in qs])
                learning.update_mastery(uid, results)
                learning.save_attempt(uid, "quiz", results, ss, simulated=True)
        # simulated study history over the last 10 weeks (more for keener students)
        today = date.today()
        for back in range(70):
            if rng.random() < 0.15 + 0.5 * ability:
                for _ in range(rng.randint(1, 3)):
                    study.add_simulated(uid, rng.choice(topics), today - timedelta(days=back), rng.randint(6, 35) * 60)
    conn.commit()
    print(f"Seeded. Demo password for all accounts: {DEMO_PASSWORD}")
    print("Live accounts: " + ", ".join(u for u, _, _ in LIVE_ACCOUNTS))


if __name__ == "__main__":
    seed(reset="--reset" in sys.argv)
