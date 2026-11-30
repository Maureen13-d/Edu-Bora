"""One learner turn: observe -> interpret -> plan -> act -> evaluate -> update.

The plan comes from the AI planner when it is available and within budget; otherwise (or if its plan breaks
a rule) from the rule-based planner below, which uses the same learner model and tools. Either way the
policy layer decides what is allowed and code decides what is saved.
"""
from __future__ import annotations

import json
import random
import re

from .. import learner_model as lm
from ..ai.providers import ProviderError
from ..curriculum import get_kb
from ..db import get_conn, now
from . import policy, tools

APPROACH_NAMES = lm._catalogue_file()["approaches"]
PREFERENCE_OPTIONS = [("everyday_example", "Show me a real-life example"), ("vocabulary_first", "Explain the key words first"),
                      ("worked_example", "Go through one example step by step"), ("guided_discovery", "Ask me questions so I can work it out")]


class CompanionError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


# ---------- context ----------
def _context(user_id: int, resource_id: int, step: int | None) -> dict:
    conn = get_conn()
    r = conn.execute("SELECT * FROM resources WHERE id=?", (resource_id,)).fetchone()
    if r is None:
        raise CompanionError(404, "Lesson not found")
    sid = r["sub_strand_id"]
    if not policy.companion_allowed(sid):
        raise CompanionError(403, "This topic is taught with your teacher, so the companion is not available here.")
    if not policy.has_consent(user_id):
        raise CompanionError(403, "The learning companion needs a parent or guardian's consent first. Ask your teacher.")
    lesson = json.loads(r["content"])
    sections = lesson.get("sections", [])
    kb = get_kb()
    sub = kb.get(sid)
    step_i = step if step is not None and 0 <= step < len(sections) else None
    step_outcomes = (sections[step_i].get("outcome_ids") or []) if step_i is not None else []
    outcome_ids = step_outcomes or sub.outcome_ids
    prof = conn.execute("SELECT * FROM student_profiles WHERE user_id=?", (user_id,)).fetchone()
    return {
        "user_id": user_id, "resource_id": resource_id, "lesson": lesson, "sub_strand_id": sid, "topic": sub.title,
        "grade": sub.grade, "step": step_i, "step_heading": sections[step_i]["heading"] if step_i is not None else None,
        "step_text": sections[step_i].get("body", "") if step_i is not None else "",
        "outcome_ids": outcome_ids, "allowed_outcomes": set(sub.outcome_ids),
        "known_misconceptions": {m["id"] for m in lm.catalogue(sid)},
        "interest": (json.loads(prof["interests"] or "[]") or [prof["interest"]])[0] if prof else None,
    }


def _history(user_id: int, resource_id: int, n: int = 6) -> list[dict]:
    rows = get_conn().execute("SELECT id, role, text, meta FROM companion_messages WHERE user_id=? AND resource_id=? "
                              "ORDER BY id DESC LIMIT ?", (user_id, resource_id, n)).fetchall()
    return [{"id": f"msg:{r['id']}", "role": r["role"], "text": r["text"][:300], "meta": json.loads(r["meta"])} for r in rows][::-1]


def _save(user_id: int, resource_id: int, role: str, text: str, meta: dict) -> int:
    cur = get_conn().execute("INSERT INTO companion_messages (user_id, resource_id, role, text, meta, created_at) "
                             "VALUES (?,?,?,?,?,?)", (user_id, resource_id, role, text, json.dumps(meta), now()))
    return cur.lastrowid


# ---------- interpret ----------
_CONFUSED = r"don'?t (get|understand)|not sure|confus|lost|explain (it )?again|huh|sielewi|sijaelewa|hard to understand"
_EXAMPLE = r"\bexample|real life|mfano"
_TEST = r"test me|quiz me|practi[cs]e|give me a question|another question"


def classify(text: str) -> str:
    t = text.lower().strip()
    if re.search(_CONFUSED, t):
        return "confused"
    if re.search(_EXAMPLE, t):
        return "wants_example"
    if re.search(_TEST, t):
        return "wants_practice"
    if "?" in t or re.match(r"(what|why|how|which|where|when|is|are|does|do|can|will|who)\b", t):
        return "question"
    return "other"


# ---------- rule-based planner (no AI) ----------
def rules_plan(ctx: dict, situation: dict, rng: random.Random) -> dict:
    uid, sid = ctx["user_id"], ctx["sub_strand_id"]
    oid = situation.get("outcome_id") or ctx["outcome_ids"][0]
    failed = lm.recent_failed_approaches(uid, oid) | set(situation.get("disliked", []))
    approach, _ = lm.choose_approach(uid, sid, rng, exclude=failed if len(failed) < len(lm.APPROACHES) else None)
    if situation.get("preferred"):
        approach = situation["preferred"]
    state = lm.knowledge(uid, [oid])[oid]
    open_mis = [m for m in lm.learner_misconceptions(uid, sid) if m["outcome_id"] == oid]
    mis = situation.get("misconception") or (open_mis[0]["misconception_id"] if open_mis else None)
    stuck = len(lm.recent_failed_approaches(uid, oid, limit=5)) >= 2
    kind = situation["kind"]

    def plan(action, reason, **kw):
        return {"action": action, "approach": kw.get("approach"), "target_outcome": oid, "misconception_id": kw.get("mis"),
                "reason_for_learner": reason, "message": "", "hypotheses": [], "planner": "rules"}

    if kind == "answer":
        if situation["correct"]:
            if situation.get("helped"):
                return plan("encourage_next", "That explanation worked for you, so let's keep going.")
            if (state["mastery"] or 0) >= 0.8 and state["confidence"] != "low":
                return plan("challenge", "You are getting these right, so here is a harder one.")
            if situation.get("streak", 0) >= 2:
                return plan("encourage_next", "Two right in a row: you have got this part.")
            return plan("practice", "Nice. One more to make sure it sticks.")
        if stuck:
            pre = [p for p in get_kb().prerequisites_of(sid, hard_only=True)
                   if (lm.knowledge(uid, sub_strand_id=p) or {}) == {} or
                   min(v["mastery"] for v in lm.knowledge(uid, sub_strand_id=p).values()) < 0.6]
            if pre:
                return plan("revisit_prerequisite", "This idea builds on an earlier topic, so a quick look back may help.")
            if not situation.get("asked_preference"):
                return plan("ask_preference", "I have tried two ways of explaining this. Which way works best for you?")
            return plan("refer_to_teacher", "This one is worth asking your teacher about: a person can show it in a new way.")
        if mis:
            return plan("explain_differently", f"Your answer suggests: {lm.misconception(mis)['description'].lower()}. "
                        "Let's look at that part.", approach=approach, mis=mis)
        if any(m["outcome_id"] == oid for m in lm.catalogue(sid)) and not situation.get("probed_recently"):
            return plan("ask_diagnostic", "Let's find out which part is tricky.", mis=None)
        return plan("explain_differently", "Let's look at it another way.", approach=approach)

    if kind == "confused":
        if situation.get("preferred"):
            return plan("explain_differently", f"You chose: {dict(PREFERENCE_OPTIONS)[approach].lower()}. Here goes.",
                        approach=approach, mis=mis)
        if mis:
            return plan("explain_differently", "Last time this part caused trouble, so let's start there.", approach=approach, mis=mis)
        if state["confidence"] in ("none", "low") and not situation.get("probed_recently") and \
                any(m["outcome_id"] == oid for m in lm.catalogue(sid)):
            return plan("ask_diagnostic", "First, one quick question so I can see where it gets confusing.")
        return plan("explain_differently", "Let's try a different way of explaining it.", approach=approach)
    if kind == "wants_example":
        return plan("give_example", "You asked for an example.", approach="everyday_example", mis=mis)
    if kind == "wants_practice":
        return plan("practice", "You asked to practise.")
    return plan("answer_question", "You asked a question, so I looked for the answer in your curriculum and lessons.")


# ---------- AI planner ----------
PLANNER_SYSTEM = """You are the planning part of a learning companion for Kenyan Junior School Integrated Science.
You choose ONE next teaching action for this learner from ALLOWED_ACTIONS, based on the evidence in the brief.
Rules:
- Think about why the learner may be struggling; a wrong answer is not always a lack of understanding
  (it may be vocabulary, reading the question, or a misconception). If the evidence is weak, choose
  ask_diagnostic or ask_preference instead of guessing.
- Prefer approaches that have helped this learner before; avoid approaches that recently failed.
- Stay inside the topic's learning outcomes. Never judge the learner's ability, personality, feelings,
  health or family. Never use learning-style labels.
- Hypotheses: at most 2, category from [knowledge, vocabulary, misconception, approach, pace, interest],
  each citing evidence ids from the brief and naming what would contradict it.
- reason_for_learner: one friendly sentence telling the learner why you chose this.
- message: only for answer_question: at most 90 words, using only the SOURCES, and list their ids in sources.
Reply with ONE JSON object:
{"interpretation": "...", "action": "...", "approach": "everyday_example|vocabulary_first|worked_example|guided_discovery|null",
 "target_outcome": "outcome id", "misconception_id": "known id or null", "new_misconception": "short description or null",
 "needs_more_info": true|false, "reason_for_learner": "...", "message": "...", "sources": ["..."],
 "hypotheses": [{"category": "...", "statement": "...", "test": "...", "evidence": ["ids"], "confidence": 0.3}]}"""


def ai_plan(ctx: dict, situation: dict, history: list[dict], retrieved: tools.Retrieved) -> dict | None:
    uid, sid = ctx["user_id"], ctx["sub_strand_id"]
    oid = situation.get("outcome_id") or ctx["outcome_ids"][0]
    kv = tools.inspect_learner_knowledge_state(uid, ctx["outcome_ids"], sid)
    brief = {
        "topic": ctx["topic"], "grade": ctx["grade"], "current_step": ctx["step_heading"], "step_text": ctx["step_text"][:600],
        "target_outcomes": [{"id": o, "text": next((x["text"] for x in get_kb().get(sid).learning_outcomes if x["id"] == o), "")}
                            for o in ctx["outcome_ids"]],
        "event": {k: v for k, v in situation.items() if k not in ("item",)},
        "knowledge_state": [o.model_dump() for o in kv.outcomes],
        "known_misconceptions": [{"id": m["id"], "description": m["description"]} for m in lm.catalogue(sid) if m["outcome_id"] == oid],
        "learner_misconceptions": kv.misconceptions, "open_hypotheses": kv.hypotheses,
        "approach_record": lm.approach_record(uid), "recently_failed_approaches": sorted(lm.recent_failed_approaches(uid, oid)),
        "interest": ctx["interest"], "history": history,
        "previous_sessions": tools.retrieve_previous_learning_history(uid, sid)["episodes"],
        "sources": [{"id": c.id, "label": c.label, "text": c.text} for c in retrieved.chunks],
        "ALLOWED_ACTIONS": policy.ACTIONS,
    }
    out = tools.call_ai(PLANNER_SYSTEM, json.dumps(brief, ensure_ascii=False))
    if not out:
        return None
    plan, errs = policy.validate_plan(out, ctx)
    if errs:
        return {"_rejected": errs}
    if plan["action"] == "answer_question":
        cited = set(out.get("sources") or [])
        if not plan["message"] or not cited or not cited <= {c.id for c in retrieved.chunks}:
            plan["message"] = ""   # the act step will answer from the sources instead
        plan["sources"] = sorted(cited)
    return plan | {"planner": out.get("_model", "ai")}


# ---------- act ----------
def _best_sentences(text: str, query: str, n: int = 2) -> str:
    """Without AI, quote only the sentences of a source that best match the question, in their original order."""
    from ..evidence import tokens
    sents = [x for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]
    if len(sents) <= n:
        return text
    q = {t[:5] for t in tokens(query)}
    overlap = [len(q & {t[:5] for t in tokens(x)}) for x in sents]
    best = max(range(len(sents)), key=lambda i: overlap[i]) if max(overlap) > 0 else 0
    return " ".join(sents[best:best + n])   # the best sentence and the one after it, for context



def _ask(ctx: dict, item: tools.Item | None, intervention_id: int | None) -> dict | None:
    if item is None:
        return None
    iid = tools.store_item(ctx["user_id"], ctx["resource_id"], item, intervention_id)
    return {"id": iid, "question": item.question, "options": item.options}


def act(ctx: dict, plan: dict, situation: dict, retrieved: tools.Retrieved, rng: random.Random) -> dict:
    uid, sid, oid = ctx["user_id"], ctx["sub_strand_id"], plan["target_outcome"]
    a = plan["action"]
    out = {"text": "", "item": None, "sources": [], "buttons": []}
    if a in ("explain_differently", "give_example"):
        approach = plan.get("approach") or "everyday_example"
        exp = tools.generate_personalised_explanation(oid, approach, plan.get("misconception_id"), ctx["interest"],
                                                      retrieved, ctx["step_text"])
        iid = lm.open_intervention(uid, ctx["resource_id"], oid, a, approach, plan.get("misconception_id"))
        follow = tools.generate_practice_exercise(oid, sid, rng, ctx["lesson"])
        out.update(text=exp.text + "\n\nNow try this one:", sources=exp.sources, approach=approach,
                   generated_by=exp.generated_by, item=_ask(ctx, follow, iid))
    elif a == "ask_diagnostic":
        item = tools.generate_diagnostic_question(oid, plan.get("misconception_id"), sid, rng)
        out.update(text="Which of these do you think is right? There's no score for this one.", item=_ask(ctx, item, None))
    elif a in ("practice", "challenge"):
        target = oid
        if a == "challenge":   # a different outcome in the topic that has had less practice
            ks = lm.knowledge(uid, sorted(ctx["allowed_outcomes"]))
            target = min(ks, key=lambda o: ks[o]["evidence"]) if ks else oid
        item = tools.generate_practice_exercise(target, sid, rng, ctx["lesson"])
        out.update(text="Here's one to try:" if a == "practice" else "Ready for a harder one?", item=_ask(ctx, item, None))
    elif a == "answer_question":
        if retrieved.insufficient:
            out["text"] = (f"I can only help with your Integrated Science lessons, and I couldn't find that in your "
                           f"curriculum. Want to ask something about {ctx['topic']}?")
        elif plan.get("message"):
            out.update(text=plan["message"], sources=plan.get("sources", []), generated_by=plan.get("planner"))
        else:
            c = retrieved.chunks[0]
            out.update(text=f"{c.label}: {_best_sentences(c.text, situation.get('text', ''))}", sources=[c.id],
                       generated_by="curriculum")
    elif a == "revisit_prerequisite":
        pre = get_kb().prerequisites_of(sid, hard_only=True)
        if pre:
            p = get_kb().get(pre[0])
            out.update(text=f"This builds on {p.title} (Grade {p.grade}). A quick look back there will make this easier.",
                       buttons=[{"label": f"Open {p.title}", "lesson": p.id}])
        else:
            out["text"] = "Let's go back to the start of this step and read it slowly together."
    elif a == "ask_preference":
        out.update(text="I've tried a couple of ways. How would you like me to explain it?",
                   item={"id": f"pref:{oid}", "question": "Choose one:", "options": [lbl for _, lbl in PREFERENCE_OPTIONS]})
    elif a == "encourage_next":
        rec = tools.recommend_next_learning_activity(uid)
        nxt = f" Next: {rec['title']}." if rec.get("title") else ""
        out.update(text="Well done, that part is clicking." + nxt,
                   buttons=[{"label": "Next step in this lesson", "step": (ctx["step"] or 0) + 1}] if ctx["step"] is not None else [])
    elif a == "refer_to_teacher":
        out["text"] = "This is a good one to ask your teacher about. I've noted that this part is tricky so they can help."
    return out


# ---------- one turn ----------
def handle_turn(user_id: int, resource_id: int, step: int | None, event: dict, rng: random.Random | None = None) -> dict:
    rng = rng or random.Random()
    ctx = _context(user_id, resource_id, step)
    if policy.turns_today(user_id) >= policy.TURNS_PER_LEARNER_PER_DAY:
        raise CompanionError(429, "That's a lot of questions for one day! Take a break and come back tomorrow.")
    kind = event.get("type")
    history = _history(user_id, resource_id)
    situation: dict = {"outcome_id": ctx["outcome_ids"][0]}
    evidence_ids: set[str] = {h["id"] for h in history}

    # OBSERVE + INTERPRET
    if kind == "open":
        eps = lm.episodes(user_id, ctx["sub_strand_id"], limit=1)
        mis = lm.learner_misconceptions(user_id, ctx["sub_strand_id"])
        memory = ""
        if mis:
            memory = f" Last time, this part was tricky: {mis[0]['description'].lower()}. We can start there if you like."
        elif eps:
            memory = " Welcome back to this topic."
        text = (f"Hi! I'm your study buddy for {ctx['topic']}." + memory +
                " Ask me anything about this lesson, or tap a button below.")
        mid = _save(user_id, resource_id, "companion", text, {"action": "greet"})
        get_conn().commit()
        return {"messages": [{"id": mid, "text": text, "reason": None, "item": None, "sources": [], "buttons": []}],
                "quick": ["I don't get it", "Give me an example", "Test me"]}

    if kind == "message":
        text = str(event.get("text") or "").strip()[:policy.MAX_MESSAGE]
        if not text:
            raise CompanionError(422, "Type a message first")
        cat = policy.safeguarding_screen(text)
        lid = _save(user_id, resource_id, "learner", text, {"safeguarding": cat} if cat else {})
        if cat:
            policy.raise_alert(user_id, cat)
            mid = _save(user_id, resource_id, "companion", policy.SAFEGUARDING_REPLY, {"action": "safeguarding"})
            get_conn().commit()
            return {"messages": [{"id": mid, "text": policy.SAFEGUARDING_REPLY, "reason": None, "item": None,
                                  "sources": [], "buttons": []}], "safeguarding": True}
        evidence_ids.add(f"msg:{lid}")
        situation |= {"kind": classify(text), "text": text}
        query = text
    elif kind == "answer":
        item_id = str(event.get("item_id"))
        given = event.get("option")
        if item_id.startswith("pref:"):   # the learner told us how they want it explained: a stated preference
            approach = PREFERENCE_OPTIONS[int(given)][0] if isinstance(given, int) and 0 <= given < 4 else None
            if approach:
                lm.save_hypothesis(user_id, {"category": "approach", "kind": "stated", "statement":
                                   f"Asked for: {APPROACH_NAMES[approach].lower()}", "sub_strand_id": ctx["sub_strand_id"]}, set())
            _save(user_id, resource_id, "learner", PREFERENCE_OPTIONS[int(given)][1] if approach else "(no choice)", {})
            situation |= {"kind": "confused", "preferred": approach, "outcome_id": item_id[5:]}
            query = ctx["step_text"] or ctx["topic"]
        else:
            row = get_conn().execute("SELECT * FROM companion_items WHERE id=? AND user_id=? AND answered=0",
                                     (int(item_id), user_id)).fetchone()
            if row is None:
                raise CompanionError(404, "That question has already been answered")
            item = tools.Item.model_validate_json(row["item"])
            get_conn().execute("UPDATE companion_items SET answered=1 WHERE id=?", (row["id"],))
            res = tools.assess_learner_response(user_id, ctx["sub_strand_id"], item, given if isinstance(given, int) else None)
            chosen = item.options[given] if isinstance(given, int) and 0 <= given < len(item.options) else "(no answer)"
            lid = _save(user_id, resource_id, "learner", chosen, {"item": row["id"], "correct": res.correct})
            evidence_ids |= {f"msg:{lid}", f"item:{row['id']}"}
            recent = [h for h in history if h["role"] == "learner" and "correct" in h["meta"]]
            streak = 0
            for h in reversed(recent):
                if h["meta"].get("correct"):
                    streak += 1
                else:
                    break
            situation |= {"kind": "answer", "correct": res.correct, "misconception": res.misconception,
                          "outcome_id": item.outcome_id, "helped": any(c["status"] == "helped" for c in res.closed_interventions),
                          "streak": streak + (1 if res.correct else 0),
                          "probed_recently": any(h["meta"].get("action") == "ask_diagnostic" for h in history[-4:]),
                          "asked_preference": any(h["meta"].get("action") == "ask_preference" for h in history)}
            feedback = ("✔ Right! " if res.correct else f"Not quite: the answer is “{item.options[item.answer_index]}”. ") + \
                (item.explanation if not res.correct and item.explanation else "")
            situation["feedback"] = feedback.strip()
            query = item.question
    elif kind == "feedback":
        helpful = bool(event.get("helpful"))
        last = next((h for h in reversed(history) if h["role"] == "companion" and h["meta"].get("approach")), None)
        _save(user_id, resource_id, "learner", "👍" if helpful else "👎", {"feedback": helpful,
              "approach": last["meta"].get("approach") if last else None})
        get_conn().commit()
        return {"messages": [], "ok": True}
    else:
        raise CompanionError(422, "Unknown event")

    situation.setdefault("probed_recently", any(h["meta"].get("action") == "ask_diagnostic" for h in history[-4:]))
    situation.setdefault("asked_preference", any(h["meta"].get("action") == "ask_preference" for h in history))
    situation["disliked"] = [h["meta"]["approach"] for h in history if h["meta"].get("feedback") is False and h["meta"].get("approach")]
    retrieved = tools.retrieve_curriculum_content(query, ctx["grade"], ctx["sub_strand_id"])

    # PLAN: the AI planner if available, else the rules (same tools, same limits)
    plan, planner_note = None, None
    try:
        ap = ai_plan(ctx, situation, history, retrieved)
    except ProviderError:
        ap = None
    if ap and "_rejected" not in ap:
        plan = ap
    else:
        planner_note = ap["_rejected"] if ap else None
        plan = rules_plan(ctx, situation, rng)

    # ACT
    reply = act(ctx, plan, situation, retrieved, rng)
    text = (situation.get("feedback", "") + "\n\n" + reply["text"]).strip() if situation.get("feedback") else reply["text"]

    # UPDATE: hypotheses and proposals only through validation
    upd = tools.update_learner_model(user_id, ctx["sub_strand_id"], plan.get("hypotheses", []), evidence_ids,
                                     plan.get("new_misconception"), plan["target_outcome"]) if plan.get("planner") != "rules" else {}
    meta = {"action": plan["action"], "approach": reply.get("approach"), "planner": plan.get("planner"),
            "reason": plan.get("reason_for_learner"), "sources": reply["sources"], "generated_by": reply.get("generated_by"),
            "item": reply["item"]["id"] if reply["item"] else None, "rejected_plan": planner_note, "update": upd}
    mid = _save(user_id, resource_id, "companion", text, meta)
    n_turns = get_conn().execute("SELECT COUNT(*) FROM companion_messages WHERE user_id=? AND resource_id=? AND role='learner'",
                                 (user_id, resource_id)).fetchone()[0]
    if n_turns % 10 == 0:   # keep an evidence summary every 10 turns (transcripts are deleted after 14 days)
        since = get_conn().execute("SELECT MIN(created_at) FROM companion_messages WHERE user_id=? AND resource_id=?",
                                   (user_id, resource_id)).fetchone()[0]
        tools.save_learning_session(user_id, resource_id, ctx["sub_strand_id"], since)
    get_conn().commit()
    return {"messages": [{"id": mid, "text": text, "reason": plan.get("reason_for_learner"), "item": reply["item"],
                          "sources": reply["sources"], "buttons": reply["buttons"], "action": plan["action"],
                          "approach": reply.get("approach"), "planner": plan.get("planner")}],
            "quick": ["I don't get it", "Give me an example", "Test me"]}
