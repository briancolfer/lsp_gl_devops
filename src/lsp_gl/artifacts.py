from __future__ import annotations

import json
from datetime import date, datetime, time
from pathlib import Path
from typing import Mapping

from .config import Policy
from .model import EvaluationResult


def _json_value(value: object) -> object:
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    return value


def evaluation_result_document(result: EvaluationResult) -> dict[str, object]:
    document: dict[str, object] = {
        "id": result.name,
        "score": result.score,
    }
    if result.children:
        document["children"] = [
            evaluation_result_document(child) for child in result.children
        ]
    else:
        document["raw_metrics"] = _json_value(dict(result.raw_metrics))
    return document


def _profile_document(policy: Policy) -> dict[str, str]:
    return {
        "id": policy.profile_id,
        "version": policy.profile_version,
    }


def _breakdown_with_value(breakdowns: Mapping, value: str) -> EvaluationResult:
    for key, breakdown in breakdowns.items():
        if key.value == value:
            return breakdown
    raise ValueError(f"missing evaluation breakdown: {value}")


def cicd_result_document(policy: Policy, decision) -> dict[str, object]:
    return {
        "schema_version": 1,
        "profile": _profile_document(policy),
        "decision": {
            "recommendation": decision.recommendation.value,
            "score": decision.score,
        },
        "evaluation": evaluation_result_document(decision.breakdown),
    }


def incident_result_document(policy: Policy, decision) -> dict[str, object]:
    cause_breakdowns: Mapping = decision.cause.breakdowns
    recovery_breakdowns: Mapping = decision.recovery.breakdowns
    return {
        "schema_version": 1,
        "profile": _profile_document(policy),
        "decision": {
            "cause": {
                "outcome": decision.cause.outcome.value,
                "scores": {
                    key.value: value for key, value in decision.cause.scores.items()
                },
            },
            "recovery": {
                "outcome": decision.recovery.outcome.value,
                "scores": {
                    key.value: value for key, value in decision.recovery.scores.items()
                },
            },
        },
        "evaluations": {
            "application": evaluation_result_document(
                _breakdown_with_value(cause_breakdowns, "application")
            ),
            "infrastructure": evaluation_result_document(
                _breakdown_with_value(cause_breakdowns, "infrastructure")
            ),
            "rollback": evaluation_result_document(
                _breakdown_with_value(recovery_breakdowns, "rollback")
            ),
            "rollforward": evaluation_result_document(
                _breakdown_with_value(recovery_breakdowns, "rollforward")
            ),
        },
        "evidence": {
            name: {
                "category": observation.category,
                "raw_metrics": _json_value(dict(observation.raw_metrics)),
            }
            for name, observation in decision.evidence.items()
        },
    }


def result_json(document: Mapping[str, object]) -> str:
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def write_result_json(
    path: Path | str,
    document: Mapping[str, object],
) -> None:
    Path(path).write_text(result_json(document), encoding="utf-8")
