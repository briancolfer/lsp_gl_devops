from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Mapping, Optional

from ..category import FactorObservation
from ..config import Policy, load_packaged_policy
from ..model import EvaluationResult


INCIDENT_POLICY = load_packaged_policy("incident.toml")
APPLICATION_CAUSE_FACTORS = INCIDENT_POLICY.factor_names_for(
    str(INCIDENT_POLICY.decision["application_root"])
)
INFRASTRUCTURE_CAUSE_FACTORS = INCIDENT_POLICY.factor_names_for(
    str(INCIDENT_POLICY.decision["infrastructure_root"])
)
ROLLBACK_FACTORS = INCIDENT_POLICY.factor_names_for(
    str(INCIDENT_POLICY.decision["rollback_root"])
)
ROLLFORWARD_FACTORS = INCIDENT_POLICY.factor_names_for(
    str(INCIDENT_POLICY.decision["rollforward_root"])
)
INCIDENT_FACTOR_NAMES = INCIDENT_POLICY.factor_names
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
    breakdowns: Mapping[Cause, EvaluationResult]


@dataclass(frozen=True)
class RecoveryDecision:
    outcome: RecoveryAction
    scores: Mapping[RecoveryAction, float]
    breakdowns: Mapping[RecoveryAction, EvaluationResult]


@dataclass(frozen=True)
class IncidentDecision:
    cause: CauseDecision
    recovery: RecoveryDecision
    evidence: Mapping[str, FactorObservation]


class IncidentEvaluator:
    """Evaluate cause evidence and recovery alternatives without forcing certainty."""

    def __init__(
        self,
        *,
        minimum_score: Optional[float] = None,
        minimum_margin: Optional[float] = None,
        policy: Policy = INCIDENT_POLICY,
    ) -> None:
        if policy.decision["kind"] != "incident":
            raise ValueError("IncidentEvaluator requires an incident policy")
        self.policy = policy
        self.minimum_score = (
            float(policy.decision["minimum_score"])
            if minimum_score is None
            else minimum_score
        )
        self.minimum_margin = (
            float(policy.decision["minimum_margin"])
            if minimum_margin is None
            else minimum_margin
        )
        self.application_model = policy.model(
            str(policy.decision["application_root"])
        )
        self.infrastructure_model = policy.model(
            str(policy.decision["infrastructure_root"])
        )
        self.rollback_model = policy.model(str(policy.decision["rollback_root"]))
        self.rollforward_model = policy.model(
            str(policy.decision["rollforward_root"])
        )

    def evaluate(
        self, observations: Mapping[str, FactorObservation]
    ) -> IncidentDecision:
        cause_breakdowns = {
            Cause.APPLICATION: self.application_model.evaluate(observations),
            Cause.INFRASTRUCTURE: self.infrastructure_model.evaluate(observations),
        }
        cause_scores: Dict[Cause, float] = {
            cause: breakdown.score for cause, breakdown in cause_breakdowns.items()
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

        recovery_breakdowns = {
            RecoveryAction.ROLLBACK: self.rollback_model.evaluate(observations),
            RecoveryAction.ROLLFORWARD: self.rollforward_model.evaluate(observations),
        }
        recovery_scores: Dict[RecoveryAction, float] = {
            action: breakdown.score
            for action, breakdown in recovery_breakdowns.items()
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
            cause=CauseDecision(
                outcome=cause,
                scores=cause_scores,
                breakdowns=cause_breakdowns,
            ),
            recovery=RecoveryDecision(
                outcome=recovery,
                scores=recovery_scores,
                breakdowns=recovery_breakdowns,
            ),
            evidence=dict(observations),
        )
