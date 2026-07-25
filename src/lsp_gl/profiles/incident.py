from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Mapping

from ..category import FactorObservation
from ..model import AggregateCriterion, EvaluationModel, LeafCriterion, weighted
from ..operators import GradedOperator


APPLICATION_CAUSE_FACTORS = (
    "recent_application_change",
    "application_error_concentration",
    "application_scope_isolation",
)
INFRASTRUCTURE_CAUSE_FACTORS = (
    "infrastructure_fault_evidence",
    "cross_service_impact",
    "dependency_failure_evidence",
)
ROLLBACK_FACTORS = (
    "recent_application_change",
    "rollback_reversibility",
    "known_good_version_confidence",
    "rollback_recovery_speed",
    "database_backward_compatibility",
)
ROLLFORWARD_FACTORS = (
    "cause_understanding",
    "fix_readiness",
    "fix_validation_confidence",
    "deployment_path_health",
    "database_forward_safety",
)
INCIDENT_FACTOR_NAMES = tuple(
    dict.fromkeys(
        APPLICATION_CAUSE_FACTORS
        + INFRASTRUCTURE_CAUSE_FACTORS
        + ROLLBACK_FACTORS
        + ROLLFORWARD_FACTORS
    )
)
"""Factor names in the initial, explicitly heuristic incident profile."""


class Cause(Enum):
    APPLICATION = "application"
    INFRASTRUCTURE = "infrastructure"
    AMBIGUOUS = "ambiguous"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class RecoveryAction(Enum):
    ROLLBACK = "rollback"
    ROLLFORWARD = "rollforward"
    ESCALATE = "escalate"


@dataclass(frozen=True)
class CauseDecision:
    outcome: Cause
    scores: Mapping[Cause, float]


@dataclass(frozen=True)
class RecoveryDecision:
    outcome: RecoveryAction
    scores: Mapping[RecoveryAction, float]


@dataclass(frozen=True)
class IncidentDecision:
    cause: CauseDecision
    recovery: RecoveryDecision
    evidence: Mapping[str, FactorObservation]


def _mean_model(name: str, factors: tuple[str, ...]) -> EvaluationModel:
    return EvaluationModel(
        AggregateCriterion(
            name=name,
            operator=GradedOperator.neutral(),
            children=tuple(weighted(LeafCriterion(factor)) for factor in factors),
        )
    )


def _recovery_model(
    name: str, factors: tuple[str, ...], mandatory_factor: str
) -> EvaluationModel:
    supporting_factors = tuple(
        factor for factor in factors if factor != mandatory_factor
    )
    support = AggregateCriterion(
        name=f"{name}_support",
        operator=GradedOperator.soft_conjunction(0.5),
        children=tuple(
            weighted(LeafCriterion(factor)) for factor in supporting_factors
        ),
    )
    return EvaluationModel(
        AggregateCriterion(
            name=name,
            operator=GradedOperator.hard_conjunction(),
            children=(
                weighted(LeafCriterion(mandatory_factor)),
                weighted(support),
            ),
        )
    )


class IncidentEvaluator:
    """Evaluate cause evidence and recovery alternatives without forcing certainty."""

    def __init__(
        self,
        *,
        minimum_score: float = 0.6,
        minimum_margin: float = 0.1,
    ) -> None:
        self.minimum_score = minimum_score
        self.minimum_margin = minimum_margin
        self.application_model = _mean_model(
            "application_cause", APPLICATION_CAUSE_FACTORS
        )
        self.infrastructure_model = _mean_model(
            "infrastructure_cause", INFRASTRUCTURE_CAUSE_FACTORS
        )
        self.rollback_model = _recovery_model(
            "rollback",
            ROLLBACK_FACTORS,
            "database_backward_compatibility",
        )
        self.rollforward_model = _recovery_model(
            "rollforward",
            ROLLFORWARD_FACTORS,
            "database_forward_safety",
        )

    def evaluate(
        self, observations: Mapping[str, FactorObservation]
    ) -> IncidentDecision:
        cause_scores: Dict[Cause, float] = {
            Cause.APPLICATION: self.application_model.evaluate(observations).score,
            Cause.INFRASTRUCTURE: self.infrastructure_model.evaluate(
                observations
            ).score,
        }
        application_score = cause_scores[Cause.APPLICATION]
        infrastructure_score = cause_scores[Cause.INFRASTRUCTURE]
        if max(cause_scores.values()) < self.minimum_score:
            cause = Cause.INSUFFICIENT_EVIDENCE
        elif abs(application_score - infrastructure_score) < self.minimum_margin:
            cause = Cause.AMBIGUOUS
        elif application_score > infrastructure_score:
            cause = Cause.APPLICATION
        else:
            cause = Cause.INFRASTRUCTURE

        recovery_scores: Dict[RecoveryAction, float] = {
            RecoveryAction.ROLLBACK: self.rollback_model.evaluate(
                observations
            ).score,
            RecoveryAction.ROLLFORWARD: self.rollforward_model.evaluate(
                observations
            ).score,
        }
        rollback_score = recovery_scores[RecoveryAction.ROLLBACK]
        rollforward_score = recovery_scores[RecoveryAction.ROLLFORWARD]
        if (
            max(recovery_scores.values()) < self.minimum_score
            or abs(rollback_score - rollforward_score) < self.minimum_margin
        ):
            recovery = RecoveryAction.ESCALATE
        elif rollback_score > rollforward_score:
            recovery = RecoveryAction.ROLLBACK
        else:
            recovery = RecoveryAction.ROLLFORWARD

        return IncidentDecision(
            cause=CauseDecision(outcome=cause, scores=cause_scores),
            recovery=RecoveryDecision(outcome=recovery, scores=recovery_scores),
            evidence=dict(observations),
        )
