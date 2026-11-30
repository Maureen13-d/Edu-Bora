"""Curriculum retrieval for the learning companion.

Three stores are kept apart: the KICD curriculum (the authority), Edu-Bora lessons (generated or
hand-written, labelled as such) and learner memory (never retrieved here). Every chunk carries its source
label so the companion can say "From your curriculum" versus "From an Edu-Bora lesson".
Restricted topics are never retrievable by the companion.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..db import get_conn
from ..evidence import BM25, tokens
from .loader import get_kb

MIN_SCORE = 2.0   # below this, the question is treated as not covered by our sources
MIN_COVERAGE = 0.34  # and more than a third of the question's key words (by stem) must appear in the best chunks
LABELS = {
    "kicd": "From your curriculum (KICD)",
    "approved": "From a teacher-approved Edu-Bora lesson",
    "authored": "From an Edu-Bora lesson (not yet teacher-approved)",
}
_cache: dict = {}


def stems(text: str) -> str:
    """Words cut to their first 5 letters, so attract ~ attraction and dispersed ~ dispersal."""
    return " ".join(t[:5] for t in tokens(text))


def _kicd_chunks() -> list[dict]:
    kb = get_kb()
    out = []
    for s in sorted(kb.sub_strands.values(), key=lambda x: x.id):
        if kb.is_restricted(s.id):
            continue
        head = f"{s.title} ({s.strand_title}, Grade {s.grade})"
        for o in s.learning_outcomes:
            out.append({"id": o["id"], "source": "kicd", "sub_strand_id": s.id, "outcome_id": o["id"], "grade": s.grade,
                        "text": f"{head}. Learning outcome: {o['text']}."})
        for i, item in enumerate(s.content_scope):
            out.append({"id": f"{s.id}/scope{i}", "source": "kicd", "sub_strand_id": s.id, "outcome_id": None,
                        "grade": s.grade, "text": f"{head}. Content: {item}."})
        for i, q in enumerate(s.key_inquiry_questions):
            out.append({"id": f"{s.id}/kiq{i}", "source": "kicd", "sub_strand_id": s.id, "outcome_id": None,
                        "grade": s.grade, "text": f"{head}. Key inquiry question: {q}"})
    return out


def _lesson_chunks() -> list[dict]:
    kb = get_kb()
    out = []
    path = Path(__file__).resolve().parents[1] / "ai" / "authored_lessons.json"
    authored = json.loads(path.read_text(encoding="utf-8"))["lessons"] if path.exists() else {}
    for sid, pack in authored.items():
        for i, s in enumerate(pack.get("sections", [])):
            out.append({"id": f"authored/{sid}/s{i}", "source": "authored", "sub_strand_id": sid,
                        "outcome_id": (s.get("outcome_ids") or [None])[0], "grade": kb.get(sid).grade,
                        "text": f"{s['heading']}. {s['body']}"})
    for r in get_conn().execute("""SELECT id, sub_strand_id, content FROM resources WHERE status='approved'
                                   AND personalisation_key NOT LIKE 'sign_ready|%'"""):
        if kb.is_restricted(r["sub_strand_id"]):
            continue
        content = json.loads(r["content"])
        for i, s in enumerate(content.get("sections", [])):
            out.append({"id": f"lesson/{r['id']}/s{i}", "source": "approved", "sub_strand_id": r["sub_strand_id"],
                        "outcome_id": (s.get("outcome_ids") or [None])[0], "grade": kb.get(r["sub_strand_id"]).grade,
                        "text": f"{s.get('heading', '')}. {s.get('body', '')}"})
    return out


def _index() -> tuple[list[dict], BM25]:
    n_approved = get_conn().execute("SELECT COUNT(*) FROM resources WHERE status='approved'").fetchone()[0]
    if _cache.get("key") != n_approved:   # rebuilt only when the approved library changes
        chunks = _kicd_chunks() + _lesson_chunks()
        _cache.update(key=n_approved, chunks=chunks,
                      bm25=BM25([(c["id"], stems(c["text"] + " " + c["text"].split(".")[0])) for c in chunks]))
    return _cache["chunks"], _cache["bm25"]


def retrieve(query: str, grade: int | None = None, sub_strand_id: str | None = None, k: int = 4,
             sources: tuple[str, ...] = ("kicd", "approved", "authored")) -> dict:
    """Top-k chunks with scores and source labels, and whether the sources are sufficient."""
    chunks, bm = _index()
    scores = bm.scores(stems(query))
    ranked = []
    for c in chunks:
        if c["source"] not in sources or (grade and c["grade"] > grade):
            continue
        s = scores.get(c["id"], 0.0)
        if sub_strand_id and c["sub_strand_id"] == sub_strand_id:
            s *= 1.3          # the lesson the learner is on is the most likely context
        if s > 0:
            ranked.append((s, c))
    ranked.sort(key=lambda x: -x[0])
    top = [c | {"score": round(s, 2), "label": LABELS[c["source"]]} for s, c in ranked[:k]]
    q = {t[:5] for t in tokens(query)}            # stems: attract ~ attraction, disperse ~ dispersal
    seen = {t[:5] for c in top[:3] for t in tokens(c["text"])}
    coverage = len(q & seen) / len(q) if q else 0.0
    return {"chunks": top, "coverage": round(coverage, 2),
            "insufficient": not top or top[0]["score"] < MIN_SCORE or coverage < MIN_COVERAGE}


def best_topic(query: str, grade: int | None = None) -> str | None:
    """The sub-strand a question is most likely about (for 'which topic is this?' and evaluation)."""
    r = retrieve(query, grade=grade, k=5)
    if r["insufficient"]:
        return None
    votes: dict[str, float] = {}
    for c in r["chunks"]:
        votes[c["sub_strand_id"]] = votes.get(c["sub_strand_id"], 0) + c["score"]
    return max(votes, key=votes.get)
