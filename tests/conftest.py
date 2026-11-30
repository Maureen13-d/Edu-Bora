"""Tests never call a real AI provider, even when .env has a key: they use the offline sample provider,
so results are repeatable, free and fast. Tests that need AI behaviour use a fake provider instead."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import config  # noqa: E402


@pytest.fixture(autouse=True)
def _offline_ai(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "mock")
