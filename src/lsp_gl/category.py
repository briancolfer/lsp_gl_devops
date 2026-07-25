from dataclasses import dataclass, field
from typing import Mapping, Protocol


class PreferenceScale(Protocol):
    """Maps a stakeholder category to a normalized preference."""

    def to_preference(self, category: int) -> float:
        ...


@dataclass(frozen=True)
class LinearCategoryScale:
    """Initial replaceable mapping from integer categories to ``[0, 1]``."""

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
    """A stakeholder rating plus the raw measurements that informed it."""

    category: int
    raw_metrics: Mapping[str, object] = field(default_factory=dict)
