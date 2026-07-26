import json
from pathlib import Path

import pytest

from lsp_gl.artifacts import (
    cicd_result_document,
    incident_result_document,
    result_json,
    write_result_json,
)
from lsp_gl.config import (
    PolicyError,
    load_evaluation_input_file,
    load_evaluation_input_text,
    load_policy_text,
)
from lsp_gl.profiles.cicd import CICD_FACTOR_NAMES, CICD_POLICY, CICDEvaluator
from lsp_gl.profiles.incident import (
    INCIDENT_FACTOR_NAMES,
    INCIDENT_POLICY,
    IncidentEvaluator,
)

from test_config import VALID_POLICY


VALID_INPUT = """
schema_version = 1
profile_id = "test-policy"
profile_version = "0.1.0"

[factors.required]
category = 7

[factors.required.raw_metrics]
critical_findings = 0

[factors.optional]
category = 4

[factors.optional.raw_metrics]
coverage = 82.5
source = "pipeline"
"""


def observations(factor_names, category=1):
    return load_evaluation_input_text(
        "\n".join(
            [
                "schema_version = 1",
                'profile_id = "generated"',
                'profile_version = "0.1.0"',
                "",
                *[
                    f"[factors.{name}]\ncategory = {category}\n"
                    for name in factor_names
                ],
            ]
        ),
        policy=None,
    ).observations


def test_evaluation_input_loads_categories_and_raw_evidence():
    policy = load_policy_text(VALID_POLICY)
    evaluation_input = load_evaluation_input_text(VALID_INPUT, policy=policy)

    assert evaluation_input.profile_id == "test-policy"
    assert evaluation_input.observations["required"].category == 7
    assert evaluation_input.observations["required"].raw_metrics == {
        "critical_findings": 0
    }
    assert evaluation_input.observations["optional"].raw_metrics == {
        "coverage": 82.5,
        "source": "pipeline",
    }


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('profile_id = "test-policy"', 'profile_id = "other"', "profile_id"),
        ('profile_version = "0.1.0"', 'profile_version = "9.9.9"', "profile_version"),
        ("category = 7", "category = 8", "category"),
        ("[factors.optional]", "[factors.unknown]", "unknown factor"),
    ],
)
def test_evaluation_input_rejects_policy_mismatches(old, new, message):
    policy = load_policy_text(VALID_POLICY)

    with pytest.raises(PolicyError, match=message):
        load_evaluation_input_text(VALID_INPUT.replace(old, new), policy=policy)


def test_evaluation_input_rejects_missing_factors():
    policy = load_policy_text(VALID_POLICY)
    incomplete = VALID_INPUT.split("[factors.optional]")[0]

    with pytest.raises(PolicyError, match="missing factor: optional"):
        load_evaluation_input_text(incomplete, policy=policy)


def test_packaged_policies_are_the_authority_for_profile_factors():
    assert CICD_POLICY.profile_id == "cicd-release-readiness"
    assert CICD_POLICY.status == "heuristic"
    assert CICD_FACTOR_NAMES == CICD_POLICY.factor_names

    assert INCIDENT_POLICY.profile_id == "incident-response"
    assert INCIDENT_POLICY.status == "heuristic"
    assert INCIDENT_FACTOR_NAMES == INCIDENT_POLICY.factor_names


def test_cicd_result_document_contains_policy_decision_tree_and_raw_evidence():
    ratings = observations(CICD_FACTOR_NAMES, category=7)
    ratings["deployment_stability"] = ratings["deployment_stability"].__class__(
        category=6,
        raw_metrics={"successful_canary_minutes": 30},
    )
    decision = CICDEvaluator().evaluate(ratings)

    document = cicd_result_document(CICD_POLICY, decision)

    assert document["profile"] == {
        "id": "cicd-release-readiness",
        "version": "0.1.0",
    }
    assert document["decision"]["recommendation"] == "deploy"
    assert document["evaluation"]["id"] == "release_readiness"
    deployment = next(
        child
        for group in document["evaluation"]["children"]
        for child in group["children"]
        if child["id"] == "deployment_stability"
    )
    assert deployment["raw_metrics"] == {"successful_canary_minutes": 30}


def test_incident_result_document_contains_all_alternative_scores():
    ratings = observations(INCIDENT_FACTOR_NAMES, category=1)
    for name in (
        "recent_application_change",
        "application_error_concentration",
        "application_scope_isolation",
        "rollback_reversibility",
        "known_good_version_confidence",
        "rollback_recovery_speed",
        "database_backward_compatibility",
    ):
        ratings[name] = ratings[name].__class__(category=7)

    decision = IncidentEvaluator().evaluate(ratings)
    document = incident_result_document(INCIDENT_POLICY, decision)

    assert document["decision"]["cause"]["outcome"] == "application"
    assert document["decision"]["recovery"]["outcome"] == "rollback"
    assert set(document["evaluations"]) == {
        "application",
        "infrastructure",
        "rollback",
        "rollforward",
    }
    assert document["evaluations"]["rollback"]["score"] == pytest.approx(1.0)


def test_result_document_serializes_as_stable_pretty_json():
    ratings = observations(CICD_FACTOR_NAMES, category=7)
    document = cicd_result_document(
        CICD_POLICY,
        CICDEvaluator().evaluate(ratings),
    )

    serialized = result_json(document)

    assert serialized.endswith("\n")
    assert json.loads(serialized) == document
    assert serialized.index('"schema_version"') < serialized.index('"profile"')


def test_result_document_can_be_written_as_json(tmp_path):
    ratings = observations(CICD_FACTOR_NAMES, category=7)
    document = cicd_result_document(
        CICD_POLICY,
        CICDEvaluator().evaluate(ratings),
    )
    destination = tmp_path / "result.json"

    write_result_json(destination, document)

    assert json.loads(destination.read_text(encoding="utf-8")) == document


@pytest.mark.parametrize(
    ("filename", "policy"),
    [
        ("cicd-evaluation.toml", CICD_POLICY),
        ("incident-evaluation.toml", INCIDENT_POLICY),
    ],
)
def test_documented_example_inputs_are_valid(filename, policy):
    path = Path(__file__).parents[1] / "examples" / filename

    evaluation_input = load_evaluation_input_file(path, policy=policy)

    assert tuple(evaluation_input.observations) == policy.factor_names
