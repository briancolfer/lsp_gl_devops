from lsp_gl.category import FactorObservation
from lsp_gl.profiles.incident import (
    INCIDENT_FACTOR_NAMES,
    Cause,
    IncidentEvaluator,
    RecoveryAction,
)


def observations(category=1, **overrides):
    ratings = {
        name: FactorObservation(category=category) for name in INCIDENT_FACTOR_NAMES
    }
    for name, value in overrides.items():
        ratings[name] = FactorObservation(category=value)
    return ratings


def test_incident_evaluator_can_prefer_application_rollback():
    decision = IncidentEvaluator().evaluate(
        observations(
            recent_application_change=7,
            application_error_concentration=7,
            application_scope_isolation=7,
            rollback_reversibility=7,
            known_good_version_confidence=7,
            rollback_recovery_speed=7,
            database_backward_compatibility=7,
        )
    )

    assert decision.cause.outcome is Cause.APPLICATION
    assert decision.recovery.outcome is RecoveryAction.ROLLBACK


def test_close_high_cause_scores_remain_ambiguous():
    decision = IncidentEvaluator().evaluate(
        observations(
            recent_application_change=7,
            application_error_concentration=7,
            application_scope_isolation=7,
            infrastructure_fault_evidence=7,
            cross_service_impact=7,
            dependency_failure_evidence=7,
        )
    )

    assert decision.cause.outcome is Cause.AMBIGUOUS


def test_low_evidence_does_not_force_a_cause_or_recovery_action():
    decision = IncidentEvaluator().evaluate(observations())

    assert decision.cause.outcome is Cause.INSUFFICIENT_EVIDENCE
    assert decision.recovery.outcome is RecoveryAction.ESCALATE


def test_database_incompatibility_vetoes_rollback():
    decision = IncidentEvaluator().evaluate(
        observations(
            rollback_reversibility=7,
            known_good_version_confidence=7,
            rollback_recovery_speed=7,
            database_backward_compatibility=1,
            cause_understanding=7,
            fix_readiness=7,
            fix_validation_confidence=7,
            deployment_path_health=7,
            database_forward_safety=7,
        )
    )

    assert decision.recovery.scores[RecoveryAction.ROLLBACK] == 0.0
    assert decision.recovery.outcome is RecoveryAction.ROLLFORWARD


def test_incident_result_preserves_supporting_raw_metrics():
    ratings = observations()
    ratings["infrastructure_fault_evidence"] = FactorObservation(
        category=6, raw_metrics={"failed_nodes": 3}
    )

    decision = IncidentEvaluator().evaluate(ratings)

    assert decision.evidence["infrastructure_fault_evidence"].raw_metrics == {
        "failed_nodes": 3
    }
