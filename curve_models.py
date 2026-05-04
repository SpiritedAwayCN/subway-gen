"""Data models for curve, rail, and envelope representations."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List, Tuple

from constants import RAIL_CORNER_LENGTH
from envelope_types import EnvelopeInfo, Facing, Shape
from rail_orientation import RailDirection

Pixel = Tuple[int, int]


class Line(ABC):
    """Abstract base class for an ordered sequence of pixels."""

    def __init__(self) -> None:
        self.pixels: List[Pixel] = []

    @abstractmethod
    def add_pixel(self, pixel: Pixel) -> None:
        """Add a pixel to this line."""
        pass

    def get_pixels(self) -> List[Pixel]:
        """Return the ordered pixel list."""
        return self.pixels

    def get_length(self) -> float:
        """Return the geometric length of this ordered pixel line."""
        if not self.pixels:
            return 0.0

        total_length = 0.0
        for index in range(len(self.pixels)):
            total_length += self.get_pixel_length(index)
        return total_length

    def get_pixel_length(self, index: int) -> float:
        """Return the contribution length of a single pixel in the ordered line."""
        if self._is_corner_pixel(index):
            return RAIL_CORNER_LENGTH
        return 1.0

    def _is_corner_pixel(self, index: int) -> bool:
        if index <= 0 or index >= len(self.pixels) - 1:
            return False

        previous_pixel = self.pixels[index - 1]
        current_pixel = self.pixels[index]
        next_pixel = self.pixels[index + 1]

        incoming_delta = (current_pixel[0] - previous_pixel[0], current_pixel[1] - previous_pixel[1])
        outgoing_delta = (next_pixel[0] - current_pixel[0], next_pixel[1] - current_pixel[1])
        return incoming_delta != outgoing_delta


class Rail(Line):
    """Represents the original Bézier curve (rail track)."""

    def __init__(self) -> None:
        super().__init__()
        # Direction metadata for rail pixels (inferred from adjacency)
        self.pixel_infos: Dict[Pixel, 'RailPixelInfo'] = {}

    def add_pixel(self, pixel: Pixel) -> None:
        """Add a rail pixel."""
        self.pixels.append(pixel)

    def set_pixel_info(self, pixel: Pixel, info: RailPixelInfo) -> None:
        """Attach direction info to a rail pixel."""
        self.pixel_infos[pixel] = info


class Envelope1(Line):
    """Represents a first-distance envelope around the rail."""

    def __init__(self, envelope_type: str) -> None:
        """
        Initialize a first-distance envelope.

        Args:
            envelope_type: 'inner' or 'outer' to indicate which side of the rail.
        """
        super().__init__()
        self.envelope_type = envelope_type
        # Facing and shape metadata for each envelope pixel
        self.envelope_infos: Dict[Pixel, EnvelopeInfo] = {}

    def add_pixel(self, pixel: Pixel) -> None:
        """Add an envelope pixel."""
        self.pixels.append(pixel)

    def set_envelope_info(self, pixel: Pixel, info: EnvelopeInfo) -> None:
        """Attach facing/shape info to an envelope pixel."""
        self.envelope_infos[pixel] = info


class Envelope2(Line):
    """Represents a second-distance envelope around the rail."""

    def __init__(self, envelope_type: str) -> None:
        """
        Initialize a second-distance envelope.

        Args:
            envelope_type: 'inner' or 'outer' to indicate which side of the rail.
        """
        super().__init__()
        self.envelope_type = envelope_type
        self.envelope_infos: Dict[Pixel, Envelope2FenceInfo] = {}

    def add_pixel(self, pixel: Pixel) -> None:
        """Add an envelope pixel."""
        self.pixels.append(pixel)

    def set_envelope_info(self, pixel: Pixel, info: Envelope2FenceInfo) -> None:
        """Attach facing/shape info to an envelope pixel."""
        self.envelope_infos[pixel] = info


@dataclass
class RailPixelInfo:
    """Direction metadata for a rail pixel (from rail_orientation.py logic)."""
    x: int
    y: int
    direction: RailDirection  # RailDirection enum value


@dataclass(frozen=True)
class Envelope2FenceInfo:
    """Fence connection flags for an envelope2 pixel."""

    EAST: bool
    NORTH: bool
    SOUTH: bool
    WEST: bool


@dataclass
class Curve:
    """Aggregates all line objects for a single Bézier curve."""

    rail: Rail
    envelope1_inner: Envelope1
    envelope1_outer: Envelope1
    envelope2_inner: Envelope2
    envelope2_outer: Envelope2
    offset: float = 0.0
    length: float = 0.0

    def get_all_pixels_by_type(self) -> Dict[str, List[Pixel]]:
        """Return all pixels grouped by type."""
        return {
            "rail": self.rail.get_pixels(),
            "envelope1_inner": self.envelope1_inner.get_pixels(),
            "envelope1_outer": self.envelope1_outer.get_pixels(),
            "envelope2_inner": self.envelope2_inner.get_pixels(),
            "envelope2_outer": self.envelope2_outer.get_pixels(),
        }
