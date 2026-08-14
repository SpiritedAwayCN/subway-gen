from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
import warnings
from typing import Dict, Iterable, List, Sequence, Set, Tuple

Pixel = Tuple[int, int]
Point = Tuple[float, float]


class RailDirection(IntEnum):
    SOUTH_NORTH = 0
    EAST_WEST = 1
    SOUTH_EAST = 2
    SOUTH_WEST = 3
    NORTH_WEST = 4
    NORTH_EAST = 5


@dataclass(frozen=True)
class PixelInfo:
    x: int
    y: int
    direction: RailDirection


def infer_pixel_infos(
    pixels: Iterable[Pixel],
    start_point: Point | None = None,
    end_point: Point | None = None,
) -> List[PixelInfo]:
    """Infer pixel infos from a sequence of pixels, with optional endpoint alignment.
    
    Args:
        pixels: Sequence of pixels to process.
        start_point: Expected starting point. If provided with end_point, output is aligned to this.
        end_point: Expected ending point. If provided with start_point, output is aligned to this.
    
    Returns:
        List of PixelInfo with inferred directions, optionally reversed if endpoints don't match.
    """
    pixel_set: Set[Pixel] = set(pixels)
    if not pixel_set:
        return []

    adjacency = _build_adjacency(pixel_set)
    ordered_pixels: List[Pixel] = []

    for component in _connected_components(pixel_set, adjacency):
        ordered_pixels.extend(_traverse_component(component, adjacency))
    
    # print(f"ordered_pixels[0]: {ordered_pixels[0]}, ordered_pixels[-1]: {ordered_pixels[-1]}")
    # print(f"Provided start_point: {start_point}, end_point: {end_point}")
    if start_point is not None and end_point is not None:
        if ordered_pixels[0] == end_point and ordered_pixels[-1] == start_point:
            # print("Reversing pixel order to align with provided endpoints.")
            ordered_pixels.reverse()
        else:
            pass
            # print("No reversal needed based on provided endpoints.")

    pixel_infos = _build_pixel_infos(ordered_pixels)
    return pixel_infos


def _build_pixel_infos(ordered_pixels: Sequence[Pixel]) -> List[PixelInfo]:
    pixel_infos: List[PixelInfo] = []

    for index, pixel in enumerate(ordered_pixels):
        previous_pixel = ordered_pixels[index - 1] if index > 0 else None
        next_pixel = ordered_pixels[index + 1] if index + 1 < len(ordered_pixels) else None
        direction = _infer_direction_from_path(pixel, previous_pixel, next_pixel)
        pixel_infos.append(PixelInfo(x=pixel[0], y=pixel[1], direction=direction))

    return pixel_infos


def _build_adjacency(pixel_set: Set[Pixel]) -> Dict[Pixel, List[Pixel]]:
    adjacency: Dict[Pixel, List[Pixel]] = {}

    for x, y in pixel_set:
        neighbors = [
            (x, y - 1),
            (x, y + 1),
            (x - 1, y),
            (x + 1, y),
        ]
        adjacency[(x, y)] = [neighbor for neighbor in neighbors if neighbor in pixel_set]

    return adjacency


def _connected_components(pixel_set: Set[Pixel], adjacency: Dict[Pixel, List[Pixel]]) -> List[List[Pixel]]:
    remaining = set(pixel_set)
    components: List[List[Pixel]] = []

    while remaining:
        start = min(remaining, key=_pixel_sort_key)
        stack = [start]
        component: List[Pixel] = []
        remaining.remove(start)

        while stack:
            current = stack.pop()
            component.append(current)
            for neighbor in adjacency[current]:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    stack.append(neighbor)

        components.append(sorted(component, key=_pixel_sort_key))

    return sorted(components, key=lambda component: _pixel_sort_key(component[0]))


def _traverse_component(component: Sequence[Pixel], adjacency: Dict[Pixel, List[Pixel]]) -> List[Pixel]:
    component_set = set(component)
    degrees = {pixel: len([neighbor for neighbor in adjacency[pixel] if neighbor in component_set]) for pixel in component}
    endpoints = [pixel for pixel, degree in degrees.items() if degree == 1]

    if len(component) == 1:
        warnings.warn("Encountered an isolated pixel while inferring rail orientation.")
        return [component[0]]

    if len(endpoints) == 2:
        start = min(endpoints, key=_pixel_sort_key)
    else:
        warnings.warn(
            "Pixel graph is not a simple path: expected exactly two endpoints, "
            f"got {len(endpoints)}. Falling back to deterministic traversal."
        )
        start = min(component, key=_pixel_sort_key)

    remaining = set(component)
    ordered: List[Pixel] = []
    current = start
    previous = None

    while remaining:
        if current in remaining:
            ordered.append(current)
            remaining.remove(current)

        candidates = [neighbor for neighbor in adjacency[current] if neighbor in remaining and neighbor != previous]

        if not candidates:
            if remaining:
                warnings.warn(
                    "Pixel graph traversal stopped before visiting all pixels; "
                    "continuing from the next unvisited pixel."
                )
                current = min(remaining, key=_pixel_sort_key)
                previous = None
                continue
            break

        if len(candidates) > 1:
            warnings.warn(
                f"Pixel graph branches at {current}; choosing a deterministic continuation."
            )

        next_pixel = min(candidates, key=_pixel_sort_key)
        previous, current = current, next_pixel

    return ordered


def _infer_direction_from_path(
    pixel: Pixel,
    previous_pixel: Pixel | None,
    next_pixel: Pixel | None,
) -> RailDirection:
    connections: Set[Tuple[int, int]] = set()

    if previous_pixel is not None:
        connections.add(_direction_delta(pixel, previous_pixel))
    if next_pixel is not None:
        connections.add(_direction_delta(pixel, next_pixel))

    if not connections:
        warnings.warn(f"Unable to infer direction for isolated pixel {pixel}; defaulting to east-west.")
        return RailDirection.EAST_WEST

    if connections == {(-1, 0), (1, 0)}:
        return RailDirection.EAST_WEST
    if connections == {(0, -1), (0, 1)}:
        return RailDirection.SOUTH_NORTH
    if connections == {(0, 1), (1, 0)}:
        return RailDirection.SOUTH_EAST
    if connections == {(0, 1), (-1, 0)}:
        return RailDirection.SOUTH_WEST
    if connections == {(0, -1), (-1, 0)}:
        return RailDirection.NORTH_WEST
    if connections == {(0, -1), (1, 0)}:
        return RailDirection.NORTH_EAST

    if len(connections) == 1:
        delta = next(iter(connections))
        if delta in {(-1, 0), (1, 0)}:
            return RailDirection.EAST_WEST
        if delta in {(0, -1), (0, 1)}:
            return RailDirection.SOUTH_NORTH

    warnings.warn(f"Unexpected rail connections at {pixel}: {sorted(connections)}. Defaulting to east-west.")
    return RailDirection.EAST_WEST


def _direction_delta(origin: Pixel, target: Pixel) -> Tuple[int, int]:
    return target[0] - origin[0], target[1] - origin[1]


def _pixel_sort_key(pixel: Pixel) -> Tuple[int, int]:
    return pixel[1], pixel[0]