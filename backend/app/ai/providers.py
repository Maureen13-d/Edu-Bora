"""LLM providers behind one interface: generate(system, user) -> dict.

Switch provider with LLM_PROVIDER in .env. The rest of the app never knows which one is used.
"""
from __future__ import annotations

import copy
import json
import random
import re
from pathlib import Path

import httpx

from .. import config
from . import bank
from .prompts import INTERESTS


class ProviderError(RuntimeError):
    pass


def _parse_json(text: str) -> dict:
    text = text.strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ProviderError("Model reply contained no JSON object")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError as e:
        raise ProviderError(f"Model reply was not valid JSON: {e}") from e


class GeminiProvider:
    name = "gemini"

    def __init__(self):
        if not config.GEMINI_API_KEY:
            raise ProviderError("GEMINI_API_KEY is not set")
        self.model = config.GEMINI_MODEL

    def generate(self, system: str, user: str) -> dict:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.7},
        }
        r = httpx.post(url, json=body, headers={"x-goog-api-key": config.GEMINI_API_KEY},
                       timeout=config.LLM_TIMEOUT_SECONDS)
        if r.status_code != 200:
            raise ProviderError(f"Gemini error {r.status_code}: {r.text[:300]}")
        try:
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as e:
            raise ProviderError(f"Unexpected Gemini response: {r.text[:300]}") from e
        return _parse_json(text)


class AnthropicProvider:
    name = "anthropic"

    def __init__(self):
        if not config.ANTHROPIC_API_KEY:
            raise ProviderError("ANTHROPIC_API_KEY is not set")
        self.model = config.ANTHROPIC_MODEL

    def generate(self, system: str, user: str) -> dict:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            json={"model": self.model, "max_tokens": 4096, "system": system,
                  "messages": [{"role": "user", "content": user}]},
            headers={"x-api-key": config.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01"},
            timeout=config.LLM_TIMEOUT_SECONDS,
        )
        if r.status_code != 200:
            raise ProviderError(f"Claude error {r.status_code}: {r.text[:300]}")
        text = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
        return _parse_json(text)


class OpenAICompatibleProvider:
    """OpenRouter, Groq, OpenAI and other OpenAI-style chat completion APIs."""
    name = "openai_compatible"

    def __init__(self):
        if not config.OPENAI_COMPAT_API_KEY or not config.OPENAI_COMPAT_MODEL:
            raise ProviderError("OPENAI_COMPAT_API_KEY and OPENAI_COMPAT_MODEL must be set")
        self.model = config.OPENAI_COMPAT_MODEL

    def generate(self, system: str, user: str) -> dict:
        r = httpx.post(
            config.OPENAI_COMPAT_BASE_URL.rstrip("/") + "/chat/completions",
            json={"model": self.model, "temperature": 0.7,
                  "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
            headers={"Authorization": f"Bearer {config.OPENAI_COMPAT_API_KEY}"},
            timeout=config.LLM_TIMEOUT_SECONDS,
        )
        if r.status_code != 200:
            raise ProviderError(f"API error {r.status_code}: {r.text[:300]}")
        try:
            text = r.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as e:
            raise ProviderError(f"Unexpected response: {r.text[:300]}") from e
        return _parse_json(text)


_HOOKS = {
    "sports": "Picture a match day at Nyayo Stadium: players, fans, water bottles and a buzzing crowd.",
    "technology": "Think about the phone in your pocket or an app you would love to build.",
    "music_arts": "Imagine you are getting ready to perform at the school music festival.",
    "farming_nature": "Picture a family shamba with crops, animals and the sun overhead.",
    "business": "Imagine you run a small kiosk and need to understand what you sell.",
    "health": "Imagine you are volunteering at a community health clinic.",
    "general": "Look around your home and your school: science is happening everywhere.",
}


class MockProvider:
    """Builds a lesson pack from the curriculum and the hand-written question bank.

    Used when no AI key is configured, and as the fallback if a real provider fails.
    Content is clearly labelled as sample content in the UI.
    """
    name = "mock"
    model = "template"

    def build(self, context: dict, interest: str, level: str) -> dict:
        sub_strand_id = context["learning_outcomes"][0]["id"].rsplit("-", 1)[0]
        authored = authored_lesson(sub_strand_id)
        if authored is not None:
            return authored
        outcomes = context["learning_outcomes"]
        interest = interest if context["personalisation_allowed"] else "general"
        sub = context["sub_strand"].split(" ", 1)[1]
        scope = context["content_scope"]
        sections = []
        for i, item in enumerate(scope[:4]):
            heading = item.split(":")[0].strip()
            detail = item.split(":", 1)[1].strip() if ":" in item else item
            target = outcomes[min(i, len(outcomes) - 1)]["id"]
            sections.append({
                "heading": heading,
                "body": (f"In this part we look at {heading.lower()}. Key ideas: {detail}. "
                         f"Your teacher will guide you through activities on this. "
                         f"Connect it to your interest in {INTERESTS[interest].split(' such as')[0]}: "
                         f"where do you see it in real life?"),
                "outcome_ids": [target],
            })
            parts = [p.strip() for p in re.split(r",|;| vs ", detail) if p.strip()]
            if 3 <= len(parts) <= 6 and all(len(p.split()) <= 5 for p in parts):
                sections[-1]["picture"] = {"kind": "parts", "title": heading, "items": parts}
        quiz = [{k: q[k] for k in ("question", "options", "answer_index", "explanation", "outcome_id")}
                for q in bank.for_sub_strand(context["learning_outcomes"][0]["id"].rsplit("-", 1)[0])]
        return {
            "title": sub,
            "hook": _HOOKS[interest] + f" Today's question: {context['key_inquiry_questions'][0]}",
            "sections": sections,
            "real_world_example": f"{_HOOKS[interest]} Ask: {context['key_inquiry_questions'][-1]}",
            "key_points": [o["text"] for o in outcomes][:6],
            "flashcards": [{"front": s["heading"], "back": scope[i]} for i, s in enumerate(sections)],
            "quiz": quiz,
            "sdg12_connection": (f"Responsible consumption link: {context['sdg12_hook']}."
                                 if context.get("sdg12_hook") else None),
        }


_AUTHORED = None


def authored_lesson(sub_strand_id: str) -> dict | None:
    """A hand-written lesson for this topic, if one exists, with answer positions shuffled
    (fixed seed per question) so the right answer is not always first. Marked with _authored."""
    global _AUTHORED
    if _AUTHORED is None:
        path = Path(__file__).with_name("authored_lessons.json")
        _AUTHORED = json.loads(path.read_text(encoding="utf-8"))["lessons"] if path.exists() else {}
    src = _AUTHORED.get(sub_strand_id)
    if src is None:
        return None
    pack = copy.deepcopy(src)

    def shuffle(q: dict, key: str) -> None:
        order = list(range(len(q["options"])))
        random.Random(key).shuffle(order)
        q["options"], q["answer_index"] = [q["options"][i] for i in order], order.index(q["answer_index"])

    for i, q in enumerate(pack["quiz"]):
        shuffle(q, f"{sub_strand_id}-quiz-{i}")
    for i, s in enumerate(pack["sections"]):
        if s.get("try_it"):
            shuffle(s["try_it"], f"{sub_strand_id}-try-{i}")
    pack["_authored"] = True
    return pack


def get_provider():
    name = config.LLM_PROVIDER
    if name == "gemini":
        return GeminiProvider()
    if name == "anthropic":
        return AnthropicProvider()
    if name == "openai_compatible":
        return OpenAICompatibleProvider()
    return MockProvider()


def provider_status() -> dict:
    try:
        p = get_provider()
        return {"provider": p.name, "model": getattr(p, "model", None), "ready": True}
    except ProviderError as e:
        return {"provider": config.LLM_PROVIDER, "ready": False, "error": str(e), "fallback": "mock"}
