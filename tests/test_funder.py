"""Checks on the funder dashboard data: consistency, honesty flags and evidence coverage."""
import json
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data-science" / "outputs"
STATIC = ROOT / "backend" / "static" / "data"


@pytest.fixture(scope="module")
def data():
    countries = json.loads((OUT / "countries.json").read_text())
    summary = json.loads((OUT / "funder_summary.json").read_text())
    evidence = json.loads((ROOT / "evidence" / "evidence_cards.json").read_text())
    return {c["code"]: c for c in countries}, summary, evidence


def test_static_copies_match_outputs():
    for name in ("countries.json", "funder_summary.json"):
        assert (STATIC / name).read_text() == (OUT / name).read_text()


def test_json_has_no_nan(data):
    countries, summary, _ = data
    def walk(o):
        if isinstance(o, float):
            assert not math.isnan(o)
        elif isinstance(o, dict):
            [walk(v) for v in o.values()]
        elif isinstance(o, list):
            [walk(v) for v in o]
    walk(list(countries.values()))
    walk(summary)


def test_type_counts_match_country_records(data):
    countries, summary, _ = data
    complete = [c for c in countries.values() if c["complete"]]
    assert len(complete) == summary["counts"]["complete"]
    for k, v in summary["types"].items():
        assert v["count"] == sum(c["type"] == k for c in complete)
    assert all(c["type"] is None and c["priority_score"] is None for c in countries.values() if not c["complete"])


def test_priority_ranks_are_consistent(data):
    countries, summary, _ = data
    scored = sorted((c for c in countries.values() if c["complete"]), key=lambda c: c["priority_rank"])
    assert scored[0]["priority_rank"] == 1
    assert all(a["priority_score"] >= b["priority_score"] for a, b in zip(scored, scored[1:]))
    assert set(summary["priority"]["robust_top"]) <= {c["code"] for c in scored}
    for c in scored:
        lo, hi = c["rank_range"]
        assert lo <= hi


def test_pace_counts_add_up(data):
    countries, summary, _ = data
    p = summary["pace"]
    statuses = [c["pace"]["status"] for c in countries.values() if c["pace"]]
    for k in ("on_pace", "too_slow", "going_backwards", "near_universal", "too_little_data", "data_too_old"):
        assert p[k] == statuses.count(k), k
    assert p["assessed"] == p["on_pace"] + p["too_slow"] + p["going_backwards"]


def test_kenya_is_flagged_not_scored(data):
    countries, _, _ = data
    ken = countries["KEN"]
    assert not ken["complete"] and ken["pace"]["status"] == "data_too_old"
    assert any("2009" in n for n in ken["data_notes"])


def test_forecast_check_does_not_relabel_the_map(data):
    _, summary, _ = data
    fc = summary["forecast_check"]
    assert fc["ok"] is True
    assert fc["countries"] == summary["pace"]["assessed"]
    closer = "random forest" if fc["mae_forest"] + 0.05 < fc["mae_line"] else "straight line"
    assert fc["winner"] == closer
    assert fc["forest_beats_majority"] == (fc["right_forest"] > fc["right_majority"])
    text = " ".join(fc["sentences"])
    assert "does not relabel" in text
    assert str(fc["mae_line"]) in text and str(fc["mae_forest"]) in text


def test_clustering_claim_backed_by_test(data):
    _, summary, _ = data
    c = summary["clustering"]["priority_score"]
    assert c["clustered"] == (c["p_value"] < 0.05 and c["I"] > 0)


def test_every_problem_type_gets_learning_and_caution_evidence(data):
    _, summary, evidence = data
    cards = evidence["cards"]
    for t, v in summary["types"].items():
        if v["count"] == 0:
            continue
        assert any(c["package"] == "learning" and t in c["applies_to"] for c in cards), t
        assert any(c["role"] == "caution" and t in c["applies_to"] for c in cards), t


def test_evidence_cards_cite_known_sources(data):
    _, _, evidence = data
    ids = [c["id"] for c in evidence["cards"]]
    assert len(ids) == len(set(ids))
    for c in evidence["cards"]:
        assert c["source"] is None or c["source"] in evidence["sources"], c["id"]
        assert c["strength"] in evidence["strength_levels"], c["id"]
        if c["strength"] == "expert_guidance":
            assert c.get("verify") or c["source"], c["id"]
