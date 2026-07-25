from lsp_gl.category import FactorObservation
from lsp_gl.profiles.cicd import (
    CICD_FACTOR_NAMES,
    CICDEvaluator,
    ReleaseRecommendation,
)


def observations(category, **overrides):
    ratings = {name: FactorObservation(category=category) for name in CICD_FACTOR_NAMES}
    for name, value in overrides.items():
        ratings[name] = FactorObservation(category=value)
    return ratings


def test_high_satisfaction_profile_recommends_deploy():
    decision = CICDEvaluator().evaluate(observations(7))

    assert decision.recommendation is ReleaseRecommendation.DEPLOY
    assert decision.score == 1.0


def test_midpoint_profile_requires_review():
    decision = CICDEvaluator().evaluate(observations(4))

    assert decision.recommendation is ReleaseRecommendation.REVIEW
    assert decision.score == 0.5


def test_unacceptable_critical_factor_holds_the_release():
    decision = CICDEvaluator().evaluate(
        observations(7, database_change_safety=1)
    )

    assert decision.recommendation is ReleaseRecommendation.HOLD
    assert decision.score == 0.0


def test_cicd_result_exposes_raw_metric_evidence():
    ratings = observations(7)
    ratings["deployment_stability"] = FactorObservation(
        category=6, raw_metrics={"successful_canary_minutes": 30}
    )

    decision = CICDEvaluator().evaluate(ratings)

    assert decision.breakdown.find("deployment_stability").raw_metrics == {
        "successful_canary_minutes": 30
    }

