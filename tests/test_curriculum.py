import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.curriculum.loader import KB_ROOT, CurriculumError, load_kb  # noqa: E402


@pytest.fixture(scope="module")
def kb():
    return load_kb()


def test_loads_all_grades(kb):
    assert {s.grade for s in kb.sub_strands.values()} == {7, 8, 9}


@pytest.mark.parametrize("grade,expected", [(7, 9), (8, 8), (9, 9)])
def test_sub_strand_counts_match_kicd_summary_tables(kb, grade, expected):
    assert len(kb.by_grade(grade)) == expected


@pytest.mark.parametrize("grade", [7, 8, 9])
def test_lessons_total_150(kb, grade):
    assert sum(s.suggested_lessons for s in kb.by_grade(grade)) == 150


def test_every_sub_strand_has_outcomes_and_inquiry_question(kb):
    for s in kb.sub_strands.values():
        assert s.learning_outcomes, s.id
        assert s.key_inquiry_questions, s.id


def test_grounding_context_shape(kb):
    ctx = kb.grounding_context("IS-G7-2.2")
    assert ctx["sub_strand"] == "2.2 Acids, Bases and Indicators"
    assert [o["id"] for o in ctx["learning_outcomes"]][0] == "IS-G7-2.2-a"
    assert ctx["personalisation_allowed"] is True
    assert ctx["sdg12_hook"]
    assert ctx["safety_rules"]


def test_restricted_topics_block_personalisation(kb):
    assert kb.grounding_context("IS-G7-3.1")["personalisation_allowed"] is False
    assert kb.grounding_context("IS-G8-2.3")["personalisation_allowed"] is False


def test_exclusions_are_carried_into_context(kb):
    assert "Ion exchange softening" in kb.grounding_context("IS-G9-1.3")["out_of_scope"]


def test_prerequisites(kb):
    assert "IS-G7-1.3" in kb.prerequisites_of("IS-G8-2.1", hard_only=True)
    assert kb.prerequisites_of("IS-G7-1.1") == []


def test_search_finds_topic(kb):
    assert kb.search("osmosis")[0].id == "IS-G8-2.2"
    assert kb.search("photosynthesis", grade=9)[0].id == "IS-G9-2.1"


def test_validator_catches_broken_lesson_total(tmp_path):
    root = tmp_path / "kb"
    shutil.copytree(KB_ROOT, root)
    g7 = root / "grade-7.json"
    doc = json.loads(g7.read_text())
    doc["strands"][0]["sub_strands"][0]["suggested_lessons"] = 99
    g7.write_text(json.dumps(doc))
    with pytest.raises(CurriculumError, match="lessons sum"):
        load_kb(root)


def test_validator_catches_prerequisite_cycle(tmp_path):
    root = tmp_path / "kb"
    shutil.copytree(KB_ROOT, root)
    p = root / "annotations" / "prerequisites.json"
    doc = json.loads(p.read_text())
    doc["edges"].append({"from": "IS-G8-2.2", "to": "IS-G8-2.1", "type": "soft", "reason": "test"})
    p.write_text(json.dumps(doc))
    with pytest.raises(CurriculumError, match="cycle"):
        load_kb(root)
