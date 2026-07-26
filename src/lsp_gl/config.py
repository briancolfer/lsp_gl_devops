from __future__ import annotations

import math
import tomllib
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Mapping, Optional

from .category import FactorObservation, LinearCategoryScale, PreferenceScale
from .model import AggregateCriterion, EvaluationModel, LeafCriterion, weighted
from .operators import GradedOperator


class PolicyError(ValueError):
    """Raised when a policy or evaluation-input document is invalid."""


@dataclass(frozen=True)
class _CriterionSpec:
    identifier: str
    kind: str
    operator: Optional[GradedOperator] = None
    children: tuple[tuple[str, float], ...] = ()


@dataclass(frozen=True)
class Policy:
    schema_version: int
    profile_id: str
    profile_version: str
    status: str
    scale: PreferenceScale
    decision: Mapping[str, object]
    factor_names: tuple[str, ...]
    _criteria: Mapping[str, _CriterionSpec]

    def model(self, root: str) -> EvaluationModel:
        if root not in self._criteria:
            raise PolicyError(f"unknown decision root: {root}")

        def build(identifier: str):
            spec = self._criteria[identifier]
            if spec.kind == "factor":
                return LeafCriterion(identifier)
            return AggregateCriterion(
                name=identifier,
                operator=spec.operator,
                children=tuple(
                    weighted(build(child), weight) for child, weight in spec.children
                ),
            )

        return EvaluationModel(build(root), scale=self.scale)

    def factor_names_for(self, root: str) -> tuple[str, ...]:
        if root not in self._criteria:
            raise PolicyError(f"unknown decision root: {root}")
        names: list[str] = []

        def visit(identifier: str) -> None:
            spec = self._criteria[identifier]
            if spec.kind == "factor":
                if identifier not in names:
                    names.append(identifier)
                return
            for child, _ in spec.children:
                visit(child)

        visit(root)
        return tuple(names)


@dataclass(frozen=True)
class EvaluationInput:
    schema_version: int
    profile_id: str
    profile_version: str
    observations: Mapping[str, FactorObservation]


def _mapping(value: object, location: str) -> Mapping[str, object]:
    if not isinstance(value, dict):
        raise PolicyError(f"{location} must be a table")
    return value


def _exact_keys(
    table: Mapping[str, object],
    *,
    allowed: set[str],
    required: set[str],
    location: str,
) -> None:
    unknown = set(table) - allowed
    if unknown:
        raise PolicyError(f"unknown key in {location}: {sorted(unknown)[0]}")
    missing = required - set(table)
    if missing:
        raise PolicyError(f"missing key in {location}: {sorted(missing)[0]}")


def _text(value: object, location: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PolicyError(f"{location} must be a nonempty string")
    return value


def _integer(value: object, location: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise PolicyError(f"{location} must be an integer")
    return value


def _number(value: object, location: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PolicyError(f"{location} must be a number")
    result = float(value)
    if not math.isfinite(result):
        raise PolicyError(f"{location} must be finite")
    return result


def _unit_interval(value: object, location: str) -> float:
    result = _number(value, location)
    if not 0.0 <= result <= 1.0:
        raise PolicyError(f"{location} must be between zero and one")
    return result


def _operator(name: object, exponent: object = None) -> GradedOperator:
    operator_name = _text(name, "criterion operator")
    try:
        if operator_name == "pure_conjunction":
            if exponent is not None:
                raise PolicyError("pure conjunction does not accept an exponent")
            return GradedOperator.pure_conjunction()
        if operator_name == "hard_conjunction":
            return GradedOperator.hard_conjunction(
                0.0 if exponent is None else _number(exponent, "criterion exponent")
            )
        if operator_name == "soft_conjunction":
            if exponent is None:
                raise PolicyError("soft conjunction requires an exponent")
            return GradedOperator.soft_conjunction(
                _number(exponent, "criterion exponent")
            )
        if operator_name == "neutral":
            if exponent is not None:
                raise PolicyError("neutrality does not accept an exponent")
            return GradedOperator.neutral()
        if operator_name == "soft_disjunction":
            if exponent is None:
                raise PolicyError("soft disjunction requires an exponent")
            return GradedOperator.soft_disjunction(
                _number(exponent, "criterion exponent")
            )
        if operator_name == "hard_disjunction":
            return GradedOperator.hard_disjunction(
                0.0 if exponent is None else _number(exponent, "criterion exponent")
            )
        if operator_name == "pure_disjunction":
            if exponent is not None:
                raise PolicyError("pure disjunction does not accept an exponent")
            return GradedOperator.pure_disjunction()
    except ValueError as error:
        raise PolicyError(str(error)) from error
    raise PolicyError(f"unknown operator: {operator_name}")


def _parse_decision(table: Mapping[str, object]) -> tuple[dict[str, object], tuple[str, ...]]:
    kind = _text(table.get("kind"), "decision.kind")
    if kind == "score":
        _exact_keys(
            table,
            allowed={"kind", "root"},
            required={"kind", "root"},
            location="decision",
        )
        root = _text(table["root"], "decision.root")
        return {"kind": kind, "root": root}, (root,)
    if kind == "cicd":
        _exact_keys(
            table,
            allowed={
                "kind",
                "root",
                "deploy_threshold",
                "review_threshold",
            },
            required={
                "kind",
                "root",
                "deploy_threshold",
                "review_threshold",
            },
            location="decision",
        )
        deploy = _unit_interval(table["deploy_threshold"], "deploy_threshold")
        review = _unit_interval(table["review_threshold"], "review_threshold")
        if review > deploy:
            raise PolicyError("review_threshold must not exceed deploy_threshold")
        root = _text(table["root"], "decision.root")
        return {
            "kind": kind,
            "root": root,
            "deploy_threshold": deploy,
            "review_threshold": review,
        }, (root,)
    if kind == "incident":
        root_keys = (
            "application_root",
            "infrastructure_root",
            "rollback_root",
            "rollforward_root",
        )
        required = {"kind", "minimum_score", "minimum_margin", *root_keys}
        _exact_keys(
            table,
            allowed=required,
            required=required,
            location="decision",
        )
        roots = tuple(_text(table[key], f"decision.{key}") for key in root_keys)
        return {
            "kind": kind,
            **{key: value for key, value in zip(root_keys, roots)},
            "minimum_score": _unit_interval(
                table["minimum_score"], "minimum_score"
            ),
            "minimum_margin": _unit_interval(
                table["minimum_margin"], "minimum_margin"
            ),
        }, roots
    raise PolicyError(f"unknown decision kind: {kind}")


def load_policy_text(text: str, *, source: str = "<string>") -> Policy:
    try:
        document = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise PolicyError(f"invalid TOML in {source}: {error}") from error

    _exact_keys(
        document,
        allowed={
            "schema_version",
            "profile_id",
            "profile_version",
            "status",
            "scale",
            "decision",
            "criteria",
        },
        required={
            "schema_version",
            "profile_id",
            "profile_version",
            "status",
            "scale",
            "decision",
            "criteria",
        },
        location="policy",
    )
    schema_version = _integer(document["schema_version"], "schema_version")
    if schema_version != 1:
        raise PolicyError(f"unsupported schema_version: {schema_version}")
    profile_id = _text(document["profile_id"], "profile_id")
    profile_version = _text(document["profile_version"], "profile_version")
    status = _text(document["status"], "status")
    if status not in {"heuristic", "advisory", "approved", "retired"}:
        raise PolicyError(f"unknown policy status: {status}")

    scale_table = _mapping(document["scale"], "scale")
    _exact_keys(
        scale_table,
        allowed={"kind", "minimum_category", "maximum_category"},
        required={"kind", "minimum_category", "maximum_category"},
        location="scale",
    )
    if scale_table["kind"] != "linear":
        raise PolicyError(f"unknown scale kind: {scale_table['kind']}")
    minimum = _integer(scale_table["minimum_category"], "minimum_category")
    maximum = _integer(scale_table["maximum_category"], "maximum_category")
    if minimum >= maximum:
        raise PolicyError("scale minimum must be less than maximum")
    scale = LinearCategoryScale(minimum=minimum, maximum=maximum)

    decision, roots = _parse_decision(_mapping(document["decision"], "decision"))

    raw_criteria = document["criteria"]
    if not isinstance(raw_criteria, list) or not raw_criteria:
        raise PolicyError("criteria must be a nonempty array of tables")
    criteria: dict[str, _CriterionSpec] = {}
    criterion_order: list[str] = []
    for index, raw_criterion in enumerate(raw_criteria):
        table = _mapping(raw_criterion, f"criteria[{index}]")
        kind = _text(table.get("kind"), f"criteria[{index}].kind")
        identifier = _text(table.get("id"), f"criteria[{index}].id")
        if identifier in criteria:
            raise PolicyError(f"duplicate criterion id: {identifier}")
        if kind == "factor":
            _exact_keys(
                table,
                allowed={"id", "kind", "description"},
                required={"id", "kind", "description"},
                location=f"criterion {identifier}",
            )
            _text(table["description"], f"criterion {identifier}.description")
            spec = _CriterionSpec(identifier=identifier, kind=kind)
        elif kind == "aggregate":
            _exact_keys(
                table,
                allowed={
                    "id",
                    "kind",
                    "description",
                    "operator",
                    "exponent",
                    "children",
                },
                required={"id", "kind", "operator", "children"},
                location=f"criterion {identifier}",
            )
            if "description" in table:
                _text(table["description"], f"criterion {identifier}.description")
            raw_children = table["children"]
            if not isinstance(raw_children, list) or len(raw_children) < 2:
                raise PolicyError(
                    f"aggregate criterion {identifier} requires at least two children"
                )
            children: list[tuple[str, float]] = []
            for child_index, raw_child in enumerate(raw_children):
                child = _mapping(
                    raw_child, f"criterion {identifier}.children[{child_index}]"
                )
                _exact_keys(
                    child,
                    allowed={"ref", "weight"},
                    required={"ref", "weight"},
                    location=f"criterion {identifier} child",
                )
                reference = _text(child["ref"], "criterion child ref")
                weight = _number(child["weight"], "criterion child weight")
                if weight <= 0.0:
                    raise PolicyError("criterion child weight must be greater than zero")
                children.append((reference, weight))
            spec = _CriterionSpec(
                identifier=identifier,
                kind=kind,
                operator=_operator(table["operator"], table.get("exponent")),
                children=tuple(children),
            )
        else:
            raise PolicyError(f"unknown criterion kind: {kind}")
        criteria[identifier] = spec
        criterion_order.append(identifier)

    for root in roots:
        if root not in criteria:
            raise PolicyError(f"unknown decision root: {root}")
    for spec in criteria.values():
        for reference, _ in spec.children:
            if reference not in criteria:
                raise PolicyError(f"unknown criterion reference: {reference}")

    reachable: set[str] = set()
    active: list[str] = []

    def visit(identifier: str) -> None:
        if identifier in active:
            cycle = " -> ".join((*active, identifier))
            raise PolicyError(f"criterion cycle: {cycle}")
        if identifier in reachable:
            return
        active.append(identifier)
        for child, _ in criteria[identifier].children:
            visit(child)
        active.pop()
        reachable.add(identifier)

    for root in roots:
        visit(root)
    unused = set(criteria) - reachable
    if unused:
        raise PolicyError(f"unused criterion: {sorted(unused)[0]}")

    factor_names = tuple(
        identifier
        for identifier in criterion_order
        if criteria[identifier].kind == "factor"
    )
    return Policy(
        schema_version=schema_version,
        profile_id=profile_id,
        profile_version=profile_version,
        status=status,
        scale=scale,
        decision=decision,
        factor_names=factor_names,
        _criteria=criteria,
    )


def load_policy_file(path: Path | str) -> Policy:
    policy_path = Path(path)
    return load_policy_text(
        policy_path.read_text(encoding="utf-8"),
        source=str(policy_path),
    )


def load_packaged_policy(filename: str) -> Policy:
    resource = files("lsp_gl.policies").joinpath(filename)
    return load_policy_text(
        resource.read_text(encoding="utf-8"),
        source=f"lsp_gl.policies/{filename}",
    )


def load_evaluation_input_text(
    text: str,
    *,
    policy: Optional[Policy],
    source: str = "<string>",
) -> EvaluationInput:
    try:
        document = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise PolicyError(f"invalid TOML in {source}: {error}") from error
    _exact_keys(
        document,
        allowed={"schema_version", "profile_id", "profile_version", "factors"},
        required={"schema_version", "profile_id", "profile_version", "factors"},
        location="evaluation input",
    )
    schema_version = _integer(document["schema_version"], "schema_version")
    if schema_version != 1:
        raise PolicyError(f"unsupported schema_version: {schema_version}")
    profile_id = _text(document["profile_id"], "profile_id")
    profile_version = _text(document["profile_version"], "profile_version")
    if policy is not None:
        if profile_id != policy.profile_id:
            raise PolicyError(
                f"profile_id does not match policy: {profile_id} != {policy.profile_id}"
            )
        if profile_version != policy.profile_version:
            raise PolicyError(
                "profile_version does not match policy: "
                f"{profile_version} != {policy.profile_version}"
            )

    factors = _mapping(document["factors"], "factors")
    if policy is not None:
        unknown = set(factors) - set(policy.factor_names)
        if unknown:
            raise PolicyError(f"unknown factor: {sorted(unknown)[0]}")
        missing = set(policy.factor_names) - set(factors)
        if missing:
            raise PolicyError(f"missing factor: {sorted(missing)[0]}")
        scale = policy.scale
    else:
        scale = LinearCategoryScale()

    observations: dict[str, FactorObservation] = {}
    for name, raw_factor in factors.items():
        factor = _mapping(raw_factor, f"factor {name}")
        _exact_keys(
            factor,
            allowed={"category", "raw_metrics"},
            required={"category"},
            location=f"factor {name}",
        )
        category = _integer(factor["category"], f"factor {name} category")
        try:
            scale.to_preference(category)
        except ValueError as error:
            raise PolicyError(str(error)) from error
        raw_metrics = (
            _mapping(factor["raw_metrics"], f"factor {name}.raw_metrics")
            if "raw_metrics" in factor
            else {}
        )
        observations[name] = FactorObservation(
            category=category,
            raw_metrics=dict(raw_metrics),
        )
    return EvaluationInput(
        schema_version=schema_version,
        profile_id=profile_id,
        profile_version=profile_version,
        observations=observations,
    )


def load_evaluation_input_file(
    path: Path | str,
    *,
    policy: Optional[Policy],
) -> EvaluationInput:
    input_path = Path(path)
    return load_evaluation_input_text(
        input_path.read_text(encoding="utf-8"),
        policy=policy,
        source=str(input_path),
    )
