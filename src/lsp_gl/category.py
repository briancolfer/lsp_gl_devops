from dataclasses import dataclass, field
from typing import Mapping


@dataclass(frozen=True)
class LinearCategoryScale:
    minimum: int = 1
    maximum: int = 7

    def to_preference(self, category: int) -> float:
        if isinstance(category, bool) or not isinstance(category, int):
            raise ValueError("category must be an integer")
        if not self.minimum <= category <= self.maximum:
            raise ValueError(
                f"category must be between {self.minimum} and {self.maximum}"
            )
        return (category - self.minimum) / (self.maximum - self.minimum)


@dataclass(frozen=True)
class FactorObservation:
    category: int
    raw_metrics: Mapping[str, object] = field(default_factory=dict)
