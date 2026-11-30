"""The simulated-learner harness runs offline and returns every metric (small run; results are in docs/EVALUATION.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))

import simulate  # noqa: E402


def test_harness_runs_and_reports_every_measure():
    out = simulate.evaluate(n_per_topic=2, turns=8, seed_=7)
    assert out["setup"]["learners"] == 4
    assert set(out["misconceptions"]) == {"planted", "suspected", "confirmed"}
    assert out["knowledge_error"]["after_5_turns"] is not None
    assert out["learning_gain"]["adaptive"] is not None
