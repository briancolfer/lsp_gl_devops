from pathlib import Path
import tomllib

import pytest

import lsp_gl.config as config
from lsp_gl.category import FactorObservation
from lsp_gl.config import PolicyError, load_packaged_policy, load_policy_text


VALID_POLICY = """
schema_version = 1
profile_id = "test-policy"
profile_version = "0.1.0"
status = "heuristic"

[scale]
kind = "linear"
minimum_category = 1
maximum_category = 7

[decision]
kind = "score"
root = "overall"

[[criteria]]
id = "required"
kind = "factor"
description = "A required factor"

[[criteria]]
id = "optional"
kind = "factor"
description = "A supporting factor"

[[criteria]]
id = "overall"
kind = "aggregate"
operator = "hard_conjunction"
exponent = 0.0
children = [
  { ref = "required", weight = 2.0 },
  { ref = "optional", weight = 1.0 },
]
"""


def test_packaged_policy_toml_is_declared_as_package_data():
    project = tomllib.loads(
        (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    )

    assert "policies/*.toml" in project["tool"]["setuptools"]["package-data"]["lsp_gl"]


def test_packaged_policy_uses_package_resources(monkeypatch):
    class Resource:
        def read_text(self, *, encoding):
            assert encoding == "utf-8"
            return VALID_POLICY

    class Package:
        def joinpath(self, filename):
            assert filename == "cicd.toml"
            return Resource()

    monkeypatch.setattr(config, "files", lambda package: Package())

    assert load_packaged_policy("cicd.toml").profile_id == "test-policy"


def test_policy_toml_builds_a_versioned_evaluation_model():
    policy = load_policy_text(VALID_POLICY)

    assert policy.schema_version == 1
    assert policy.profile_id == "test-policy"
    assert policy.profile_version == "0.1.0"
    assert policy.status == "heuristic"
    assert policy.factor_names == ("required", "optional")
    assert policy.decision == {"kind": "score", "root": "overall"}

    result = policy.model("overall").evaluate(
        {
            "required": FactorObservation(category=7),
            "optional": FactorObservation(category=4),
        }
    )

    assert result.score == pytest.approx(0.5 ** (1.0 / 3.0))


def test_policy_exposes_factor_names_for_each_root():
    policy = load_policy_text(VALID_POLICY)

    assert policy.factor_names_for("overall") == ("required", "optional")


def test_policy_rejects_unknown_keys():
    with pytest.raises(PolicyError, match="unknown key.*surprise"):
        load_policy_text(VALID_POLICY + "\nsurprise = true\n")


def test_policy_rejects_duplicate_criterion_ids():
    duplicate = VALID_POLICY + """
[[criteria]]
id = "required"
kind = "factor"
description = "Duplicate"
"""

    with pytest.raises(PolicyError, match="duplicate criterion id: required"):
        load_policy_text(duplicate)


def test_policy_rejects_references_to_missing_criteria():
    invalid = VALID_POLICY.replace('ref = "optional"', 'ref = "missing"')

    with pytest.raises(PolicyError, match="unknown criterion reference: missing"):
        load_policy_text(invalid)


def test_policy_rejects_cycles():
    invalid = VALID_POLICY.replace(
        '{ ref = "optional", weight = 1.0 }',
        '{ ref = "overall", weight = 1.0 }',
    )

    with pytest.raises(PolicyError, match="criterion cycle"):
        load_policy_text(invalid)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('operator = "hard_conjunction"', 'operator = "unknown"', "unknown operator"),
        ("exponent = 0.0", "exponent = 0.5", "hard-conjunction exponent"),
        ("weight = 2.0", "weight = 0.0", "weight"),
        ("minimum_category = 1", "minimum_category = 7", "scale"),
    ],
)
def test_policy_rejects_invalid_model_configuration(old, new, message):
    with pytest.raises(PolicyError, match=message):
        load_policy_text(VALID_POLICY.replace(old, new))


def test_policy_rejects_unused_criteria():
    unused = VALID_POLICY + """
[[criteria]]
id = "unused"
kind = "factor"
description = "Not reachable from a decision root"
"""

    with pytest.raises(PolicyError, match="unused criterion: unused"):
        load_policy_text(unused)
