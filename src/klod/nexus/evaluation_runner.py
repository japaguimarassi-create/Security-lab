from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Any


def normalize_answer(value: str) -> str:
    return " ".join(value.casefold().strip().split())


def grade_response(response: str, grader: dict[str, Any]) -> bool:
    if not isinstance(response, str) or not isinstance(grader, dict):
        return False
    kind = grader.get("type", "exact")
    expected = grader.get("expected")
    if kind == "exact":
        return isinstance(expected, str) and normalize_answer(response) == normalize_answer(expected)
    if kind == "contains":
        values = expected if isinstance(expected, list) else [expected]
        if not values or not all(isinstance(item, str) and item for item in values):
            return False
        normalized = normalize_answer(response)
        return all(normalize_answer(item) in normalized for item in values)
    if kind == "regex":
        pattern = grader.get("pattern")
        if not isinstance(pattern, str) or len(pattern) > 500:
            return False
        try:
            return re.search(pattern, response, flags=re.IGNORECASE | re.DOTALL) is not None
        except re.error:
            return False
    if kind == "numeric":
        try:
            actual = float(response.strip().replace(",", "."))
            target = float(expected)
            tolerance = float(grader.get("tolerance", 1e-6))
        except (TypeError, ValueError):
            return False
        return math.isfinite(actual) and math.isfinite(target) and abs(actual - target) <= tolerance
    return False


def aggregate_evaluation(
    results: list[dict[str, Any]],
    minimum_examples: int = 200,
    minimum_overall_score: float = 50.0,
    minimum_domain_score: float = 25.0,
) -> dict[str, Any]:
    if minimum_examples < 1:
        raise ValueError("minimum_examples must be positive")
    if not 0 <= minimum_overall_score <= 100 or not 0 <= minimum_domain_score <= 100:
        raise ValueError("evaluation score thresholds must be between 0 and 100")
    if not results:
        raise ValueError("at least one evaluation result is required")
    domains: dict[str, list[bool]] = defaultdict(list)
    for result in results:
        if not isinstance(result, dict) or not isinstance(result.get("correct"), bool):
            raise ValueError("every result needs a boolean correct field")
        domains[str(result.get("domain") or "general")].append(result["correct"])
    correct = sum(sum(values) for values in domains.values())
    total = sum(len(values) for values in domains.values())
    domain_scores = {
        domain: round(sum(values) / len(values) * 100, 4)
        for domain, values in sorted(domains.items())
    }
    overall_score = round(correct / total * 100, 4)
    absolute_pass = (
        overall_score >= minimum_overall_score
        and all(value >= minimum_domain_score for value in domain_scores.values())
    )
    return {
        "passed": total >= minimum_examples and absolute_pass,
        "overall_score": overall_score,
        "domain_scores": domain_scores,
        "example_count": total,
        "correct_count": correct,
        "minimum_examples": minimum_examples,
        "minimum_overall_score": minimum_overall_score,
        "minimum_domain_score": minimum_domain_score,
        "grader": "deterministic_holdout",
    }
