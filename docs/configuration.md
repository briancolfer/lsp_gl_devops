# TOML Policy and Evaluation Format

The repository treats decision policy as versioned data. The packaged
reference policies are:

- [`src/lsp_gl/policies/cicd.toml`](../src/lsp_gl/policies/cicd.toml)
- [`src/lsp_gl/policies/incident.toml`](../src/lsp_gl/policies/incident.toml)

They are the authority for factor names, evaluation trees, weights, operators,
and default decision thresholds. Python code supplies loading, validation, and
evaluation behavior.

## Policy metadata

Every policy begins with:

```toml
schema_version = 1
profile_id = "cicd-release-readiness"
profile_version = "0.1.0"
status = "heuristic"
```

Supported statuses are `heuristic`, `advisory`, `approved`, and `retired`.
`schema_version` describes the TOML structure. `profile_version` identifies a
revision of stakeholder policy and should change whenever a revision could
alter an evaluation result.

## Category scale

Version 1 supports the linear integer scale:

```toml
[scale]
kind = "linear"
minimum_category = 1
maximum_category = 7
```

The normalized preference is:

```text
(category - minimum_category)
-----------------------------------------
(maximum_category - minimum_category)
```

## Decision configuration

A CI/CD policy identifies one root and two thresholds:

```toml
[decision]
kind = "cicd"
root = "release_readiness"
deploy_threshold = 0.75
review_threshold = 0.50
```

An incident policy identifies four alternative roots:

```toml
[decision]
kind = "incident"
application_root = "application_cause"
infrastructure_root = "infrastructure_cause"
rollback_root = "rollback"
rollforward_root = "rollforward"
minimum_score = 0.60
minimum_margin = 0.10
```

Weak scores or a winning margin smaller than `minimum_margin` preserve
uncertainty and produce ambiguity or escalation.

## Factor criteria

Factors are leaves of an evaluation tree:

```toml
[[criteria]]
id = "database_change_safety"
kind = "factor"
description = "Safety, compatibility, and reversibility of database changes"
```

Factor IDs must be unique. Every factor must be reachable from a configured
decision root.

## Aggregate criteria

Aggregates reference other criteria:

```toml
[[criteria]]
id = "critical_safety"
kind = "aggregate"
description = "Mandatory safety conditions"
operator = "hard_conjunction"
exponent = 0.0
children = [
  { ref = "security_control_effectiveness", weight = 1.0 },
  { ref = "security_exposure", weight = 1.0 },
  { ref = "deployment_stability", weight = 1.0 },
  { ref = "database_change_safety", weight = 1.0 },
]
```

Every aggregate requires at least two children. Weights must be finite and
greater than zero. They are relative values and are normalized during
aggregation.

Supported operators are `pure_conjunction`, `hard_conjunction`,
`soft_conjunction`, `neutral`, `soft_disjunction`, `hard_disjunction`, and
`pure_disjunction`.

Hard conjunction and disjunction accept an optional exponent no greater than
zero. Soft conjunction requires an exponent strictly between zero and one.
Soft disjunction requires an exponent greater than one. Pure operators and
neutrality do not accept an exponent.

## Evaluation input

An evaluation input identifies the exact policy version and supplies every
factor:

```toml
schema_version = 1
profile_id = "cicd-release-readiness"
profile_version = "0.1.0"

[factors.deployment_stability]
category = 6

[factors.deployment_stability.raw_metrics]
successful_canary_minutes = 30
canary_error_rate = 0.001
```

See the complete examples:

- [`examples/cicd-evaluation.toml`](../examples/cicd-evaluation.toml)
- [`examples/incident-evaluation.toml`](../examples/incident-evaluation.toml)

Loading fails when the profile identity or version differs, a factor is
missing or unknown, a category is outside the configured scale, or an
unrecognized key is present.

## Result artifacts

Calculated scores are not written back into policy TOML. A result is a
separate JSON document containing:

- policy ID and version
- final decision and scores
- the complete evaluated criterion tree
- raw evidence attached to factor leaves
- all four incident alternative evaluations when applicable

Keeping policy, input, and result separate prevents stale calculated scores
from being mistaken for current policy.

## Validation behavior

The loader rejects:

- unknown or missing keys
- unsupported schema versions, policy statuses, scales, or decision kinds
- duplicate criterion IDs
- missing criterion references
- cycles
- unused criteria
- invalid weights
- operator/exponent mismatches
- inconsistent decision thresholds

Validation is intentionally strict so configuration mistakes fail before a
release or incident decision is scored.
