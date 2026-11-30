"""The companion's tools: the only actions the agent can take, each with a typed contract.

The AI never touches the database. It names a tool and arguments in its plan; the orchestrator checks the
plan (policy.validate_plan) and calls these functions. Generated text goes through the same checks as
lessons. When the AI is unavailable or over budget, every generating tool has a no-AI path.
"""
from __future__ import annotations

import json
import random

from pydantic import BaseModel, Field

from .. import learner_model as lm
from .. import learning
from ..ai import bank
from ..ai.providers import MockProvider, ProviderError, get_provider
from ..curriculum import get_kb, rag
from ..db import get_conn, now
from . import policy


# ---------- contracts ----------
class Chunk(BaseModel):
    id: str
    text: str
    label: str
    source: str
    sub_strand_id: str
    outcome_id: str | None = None
    score: float


class Retrieved(BaseModel):
    chunks: list[Chunk]
    insufficient: bool


class OutcomeState(BaseModel):
    outcome_id: str
    mastery: float | None
    evidence: int
    confidence: str


class KnowledgeView(BaseModel):
    outcomes: list[OutcomeState]
    misconceptions: list[dict]
    hypotheses: list[dict]


class Item(BaseModel):
    """A question the companion asks. option_misconceptions ties wrong options to known misconceptions."""
    question: str
    options: list[str] = Field(min_length=2, max_length=4)
    answer_index: int
    explanation: str = ""
    outcome_id: str
    option_misconceptions: list[str | None] = []
    source: str


class Explanation(BaseModel):
    text: str
    approach: str | None
    sources: list[str]          # chunk ids or catalogue ids the text rests on
    generated_by: str           # "team" (catalogue), "ai:<model>" or "curriculum" (quoted)


class Assessment(BaseModel):
    correct: bool
    misconception: str | None
    resolved: list[str]
    closed_interventions: list[dict]


# ---------- AI helper ----------
def _ai():
    """A real provider within budget, or None (then tools use their no-AI path)."""
    if not policy.ai_budget_ok():
        return None
    try:
        p = get_provider()
    except ProviderError:
        return None
    return None if isinstance(p, MockProvider) else p


def call_ai(system: str, user: str) -> dict | None:
    p = _ai()
    if p is None:
        return None
    policy.count_ai_call()
    try:
        out = p.generate(system, user)
        return out | {"_model": f"{p.name}:{p.model}"} if isinstance(out, dict) else None
    except ProviderError:
        return None


# ---------- 1. retrieve_curriculum_content ----------
def retrieve_curriculum_content(query: str, grade: int | None, sub_strand_id: str | None, k: int = 4) -> Retrieved:
    r = rag.retrieve(query, grade=grade, sub_strand_id=sub_strand_id, k=k)
    return Retrieved(chunks=[Chunk(**{f: c.get(f) for f in Chunk.model_fields}) for c in r["chunks"]],
                     insufficient=r["insufficient"])


# ---------- 2. retrieve_previous_learning_history ----------
def retrieve_previous_learning_history(user_id: int, sub_strand_id: str) -> dict:
    eps = lm.episodes(user_id, sub_strand_id, limit=3)
    att = [dict(r) for r in get_conn().execute(
        "SELECT kind, score, total, created_at FROM attempts WHERE user_id=? AND sub_strand_id=? ORDER BY id DESC LIMIT 3",
        (user_id, sub_strand_id))]
    return {"episodes": [e["summary"] for e in eps], "recent_attempts": att}


# ---------- 3. inspect_learner_knowledge_state ----------
def inspect_learner_knowledge_state(user_id: int, outcome_ids: list[str], sub_strand_id: str) -> KnowledgeView:
    ks = lm.knowledge(user_id, outcome_ids)
    return KnowledgeView(
        outcomes=[OutcomeState(outcome_id=o, **ks[o]) for o in outcome_ids if o in ks],
        misconceptions=[{"id": m["misconception_id"], "description": m["description"], "status": m["status"]}
                        for m in lm.learner_misconceptions(user_id, sub_strand_id)],
        hypotheses=[{"id": h["id"], "category": h["category"], "statement": h["statement"],
                     "confidence": h["confidence"]} for h in lm.hypotheses(user_id)][:5])


# ---------- 4. retrieve_relevant_learning_resources ----------
def retrieve_relevant_learning_resources(lesson: dict, outcome_id: str) -> dict:
    """Steps of the current lesson that teach this outcome (the companion points back to them)."""
    steps = [{"step": i, "heading": s.get("heading"), "body": s.get("body")}
             for i, s in enumerate(lesson.get("sections", [])) if outcome_id in (s.get("outcome_ids") or [])]
    return {"steps": steps}


# ---------- 5. generate_personalised_explanation ----------
EXPLAIN_SYSTEM = """You are a patient Integrated Science tutor for a Kenyan Grade 7-9 learner.
Write ONE short explanation (at most 90 words) of the idea named, using the approach named:
everyday_example = a familiar Kenyan example; vocabulary_first = define the key words first;
worked_example = one example step by step; guided_discovery = a question that leads the learner to the idea, then a hint.
Use ONLY facts from the SOURCES. Address the misconception if one is given, starting from what the learner
believes. Do not judge the learner. Reply with JSON: {"text": "...", "sources": ["source ids you used"]}"""


def generate_personalised_explanation(outcome_id: str, approach: str, misconception_id: str | None,
                                      interest: str | None, retrieved: Retrieved, step_text: str = "") -> Explanation:
    m = lm.misconception(misconception_id) if misconception_id else None
    fixes = (m or {}).get("data", {}).get("fixes", {})
    if approach in fixes:   # team-written fix: no AI call needed
        return Explanation(text=fixes[approach], approach=approach, sources=[misconception_id], generated_by="team")
    kb = get_kb()
    oid_text = next((o["text"] for o in kb.get(outcome_id.rsplit("-", 1)[0]).learning_outcomes if o["id"] == outcome_id), outcome_id)
    src = [{"id": c.id, "text": c.text} for c in retrieved.chunks] + ([{"id": "step", "text": step_text}] if step_text else [])
    out = call_ai(EXPLAIN_SYSTEM, json.dumps({"idea": oid_text, "approach": approach, "interest": interest,
                                              "misconception": (m or {}).get("description"), "sources": src}))
    if out and isinstance(out.get("text"), str):
        text, cited = out["text"].strip(), set(out.get("sources") or [])
        valid = {s["id"] for s in src}
        if 10 <= len(text.split()) <= 120 and cited and cited <= valid and not policy.screen_output(text, outcome_id.rsplit("-", 1)[0]):
            return Explanation(text=text, approach=approach, sources=sorted(cited), generated_by=f"ai:{out['_model']}")
    # no AI (or it failed the checks): quote the lesson step or the curriculum, framed by the approach
    best = step_text or (retrieved.chunks[0].text if retrieved.chunks else oid_text)
    lead = {"vocabulary_first": "Let's start with the key words. ", "worked_example": "Let's go through it step by step. ",
            "everyday_example": "Here it is again, with an example. ", "guided_discovery": "Read this, then ask yourself why. "}
    return Explanation(text=lead.get(approach, "") + best, approach=approach,
                       sources=["step"] if step_text else [c.id for c in retrieved.chunks[:1]], generated_by="curriculum")


# ---------- 6. generate_diagnostic_question ----------
def generate_diagnostic_question(outcome_id: str, misconception_id: str | None, sub_strand_id: str,
                                 rng: random.Random | None = None) -> Item | None:
    rng = rng or random.Random()
    cands = [lm.misconception(misconception_id)] if misconception_id else \
        [m for m in lm.catalogue(sub_strand_id) if m["outcome_id"] == outcome_id]
    cands = [m for m in cands if m and m["data"].get("probe")]
    if cands:
        m = rng.choice(cands)
        p = m["data"]["probe"]
        order = list(range(len(p["options"])))
        rng.shuffle(order)
        return Item(question=p["question"], options=[p["options"][i] for i in order], answer_index=order.index(p["answer_index"]),
                    outcome_id=m["outcome_id"], option_misconceptions=[p["option_misconceptions"][i] for i in order],
                    explanation=m["data"]["fixes"].get("vocabulary_first", ""), source=f"catalogue:{m['id']}")
    return generate_practice_exercise(outcome_id, sub_strand_id, rng=rng)


# ---------- 7. generate_practice_exercise ----------
def generate_practice_exercise(outcome_id: str, sub_strand_id: str, rng: random.Random | None = None,
                               lesson: dict | None = None) -> Item | None:
    rng = rng or random.Random()
    pool = list(bank.for_sub_strand(sub_strand_id)) + ([dict(q) for q in lesson.get("quiz", [])] if lesson else [])
    items = [q for q in pool if q.get("outcome_id") == outcome_id] or pool   # same outcome first, else the topic
    if not items:
        return None
    q = rng.choice(items)
    return Item(question=q["question"], options=q["options"], answer_index=q["answer_index"],
                explanation=q.get("explanation", ""), outcome_id=q["outcome_id"], source="bank")


# ---------- 8. assess_learner_response ----------
def assess_learner_response(user_id: int, sub_strand_id: str, item: Item, given: int | None) -> Assessment:
    obs = lm.observe_answer(user_id, sub_strand_id, item.outcome_id, item.question, item.options, given,
                            item.answer_index, "probe" if item.option_misconceptions else "companion",
                            option_misconceptions=item.option_misconceptions or None)
    learning.nudge_mastery(user_id, item.outcome_id, 1.0 if obs["correct"] else 0.0)
    return Assessment(correct=obs["correct"], misconception=obs["misconception"], resolved=obs["resolved"],
                      closed_interventions=obs["closed"])


# ---------- 9. update_learner_model ----------
def update_learner_model(user_id: int, sub_strand_id: str, hypotheses: list[dict], evidence_ids: set[str],
                         new_misconception: str | None = None, outcome_id: str | None = None) -> dict:
    saved, rejected = [], []
    for h in hypotheses[:2]:
        hid, errs = lm.save_hypothesis(user_id, h | {"sub_strand_id": sub_strand_id, "kind": "inferred"}, evidence_ids)
        (saved if hid else rejected).append(hid if hid else {"statement": h.get("statement"), "errors": errs})
    proposed = lm.propose_misconception(sub_strand_id, outcome_id, new_misconception) if new_misconception and outcome_id else None
    return {"saved": saved, "rejected": rejected, "proposed_misconception": proposed}


# ---------- 10. recommend_next_learning_activity ----------
def recommend_next_learning_activity(user_id: int) -> dict:
    p = get_conn().execute("SELECT * FROM student_profiles WHERE user_id=?", (user_id,)).fetchone()
    return learning.recommend(user_id, p["grade"], json.loads(p["difficult_topics"] or "[]"))


# ---------- 11. save_learning_session ----------
def save_learning_session(user_id: int, resource_id: int | None, sub_strand_id: str, since: str) -> dict:
    return lm.save_episode(user_id, resource_id, sub_strand_id, since)


def store_item(user_id: int, resource_id: int | None, item: Item, intervention_id: int | None) -> int:
    cur = get_conn().execute(
        "INSERT INTO companion_items (user_id, resource_id, outcome_id, item, intervention_id, created_at) VALUES (?,?,?,?,?,?)",
        (user_id, resource_id, item.outcome_id, item.model_dump_json(), intervention_id, now()))
    return cur.lastrowid
