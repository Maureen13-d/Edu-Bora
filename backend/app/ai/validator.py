"""Checks every generated lesson pack before it is saved.

errors   -> the pack is rejected (the generator retries, then falls back to the mock provider)
warnings -> the pack is saved but the teacher sees them on the review screen
"""
from __future__ import annotations

from ..curriculum import get_kb


def validate_pack(pack: dict, sub_strand_id: str) -> tuple[list[str], list[str]]:
    kb = get_kb()
    allowed = set(kb.get(sub_strand_id).outcome_ids)
    errors: list[str] = []
    warnings: list[str] = []

    def need_str(key: str):
        if not isinstance(pack.get(key), str) or not pack[key].strip():
            errors.append(f"'{key}' must be a non-empty string")

    need_str("title")
    need_str("hook")

    sections = pack.get("sections")
    if not isinstance(sections, list) or not sections:
        errors.append("'sections' must be a non-empty list")
        sections = []
    for i, s in enumerate(sections):
        if not isinstance(s, dict) or not s.get("heading") or not s.get("body"):
            errors.append(f"section {i + 1} needs a heading and a body")
            continue
        bad = set(s.get("outcome_ids") or []) - allowed
        if bad:
            errors.append(f"section {i + 1} cites unknown outcomes {sorted(bad)}")

    warnings += tidy_steps(sections)

    quiz = pack.get("quiz")
    if not isinstance(quiz, list) or not 3 <= len(quiz) <= 8:
        errors.append("'quiz' must have 3 to 8 questions")
        quiz = quiz if isinstance(quiz, list) else []
    for i, q in enumerate(quiz):
        n = i + 1
        if not isinstance(q, dict):
            errors.append(f"question {n} is not an object")
            continue
        fb = q.get("option_feedback")
        if fb is not None and not (isinstance(fb, list) and len(fb) == len(q.get("options") or [])):
            q.pop("option_feedback")
        opts = q.get("options")
        if not isinstance(opts, list) or len(opts) != 4 or len({str(o).strip().lower() for o in opts}) != 4:
            errors.append(f"question {n} needs 4 different options")
        if not isinstance(q.get("answer_index"), int) or not 0 <= q["answer_index"] <= 3:
            errors.append(f"question {n} has an invalid answer_index")
        if q.get("outcome_id") not in allowed:
            errors.append(f"question {n} cites unknown outcome {q.get('outcome_id')!r}")
        if not q.get("question") or not q.get("explanation"):
            errors.append(f"question {n} needs question and explanation text")

    for key in ("key_points", "flashcards"):
        if not isinstance(pack.get(key), list):
            errors.append(f"'{key}' must be a list")

    # Scope and safety checks become warnings for the teacher, not hard failures.
    text = _all_text(pack).lower()
    policy = kb.policy
    for word in policy.get("exclusion_keywords", {}).get(sub_strand_id, []):
        if word.lower() in text:
            warnings.append(f"Mentions '{word}', which KICD lists as out of scope for this sub-strand")
    for word in policy.get("safety_keywords", {}).get(sub_strand_id, []):
        if word.lower() in text:
            warnings.append(f"Mentions '{word}': check the activity is safe")
    covered = {q.get("outcome_id") for q in quiz if isinstance(q, dict)}
    assessable = {o["id"] for o in kb.get(sub_strand_id).learning_outcomes if o["domain"] != "attitude"}
    missing = assessable - covered
    if missing and not errors:
        warnings.append(f"Quiz does not test outcomes {sorted(missing)}")
    return errors, warnings


def tidy_steps(sections: list) -> list[str]:
    """Pictures and 'try it' checks are optional extras. A malformed one is removed (with a warning)
    instead of rejecting the whole lesson, so a small slip by the AI never costs a lesson."""
    warnings = []
    for i, s in enumerate(sections):
        if not isinstance(s, dict):
            continue
        pic = s.get("picture")
        if pic is not None and not _picture_ok(pic):
            s.pop("picture")
            warnings.append(f"Section {i + 1}: picture removed (not in a format the app can draw)")
        t = s.get("try_it")
        if isinstance(t, dict) and "feedback" in t and not (
                isinstance(t["feedback"], list) and len(t["feedback"]) == len(t.get("options") or [])):
            t.pop("feedback")
        if t is not None and not _try_ok(t):
            s.pop("try_it")
            warnings.append(f"Section {i + 1}: 'try it' question removed (needs 2-4 different options and a valid answer)")
    return warnings


def _labels(items, lo, hi) -> bool:
    return isinstance(items, list) and lo <= len(items) <= hi and all(
        isinstance(x, str) and x.strip() and len(x) <= 80 for x in items)


def _picture_ok(p) -> bool:
    if not isinstance(p, dict):
        return False
    kind = p.get("kind")
    if kind in ("flow", "parts"):
        return _labels(p.get("items"), 2, 6)
    if kind == "compare":
        return all(isinstance(p.get(side), dict) and _labels(p[side].get("items"), 1, 5) for side in ("left", "right"))
    return False


def _try_ok(t) -> bool:
    opts = t.get("options") if isinstance(t, dict) else None
    return (isinstance(opts, list) and 2 <= len(opts) <= 4 and len({str(o).strip().lower() for o in opts}) == len(opts)
            and isinstance(t.get("answer_index"), int) and 0 <= t["answer_index"] < len(opts)
            and bool(t.get("question")))


def _all_text(obj) -> str:
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        return " ".join(_all_text(v) for v in obj.values())
    if isinstance(obj, list):
        return " ".join(_all_text(v) for v in obj)
    return ""
