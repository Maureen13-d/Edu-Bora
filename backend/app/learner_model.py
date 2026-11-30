"""The learner model: what Edu-Bora believes about each learner, with the evidence behind it.

Everything here is deterministic and validated. The AI can *propose* hypotheses and misconceptions;
this module decides what is stored. Three kinds of record are kept apart everywhere:
  stated   - the learner said it
  observed - computed from their answers
  inferred - an AI hypothesis (never shown to teachers; the learner can reject it)
Spec: docs/AGENT_ARCHITECTURE.md
"""
from __future__ import annotations

import json
import random
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from . import config
from .db import get_conn, now

# ---------- knowledge state: Beta distribution per outcome ----------
DECAY = 0.92                 # older evidence counts a little less each time new evidence arrives
WEIGHTS = {"quiz": 1.0, "diagnostic": 0.8, "probe": 1.0, "practice": 0.6, "companion": 0.8}


def add_evidence(user_id: int, outcome_id: str, score: float, source: str) -> dict:
    """score in [0, 1] (1 = right first time, partial credit allowed). Returns the new state."""
    w = WEIGHTS.get(source, 0.6)
    conn = get_conn()
    row = conn.execute("SELECT alpha, beta, evidence FROM knowledge_state WHERE user_id=? AND outcome_id=?",
                       (user_id, outcome_id)).fetchone()
    a, b, n = (row["alpha"], row["beta"], row["evidence"]) if row else (1.0, 1.0, 0)
    a = 1 + (a - 1) * DECAY + w * score
    b = 1 + (b - 1) * DECAY + w * (1 - score)
    conn.execute(
        """INSERT INTO knowledge_state (user_id, outcome_id, sub_strand_id, alpha, beta, evidence, updated_at)
           VALUES (?,?,?,?,?,?,?) ON CONFLICT(user_id, outcome_id) DO UPDATE SET
           alpha=excluded.alpha, beta=excluded.beta, evidence=excluded.evidence, updated_at=excluded.updated_at""",
        (user_id, outcome_id, outcome_id.rsplit("-", 1)[0], a, b, n + 1, now()))
    return _state(a, b, n + 1)


def _state(a: float, b: float, n: int) -> dict:
    strength = a + b - 2
    conf = "low" if strength < 2.5 else "medium" if strength < 6 else "high"
    return {"mastery": round(a / (a + b), 3), "evidence": n, "confidence": conf, "strength": round(strength, 2)}


def knowledge(user_id: int, outcome_ids: list[str] | None = None, sub_strand_id: str | None = None) -> dict:
    q, args = "SELECT * FROM knowledge_state WHERE user_id=?", [user_id]
    if sub_strand_id:
        q, args = q + " AND sub_strand_id=?", args + [sub_strand_id]
    out = {r["outcome_id"]: _state(r["alpha"], r["beta"], r["evidence"]) for r in get_conn().execute(q, args)}
    if outcome_ids is not None:
        out = {o: out.get(o, {"mastery": None, "evidence": 0, "confidence": "none", "strength": 0}) for o in outcome_ids}
    return out


# ---------- misconception catalogue ----------
@lru_cache(maxsize=1)
def _catalogue_file() -> dict:
    path = config.REPO_ROOT / "curriculum/kenya-cbc/integrated-science/annotations/misconceptions.json"
    return json.loads(path.read_text(encoding="utf-8"))


APPROACHES = list(_catalogue_file()["approaches"])


def load_catalogue() -> None:
    """Copy the team catalogue into the database (idempotent). AI proposals live only in the database."""
    conn = get_conn()
    for m in _catalogue_file()["misconceptions"]:
        data = {k: m[k] for k in ("signals", "probe", "fixes")}
        conn.execute(
            """INSERT INTO misconception_catalogue (id, sub_strand_id, outcome_id, description, data, status, source, created_at)
               VALUES (?,?,?,?,?, 'approved', 'team', ?) ON CONFLICT(id) DO UPDATE SET
               description=excluded.description, data=excluded.data""",
            (m["id"], m["sub_strand_id"], m["outcome_id"], m["description"], json.dumps(data), now()))
    conn.commit()


def catalogue(sub_strand_id: str | None = None, include_proposed: bool = False) -> list[dict]:
    q = "SELECT * FROM misconception_catalogue WHERE status IN (%s)" % ("'approved','proposed'" if include_proposed else "'approved'")
    args: list = []
    if sub_strand_id:
        q += " AND sub_strand_id=?"
        args.append(sub_strand_id)
    rows = get_conn().execute(q + " ORDER BY id", args).fetchall()
    return [dict(r) | {"data": json.loads(r["data"])} for r in rows]


def misconception(mid: str) -> dict | None:
    r = get_conn().execute("SELECT * FROM misconception_catalogue WHERE id=?", (mid,)).fetchone()
    return dict(r) | {"data": json.loads(r["data"])} if r else None


def match_misconception(sub_strand_id: str, question: str, chosen: str) -> str | None:
    """Which known misconception does this wrong option suggest? Matching is by question words + option
    text, so it survives option shuffling."""
    q, o = question.lower(), chosen.strip().lower()
    for m in catalogue(sub_strand_id):
        for sig in m["data"].get("signals", []):
            if sig["o"].strip().lower() == o and sig["q"].lower() in q:
                return m["id"]
    return None


def note_misconception(user_id: int, mid: str, confirmed: bool = False) -> str:
    """A wrong answer that signals a misconception. Two signals, or a probe answer, confirm it."""
    conn = get_conn()
    row = conn.execute("SELECT * FROM learner_misconceptions WHERE user_id=? AND misconception_id=?",
                       (user_id, mid)).fetchone()
    if row is None:
        status = "suspected"   # one sign, even from a probe, may be a guess
        conn.execute("""INSERT INTO learner_misconceptions (user_id, misconception_id, status, signals, correct_since,
                        first_seen, last_seen) VALUES (?,?,?,1,0,?,?)""", (user_id, mid, status, now(), now()))
        return status
    signals = row["signals"] + 1
    # confirmed: at least two signs AND a consistent pattern (it is chosen at least twice as often as it is
    # passed over for another wrong answer), so a learner who is guessing is not labelled
    status = "confirmed" if signals >= 2 and signals >= 2 * row["counter"] else "suspected"
    conn.execute("""UPDATE learner_misconceptions SET status=?, signals=?, correct_since=0, last_seen=?
                    WHERE user_id=? AND misconception_id=?""", (status, signals, now(), user_id, mid))
    return status


def note_correct(user_id: int, outcome_id: str) -> list[str]:
    """Right answers on an outcome count towards resolving its misconceptions (2 in a row resolves)."""
    conn = get_conn()
    resolved = []
    for r in conn.execute("""SELECT lm.* FROM learner_misconceptions lm JOIN misconception_catalogue c
                             ON c.id = lm.misconception_id WHERE lm.user_id=? AND c.outcome_id=?
                             AND lm.status != 'resolved'""", (user_id, outcome_id)).fetchall():
        n = r["correct_since"] + 1
        status = "resolved" if n >= 2 else r["status"]
        conn.execute("""UPDATE learner_misconceptions SET correct_since=?, status=?, last_seen=?
                        WHERE user_id=? AND misconception_id=?""", (n, status, now(), user_id, r["misconception_id"]))
        if status == "resolved":
            resolved.append(r["misconception_id"])
    return resolved


def learner_misconceptions(user_id: int, sub_strand_id: str | None = None, include_resolved: bool = False) -> list[dict]:
    q = """SELECT lm.*, c.description, c.outcome_id, c.sub_strand_id FROM learner_misconceptions lm
           JOIN misconception_catalogue c ON c.id = lm.misconception_id WHERE lm.user_id=? AND lm.signals > 0"""
    args: list = [user_id]
    if sub_strand_id:
        q += " AND c.sub_strand_id=?"
        args.append(sub_strand_id)
    if not include_resolved:
        q += " AND lm.status != 'resolved'"
    return [dict(r) for r in get_conn().execute(q + " ORDER BY lm.last_seen DESC", args)]


def propose_misconception(sub_strand_id: str, outcome_id: str, description: str) -> str | None:
    """An AI-proposed misconception waits for teacher approval; it is never used before that."""
    description = description.strip()
    if not (10 <= len(description) <= 160) or banned(description):
        return None
    mid = "ai-" + re.sub(r"[^a-z0-9]+", "-", description.lower())[:40].strip("-")
    get_conn().execute(
        """INSERT OR IGNORE INTO misconception_catalogue (id, sub_strand_id, outcome_id, description, data, status, source, created_at)
           VALUES (?,?,?,?, '{}', 'proposed', 'ai', ?)""", (mid, sub_strand_id, outcome_id, description, now()))
    return mid


# ---------- hypotheses ----------
CATEGORIES = {"knowledge", "vocabulary", "misconception", "approach", "pace", "interest"}
# Never stored, whatever the AI proposes: learning-style labels, ability judgements, health, family, emotion.
_BANNED = re.compile(
    r"\b(visual|auditory|aural|kinaesthetic|kinesthetic|learning style|intelligen\w*|iq|smart|clever|stupid|dumb|lazy|"
    r"slow learner|gifted|talented|weak student|adhd|dyslex\w*|autis\w*|disab\w*|disorder|depress\w*|"
    r"anxi\w*|trauma\w*|stress\w*|sad|angry|upset|emotion\w*|mental|sick|illness|diagnos\w*|family|parent\w*|mother|"
    r"father|poor|poverty|rich|tribe|tribal|ethnic\w*|religio\w*|gender|girl|boy|personality)\b", re.I)


def banned(text: str) -> bool:
    return bool(_BANNED.search(text or ""))


def validate_hypothesis(h: dict, evidence_ids: set[str]) -> list[str]:
    errs = []
    if h.get("category") not in CATEGORIES:
        errs.append(f"category must be one of {sorted(CATEGORIES)}")
    st = str(h.get("statement", "")).strip()
    if not 10 <= len(st) <= 160:
        errs.append("statement must be 10-160 characters")
    if banned(st) or banned(h.get("test", "")):
        errs.append("statement makes a judgement Edu-Bora never stores (learning style, ability, health, family or emotions)")
    if h.get("kind", "inferred") not in ("stated", "observed", "inferred"):
        errs.append("bad kind")
    cited = set(h.get("evidence") or [])
    if h.get("kind", "inferred") != "stated" and not (cited and cited <= evidence_ids):
        errs.append("must cite evidence from this session")
    return errs


def save_hypothesis(user_id: int, h: dict, evidence_ids: set[str]) -> tuple[int | None, list[str]]:
    errs = validate_hypothesis(h, evidence_ids)
    if errs:
        return None, errs
    conn = get_conn()
    st = h["statement"].strip()
    same = conn.execute("SELECT * FROM hypotheses WHERE user_id=? AND statement=? AND status IN ('open','supported')",
                        (user_id, st)).fetchone()
    if same:   # seen again: more support
        ev = sorted(set(json.loads(same["evidence"])) | set(h.get("evidence") or []))
        conf = min(0.95, same["confidence"] + 0.15)
        conn.execute("UPDATE hypotheses SET evidence=?, confidence=?, status=?, last_observed=? WHERE id=?",
                     (json.dumps(ev), conf, "supported" if conf >= 0.6 else "open", now(), same["id"]))
        return same["id"], []
    cur = conn.execute(
        """INSERT INTO hypotheses (user_id, category, kind, sub_strand_id, statement, test, evidence, confidence,
           status, created_at, last_observed) VALUES (?,?,?,?,?,?,?,?, 'open', ?, ?)""",
        (user_id, h["category"], h.get("kind", "inferred"), h.get("sub_strand_id"), st, h.get("test"),
         json.dumps(sorted(set(h.get("evidence") or []))), float(min(0.6, max(0.2, h.get("confidence", 0.4)))), now(), now()))
    return cur.lastrowid, []


def contradict_hypothesis(user_id: int, hid: int) -> None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM hypotheses WHERE id=? AND user_id=?", (hid, user_id)).fetchone()
    if row:
        conf = max(0.0, row["confidence"] - 0.25)
        conn.execute("UPDATE hypotheses SET confidence=?, status=?, last_observed=? WHERE id=?",
                     (conf, "contradicted" if conf < 0.2 else row["status"], now(), hid))


def reject_hypothesis(user_id: int, hid: int) -> bool:
    """The learner says 'that's not right': the hypothesis is closed and never used again."""
    cur = get_conn().execute("UPDATE hypotheses SET status='rejected_by_learner', last_observed=? WHERE id=? AND user_id=?",
                             (now(), hid, user_id))
    get_conn().commit()
    return cur.rowcount == 1


def expire_hypotheses(days: int = 30) -> int:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    cur = get_conn().execute("UPDATE hypotheses SET status='expired' WHERE status IN ('open','supported') AND last_observed < ?",
                             (cutoff,))
    return cur.rowcount


def hypotheses(user_id: int, active_only: bool = True) -> list[dict]:
    q = "SELECT * FROM hypotheses WHERE user_id=?" + (" AND status IN ('open','supported')" if active_only else "")
    return [dict(r) | {"evidence": json.loads(r["evidence"])} for r in get_conn().execute(q + " ORDER BY id DESC", (user_id,))]


# ---------- interventions and what works for this learner ----------
def open_intervention(user_id: int, resource_id: int | None, outcome_id: str, action: str, approach: str | None,
                      misconception_id: str | None) -> int:
    before = knowledge(user_id, [outcome_id])[outcome_id]["mastery"]
    cur = get_conn().execute(
        """INSERT INTO interventions (user_id, resource_id, sub_strand_id, outcome_id, action, approach, misconception_id,
           mastery_before, status, created_at) VALUES (?,?,?,?,?,?,?,?, 'open', ?)""",
        (user_id, resource_id, outcome_id.rsplit("-", 1)[0], outcome_id, action, approach, misconception_id, before, now()))
    return cur.lastrowid


CLOSE_AFTER = 2


def evaluate_interventions(user_id: int, outcome_id: str, score: float) -> list[dict]:
    """A new answer on an outcome counts towards every open intervention on it. After 2 answers it closes,
    judged against what we expected before the explanation (the estimated mastery then):
    helped if the answers beat it by 0.2 or more, no change if they did not beat it at all, else unclear.
    So an explanation is not credited when the learner already knew the idea."""
    conn = get_conn()
    closed = []
    for r in conn.execute("SELECT * FROM interventions WHERE user_id=? AND outcome_id=? AND status='open'",
                          (user_id, outcome_id)).fetchall():
        n, s = r["answers"] + 1, r["score_sum"] + score
        status = "open"
        if n >= CLOSE_AFTER:
            gain = s / n - (r["mastery_before"] if r["mastery_before"] is not None else 0.5)
            status = "helped" if gain >= 0.2 else "no_change" if gain <= 0 else "unclear"
        conn.execute("UPDATE interventions SET answers=?, score_sum=?, status=?, closed_at=? WHERE id=?",
                     (n, s, status, now() if status != "open" else None, r["id"]))
        if status != "open":
            closed.append({"id": r["id"], "approach": r["approach"], "action": r["action"], "status": status})
    return closed


def approach_record(user_id: int | None, sub_strand_id: str | None = None) -> dict:
    """helped / no_change counts per approach (user_id None = the whole class)."""
    q = "SELECT approach, status, COUNT(*) n FROM interventions WHERE status IN ('helped','no_change','unclear') AND approach IS NOT NULL"
    args: list = []
    if user_id is not None:
        q += " AND user_id=?"
        args.append(user_id)
    if sub_strand_id:
        q += " AND sub_strand_id=?"
        args.append(sub_strand_id)
    out = {a: {"helped": 0, "no_change": 0, "unclear": 0} for a in APPROACHES}
    for r in get_conn().execute(q + " GROUP BY approach, status", args):
        if r["approach"] in out:
            out[r["approach"]][r["status"]] = r["n"]
    return out


def choose_approach(user_id: int, sub_strand_id: str, rng: random.Random | None = None,
                    exclude: set[str] | None = None) -> tuple[str, dict]:
    """Thompson sampling: draw a plausible success rate for each approach from what has worked for this
    learner (full weight) and for the class (half weight), and pick the best draw. Approaches that work are
    picked more often; others are still tried now and then, so the choice can change."""
    rng = rng or random.Random()
    mine, cls = approach_record(user_id, None), approach_record(None, sub_strand_id)
    draws = {}
    for a in APPROACHES:
        if exclude and a in exclude:
            continue
        s = 1 + mine[a]["helped"] + 0.2 * cls[a]["helped"] + 0.25 * mine[a]["unclear"]
        f = 1 + mine[a]["no_change"] + 0.2 * cls[a]["no_change"] + 0.25 * mine[a]["unclear"]
        draws[a] = rng.betavariate(s, f)
    best = max(draws, key=draws.get)
    return best, {"mine": mine, "draws": {k: round(v, 3) for k, v in draws.items()}}


def recent_failed_approaches(user_id: int, outcome_id: str, limit: int = 3) -> set[str]:
    rows = get_conn().execute("""SELECT approach FROM interventions WHERE user_id=? AND outcome_id=? AND status='no_change'
                                 ORDER BY id DESC LIMIT ?""", (user_id, outcome_id, limit)).fetchall()
    return {r["approach"] for r in rows if r["approach"]}


# ---------- episodes (what is kept long term instead of transcripts) ----------
def save_episode(user_id: int, resource_id: int | None, sub_strand_id: str, since: str) -> dict:
    conn = get_conn()
    ks = knowledge(user_id, sub_strand_id=sub_strand_id)
    ints = [dict(r) for r in conn.execute("""SELECT action, approach, status FROM interventions WHERE user_id=?
                                             AND sub_strand_id=? AND created_at >= ?""", (user_id, sub_strand_id, since))]
    mis = [{"id": m["misconception_id"], "status": m["status"]}
           for m in learner_misconceptions(user_id, sub_strand_id, include_resolved=True) if m["last_seen"] >= since]
    summary = {"outcomes": {k: v["mastery"] for k, v in ks.items()}, "interventions": ints, "misconceptions": mis}
    conn.execute("INSERT INTO episodes (user_id, resource_id, sub_strand_id, summary, created_at) VALUES (?,?,?,?,?)",
                 (user_id, resource_id, sub_strand_id, json.dumps(summary), now()))
    conn.commit()
    return summary


def episodes(user_id: int, sub_strand_id: str | None = None, limit: int = 3) -> list[dict]:
    q, args = "SELECT * FROM episodes WHERE user_id=?", [user_id]
    if sub_strand_id:
        q, args = q + " AND sub_strand_id=?", args + [sub_strand_id]
    return [dict(r) | {"summary": json.loads(r["summary"])}
            for r in get_conn().execute(q + " ORDER BY id DESC LIMIT ?", args + [limit])]


# ---------- one entry point for every answer the learner gives ----------
def observe_answer(user_id: int, sub_strand_id: str, outcome_id: str, question: str, options: list[str],
                   given: int | None, correct_index: int, source: str, score: float | None = None,
                   option_misconceptions: list | None = None) -> dict:
    """Record an answer as evidence: knowledge state, misconceptions, and any open interventions."""
    right = given == correct_index
    sc = score if score is not None else (1.0 if right else 0.0)
    tags = [(option_misconceptions[j] if option_misconceptions and j < len(option_misconceptions) and option_misconceptions[j]
             else match_misconception(sub_strand_id, question, o)) for j, o in enumerate(options)]
    state = add_evidence(user_id, outcome_id, sc, source)
    found, resolved = None, []
    if right:
        resolved = note_correct(user_id, outcome_id)
    elif given is not None and 0 <= given < len(options):
        if option_misconceptions and given < len(option_misconceptions) and option_misconceptions[given]:
            found = option_misconceptions[given]   # a probe built to tell misconceptions apart
            note_misconception(user_id, found, confirmed=True)
        else:
            wrong_tags = [tags[j] for j in range(len(options)) if j != correct_index]
            found = tags[given]
            # a sign only if the question could tell the difference: some other wrong option points elsewhere
            if found and wrong_tags.count(found) < len(wrong_tags):
                note_misconception(user_id, found)
            else:
                found = None
        for t in set(x for j, x in enumerate(tags) if x and j != correct_index and x != tags[given]):
            # its option was there but a different wrong one was chosen: evidence against it
            get_conn().execute(
                """INSERT INTO learner_misconceptions (user_id, misconception_id, status, signals, counter, correct_since,
                   first_seen, last_seen) VALUES (?,?, 'suspected', 0, 1, 0, ?, ?)
                   ON CONFLICT(user_id, misconception_id) DO UPDATE SET counter = counter + 1""", (user_id, t, now(), now()))
    closed = evaluate_interventions(user_id, outcome_id, sc)
    get_conn().commit()
    return {"correct": right, "state": state, "misconception": found, "resolved": resolved, "closed": closed}


# ---------- the learner's own view ----------
def learner_view(user_id: int) -> dict:
    """Everything the learner may see and correct, in plain words, grouped by stated / observed / inferred."""
    from .curriculum import get_kb
    kb = get_kb()
    prof = get_conn().execute("SELECT * FROM student_profiles WHERE user_id=?", (user_id,)).fetchone()
    stated = []
    if prof:
        interests = json.loads(prof["interests"] or "[]") or [prof["interest"]]
        stated.append({"text": "You like learning through: " + ", ".join(i.replace("_", " and ") for i in interests)})
        hard = json.loads(prof["difficult_topics"] or "[]")
        if hard:
            stated.append({"text": "You said these topics feel hard: " + ", ".join(kb.get(h).title for h in hard if _ok(kb, h))})
    topics = {}
    for oid, st in knowledge(user_id).items():
        sid = oid.rsplit("-", 1)[0]
        if not _ok(kb, sid):
            continue
        t = topics.setdefault(sid, {"topic": kb.get(sid).title, "outcomes": []})
        text = next((o["text"] for o in kb.get(sid).learning_outcomes if o["id"] == oid), oid)
        t["outcomes"].append({"id": oid, "text": text} | st)
    observed = []
    rec = approach_record(user_id)
    names = _catalogue_file()["approaches"]
    for a, r in rec.items():
        tried = r["helped"] + r["no_change"] + r["unclear"]
        if tried >= 2:
            observed.append({"text": f"{names[a]}: helped {r['helped']} of {tried} times"})
    return {
        "stated": stated,
        "observed": observed,
        "knowledge": list(topics.values()),
        "misconceptions": [{"id": m["misconception_id"], "text": m["description"], "status": m["status"],
                            "topic": kb.get(m["sub_strand_id"]).title} for m in learner_misconceptions(user_id, include_resolved=True)],
        "inferred": [{"id": h["id"], "text": h["statement"], "confidence": h["confidence"], "status": h["status"]}
                     for h in hypotheses(user_id)],
    }


def _ok(kb, sid: str) -> bool:
    try:
        kb.get(sid)
        return True
    except KeyError:
        return False
