# How to Use the Repository

## Set up the project

The project requires Python 3.14 and uses `uv` for dependency management.

```shell
uv sync
.venv/bin/python -m pytest
```

The tests are the behavioral specification. Run them before and after changing
operators, preference mappings, factor trees, or decision thresholds.

## Use the CLI

The package now includes a CLI entry point named `lsp-gl`.

Show top-level help:

```shell
.venv/bin/python -m lsp_gl --help
```

Evaluate CI/CD readiness from the example input and print the JSON artifact:

```shell
.venv/bin/python -m lsp_gl cicd --evaluation examples/cicd-evaluation.toml
```

Evaluate incident-response alternatives and write JSON output to a file:

```shell
.venv/bin/python -m lsp_gl incident \
  --evaluation examples/incident-evaluation.toml \
  --output incident-result.json
```

Both subcommands support `--help` and optional threshold overrides.

## Load a policy and evaluation input

The built-in evaluators load their packaged policies automatically. External
policy files use the same strict loader:

```python
from lsp_gl import load_evaluation_input_file, load_policy_file

policy = load_policy_file("policy.toml")
evaluation_input = load_evaluation_input_file(
    "evaluation.toml",
    policy=policy,
)
```

Complete input examples are available in [`examples/`](../examples/). The
loader requires the input profile ID and version to match the policy and
requires exactly the policy's factor set.

## Use the generic preference model

Build a tree from leaf criteria and aggregate criteria:

```python
from lsp_gl import (
    AggregateCriterion,
    EvaluationModel,
    FactorObservation,
    GradedOperator,
    LeafCriterion,
    weighted,
)

model = EvaluationModel(
    AggregateCriterion(
        name="release_safety",
        operator=GradedOperator.hard_conjunction(),
        children=(
            weighted(LeafCriterion("deployment_stability")),
            weighted(LeafCriterion("database_change_safety")),
        ),
    )
)

result = model.evaluate(
    {
        "deployment_stability": FactorObservation(
            category=6,
            raw_metrics={"successful_canary_minutes": 30},
        ),
        "database_change_safety": FactorObservation(
            category=5,
            raw_metrics={"backward_compatible": True},
        ),
    }
)

print(result.score)
print(result.find("database_change_safety").raw_metrics)
```

Weights express relative importance and are normalized by the operator:

```python
children=(
    weighted(LeafCriterion("security_exposure"), 2.0),
    weighted(LeafCriterion("test_effectiveness"), 1.0),
)
```

All input preferences and weights are validated. Missing factors and duplicate
criterion names are rejected.

## Choose an operator

Use the factory that matches the intended compensation rule:

```python
GradedOperator.pure_conjunction()
GradedOperator.hard_conjunction()          # geometric mean by default
GradedOperator.soft_conjunction(0.5)
GradedOperator.neutral()
GradedOperator.soft_disjunction(2.0)
GradedOperator.hard_disjunction()
GradedOperator.pure_disjunction()
```

Parameterized hard conjunction accepts an exponent at most zero. Soft
conjunction requires an exponent strictly between zero and one. Soft
disjunction requires an exponent greater than one.

## Use the CI/CD evaluator

The initial release profile expects every name in `CICD_FACTOR_NAMES`:

```python
from lsp_gl import FactorObservation
from lsp_gl.profiles.cicd import CICD_FACTOR_NAMES, CICDEvaluator

observations = {
    name: FactorObservation(category=5) for name in CICD_FACTOR_NAMES
}

observations["deployment_stability"] = FactorObservation(
    category=6,
    raw_metrics={
        "canary_error_rate": 0.001,
        "successful_canary_minutes": 30,
    },
)

decision = CICDEvaluator().evaluate(observations)

print(decision.score)
print(decision.recommendation.value)  # deploy, review, or hold
print(decision.breakdown.find("critical_safety").score)
```

The default evaluator reads factor names, operators, weights, and thresholds
from [`cicd.toml`](../src/lsp_gl/policies/cicd.toml). A separately loaded CI/CD
policy can be injected with `CICDEvaluator(policy=policy)`.

The default thresholds are:

- deploy at `0.75` or higher
- review at `0.50` or higher
- hold below `0.50`

They can be replaced when constructing the evaluator:

```python
evaluator = CICDEvaluator(
    deploy_threshold=0.80,
    review_threshold=0.60,
)
```

## Use the incident-response evaluator

The incident profile produces two separate decisions:

1. application cause, infrastructure cause, ambiguous, or insufficient
   evidence
2. rollback, rollforward, or escalate

```python
from lsp_gl import FactorObservation
from lsp_gl.profiles.incident import INCIDENT_FACTOR_NAMES, IncidentEvaluator

observations = {
    name: FactorObservation(category=1) for name in INCIDENT_FACTOR_NAMES
}

observations.update(
    {
        "recent_application_change": FactorObservation(category=7),
        "application_error_concentration": FactorObservation(category=7),
        "application_scope_isolation": FactorObservation(category=7),
        "rollback_reversibility": FactorObservation(category=7),
        "known_good_version_confidence": FactorObservation(category=7),
        "rollback_recovery_speed": FactorObservation(category=7),
        "database_backward_compatibility": FactorObservation(category=7),
    }
)

decision = IncidentEvaluator().evaluate(observations)

print(decision.cause.outcome.value)
print(decision.cause.scores)
print(decision.recovery.outcome.value)
print(decision.recovery.scores)
```

The default evaluator reads its four alternative trees from
[`incident.toml`](../src/lsp_gl/policies/incident.toml).

The default policy requires a preference of at least `0.60` and a winning
margin of at least `0.10`. Weak or close evidence causes escalation rather
than a forced choice.

Both values are configurable:

```python
evaluator = IncidentEvaluator(
    minimum_score=0.70,
    minimum_margin=0.15,
)
```

## Write a result artifact

Policy and calculated scores remain separate. Build and write a JSON result:

```python
from lsp_gl.artifacts import cicd_result_document, write_result_json
from lsp_gl.profiles.cicd import CICD_POLICY, CICDEvaluator

decision = CICDEvaluator().evaluate(observations)
document = cicd_result_document(CICD_POLICY, decision)
write_result_json("result.json", document)
```

For incidents, use `incident_result_document`. The result includes the final
decision, alternative scores, evaluated trees, and raw metric evidence.

## Operational use

Begin in advisory mode:

1. Collect raw evidence.
2. Assign factor categories using written category definitions.
3. Record the complete evaluation result.
4. Let an authorized human make the actual decision.
5. Compare the recommendation and decision with the observed outcome.
6. Use mismatches to propose tested policy revisions.

Do not connect the initial heuristic profiles directly to production
deployment or recovery automation.
