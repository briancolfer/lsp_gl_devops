from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Sequence


class _OperatorKind(Enum):
    PURE_CONJUNCTION = "pure_conjunction"
    HARD_CONJUNCTION = "hard_conjunction"
    SOFT_CONJUNCTION = "soft_conjunction"
    NEUTRAL = "neutral"
    SOFT_DISJUNCTION = "soft_disjunction"
    HARD_DISJUNCTION = "hard_disjunction"
    PURE_DISJUNCTION = "pure_disjunction"


def _validated_inputs(
    values: Sequence[float], weights: Sequence[float]
) -> tuple[list[float], list[float]]:
    if not values:
        raise ValueError("at least one preference value is required")
    if len(values) != len(weights):
        raise ValueError("values and weights must have the same length")

    normalized_values = [float(value) for value in values]
    normalized_weights = [float(weight) for weight in weights]
    if any(
        not math.isfinite(value) or value < 0.0 or value > 1.0
        for value in normalized_values
    ):
        raise ValueError("preference values must be finite and between 0 and 1")
    if any(
        not math.isfinite(weight) or weight <= 0.0 for weight in normalized_weights
    ):
        raise ValueError("weights must be finite and greater than zero")

    weight_total = sum(normalized_weights)
    return normalized_values, [weight / weight_total for weight in normalized_weights]


def weighted_power_mean(
    values: Sequence[float],
    weights: Sequence[float],
    *,
    exponent: float,
) -> float:
    """Return a weighted power mean after normalizing positive weights."""

    normalized_values, normalized_weights = _validated_inputs(values, weights)
    if not math.isfinite(exponent):
        raise ValueError("exponent must be finite")
    if all(value == normalized_values[0] for value in normalized_values):
        return normalized_values[0]

    if exponent == 0.0:
        if any(value == 0.0 for value in normalized_values):
            return 0.0
        return math.exp(
            sum(
                weight * math.log(value)
                for value, weight in zip(normalized_values, normalized_weights)
            )
        )

    if exponent < 0.0 and any(value == 0.0 for value in normalized_values):
        return 0.0

    powered_sum = sum(
        weight * value**exponent
        for value, weight in zip(normalized_values, normalized_weights)
    )
    return powered_sum ** (1.0 / exponent)


def negate(value: float) -> float:
    """Return the standard graded complement ``1 - value``."""

    normalized_value = float(value)
    if (
        not math.isfinite(normalized_value)
        or normalized_value < 0.0
        or normalized_value > 1.0
    ):
        raise ValueError("preference value must be finite and between 0 and 1")
    return 1.0 - normalized_value


@dataclass(frozen=True)
class GradedOperator:
    """One of the seven basic graded conjunction/disjunction cases."""

    kind: _OperatorKind
    exponent: Optional[float] = None

    @classmethod
    def pure_conjunction(cls) -> GradedOperator:
        return cls(_OperatorKind.PURE_CONJUNCTION)

    @classmethod
    def hard_conjunction(cls, exponent: float = 0.0) -> GradedOperator:
        if exponent > 0.0:
            raise ValueError("hard-conjunction exponent must be at most zero")
        return cls(_OperatorKind.HARD_CONJUNCTION, exponent)

    @classmethod
    def soft_conjunction(cls, exponent: float) -> GradedOperator:
        if not 0.0 < exponent < 1.0:
            raise ValueError("soft-conjunction exponent must be between zero and one")
        return cls(_OperatorKind.SOFT_CONJUNCTION, exponent)

    @classmethod
    def neutral(cls) -> GradedOperator:
        return cls(_OperatorKind.NEUTRAL, 1.0)

    @classmethod
    def soft_disjunction(cls, exponent: float) -> GradedOperator:
        if exponent <= 1.0:
            raise ValueError("soft-disjunction exponent must be greater than one")
        return cls(_OperatorKind.SOFT_DISJUNCTION, exponent)

    @classmethod
    def hard_disjunction(cls, exponent: float = 0.0) -> GradedOperator:
        if exponent > 0.0:
            raise ValueError("hard-disjunction exponent must be at most zero")
        return cls(_OperatorKind.HARD_DISJUNCTION, exponent)

    @classmethod
    def pure_disjunction(cls) -> GradedOperator:
        return cls(_OperatorKind.PURE_DISJUNCTION)

    def score(
        self, values: Sequence[float], weights: Optional[Sequence[float]] = None
    ) -> float:
        actual_weights = list(weights) if weights is not None else [1.0] * len(values)
        normalized_values, normalized_weights = _validated_inputs(
            values, actual_weights
        )

        if self.kind is _OperatorKind.PURE_CONJUNCTION:
            return min(normalized_values)
        if self.kind is _OperatorKind.PURE_DISJUNCTION:
            return max(normalized_values)
        if self.kind is _OperatorKind.HARD_DISJUNCTION:
            complements = [negate(value) for value in normalized_values]
            return negate(
                weighted_power_mean(
                    complements,
                    normalized_weights,
                    exponent=self.exponent or 0.0,
                )
            )
        return weighted_power_mean(
            normalized_values,
            normalized_weights,
            exponent=self.exponent if self.exponent is not None else 1.0,
        )
