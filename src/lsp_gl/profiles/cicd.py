from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Mapping, Optional

from ..category import FactorObservation
from ..config import Policy, load_packaged_policy
from ..model import EvaluationResult


CICD_POLICY = load_packaged_policy("cicd.toml")
CICD_FACTOR_NAMES = CICD_POLICY.factor_names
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


class CICDEvaluator:
    """Score CI/CD release readiness using the initial heuristic profile."""

    def __init__(
        self,
        *,
        deploy_threshold: Optional[float] = None,
        review_threshold: Optional[float] = None,
        policy: Policy = CICD_POLICY,
    ) -> None:
        if policy.decision["kind"] != "cicd":
            raise ValueError("CICDEvaluator requires a cicd policy")
        self.policy = policy
        self.deploy_threshold = (
            float(policy.decision["deploy_threshold"])
            if deploy_threshold is None
            else deploy_threshold
        )
        self.review_threshold = (
            float(policy.decision["review_threshold"])
            if review_threshold is None
            else review_threshold
        )
        self.model = policy.model(str(policy.decision["root"]))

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
