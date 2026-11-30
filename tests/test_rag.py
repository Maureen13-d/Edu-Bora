"""Curriculum retrieval: accuracy on labelled learner questions, refusals, labels and restricted topics."""
import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import config, db  # noqa: E402
from app.curriculum import rag  # noqa: E402

DATA = json.loads((Path(__file__).resolve().parents[1] / "evaluation" / "rag_queries.json").read_text())


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "t.db")
    db.use_connection(sqlite3.connect(tmp_path / "t.db", check_same_thread=False))
    db.get_conn().row_factory = sqlite3.Row
    rag._cache.clear()


def test_top_topic_accuracy_on_labelled_questions():
    hits = sum(rag.best_topic(x["q"]) == x["expect"] for x in DATA["queries"])
    # measured 35 of 39 (90%) on 30 Nov 2026; this guards against regressions
    assert hits / len(DATA["queries"]) >= 0.85


def test_off_curriculum_questions_are_mostly_refused():
    refused = sum(rag.retrieve(q)["insufficient"] for q in DATA["off_curriculum"])
    assert refused >= 4  # measured 4 of 5: "solve" still matches "solvent"


def test_chunks_carry_source_labels_and_restricted_topics_never_appear():
    r = rag.retrieve("human reproductive system puberty", k=10)
    assert all(c["sub_strand_id"] not in ("IS-G7-3.1", "IS-G8-2.3") for c in r["chunks"])
    r = rag.retrieve("separate salt from salty water", sub_strand_id="IS-G7-2.1")
    labels = {c["source"] for c in r["chunks"]}
    assert labels <= {"kicd", "approved", "authored"} and all(c["label"] for c in r["chunks"])


def test_grade_filter_keeps_later_grades_out():
    r = rag.retrieve("structure of the atom protons", grade=7, k=10)
    assert all(c["grade"] <= 7 for c in r["chunks"])
