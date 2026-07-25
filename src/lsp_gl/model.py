from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Optional, Tuple, Union

from .category import FactorObservation, LinearCategoryScale, PreferenceScale
from .operators import GradedOperator


@dataclass(frozen=True)
class LeafCriterion:
    name: str


@dataclass(frozen=True)
class WeightedCriterion:
    criterion: Criterion
    weight: float = 1.0


@dataclass(frozen=True)
class AggregateCriterion:
    name: str
    operator: GradedOperator
    children: Tuple[WeightedCriterion, ...]


Criterion = Union[LeafCriterion, AggregateCriterion]


def weighted(criterion: Criterion, weight: float = 1.0) -> WeightedCriterion:
    return WeightedCriterion(criterion=criterion, weight=weight)


@dataclass(frozen=True)
class EvaluationResult:
    """One scored node in an evaluated preference tree."""

    name: str
    score: float
    children: Tuple[EvaluationResult, ...] = ()
    raw_metrics: Mapping[str, object] = field(default_factory=dict)

    def find(self, name: str) -> EvaluationResult:
        if self.name == name:
            return self
        for child in self.children:
            try:
                return child.find(name)
            except KeyError:
                continue
        raise KeyError(name)


class EvaluationModel:
    """Evaluates a hierarchical LSP criterion against factor observations."""

    def __init__(
        self,
        root: Criterion,
        *,
        scale: Optional[PreferenceScale] = None,
    ) -> None:
        self.root = root
        self.scale = scale or LinearCategoryScale()
        self._validate_unique_names()

    def _validate_unique_names(self) -> None:
        names = set()

        def visit(criterion: Criterion) -> None:
            if criterion.name in names:
                raise ValueError(f"duplicate criterion name: {criterion.name}")
            names.add(criterion.name)
            if isinstance(criterion, AggregateCriterion):
                for child in criterion.children:
                    visit(child.criterion)

        visit(self.root)

    def evaluate(
        self, observations: Mapping[str, FactorObservation]
    ) -> EvaluationResult:
        def evaluate_criterion(criterion: Criterion) -> EvaluationResult:
            if isinstance(criterion, LeafCriterion):
                try:
                    observation = observations[criterion.name]
                except KeyError:
                    raise KeyError(criterion.name) from None
                return EvaluationResult(
                    name=criterion.name,
                    score=self.scale.to_preference(observation.category),
                    raw_metrics=observation.raw_metrics,
                )

            child_results = tuple(
                evaluate_criterion(child.criterion) for child in criterion.children
            )
            return EvaluationResult(
                name=criterion.name,
                score=criterion.operator.score(
                    [child.score for child in child_results],
                    [child.weight for child in criterion.children],
                ),
                children=child_results,
            )

        return evaluate_criterion(self.root)
