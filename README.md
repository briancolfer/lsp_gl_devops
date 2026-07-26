# LSP Graded Logic for Delivery Decisions

This project is a reference implementation of Jozo Dujmović's Logic Scoring
of Preference (LSP) and Graded Logic ideas applied to software delivery and
incident response.

It contains four layers:

1. A reusable Python library for category-to-preference mapping, weighted
   power means, seven basic graded conjunction/disjunction cases, negation,
   and hierarchical evaluation trees.
2. An initial CI/CD release-readiness profile.
3. An initial incident profile that separately evaluates likely cause
   (application or infrastructure) and recovery action (rollback or
   rollforward).
4. A CLI that evaluates TOML inputs and writes JSON decision artifacts.

The domain profiles are **heuristic starting hypotheses**, not universal
policy. Their factors, weights, operators, and decision thresholds must be
reviewed by stakeholders and calibrated against observed outcomes.

## Documentation

- [Documentation index](docs/README.md)
- [What this repository is and why it exists](docs/what-and-why.md)
- [How to use the library and reference profiles](docs/how-to-use.md)
- [TOML policy and evaluation format](docs/configuration.md)
- [How to calibrate the model from feedback](docs/calibration.md)

## Preference inputs

Each factor is rated in one of seven categories. The initial mapping is linear:

```text
preference = (category - 1) / 6

category:    1    2    3    4    5    6    7
preference:  0  .17  .33  .50  .67  .83  1.0
```

The category is the decision input. Optional raw metrics remain attached as
evidence so reviewers can understand and later recalibrate the rating.

```python
from lsp_gl import FactorObservation

stability = FactorObservation(
    category=6,
    raw_metrics={
        "successful_canary_minutes": 30,
        "error_rate": 0.001,
    },
)
```

`EvaluationModel` accepts the `PreferenceScale` interface. A future
feedback-derived nonlinear mapping can therefore replace
`LinearCategoryScale` without changing the aggregation tree.

## Basic graded operators

`GradedOperator` exposes the seven basic cases used in this implementation:

| Operator | Implementation | Annihilator |
|---|---|---|
| Pure conjunction | minimum | `0` |
| Hard graded conjunction | weighted power mean, exponent `r <= 0` | `0` |
| Soft graded conjunction | weighted power mean, `0 < r < 1` | none |
| Neutrality | weighted arithmetic mean, `r = 1` | none |
| Soft graded disjunction | weighted power mean, `r > 1` | none |
| Hard graded disjunction | De Morgan dual of hard conjunction | `1` |
| Pure disjunction | maximum | `1` |

Negation is `1 - x`. Weights are positive relative importance values and are
normalized internally.

This first version intentionally excludes hyperconjunction,
hyperdisjunction, partial absorption, selector-based formulas, and
nonstationary aggregation.

## Generic model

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
        "deployment_stability": FactorObservation(category=6),
        "database_change_safety": FactorObservation(category=5),
    }
)
print(result.score)
```

Every aggregate result contains its child results. `result.find(name)` locates
a node and exposes its score and raw evidence.

## CI/CD heuristic profile

The release-readiness profile starts with equal weights.

The following critical factors use hard conjunction:

- security control effectiveness
- security exposure
- deployment stability
- database change safety

The following supporting factors use soft conjunction:

- test effectiveness
- lead-time performance
- deployment-frequency suitability
- observability readiness
- rollback readiness
- policy compliance
- auditability
- pipeline efficiency
- delivery-cost efficiency

The two groups are joined using hard conjunction. The initial recommendations
are:

| Overall preference | Recommendation |
|---|---|
| `>= 0.75` | deploy |
| `>= 0.50` | human review |
| `< 0.50` | hold |

These thresholds are constructor arguments, not claims about universally safe
release policy.

```python
from lsp_gl import FactorObservation
from lsp_gl.profiles.cicd import CICD_FACTOR_NAMES, CICDEvaluator

observations = {
    name: FactorObservation(category=5) for name in CICD_FACTOR_NAMES
}
decision = CICDEvaluator().evaluate(observations)
print(decision.recommendation.value, decision.score)
```

## Incident-response heuristic profile

Cause attribution and recovery are kept as separate, linked results.

Application-cause evidence:

- recent application change
- application error concentration
- application scope isolation

Infrastructure-cause evidence:

- infrastructure fault evidence
- cross-service impact
- dependency failure evidence

Rollback suitability:

- recent application change
- rollback reversibility
- known-good version confidence
- rollback recovery speed
- database backward compatibility (mandatory)

Rollforward suitability:

- cause understanding
- fix readiness
- fix validation confidence
- deployment path health
- database forward safety (mandatory)

The initial policy requires a score of `0.60` and a margin of `0.10`. A weak
or close result preserves uncertainty:

- cause becomes `insufficient_evidence` or `ambiguous`
- recovery becomes `escalate`

Database backward incompatibility annihilates rollback suitability; database
forward unsafety similarly annihilates rollforward suitability.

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
print(decision.recovery.outcome.value)
```

## Feedback and calibration

Run the profiles in advisory mode before connecting them to automated release
or recovery actions. For every decision, retain:

- factor categories and raw evidence
- preference-tree scores
- recommendation and any human override
- observed outcome, including recovery time and unintended impact

Review false-safe, false-blocking, and ambiguous cases. Change category
definitions, scale mapping, factors, weights, operators, or thresholds only
through a reviewed policy revision with regression tests for the motivating
cases.

## Development

```shell
uv sync
.venv/bin/python -m pytest
```

The test suite specifies category mapping, mathematical operator properties,
hierarchical scoring, release recommendations, uncertainty preservation, and
database compatibility vetoes.

## Primary references

- Jozo J. Dujmović, [Continuous Preference Logic for System
  Evaluation](https://doi.org/10.1109/TFUZZ.2007.902041), IEEE Transactions
  on Fuzzy Systems 15(6), 2007.
- Jozo J. Dujmović and Henrik Legind Larsen, [Generalized
  Conjunction/Disjunction](https://doi.org/10.1016/j.ijar.2006.12.011),
  International Journal of Approximate Reasoning 46(3), 2007.
- Jozo J. Dujmović, [Graded
  Logic](https://doi.org/10.4204/EPTCS.358.0.15), EPTCS 358, 2022.
- Jozo J. Dujmović, [Graded Logic and Professional Decision
  Making](https://doi.org/10.15439/2024F5242), FedCSIS 2024.
- Brian Colfer, [From Pipeline Gates to Decision Systems: Applying LSP to
  DevOps](https://briancolfer.github.io/articles/lsp-cicd/).

## CLI

Use the CLI when your input and policy are already in TOML files.

```shell
.venv/bin/python -m lsp_gl --help
.venv/bin/python -m lsp_gl cicd --evaluation examples/cicd-evaluation.toml
.venv/bin/python -m lsp_gl incident --evaluation examples/incident-evaluation.toml
```

Add `--output result.json` to either command to write the artifact to disk.
