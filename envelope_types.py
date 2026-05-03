"""Shared type definitions for envelope and direction metadata."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Tuple


class Facing(Enum):
    """Directional facing for envelope pixels."""
    NORTH = (0, -1)
    SOUTH = (0, 1)
    EAST = (1, 0)
    WEST = (-1, 0)

    @property
    def vec(self) -> Tuple[int, int]:
        return self.value


class Shape(Enum):
    """Shape type for envelope pixels."""
    STRAIGHT = "STRAIGHT"
    INNER_LEFT = "INNER_LEFT"
    INNER_RIGHT = "INNER_RIGHT"
    OUTER_LEFT = "OUTER_LEFT"
    OUTER_RIGHT = "OUTER_RIGHT"


@dataclass(frozen=True)
class EnvelopeInfo:
    """Direction and shape metadata for an envelope pixel."""
    facing: Facing
    shape: Shape
