"""Settings read from environment variables (and a local .env file, never committed)."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env")

# Which AI provider generates content: mock | gemini | anthropic | openai_compatible
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "mock").strip().lower()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")

# Any OpenAI-style chat completions API: OpenRouter, Groq, OpenAI ...
OPENAI_COMPAT_API_KEY = os.getenv("OPENAI_COMPAT_API_KEY", "")
OPENAI_COMPAT_BASE_URL = os.getenv("OPENAI_COMPAT_BASE_URL", "https://openrouter.ai/api/v1")
OPENAI_COMPAT_MODEL = os.getenv("OPENAI_COMPAT_MODEL", "")

LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "60"))

DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(REPO_ROOT / "backend" / "edubora.db")))
ANALYTICS_PATH = REPO_ROOT / "data-science" / "outputs" / "analytics.json"
