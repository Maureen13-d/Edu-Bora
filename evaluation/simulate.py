"""Simulated-learner evaluation of the learning companion.

Each simulated learner has a hidden truth the companion cannot see: true mastery per outcome, planted
misconceptions, guess and slip rates, and ONE teaching approach that genuinely helps them. They talk to the
real orchestrator (rule-based planner, no AI calls) for a number of turns. We then compare what Edu-Bora
believes with the hidden truth.

This checks that the machinery works as designed. It cannot show that real children learn more: the
simulation decides what "helps". Run:  python evaluation/simulate.py  (writes evaluation/results.json)
"""
from __future__ import annotations

import json
import random
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import config, db, learner_model as lm  # noqa: E402
from app.agent import orchestrator  # noqa: E402
from app.ai.generator import get_lesson  # noqa: E402
from app.auth import hash_password  # noqa: E402
from app.db import now  # noqa: E402
from app.seed import seed  # noqa: E402

TOPICS = {"IS-G7-2.1": 7, "IS-G8-3.1": 8}
MESSAGES = ["I don't get it", "test me", "explain it again", "give me an example"]


def setup(path: Path) -> None:
    config.DATABASE_PATH = path
    config.LLM_PROVIDER = "mock"
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    db.use_connection(conn)
    seed()


def make_learner(i: int, sid: str, grade: int, rng: random.Random) -> dict:
    conn = db.get_conn()
    cur = conn.execute("INSERT INTO users (username, password_hash, role, display_name, is_simulated, created_at) "
                       "VALUES (?,?,?,?,1,?)", (f"eval{i}", hash_password("x"), "student", f"Eval {i}", now()))
    uid = cur.lastrowid
    conn.execute("INSERT INTO student_profiles (user_id, grade, interest, interests, language, difficult_topics, diagnostic_done,"
                 " updated_at) VALUES (?,?,?,?,?,?,1,?)", (uid, grade, "technology", '["technology"]', "en", "[]", now()))
    conn.execute("INSERT INTO guardian_consent (user_id, recorded_by, note, created_at) VALUES (?,NULL,'simulation',?)", (uid, now()))
    conn.commit()
    cat = [m for m in lm.catalogue(sid)]
    held = set(m["id"] for m in rng.sample(cat, rng.randint(0, 2)))
    outcomes = sorted({m["outcome_id"] for m in cat})
    from app.curriculum import get_kb
    outcomes = get_kb().get(sid).outcome_ids
    return {"uid": uid, "sid": sid, "held": held, "planted": set(held), "best": rng.choice(lm.APPROACHES),
            "true": {o: rng.uniform(0.15, 0.6) for o in outcomes}, "guess": 0.25, "slip": 0.1}


def answer(L: dict, item: dict, rng: random.Random) -> int:
    """How the simulated learner answers: a held misconception pulls them to its option; otherwise
    they are right with probability that depends on their true mastery."""
    opts = item["options"]
    tied = item.get("option_misconceptions") or [None] * len(opts)
    for j, o in enumerate(opts):
        m = tied[j] if j < len(tied) and tied[j] else lm.match_misconception(L["sid"], item["question"], o)
        if m and m in L["held"] and rng.random() < 0.8:
            return j
    t = L["true"].get(item["outcome_id"], 0.4)
    if rng.random() < t * (1 - L["slip"]) + (1 - t) * L["guess"]:
        return item["answer_index"]
    wrong = [j for j in range(len(opts)) if j != item["answer_index"]]
    return rng.choice(wrong)


def apply_interventions(L: dict, seen: set, rng: random.Random, log: list) -> None:
    for r in db.get_conn().execute("SELECT * FROM interventions WHERE user_id=?", (L["uid"],)).fetchall():
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        good = r["approach"] == L["best"]
        o = r["outcome_id"]
        L["true"][o] = min(0.95, L["true"].get(o, 0.4) + (0.15 if good else 0.02))
        if r["misconception_id"] in L["held"] and rng.random() < (0.7 if good else 0.15):
            L["held"].discard(r["misconception_id"])
        log.append({"approach": r["approach"], "best": good})


def run_learner(L: dict, turns: int, rng: random.Random, generic: bool = False) -> dict:
    res = get_lesson(L["uid"], L["sid"], "technology", "core", "en")["resource"]
    rid, steps = res["id"], len(res["content"]["sections"])
    orchestrator.handle_turn(L["uid"], rid, 0, {"type": "open"}, rng)
    pending, seen, log, errors_at = None, set(), [], {}
    start_true = dict(L["true"])
    for t in range(1, turns + 1):
        step = (t // 6) % steps
        if pending:
            row = db.get_conn().execute("SELECT item FROM companion_items WHERE id=?", (pending["id"],)).fetchone() \
                if str(pending["id"]).isdigit() else None
            if row:
                item = json.loads(row["item"])
                out = orchestrator.handle_turn(L["uid"], rid, step, {"type": "answer", "item_id": pending["id"],
                                                                      "option": answer(L, item, rng)}, rng)
            else:   # a preference question: the learner names the approach that helps them
                pick = [a for a, _ in orchestrator.PREFERENCE_OPTIONS].index(L["best"])
                out = orchestrator.handle_turn(L["uid"], rid, step, {"type": "answer", "item_id": pending["id"], "option": pick}, rng)
        else:
            out = orchestrator.handle_turn(L["uid"], rid, step, {"type": "message", "text": rng.choice(MESSAGES)}, rng)
        pending = out["messages"][-1]["item"] if out["messages"] else None
        apply_interventions(L, seen, rng, log)
        if t in (5, 10, 20, turns):
            est = lm.knowledge(L["uid"], list(L["true"]))
            errs = [abs(est[o]["mastery"] - L["true"][o]) for o in L["true"] if est[o]["evidence"]]
            errors_at[t] = sum(errs) / len(errs) if errs else None
    rows = lm.learner_misconceptions(L["uid"], include_resolved=True)
    detected = {m["misconception_id"] for m in rows}                        # ever suspected
    confirmed = {m["misconception_id"] for m in rows                        # meets the app's confirmation rule
                 if m["signals"] >= 2 and m["signals"] >= 2 * m["counter"]}
    half = len(log) // 2
    return {"planted": sorted(L["planted"]), "detected": sorted(detected), "confirmed": sorted(confirmed), "error_at": errors_at,
            "best_share_first": (sum(x["best"] for x in log[:half]) / half) if half else None,
            "best_share_second": (sum(x["best"] for x in log[half:]) / (len(log) - half)) if len(log) - half else None,
            "gain": sum(L["true"][o] - start_true[o] for o in L["true"]) / len(L["true"]),
            "interventions": len(log)}


def evaluate(n_per_topic: int = 20, turns: int = 30, seed_: int = 2026) -> dict:
    rng = random.Random(seed_)
    # ignore_cleanup_errors: on Windows a just-closed SQLite file can still be locked for a moment
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        setup(Path(d) / "eval.db")
        adaptive, generic = [], []
        i = 0
        for sid, grade in TOPICS.items():
            for _ in range(n_per_topic):
                i += 1
                profile_rng = random.Random(rng.random())
                L = make_learner(i, sid, grade, profile_rng)
                adaptive.append(run_learner(L, turns, random.Random(rng.random())))
        # baseline: same kinds of learners, but explanations use a random approach (no learning about the learner)
        real_choose = lm.choose_approach
        lm.choose_approach = lambda uid, sid, rng=None, exclude=None: ((rng or random).choice(lm.APPROACHES), {})
        orchestrator.lm.choose_approach = lm.choose_approach
        try:
            rng = random.Random(seed_)
            for sid, grade in TOPICS.items():
                for _ in range(n_per_topic):
                    i += 1
                    profile_rng = random.Random(rng.random())
                    L = make_learner(i, sid, grade, profile_rng)
                    generic.append(run_learner(L, turns, random.Random(rng.random()), generic=True))
        finally:
            lm.choose_approach = real_choose
            orchestrator.lm.choose_approach = real_choose
            db.get_conn().close()   # close before the folder is deleted (Windows will not delete an open file)
            db._conn = None
    return summarise(adaptive, generic, n_per_topic, turns, seed_)


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 3) if xs else None


def summarise(adaptive: list, generic: list, n: int, turns: int, seed_: int) -> dict:
    def pr(key):
        tp = sum(len(set(r["planted"]) & set(r[key])) for r in adaptive)
        fp = sum(len(set(r[key]) - set(r["planted"])) for r in adaptive)
        fn = sum(len(set(r["planted"]) - set(r[key])) for r in adaptive)
        return {"found": tp, "false_alarms": fp, "recall": round(tp / (tp + fn), 3) if tp + fn else None,
                "precision": round(tp / (tp + fp), 3) if tp + fp else None}
    planted = sum(len(r["planted"]) for r in adaptive)
    err = {t: _mean([r["error_at"].get(t) for r in adaptive]) for t in (5, 10, 20, turns)}
    return {
        "setup": {"learners": len(adaptive), "per_topic": n, "topics": list(TOPICS), "turns": turns, "seed": seed_,
                  "planner": "rule-based (no AI calls)"},
        "knowledge_error": {f"after_{t}_turns": v for t, v in err.items()},
        "misconceptions": {"planted": planted, "suspected": pr("detected"), "confirmed": pr("confirmed")},
        "approach_choice": {"best_approach_share_first_half": _mean([r["best_share_first"] for r in adaptive]),
                            "best_approach_share_second_half": _mean([r["best_share_second"] for r in adaptive]),
                            "random_choice_would_be": 0.25},
        "learning_gain": {"adaptive": _mean([r["gain"] for r in adaptive]), "generic_random_approach": _mean([r["gain"] for r in generic])},
        "interventions_per_learner": _mean([r["interventions"] for r in adaptive]),
    }


if __name__ == "__main__":
    out = evaluate()
    (ROOT / "evaluation" / "results.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
