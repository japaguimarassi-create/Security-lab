from pathlib import Path

from klod.nexus.controller import ContinuousController


def controller(tmp_path: Path) -> ContinuousController:
    return ContinuousController(
        state_path=tmp_path / "state.json",
        cycle_seconds=3600,
        minimum_improvement=0.1,
        max_domain_regression=2.0,
    )


def test_first_passing_candidate_is_promoted(tmp_path):
    current = controller(tmp_path)
    promoted = []
    result = current.run_cycle(
        train_fn=lambda seconds, controls: "candidate-a",
        evaluate_fn=lambda candidate, stable: {
            "passed": True, "overall_score": 70.0,
            "domain_scores": {"general": 70.0, "coding": 65.0},
        },
        promote_fn=promoted.append,
        rollback_fn=lambda stable: None,
    )
    assert result["decision"] == "promoted"
    assert promoted == ["candidate-a"]
    assert current.status()["stable_checkpoint"] == "candidate-a"


def test_regression_is_rolled_back_and_learning_rate_reduced(tmp_path):
    current = controller(tmp_path)
    current.state_path.parent.mkdir(parents=True, exist_ok=True)
    current._write_state({
        "schema_version": 1, "cycle_index": 1, "status": "stable",
        "stable_checkpoint": "stable-a",
        "stable_metrics": {
            "passed": True, "overall_score": 70.0,
            "domain_scores": {"general": 70.0, "coding": 65.0},
        },
        "non_improving_cycles": 0, "learning_rate": 1e-5,
        "objective_weights": {}, "history": [],
    })
    rolled_back = []
    result = current.run_cycle(
        train_fn=lambda seconds, controls: "candidate-b",
        evaluate_fn=lambda candidate, stable: {
            "passed": True, "overall_score": 71.0,
            "domain_scores": {"general": 72.0, "coding": 60.0},
        },
        promote_fn=lambda candidate: None,
        rollback_fn=rolled_back.append,
    )
    assert result["decision"] == "rejected"
    assert rolled_back == ["stable-a"]
    assert current.status()["learning_rate"] < 1e-5


def test_failed_candidate_never_replaces_stable_checkpoint(tmp_path):
    current = controller(tmp_path)
    current.state_path.parent.mkdir(parents=True, exist_ok=True)
    current._write_state({
        "schema_version": 1, "cycle_index": 1, "status": "stable",
        "stable_checkpoint": "stable-a", "stable_metrics": None,
        "non_improving_cycles": 0, "learning_rate": 1e-5,
        "objective_weights": {}, "history": [],
    })
    result = current.run_cycle(
        train_fn=lambda seconds, controls: "candidate-b",
        evaluate_fn=lambda candidate, stable: {"passed": False, "overall_score": 99.0},
        promote_fn=lambda candidate: None,
        rollback_fn=lambda stable: None,
    )
    assert result["decision"] == "rejected"
    assert current.status()["stable_checkpoint"] == "stable-a"


def test_controller_stops_after_configured_non_improving_cycles(tmp_path):
    current = ContinuousController(tmp_path / "state.json", max_non_improving_cycles=2)
    state = current.status()
    state["non_improving_cycles"] = 2
    current._write_state(state)
    assert current.should_continue() is False
