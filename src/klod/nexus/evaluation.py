from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class EvaluationGate:
    passed: bool
    reason: str
    candidate_score: float | None
    stable_score: float | None
    domain_regressions: dict[str, float]
    example_count: int


def _finite_score(value: Any, label: str) -> float:
    try:
        score = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be numeric") from exc
    if not math.isfinite(score) or not 0 <= score <= 100:
        raise ValueError(f"{label} must be a finite score between 0 and 100")
    return score


def validate_report(report: dict[str, Any], minimum_examples: int = 200) -> dict[str, Any]:
    if not isinstance(report, dict):
        raise ValueError("Evaluation report must be an object")
    if minimum_examples < 1:
        raise ValueError("minimum_examples must be positive")
    examples = report.get("example_count")
    if not isinstance(examples, int) or isinstance(examples, bool) or examples < minimum_examples:
        raise ValueError(f"Evaluation requires at least {minimum_examples} held-out examples")
    score = _finite_score(report.get("overall_score"), "overall_score")
    domains = report.get("domain_scores")
    if not isinstance(domains, dict) or not domains:
        raise ValueError("domain_scores must be a non-empty object")
    normalized = {str(key): _finite_score(value, f"domain_scores.{key}")
                  for key, value in domains.items()}
    return {
        **report,
        "overall_score": score,
        "domain_scores": normalized,
        "example_count": examples,
    }


def compare_evaluations(
    candidate: dict[str, Any],
    stable: dict[str, Any] | None = None,
    minimum_examples: int = 200,
    minimum_improvement: float = 0.05,
    max_domain_regression: float = 2.0,
    minimum_overall_score: float = 50.0,
    minimum_domain_score: float = 25.0,
) -> EvaluationGate:
    try:
        current = validate_report(candidate, minimum_examples=minimum_examples)
        previous = validate_report(stable, minimum_examples=minimum_examples) if stable else None
    except ValueError as exc:
        return EvaluationGate(False, str(exc), None, None, {}, 0)

    regressions: dict[str, float] = {}
    if current["overall_score"] < minimum_overall_score:
        return EvaluationGate(
            False,
            f"Candidate overall score is below the absolute minimum of {minimum_overall_score}.",
            current["overall_score"],
            previous["overall_score"] if previous else None,
            regressions,
            current["example_count"],
        )
    weak_domains = [name for name, value in current["domain_scores"].items()
                    if value < minimum_domain_score]
    if weak_domains:
        return EvaluationGate(
            False,
            "Candidate is below the minimum score in domains: " + ", ".join(sorted(weak_domains)),
            current["overall_score"],
            previous["overall_score"] if previous else None,
            regressions,
            current["example_count"],
        )

    if previous is None:
        return EvaluationGate(
            True,
            "First candidate passed the absolute held-out evaluation contract.",
            current["overall_score"],
            None,
            regressions,
            current["example_count"],
        )

    if set(previous["domain_scores"]) - set(current["domain_scores"]):
        missing = sorted(set(previous["domain_scores"]) - set(current["domain_scores"]))
        return EvaluationGate(
            False,
            "Candidate is missing previously measured domains: " + ", ".join(missing),
            current["overall_score"],
            previous["overall_score"],
            regressions,
            current["example_count"],
        )

    for domain, old_score in previous["domain_scores"].items():
        delta = current["domain_scores"][domain] - old_score
        regressions[domain] = round(delta, 4)
        if delta < -max_domain_regression:
            return EvaluationGate(
                False,
                f"Regression in {domain} exceeds the allowed {max_domain_regression} points.",
                current["overall_score"],
                previous["overall_score"],
                regressions,
                current["example_count"],
            )

    if current["overall_score"] < previous["overall_score"] + minimum_improvement:
        return EvaluationGate(
            False,
            "Candidate did not exceed the stable checkpoint by the required improvement margin.",
            current["overall_score"],
            previous["overall_score"],
            regressions,
            current["example_count"],
        )

    return EvaluationGate(
        True,
        "Candidate improved overall quality without an unacceptable domain regression.",
        current["overall_score"],
        previous["overall_score"],
        regressions,
        current["example_count"],
    )


def gate_to_dict(gate: EvaluationGate) -> dict[str, Any]:
    return asdict(gate)
