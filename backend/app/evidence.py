"""Evidence retrieval and AI-written funder briefs (the RAG part of the funder view).

Retrieval: BM25 keyword search over the ~20 evidence cards, plus filtering by the country's
problem type. With a library this small, BM25 is fully explainable and needs no embedding model.

Generation: the AI may only use the retrieved cards and must cite them by id. A validator rejects
uncited claims, unknown card ids, and numbers that do not appear in the country's own data.
If no AI is connected, or its answer fails the checks, the brief is assembled from the cards directly.
"""
from __future__ import annotations

import json
import math
import re
import time
from collections import Counter
from functools import lru_cache

from . import config
from .ai.providers import MockProvider, ProviderError, get_provider
from .db import get_conn, now

EVIDENCE_PATH = config.REPO_ROOT / "evidence" / "evidence_cards.json"
COUNTRIES_PATH = config.REPO_ROOT / "data-science" / "outputs" / "countries.json"
SUMMARY_PATH = config.REPO_ROOT / "data-science" / "outputs" / "funder_summary.json"
PROMPT_VERSION = "funder-brief-v1"
ASK_MIN_SCORE = 2.0          # below this, the library has nothing relevant: say so instead of guessing
MAX_QUESTION = 300

STOP = set("""a an and are as at be by can do does for from has have how i in is it its of on or our should
so that the their them there these this to was we what when where which who why will with you your""".split())


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP or len(w) < 2:
            continue
        for suf in ("ing", "ers", "ies", "es", "s"):  # light stemming: girls→girl, schools→school
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)] + ("y" if suf == "ies" else "")
                break
        out.append(w)
    return out


@lru_cache(maxsize=1)
def library() -> dict:
    return json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def countries() -> dict:
    return {c["code"]: c for c in json.loads(COUNTRIES_PATH.read_text(encoding="utf-8"))}


class BM25:
    def __init__(self, docs: list[tuple[str, str]], k1: float = 1.5, b: float = 0.75):
        self.ids = [d[0] for d in docs]
        self.toks = [tokens(d[1]) for d in docs]
        self.k1, self.b = k1, b
        self.avg = sum(len(t) for t in self.toks) / len(self.toks)
        df = Counter(w for t in self.toks for w in set(t))
        n = len(docs)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}
        self.tf = [Counter(t) for t in self.toks]

    def scores(self, query: str) -> dict[str, float]:
        q = tokens(query)
        out = {}
        for i, cid in enumerate(self.ids):
            s, dl = 0.0, len(self.toks[i])
            for w in q:
                f = self.tf[i].get(w, 0)
                if f:
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avg))
            out[cid] = s
        return out


@lru_cache(maxsize=1)
def index() -> BM25:
    cards = library()["cards"]
    return BM25([(c["id"], f"{c['title']} {c['title']} {c['finding']} {c['package']}") for c in cards])


def card(cid: str) -> dict:
    return next(c for c in library()["cards"] if c["id"] == cid)


def search(query: str, k: int = 4) -> list[tuple[dict, float]]:
    ranked = sorted(index().scores(query).items(), key=lambda x: -x[1])[:k]
    return [(card(cid), round(s, 2)) for cid, s in ranked if s > 0]


def girls_gap(c: dict) -> bool:
    return (c.get("out_of_school_girls_share") or 0) > 0.5 or (c.get("secondary_gpi") or 9) < 0.97


def retrieve_for_country(c: dict) -> list[dict]:
    """Cards that apply to the country's problem type, ranked by BM25 against a query built from its profile."""
    t = c.get("type")
    def fits(x):
        a = x["applies_to"]
        if "all" in a or c["code"] in a:
            return True
        if "girls_gap" in a:
            return girls_gap(c)
        return t in a if t else not any(re.fullmatch(r"[A-Z]{3}", v) for v in a)
    pool = [x for x in library()["cards"] if fits(x) and x["package"] != "deaf"]  # deaf cards have their own section
    query = " ".join(filter(None, [
        c.get("type_label") or "learning access secondary",
        "children leave secondary school access travel scholarship" if t in ("leave", "leave_and_low_learning") else "",
        "learning teaching teacher lesson" if t != "leave" else "",
        "girls" if girls_gap(c) else "",
    ]))
    s = index().scores(query)
    ranked = sorted(pool, key=lambda x: (-s.get(x["id"], 0), x["id"]))
    cautions = [x for x in ranked if x["role"] == "caution"]          # always shown: what not to fund matters too
    return [x for x in ranked if x["role"] != "caution"][:8] + cautions


def allowed_numbers(c: dict) -> set[str]:
    vals = {"2030", "100", "1", "2", "3"}
    for k, v in c.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            vals |= {str(round(v)), f"{v:.1f}".rstrip("0").rstrip("."), str(v)}
            if k in ("out_of_school_girls_share", "secondary_gpi", "top_share"):
                vals |= {str(round(v * 100)), f"{v:.2f}"}
    p = c.get("pace") or {}
    for v in (p.get("latest"), p.get("slope"), p.get("needed"), p.get("reach_year"), p.get("latest_year")):
        if v is not None:
            vals |= {str(round(v)), f"{v:.1f}".rstrip("0").rstrip("."), str(v)}
    return vals


def validate_brief(b: dict, card_ids: set[str], c: dict) -> list[str]:
    errors = []
    if not isinstance(b.get("summary"), str) or not b["summary"].strip():
        errors.append("summary missing")
    recs = b.get("recommendations")
    if not isinstance(recs, list) or not 2 <= len(recs) <= 6:
        errors.append("need 2 to 6 recommendations")
        recs = []
    for i, r in enumerate(recs + (b.get("cautions") or [])):
        ids = r.get("card_ids") if isinstance(r, dict) else None
        if not ids:
            errors.append(f"item {i + 1} cites no evidence card")
        elif set(ids) - card_ids:
            errors.append(f"item {i + 1} cites cards that were not retrieved: {sorted(set(ids) - card_ids)}")
    text = json.dumps(b)
    allowed = allowed_numbers(c)
    bad = [n for n in re.findall(r"(?<![A-Z])\d+(?:\.\d+)?", text) if n not in allowed and not re.fullmatch(r"\d", n)]
    bad = [n for n in bad if not re.search(rf"[ED]0?{n}\b", text)]  # card ids like E06 are fine
    if bad:
        errors.append(f"numbers not found in the country data: {sorted(set(bad))[:5]}")
    return errors


def template_brief(c: dict, cards: list[dict]) -> dict:
    recs = [x for x in cards if x["role"] == "recommend" and x["package"] in ("learning", "access")]
    first = [x for x in recs if x["package"] == ("access" if c.get("type") == "leave" else "learning")][:2]
    nxt = [x for x in recs if x not in first][:3]
    return {
        "summary": (f"{c['name']}: {c['type_label'].lower()}." if c.get("type_label")
                    else f"{c['name']} is not scored because its data is missing or too old; the package below is general."),
        "recommendations": [{"title": x["title"], "why": x["finding"], "card_ids": [x["id"]], "priority": "first"} for x in first]
                           + [{"title": x["title"], "why": x["finding"], "card_ids": [x["id"]], "priority": "next"} for x in nxt],
        "cautions": [{"text": x["finding"], "card_ids": [x["id"]]}
                     for x in sorted((x for x in cards if x["role"] == "caution"),
                                     key=lambda x: ["E10", "E11", "E12", "E09"].index(x["id"]) if x["id"] in ("E10", "E11", "E12", "E09") else 9)],
        "data_gaps": c.get("data_notes") or [],
    }


BRIEF_SYSTEM = """You write one-page briefs for education funders deciding what to fund in a country.
Rules you must follow:
1. Use ONLY the evidence cards provided. Every recommendation and caution must list the ids of the cards it rests on.
2. Do not introduce any statistic that is not in the COUNTRY DATA. Prefer words over numbers.
3. Respect each card's strength: 'expert_guidance' is guidance, not proven; 'observational' is not causal.
4. Order recommendations: 'first' for what to fund first, 'next' for what follows.
5. Be concise and concrete. No marketing language.
6. Reply with ONE JSON object only, matching the schema."""

BRIEF_SCHEMA = {
    "summary": "string, 2-3 sentences on the country's main problem and what to fund",
    "recommendations": [{"title": "string", "why": "string, 1-2 sentences", "card_ids": ["E01"], "priority": "first | next"}],
    "cautions": [{"text": "string", "card_ids": ["E10"]}],
    "data_gaps": ["string"],
}


def _country_facts(c: dict) -> dict:
    keep = ["name", "type_label", "primary_enrolment", "primary_year", "secondary_enrolment", "secondary_year", "dropoff",
            "lays", "lays_year", "no_schooling_pct", "out_of_school_girls_share", "secondary_gpi", "priority_rank",
            "hotspot", "data_notes"]
    facts = {k: c.get(k) for k in keep if c.get(k) is not None}
    if c.get("pace"):
        facts["pace"] = {k: c["pace"].get(k) for k in ("status", "latest", "latest_year", "slope", "needed", "reach_year")}
    return facts


def _cards_payload(cards: list[dict]) -> list[dict]:
    return [{"id": x["id"], "title": x["title"], "finding": x["finding"], "strength": x["strength"], "role": x["role"]}
            for x in cards]


def brief(code: str) -> dict:
    """Cached per country: generated once, then reused for every visitor."""
    c = countries().get(code)
    if c is None:
        raise KeyError(code)
    conn = get_conn()
    row = conn.execute("SELECT content, source, created_at FROM funder_briefs WHERE code=? AND prompt_version=?",
                       (code, PROMPT_VERSION)).fetchone()
    if row:
        return {"brief": json.loads(row["content"]), "source": row["source"], "cached": True, "created_at": row["created_at"]}

    cards = retrieve_for_country(c)
    ids = {x["id"] for x in cards}
    out, source, errors = None, "template", []
    try:
        provider = get_provider()
    except ProviderError:
        provider = MockProvider()
    if not isinstance(provider, MockProvider):
        user = (f"COUNTRY DATA:\n{json.dumps(_country_facts(c), indent=1)}\n\nEVIDENCE CARDS:\n"
                f"{json.dumps(_cards_payload(cards), indent=1)}\n\nJSON SCHEMA:\n{json.dumps(BRIEF_SCHEMA, indent=1)}")
        for _ in range(2):
            try:
                cand = provider.generate(BRIEF_SYSTEM, user)
            except ProviderError as e:
                errors = [str(e)]
                continue
            errors = validate_brief(cand, ids, c)
            if not errors:
                out, source = cand, f"{provider.name}:{provider.model}"
                break
    if out is None:
        out = template_brief(c, cards)
    out["retrieved"] = sorted(ids)
    if errors:
        out["ai_note"] = "The AI draft failed our checks, so this brief was assembled from the evidence cards: " + "; ".join(errors[:2])
    conn.execute("INSERT OR REPLACE INTO funder_briefs (code, prompt_version, content, source, created_at) VALUES (?,?,?,?,?)",
                 (code, PROMPT_VERSION, json.dumps(out), source, now()))
    conn.commit()
    return {"brief": out, "source": source, "cached": False, "created_at": now()}


ASK_SYSTEM = """You answer a funder's question using ONLY the evidence cards provided.
Rules: answer in at most 120 words; cite card ids in square brackets like [E04] after each claim;
add no statistics that are not in the cards; if the cards do not answer the question, say so plainly.
Reply with ONE JSON object: {"answer": "string with [E..] citations", "card_ids": ["E04"]}."""

_recent: dict[str, list[float]] = {}


def rate_limited(key: str, limit: int = 10, window: float = 60.0) -> bool:
    t = time.time()
    hits = [h for h in _recent.get(key, []) if t - h < window]
    hits.append(t)
    _recent[key] = hits
    return len(hits) > limit


def ask(question: str) -> dict:
    question = question.strip()[:MAX_QUESTION]
    hits = search(question, k=4)
    if not hits or hits[0][1] < ASK_MIN_SCORE:
        return {"answer": None, "message": "That is not covered by our evidence library yet. Try asking about girls, travel to "
                                           "school, scholarships, textbooks, teachers, deaf learners or pre-primary.",
                "cards": [], "source": "none"}
    cards = [c for c, _ in hits]
    ids = {c["id"] for c in cards}
    try:
        provider = get_provider()
    except ProviderError:
        provider = MockProvider()
    if not isinstance(provider, MockProvider):
        user = f"QUESTION: {question}\n\nEVIDENCE CARDS:\n{json.dumps(_cards_payload(cards), indent=1)}"
        for _ in range(2):
            try:
                a = provider.generate(ASK_SYSTEM, user)
            except ProviderError:
                continue
            cited = set(re.findall(r"\[([ED]\d{2})\]", a.get("answer", "")))
            if a.get("answer") and cited and cited <= ids:
                return {"answer": a["answer"], "cards": [c for c in cards if c["id"] in cited],
                        "source": f"{provider.name}:{provider.model}", "scores": {c["id"]: s for c, s in hits}}
    return {"answer": None, "message": "Most relevant evidence from our library:", "cards": cards, "source": "search",
            "scores": {c["id"]: s for c, s in hits}}


INSIGHT_SYSTEM = """You rephrase a finished data check for an education funder.
Rules: use only the sentences provided. Do not add a number, a country, or a claim that is not already there.
Keep the point that the map still uses the straight line and that the forest does not relabel a country.
Reply with ONE JSON object: {"sentences": ["string", "string", "string"]}."""


def explain_check() -> dict:
    """Plain sentences from the held-out check. A model may rephrase them, but not add a number."""
    if not SUMMARY_PATH.exists():
        return {"source": "check", "sentences": ["The forecast check has not been run."]}
    check = json.loads(SUMMARY_PATH.read_text(encoding="utf-8")).get("forecast_check") or {}
    sentences = [str(s) for s in check.get("sentences") or []]
    base = {"source": "check", "sentences": sentences or ["The forecast check has not been run."]}
    try:
        provider = get_provider()
    except ProviderError:
        provider = MockProvider()
    if isinstance(provider, MockProvider):
        return base
    allowed = set(re.findall(r"\d+(?:\.\d+)?", " ".join(sentences)))
    try:
        cand = provider.generate(INSIGHT_SYSTEM, "SENTENCES:\n" + "\n".join(sentences))
    except ProviderError:
        return base
    fresh = cand.get("sentences") if isinstance(cand, dict) else None
    if not isinstance(fresh, list) or not fresh:
        return base
    fresh = [str(s).strip() for s in fresh[:6] if str(s).strip()]
    used = set(re.findall(r"\d+(?:\.\d+)?", " ".join(fresh)))
    if not fresh or not used <= allowed:
        return base
    return {"source": f"{provider.name}:{getattr(provider, 'model', '')}", "sentences": fresh}
