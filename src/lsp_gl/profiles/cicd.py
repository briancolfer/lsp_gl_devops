from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Mapping

from ..category import FactorObservation
from ..model import (
    AggregateCriterion,
    EvaluationModel,
    EvaluationResult,
    LeafCriterion,
    weighted,
)
from ..operators import GradedOperator


CICD_FACTOR_NAMES = (
    "security_control_effectiveness",
    "security_exposure",
    "deployment_stability",
    "database_change_safety",
    "test_effectiveness",
    "lead_time_performance",
    "deployment_frequency_suitability",
    "observability_readiness",
    "rollback_readiness",
    "policy_compliance",
    "auditability",
    "pipeline_efficiency",
    "delivery_cost_efficiency",
)
"""Factor names in the initial, explicitly heuristic release profile."""


class ReleaseRecommendation(Enum):
    DEPLOY = "deploy"
    REVIEW = "review"
    HOLD = "hold"


@dataclass(frozen=True)
class CICDDecision:
    score: float
    recommendation: ReleaseRecommendation
    breakdown: EvaluationResult


def _build_model() -> EvaluationModel:
    critical_safety = AggregateCriterion(
        name="critical_safety",
        operator=GradedOperator.hard_conjunction(),
        children=tuple(
            weighted(LeafCriterion(name))
            for name in (
                "security_control_effectiveness",
                "security_exposure",
                "deployment_stability",
                "database_change_safety",
            )
        ),
    )
    delivery_fitness = AggregateCriterion(
        name="delivery_fitness",
        operator=GradedOperator.soft_conjunction(0.5),
        children=tuple(
            weighted(LeafCriterion(name))
            for name in CICD_FACTOR_NAMES
            if name
            not in {
                "security_control_effectiveness",
                "security_exposure",
                "deployment_stability",
                "database_change_safety",
            }
        ),
    )
    return EvaluationModel(
        AggregateCriterion(
            name="release_readiness",
            operator=GradedOperator.hard_conjunction(),
            children=(weighted(critical_safety), weighted(delivery_fitness)),
        )
    )


class CICDEvaluator:
    """Score CI/CD release readiness using the initial heuristic profile."""

    def __init__(
        self,
        *,
        deploy_threshold: float = 0.75,
        review_threshold: float = 0.5,
    ) -> None:
        self.deploy_threshold = deploy_threshold
        self.review_threshold = review_threshold
        self.model = _build_model()

    def evaluate(
        self, observations: Mapping[str, FactorObservation]
    ) -> CICDDecision:
        breakdown = self.model.evaluate(observations)
        if breakdown.score >= self.deploy_threshold:
            recommendation = ReleaseRecommendation.DEPLOY
        elif breakdown.score >= self.review_threshold:
            recommendation = ReleaseRecommendation.REVIEW
        else:
            recommendation = ReleaseRecommendation.HOLD
        return CICDDecision(
            score=breakdown.score,
            recommendation=recommendation,
            breakdown=breakdown,
        )
