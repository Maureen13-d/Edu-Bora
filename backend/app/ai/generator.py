"""Reuse-first resource generation: the library is checked before the AI is ever called.

This is the SDG 12 mechanism: one approved lesson pack serves every learner with the same
topic, interest, level and language, instead of generating a new one each time.
"""
from __future__ import annotations

import json
import logging

from ..curriculum import get_kb
from ..db import get_conn, now, row_to_dict
from .prompts import INTERESTS, PROMPT_VERSION, build_messages
from .providers import MockProvider, ProviderError, get_provider
from .validator import validate_pack

log = logging.getLogger("edubora.generator")
JSON_FIELDS = ("content", "outcome_ids", "warnings")


def personalisation_key(sub_strand_id: str, interest: str, level: str, language: str) -> str:
    if get_kb().is_restricted(sub_strand_id):
        return f"neutral|core|{language}"
    interest = interest if interest in INTERESTS else "general"
    return f"{interest}|{level}|{language}"


def find_reusable(sub_strand_id: str, key: str, include_drafts: bool) -> dict | None:
    conn = get_conn()
    statuses = ("approved", "draft") if include_drafts else ("approved",)
    placeholders = ",".join("?" * len(statuses))
    row = conn.execute(
        f"""SELECT * FROM resources WHERE sub_strand_id = ? AND personalisation_key = ?
            AND status IN ({placeholders})
            ORDER BY CASE status WHEN 'approved' THEN 0 ELSE 1 END, version DESC, id DESC LIMIT 1""",
        (sub_strand_id, key, *statuses),
    ).fetchone()
    return row_to_dict(row, JSON_FIELDS)


def find_any_approved(sub_strand_id: str, language: str) -> dict | None:
    row = get_conn().execute(
        """SELECT * FROM resources WHERE sub_strand_id = ? AND status = 'approved'
           AND personalisation_key NOT LIKE 'sign_ready|%'
           ORDER BY CASE WHEN personalisation_key LIKE ? THEN 0 ELSE 1 END, id DESC LIMIT 1""",
        (sub_strand_id, f"%|{language}"),
    ).fetchone()
    return row_to_dict(row, JSON_FIELDS)


def record_event(resource_id: int, user_id: int | None, event: str, simulated: bool = False) -> None:
    get_conn().execute(
        "INSERT INTO resource_events (resource_id, user_id, event, is_simulated, created_at) VALUES (?,?,?,?,?)",
        (resource_id, user_id, event, int(simulated), now()),
    )


def generate_pack(sub_strand_id: str, interest: str, level: str, language: str) -> tuple[dict, str, list[str]]:
    """Returns (pack, source_label, warnings). Never raises for provider problems: falls back to mock."""
    kb = get_kb()
    context = kb.grounding_context(sub_strand_id)
    warnings: list[str] = []
    try:
        provider = get_provider()
    except ProviderError as e:
        provider = MockProvider()
        warnings.append(f"AI provider unavailable ({e}); sample content used")

    if isinstance(provider, MockProvider):
        pack = provider.build(context, interest, level)
        source = "authored" if pack.pop("_authored", False) else "mock"
        errors, w = validate_pack(pack, sub_strand_id)
        return pack, source, warnings + w + [f"Validation: {e}" for e in errors]

    system, user = build_messages(context, interest, level, language)
    last_errors: list[str] = []
    for attempt in range(2):
        try:
            pack = provider.generate(system, user)
        except ProviderError as e:
            last_errors = [str(e)]
            log.warning("Generation failed (attempt %s): %s", attempt + 1, e)
            continue
        errors, w = validate_pack(pack, sub_strand_id)
        if not errors:
            return pack, f"{provider.name}:{provider.model}", warnings + w
        last_errors = errors
        log.warning("Generated pack failed validation (attempt %s): %s", attempt + 1, errors)

    pack = MockProvider().build(context, interest, level)
    source = "authored" if pack.pop("_authored", False) else "mock"
    _, w = validate_pack(pack, sub_strand_id)
    warnings.append("AI output could not be used (" + "; ".join(last_errors[:3]) + "); "
                    + ("hand-written lesson used" if source == "authored" else "sample content used"))
    return pack, source, warnings + w


def create_resource(sub_strand_id: str, key: str, pack: dict, source: str, warnings: list[str],
                    created_by: int | None, parent_id: int | None = None, version: int = 1) -> dict:
    outcome_ids = sorted({q["outcome_id"] for q in pack.get("quiz", [])}
                         | {o for s in pack.get("sections", []) for o in s.get("outcome_ids", [])})
    conn = get_conn()
    cur = conn.execute(
        """INSERT INTO resources (sub_strand_id, personalisation_key, content, outcome_ids, status, source,
           prompt_version, version, parent_id, warnings, created_by, created_at)
           VALUES (?,?,?,?, 'draft', ?,?,?,?,?,?,?)""",
        (sub_strand_id, key, json.dumps(pack, ensure_ascii=False), json.dumps(outcome_ids), source,
         PROMPT_VERSION, version, parent_id, json.dumps(warnings), created_by, now()),
    )
    conn.commit()
    return row_to_dict(conn.execute("SELECT * FROM resources WHERE id = ?", (cur.lastrowid,)).fetchone(), JSON_FIELDS)


def get_lesson(user_id: int, sub_strand_id: str, interest: str, level: str, language: str) -> dict:
    """The student path: reuse if possible, generate only when nothing suitable exists."""
    kb = get_kb()
    conn = get_conn()
    key = personalisation_key(sub_strand_id, interest, level, language)

    if kb.is_restricted(sub_strand_id):
        res = find_any_approved(sub_strand_id, language)
        if res is None:
            return {"available": False, "restricted": True,
                    "message": "Your teacher will share this lesson. It uses teacher-approved material only."}
        record_event(res["id"], user_id, "reused")
        conn.commit()
        return {"available": True, "restricted": True, "reused": True, "resource": res}

    res = find_reusable(sub_strand_id, key, include_drafts=True)
    if res is not None:
        record_event(res["id"], user_id, "reused")
        conn.commit()
        return {"available": True, "restricted": False, "reused": True, "resource": res}

    interest_name, level_name, lang = key.split("|")
    pack, source, warnings = generate_pack(sub_strand_id, interest_name, level_name, lang)
    res = create_resource(sub_strand_id, key, pack, source, warnings, created_by=user_id)
    record_event(res["id"], user_id, "generated")
    conn.commit()
    return {"available": True, "restricted": False, "reused": False, "resource": res}
