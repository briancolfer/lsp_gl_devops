# Calibration and Feedback

The initial profiles are hypotheses. Calibration is the process of turning
them into an explicit, reviewed policy for a particular organization and
application.

## Establish ownership

Identify:

- the stakeholder who owns the risk and goals
- the domain experts who understand the system and operational evidence
- the decision engineer or team responsible for the preference model
- the people authorized to approve policy revisions

Model changes should have named owners and review dates.

## Define the seven categories

The linear mapping is shared, but the meaning of each category belongs to the
factor.

For example, a deployment-stability rubric might record:

| Category | Stakeholder meaning | Example raw evidence |
|---:|---|---|
| 1 | clearly unacceptable | active regression or uncontrolled failure |
| 2 | very poor | repeated failures with weak containment |
| 3 | below expectations | material instability requiring intervention |
| 4 | uncertain or minimally acceptable | mixed evidence |
| 5 | satisfactory | stable under expected conditions |
| 6 | strong | stable with convincing production evidence |
| 7 | fully satisfactory | agreed ideal evidence is present |

This table is only a format example. The repository deliberately does not
invent raw thresholds for an application.

## Collect an evaluation record

For each recommendation retain:

- model and policy version
- timestamp and evaluated application/service
- factor categories
- raw measurements and their sources
- every aggregate score
- recommendation
- human decision and rationale
- later outcome

For incidents, outcomes may include time to mitigation, user impact,
secondary failures, and whether the attributed cause was confirmed.

For releases, outcomes may include rollback, rollforward, change failure,
latency/error changes, security findings, and user impact.

## Review mismatches

Useful review cases include:

- a high-scoring release followed by a preventable incident
- a held release that proved harmless when released later
- a rollback recommendation when rollforward restored service faster
- a forced-looking diagnosis that remained genuinely ambiguous
- frequent human overrides in the same direction
- raw evidence that reviewers repeatedly interpret differently

Classify the likely model problem before changing it:

- missing or redundant factor
- unclear category rubric
- unsuitable category-to-preference mapping
- incorrect relative weight
- too much or too little compensation
- mandatory factor placed in a soft group
- decision threshold or ambiguity margin set incorrectly
- unreliable raw signal

## Revise through tests

Every policy change should begin with a concrete prior case:

1. Express the desired behavior as a failing test.
2. Make the smallest model or implementation change that satisfies it.
3. Run the complete regression suite.
4. Refactor without changing behavior.
5. Record the policy version and rationale.

Weights, operators, factors, and thresholds live in versioned TOML policy
files. Update `profile_version` whenever a policy change can alter results,
and retain the prior policy with historical evaluation records.

Do not tune only to improve agreement with past human decisions. Review
whether those decisions produced the desired operational outcomes.

## Suggested adoption phases

1. **Offline replay** — evaluate historical releases and incidents.
2. **Advisory** — show recommendations without affecting action.
3. **Human approval** — require an authorized decision after evaluation.
4. **Limited automation** — automate only well-understood, reversible cases.
5. **Continuous review** — monitor overrides, errors, drift, and missing
   evidence.

Automation is an earned property of a calibrated model, not a default feature
of the reference profiles.
