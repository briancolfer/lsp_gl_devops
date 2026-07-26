from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .artifacts import cicd_result_document, incident_result_document, result_json
from .config import Policy, PolicyError, load_evaluation_input_file, load_policy_file
from .profiles.cicd import CICD_POLICY, CICDEvaluator
from .profiles.incident import INCIDENT_POLICY, IncidentEvaluator


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lsp-gl",
        description=(
            "Evaluate CI/CD or incident-response observations from TOML "
            "and emit a JSON result artifact."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    cicd = subparsers.add_parser(
        "cicd",
        help="evaluate release readiness",
        description="Evaluate CI/CD release readiness from an input TOML document.",
    )
    cicd.add_argument(
        "--evaluation",
        required=True,
        help="Path to an evaluation input TOML file.",
    )
    cicd.add_argument(
        "--policy",
        help="Optional policy TOML path. Defaults to packaged cicd policy.",
    )
    cicd.add_argument("--deploy-threshold", type=float, help="Override deploy threshold.")
    cicd.add_argument("--review-threshold", type=float, help="Override review threshold.")
    cicd.add_argument("--output", help="Optional JSON output file path.")

    incident = subparsers.add_parser(
        "incident",
        help="evaluate incident cause and recovery",
        description="Evaluate incident cause and recovery alternatives from input TOML.",
    )
    incident.add_argument(
        "--evaluation",
        required=True,
        help="Path to an evaluation input TOML file.",
    )
    incident.add_argument(
        "--policy",
        help="Optional policy TOML path. Defaults to packaged incident policy.",
    )
    incident.add_argument("--minimum-score", type=float, help="Override minimum score.")
    incident.add_argument("--minimum-margin", type=float, help="Override minimum margin.")
    incident.add_argument("--output", help="Optional JSON output file path.")

    return parser


def _emit(document: dict[str, object], output: str | None) -> None:
    serialized = result_json(document)
    if output:
        Path(output).write_text(serialized, encoding="utf-8")
        return
    sys.stdout.write(serialized)


def _policy(path: str | None, default: Policy) -> Policy:
    return load_policy_file(path) if path else default


def _run_cicd(args: argparse.Namespace) -> None:
    policy = _policy(args.policy, CICD_POLICY)
    evaluation_input = load_evaluation_input_file(args.evaluation, policy=policy)
    decision = CICDEvaluator(
        policy=policy,
        deploy_threshold=args.deploy_threshold,
        review_threshold=args.review_threshold,
    ).evaluate(evaluation_input.observations)
    _emit(cicd_result_document(policy, decision), args.output)


def _run_incident(args: argparse.Namespace) -> None:
    policy = _policy(args.policy, INCIDENT_POLICY)
    evaluation_input = load_evaluation_input_file(args.evaluation, policy=policy)
    decision = IncidentEvaluator(
        policy=policy,
        minimum_score=args.minimum_score,
        minimum_margin=args.minimum_margin,
    ).evaluate(evaluation_input.observations)
    _emit(incident_result_document(policy, decision), args.output)


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    commands = {
        "cicd": _run_cicd,
        "incident": _run_incident,
    }

    try:
        commands[args.command](args)
        return 0
    except (PolicyError, OSError, ValueError) as error:
        parser.exit(2, f"lsp-gl: error: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
