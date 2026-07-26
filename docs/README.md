# Documentation

This directory explains the purpose, design, and practical use of the
repository.

Start here:

1. [What and why](what-and-why.md) explains the decision problem, the role of
   Logic Scoring of Preference (LSP), and the limits of the current
   implementation.
2. [How to use the repository](how-to-use.md) covers setup, the generic
   library, the CI/CD evaluator, and the incident-response evaluator.
3. [TOML configuration](configuration.md) specifies policy, evaluation input,
   validation, and result artifacts.
4. [Calibration](calibration.md) describes how to replace the initial
   heuristics with preferences supported by stakeholder judgment and observed
   outcomes.

The root [README](../README.md) is the concise API and profile reference.

## Current scope

The repository provides:

- a linear seven-category preference scale
- raw metric retention as evidence
- weighted power means
- seven basic graded conjunction/disjunction operators and negation
- hierarchical preference trees
- strict TOML policy and evaluation-input loading
- a CLI for evaluating TOML input files into JSON artifacts
- JSON result artifacts containing decision trees and raw evidence
- a CI/CD release-readiness reference profile
- an incident-response reference profile for cause attribution and recovery
  choice

The reference profiles are advisory examples. They do not define a generally
safe deployment or incident policy.
