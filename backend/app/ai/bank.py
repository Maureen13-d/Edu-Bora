"""Hand-written question bank: diagnostic items and no-AI fallback quizzes."""
from __future__ import annotations

import json
import random
from functools import lru_cache
from pathlib import Path

_PATH = Path(__file__).with_name("question_bank.json")


@lru_cache(maxsize=1)
def all_items() -> list[dict]:
    raw = json.loads(_PATH.read_text(encoding="utf-8"))["items"]
    items, counters = [], {}
    for outcome_id, question, options, answer_index, explanation in raw:
        sub_strand = outcome_id.rsplit("-", 1)[0]
        counters[sub_strand] = counters.get(sub_strand, 0) + 1
        qid = f"{sub_strand}-q{counters[sub_strand]}"
        # The source lists the right answer first; shuffle with a fixed seed per question
        # so the position is stable between runs but not always "A".
        order = list(range(len(options)))
        random.Random(qid).shuffle(order)
        items.append({
            "id": qid,
            "sub_strand_id": sub_strand,
            "outcome_id": outcome_id,
            "question": question,
            "options": [options[i] for i in order],
            "answer_index": order.index(answer_index),
            "explanation": explanation,
        })
    return items


def for_sub_strand(sub_strand_id: str) -> list[dict]:
    return [q for q in all_items() if q["sub_strand_id"] == sub_strand_id]


def by_id(qid: str) -> dict | None:
    return next((q for q in all_items() if q["id"] == qid), None)


def diagnostic_for_grade(grade: int, exclude: set[str]) -> list[dict]:
    """First item of each sub-strand in the grade, skipping restricted topics."""
    seen, out = set(), []
    for q in all_items():
        ss = q["sub_strand_id"]
        if ss.startswith(f"IS-G{grade}-") and ss not in exclude and ss not in seen:
            seen.add(ss)
            out.append(q)
    return out
