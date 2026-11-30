"""Sign-ready lessons for deaf learners.

Turns an existing lesson into plain language with picture cues, and flags science words that may
not yet have an agreed Kenyan Sign Language sign. It never invents signs: signs come from Deaf
educators. Spec: docs/DEAF_TOOL_SPEC.md. Evidence status: expert guidance (card D06), not a proven effect.
"""
from __future__ import annotations

import json
import re

from ..curriculum import get_kb
from .providers import MockProvider, ProviderError, get_provider

PROMPT_VERSION = "sign-ready-v1"
MAX_WORDS = 15
EMOJI = ["☀️", "🔋", "💡", "🌍", "💧", "🔥", "🌱", "⚡", "🧲", "🧪", "🔬", "🏠", "🚗", "🍲", "🔊", "🌬️", "🏭",
         "⚽", "💻", "🎨", "🩺", "🛒", "🐄", "🌳", "👀", "✋", "➡️", "✅", "❓", "📘"]
# picture cue by keyword, for the automatic version and as a hint to the AI
CUES = [("sun", "☀️"), ("solar", "☀️"), ("light", "💡"), ("electric", "⚡"), ("circuit", "⚡"), ("current", "⚡"),
        ("batter", "🔋"), ("cell", "🔋"), ("heat", "🔥"), ("fire", "🔥"), ("burn", "🔥"), ("water", "💧"),
        ("rain", "💧"), ("plant", "🌱"), ("leaf", "🌱"), ("seed", "🌱"), ("tree", "🌳"), ("forest", "🌳"),
        ("magnet", "🧲"), ("chemical", "🧪"), ("acid", "🧪"), ("mixture", "🧪"), ("microscope", "🔬"),
        ("sound", "🔊"), ("wind", "🌬️"), ("car", "🚗"), ("food", "🍲"), ("cook", "🍲"), ("earth", "🌍"),
        ("environment", "🌍"), ("climate", "🌍"), ("home", "🏠"), ("factory", "🏭"), ("dam", "💧"),
        ("football", "⚽"), ("phone", "💻"), ("computer", "💻"), ("animal", "🐄"), ("energy", "⚡")]
LIMITS = ("We have no Kenyan Sign Language dictionary, so this tool cannot say which signs exist. "
          "Signs must come from Deaf educators. Plain-language, picture-supported lessons are expert guidance, "
          "not a proven effect.")
COMMON = set("""about after also among another because before being between both cannot could daily different
during each either every example examples further their there these thing things those through under using
various which while within without would learner learners appreciate describe explain identify outline
demonstrate develop importance applications application including common simple basic types meaning life
day-to-day sources forms environment process processes method methods ways different-ways components parts
properties uses functions factors effects activities practices situations materials world things""".split())


def cue_for(text: str) -> str:
    t = text.lower()
    for key, emo in CUES:
        if key in t:
            return emo
    return "📘"


def lesson_text(pack: dict) -> str:
    parts = [pack.get("title", ""), pack.get("hook", ""), pack.get("real_world_example", "")]
    parts += [f"{s.get('heading', '')}. {s.get('body', '')}" for s in pack.get("sections", [])]
    parts += pack.get("key_points", [])
    return " ".join(p for p in parts if p)


STOP = COMMON | set("""with from into onto that this than then them they what when where your have will shall
should must need used make made show shows draw determine classify describe prepare identify explain carry
investigate state name list give compare relate discuss observe record measure construct apply appreciate
demonstrate analyse analyze outline select perform design discover introduction identifying classifying
preparing making using drawing learning interest learner lesson teacher today question picture related simple""".split())


def key_terms(sub_strand_id: str, pack: dict, limit: int = 12) -> list[str]:
    """Science words chosen by code (not by the AI): phrases and words from the curriculum scope and
    outcomes that also appear in the lesson. Verbs and everyday words are skipped."""
    s = get_kb().get(sub_strand_id)
    text = lesson_text(pack).lower()
    phrases, singles = [], []
    for chunk in list(s.content_scope) + [o["text"] for o in s.learning_outcomes]:
        for clause in re.split(r"[,.;:()/]| and | or ", chunk.lower()):
            words = re.findall(r"[a-z][a-z\-]+", clause)
            for w1, w2 in zip(words, words[1:]):
                if w1 not in STOP and w2 not in STOP and len(w1) > 3 and len(w2) > 3 and f"{w1} {w2}" in text:
                    phrases.append(f"{w1} {w2}")
            singles += [w for w in words if w not in STOP and len(w) >= 5 and re.search(rf"\b{re.escape(w)}\b", text)]
    def stem(t):
        return " ".join(w[:-1] if w.endswith("s") and not w.endswith("ss") else w for w in t.split())
    out, stems = [], set()
    in_phrase = {w for p in phrases for w in p.split()} | {stem(w) for p in phrases for w in p.split()}
    order = lambda c: text.find(c)
    for c in sorted(dict.fromkeys(phrases), key=order) + sorted(dict.fromkeys(singles), key=order):
        if stem(c) in stems or (" " not in c and (c in in_phrase or stem(c) in in_phrase)):
            continue
        stems.add(stem(c))
        out.append(c)
    return out[:limit]


def _short_sentences(text: str) -> list[str]:
    out = []
    for sent in re.split(r"(?<=[.!?])\s+", text.strip()):
        words = sent.split()
        while len(words) > MAX_WORDS:
            cut = next((i for i in range(MAX_WORDS - 1, 3, -1) if words[i - 1].endswith((",", ";", ":"))), MAX_WORDS - 1)
            out.append(" ".join(words[:cut]).rstrip(",;:") + ".")
            words = words[cut:]
            if words:
                words[0] = words[0][:1].upper() + words[0][1:]
        if words:
            out.append(" ".join(words))
    return [s for s in out if s.strip(" .")]


# a usable meaning explains something ("X is/means/changes ..."); lists and outcome instructions are skipped
EXPLAINS = re.compile(r"\b(is|are|means|mean|has|have|can|changes|change|turns|makes|gives|stores|helps)\b", re.I)


def automatic(sub_strand_id: str, pack: dict) -> dict:
    """No-AI version: short sentences, keyword picture cues, flagged words."""
    sections = []
    for s in pack.get("sections", []):
        sections.append({"heading": s.get("heading", ""), "outcome_ids": s.get("outcome_ids", []),
                         "sentences": [{"text": t, "emoji": cue_for(t), "draw": ""} for t in _short_sentences(s.get("body", ""))]})
    bodies = [t for sec in pack.get("sections", []) for t in _short_sentences(sec.get("body", ""))] + list(pack.get("key_points", []))
    terms = []
    for term in key_terms(sub_strand_id, pack):
        hit = next((b for b in bodies if re.search(rf"\b{re.escape(term)}\b", b, re.I)
                    and EXPLAINS.search(b) and len(b.split()) <= 20), "")
        terms.append({"term": term, "meaning": hit, "emoji": cue_for(term)})
    return {"sections": sections, "terms": terms}


SYSTEM = f"""You rewrite science lessons for deaf learners in Kenyan junior schools, whose first language is sign.
Rules you must follow:
1. Every sentence has at most {MAX_WORDS} words, one idea, active voice, everyday words.
2. Keep the science and the learning outcomes exactly; do not add new facts.
3. Give each sentence ONE emoji from this list only: {" ".join(EMOJI)}
4. For each sentence, "draw" is a short hint for a teacher's quick sketch (or "" if none is needed).
5. For each KEY TERM given, write a meaning of at most 12 words and pick one emoji from the list.
   Do not add terms that are not in the list. Never describe or invent a sign.
6. Reply with ONE JSON object only:
{{"sections":[{{"heading":"","outcome_ids":[""],"sentences":[{{"text":"","emoji":"","draw":""}}]}}],
 "terms":[{{"term":"","meaning":"","emoji":""}}]}}"""


def validate(out: dict, pack: dict, terms: list[str]) -> list[str]:
    errors = []
    allowed_outcomes = {o for s in pack.get("sections", []) for o in s.get("outcome_ids", [])} | \
                       {q.get("outcome_id") for q in pack.get("quiz", [])}
    sections = out.get("sections")
    if not isinstance(sections, list) or not sections:
        return ["no sections"]
    for i, s in enumerate(sections):
        if set(s.get("outcome_ids") or []) - allowed_outcomes:
            errors.append(f"section {i + 1} adds outcome ids")
        sents = s.get("sentences") or []
        if not sents:
            errors.append(f"section {i + 1} is empty")
        for t in sents:
            if len(str(t.get("text", "")).split()) > MAX_WORDS:
                errors.append(f"sentence over {MAX_WORDS} words: {str(t.get('text'))[:40]}…")
            if t.get("emoji") not in EMOJI:
                errors.append(f"emoji not in the allowed list: {t.get('emoji')!r}")
    text = lesson_text(pack).lower()
    for t in out.get("terms") or []:
        if t.get("term", "").lower() not in terms or t.get("term", "").lower() not in text:
            errors.append(f"term not taken from the lesson: {t.get('term')!r}")
        if t.get("emoji") not in EMOJI:
            errors.append(f"term emoji not in the list: {t.get('emoji')!r}")
    return errors[:6]


def build(sub_strand_id: str, pack: dict) -> tuple[dict, str, list[str]]:
    """Returns (content, source, warnings). Falls back to the automatic version if the AI is missing or fails."""
    terms = key_terms(sub_strand_id, pack)
    warnings: list[str] = []
    try:
        provider = get_provider()
    except ProviderError as e:
        provider, warnings = MockProvider(), [f"AI not available ({e})"]
    result, source = None, "automatic"
    if not isinstance(provider, MockProvider):
        lesson = {"title": pack.get("title"), "sections": pack.get("sections", []), "key_points": pack.get("key_points", [])}
        user = f"LESSON:\n{json.dumps(lesson, ensure_ascii=False, indent=1)}\n\nKEY TERMS:\n{json.dumps(terms)}"
        for _ in range(2):
            try:
                cand = provider.generate(SYSTEM, user)
            except ProviderError as e:
                warnings = [str(e)]
                continue
            errs = validate(cand, pack, terms)
            if not errs:
                result, source = {"sections": cand["sections"], "terms": cand.get("terms", [])}, f"{provider.name}:{provider.model}"
                break
            warnings = ["AI version failed checks: " + "; ".join(errs[:2])]
    if result is None:
        result = automatic(sub_strand_id, pack)
    # every key term is listed, even if the AI skipped one
    listed = {t["term"].lower() for t in result["terms"]}
    for term in terms:
        if term not in listed:
            result["terms"].append({"term": term, "meaning": "", "emoji": cue_for(term)})
    content = {"kind": "sign_ready", "title": f"{pack.get('title', 'Lesson')} (simple + pictures)",
               "sections": result["sections"], "terms": result["terms"], "limits": LIMITS,
               "sign_status": "Check with Deaf educators: a sign may not exist yet."}
    return content, source, warnings
