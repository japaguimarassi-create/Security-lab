from klod.nexus.evaluation import compare_evaluations


def report(overall=70, general=70, coding=65, examples=250):
    return {
        "overall_score": overall,
        "domain_scores": {"general": general, "coding": coding},
        "example_count": examples,
    }


def test_first_candidate_passes_absolute_contract():
    gate = compare_evaluations(report(), stable=None)
    assert gate.passed is True


def test_missing_holdout_examples_blocks_promotion():
    gate = compare_evaluations(report(examples=199))
    assert gate.passed is False
    assert "at least 200" in gate.reason


def test_candidate_must_improve_over_stable_checkpoint():
    gate = compare_evaluations(report(overall=70.02), report(overall=70))
    assert gate.passed is False


def test_domain_regression_blocks_candidate():
    gate = compare_evaluations(
        report(overall=75, coding=60),
        report(overall=70, coding=65),
        max_domain_regression=2.0,
    )
    assert gate.passed is False
    assert gate.domain_regressions["coding"] == -5.0


def test_non_finite_score_is_rejected():
    gate = compare_evaluations({
        "overall_score": float("nan"),
        "domain_scores": {"general": 70},
        "example_count": 250,
    })
    assert gate.passed is False



def test_first_candidate_below_absolute_score_is_rejected():
    gate = compare_evaluations(report(overall=49, general=49, coding=60))
    assert gate.passed is False
    assert "absolute minimum" in gate.reason


def test_first_candidate_with_weak_domain_is_rejected():
    gate = compare_evaluations(report(overall=70, general=70, coding=20))
    assert gate.passed is False
    assert "below the minimum score" in gate.reason
