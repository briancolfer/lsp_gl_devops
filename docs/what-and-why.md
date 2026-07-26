# What This Repository Is and Why It Exists

## The problem

Delivery and incident tooling often converts rich operational evidence into a
small number of Boolean gates:

```text
tests passed AND scan passed -> deploy
```

Real decisions are less tidy. A team may need to consider security exposure,
deployment stability, database reversibility, observability, recovery speed,
and incomplete evidence at the same time. Some deficiencies are mandatory
stops. Others may reasonably compensate for one another.

A weighted average cannot express that distinction by itself. A strong score
in a flexible area can compensate for an unacceptable score in a mandatory
area.

## The approach

This repository applies Jozo Dujmović's Logic Scoring of Preference (LSP) and
Graded Logic to that problem.

The evaluation process has four parts:

1. Observe raw operational measurements.
2. Assign each factor a stakeholder preference category from 1 through 7.
3. Convert each category into a normalized preference in `[0, 1]`.
4. aggregate the preferences through a tree whose operators express how much
   compensation is permitted.

The initial category mapping is:

```text
preference = (category - 1) / 6
```

Raw measurements are retained beside the category. They support explanation,
review, and later calibration; they are not silently discarded after a rating
is assigned.

## Why graded operators matter

The generic engine distinguishes seven basic cases:

| Case | Meaning in this repository |
|---|---|
| Pure conjunction | the lowest preference controls |
| Hard conjunction | every input is mandatory; `0` annihilates the result |
| Soft conjunction | most inputs should be satisfied, with limited compensation |
| Neutrality | weighted arithmetic mean |
| Soft disjunction | some satisfied inputs may compensate for weaker inputs |
| Hard disjunction | any fully satisfied input is sufficient |
| Pure disjunction | the highest preference controls |

For example, database backward compatibility is mandatory for a rollback in
the initial incident profile. A category of 1 maps to preference `0`, which
annihilates rollback suitability. High recovery speed cannot compensate for a
rollback that the database cannot safely support.

## Why the profiles are separate from the engine

The mathematics is reusable. The preferences are contextual.

The generic library supplies scales, operators, and hierarchical criteria.
Versioned TOML policies supply the factor trees, weights, operators, and
decision thresholds. Keeping those layers separate makes it possible to
change stakeholder policy without rewriting the scoring implementation.

## What the result means

A score is a structured expression of the supplied preferences. It is not:

- an objective probability of success
- proof that a deployment is safe
- a replacement for incident command
- a universal industry benchmark

The decision result is useful only when its factors, category definitions,
weights, operators, and thresholds represent the stakeholder's actual goals
and risk tolerance.

## Current boundaries

This first version intentionally does not implement:

- hyperconjunction or hyperdisjunction
- partial absorption
- selector-based formulas
- nonstationary aggregation
- automatic conversion of raw metrics into categories
- automated deployment, rollback, or rollforward actions

Those capabilities should be added only with explicit behavioral
specifications and tests.
