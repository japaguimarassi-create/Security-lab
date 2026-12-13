from klod.nexus.evaluation_runner import aggregate_evaluation, grade_response


def test_exact_grader_normalizes_whitespace_and_case():
    assert grade_response("  The Answer  ", {"type": "exact", "expected": "the answer"})


def test_contains_grader_requires_all_expected_terms():
    assert grade_response("Python uses indentation and dynamic typing.", {
        "type": "contains", "expected": ["indentation", "dynamic typing"]
    })
    assert not grade_response("Python uses indentation.", {
        "type": "contains", "expected": ["indentation", "dynamic typing"]
    })


def test_numeric_grader_uses_tolerance():
    assert grade_response("3,14159", {
        "type": "numeric", "expected": 3.1416, "tolerance": 0.00002
    })


def test_regex_grader_rejects_invalid_patterns():
    assert not grade_response("anything", {"type": "regex", "pattern": "["})


def test_aggregate_scores_domains_and_minimum_count():
    report = aggregate_evaluation([
        {"domain": "math", "correct": True},
        {"domain": "math", "correct": False},
        {"domain": "coding", "correct": True},
    ], minimum_examples=3)
    assert report["passed"] is True
    assert report["overall_score"] == round(2 / 3 * 100, 4)
    assert report["domain_scores"]["math"] == 50.0
    assert report["domain_scores"]["coding"] == 100.0


def test_aggregate_does_not_claim_gate_pass_for_small_holdout():
    report = aggregate_evaluation([{"domain": "general", "correct": True}], minimum_examples=200)
    assert report["passed"] is False



def test_aggregate_blocks_low_absolute_quality_even_with_enough_examples():
    report = aggregate_evaluation(
        [{"domain": "general", "correct": False} for _ in range(200)],
        minimum_examples=200,
    )
    assert report["passed"] is False
    assert report["overall_score"] == 0.0
