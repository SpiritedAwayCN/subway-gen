from __future__ import annotations

import warnings
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Set, Tuple
from enum import Enum

from rail_orientation import PixelInfo, infer_pixel_infos

Point = Tuple[float, float]
Pixel = Tuple[int, int]


class Facing(Enum):
    NORTH = (0, -1)
    SOUTH = (0, 1)
    EAST = (1, 0)
    WEST = (-1, 0)

    @property
    def vec(self) -> Tuple[int, int]:
        return self.value


class Shape(Enum):
    STRAIGHT = "STRAIGHT"
    INNER_LEFT = "INNER_LEFT"
    INNER_RIGHT = "INNER_RIGHT"
    OUTER_LEFT = "OUTER_LEFT"
    OUTER_RIGHT = "OUTER_RIGHT"


@dataclass(frozen=True)
class EnvelopeInfo:
    facing: Facing
    shape: Shape


@dataclass(frozen=True)
class CurvePoint:
    anchor: Point
    control_in: Point
    control_out: Point


class BezierCurveGenerator:
    """Generate 1-pixel-wide Bezier curves and export them as a matrix."""

    def __init__(self) -> None:
        self.curves: List[List[CurvePoint]] = []
        self.pixels: Set[Pixel] = set()
        self.envelopes: Dict[Tuple[int, int], Set[Pixel]] = {}
        # Per-pixel metadata for envelope layers: key = (curve_idx, distance)
        # value = mapping Pixel -> EnvelopeInfo
        self.envelope_infos: Dict[Tuple[int, int], Dict[Pixel, "EnvelopeInfo"]] = {}

    def add_curve(self, points: Sequence[Dict[str, Point]], points_per_segment: int = 1000) -> None:
        """Add one curve defined by multiple anchor points."""
        curve = [self._normalize_point(point) for point in points]
        if len(curve) < 2:
            raise ValueError("A curve needs at least two points.")

        self.curves.append(curve)
        self.pixels.update(self._rasterize_curve(curve, points_per_segment))

    def export_matrix(self) -> List[List[int]]:
        """Export curves and envelopes as a matrix with conflict resolution.
        
        Returns a matrix where:
        - 0 = background
        - 1 = original curve pixel
        - 2+ = envelope pixel (each curve/distance layer gets a unique value)
        
        Conflict resolution: original curves > envelopes; among envelopes, smallest ID wins.
        """
        all_pixels = set(self.pixels)
        for envelope_pixels in self.envelopes.values():
            all_pixels.update(envelope_pixels)

        if not all_pixels:
            return []

        min_x = min(x for x, _ in all_pixels)
        max_x = max(x for x, _ in all_pixels)
        min_y = min(y for _, y in all_pixels)
        max_y = max(y for _, y in all_pixels)

        width = max_x - min_x + 1
        height = max_y - min_y + 1
        matrix = [[0 for _ in range(width)] for _ in range(height)]

        # Place envelope pixels first (lower priority)
        envelope_conflicts: Dict[Pixel, Set[Tuple[int, int]]] = {}
        envelope_layer_ids = {layer_key: index + 2 for index, layer_key in enumerate(sorted(self.envelopes))}

        for layer_key in sorted(self.envelopes):
            envelope_id = envelope_layer_ids[layer_key]
            envelope_pixels = self.envelopes[layer_key]
            for x, y in envelope_pixels:
                mx, my = x - min_x, y - min_y
                if matrix[my][mx] == 0:
                    matrix[my][mx] = envelope_id
                elif matrix[my][mx] >= 2:
                    if (x, y) not in envelope_conflicts:
                        envelope_conflicts[(x, y)] = set()
                    envelope_conflicts[(x, y)].add(layer_key)
                    existing_layer_index = matrix[my][mx] - 2
                    existing_layer_key = sorted(self.envelopes)[existing_layer_index]
                    envelope_conflicts[(x, y)].add(existing_layer_key)

        # Place original curve pixels (highest priority)
        for x, y in self.pixels:
            mx, my = x - min_x, y - min_y
            if matrix[my][mx] != 1:
                if matrix[my][mx] >= 2:
                    warnings.warn(f"Envelope pixel at {(x, y)} overridden by original curve.")
                matrix[my][mx] = 1

        if envelope_conflicts:
            for (x, y), conflicting_ids in envelope_conflicts.items():
                if len(conflicting_ids) > 1:
                    warnings.warn(
                        f"Multiple envelopes conflict at {(x, y)}: {sorted(conflicting_ids)}. "
                        f"Using envelope {min(conflicting_ids)}."
                    )

        return matrix

    def export_pixel_infos(self) -> List[PixelInfo]:
        """Export final pixels with inferred rail orientation codes."""
        return infer_pixel_infos(self.pixels)

    def _normalize_point(self, point: Dict[str, Point]) -> CurvePoint:
        anchor = tuple(point["anchor"])
        control_in = tuple(point.get("control_in", anchor))
        control_out = tuple(point.get("control_out", anchor))
        return CurvePoint(anchor=anchor, control_in=control_in, control_out=control_out)

    def _cubic_bezier(
        self,
        p0: Point,
        p1: Point,
        p2: Point,
        p3: Point,
        t: float,
    ) -> Point:
        one_minus_t = 1.0 - t
        x = (
            one_minus_t**3 * p0[0]
            + 3 * one_minus_t**2 * t * p1[0]
            + 3 * one_minus_t * t**2 * p2[0]
            + t**3 * p3[0]
        )
        y = (
            one_minus_t**3 * p0[1]
            + 3 * one_minus_t**2 * t * p1[1]
            + 3 * one_minus_t * t**2 * p2[1]
            + t**3 * p3[1]
        )
        return x, y

    def _rasterize_curve(self, curve: Sequence[CurvePoint], points_per_segment: int) -> Set[Pixel]:
        pixels: List[Pixel] = []

        for index in range(len(curve) - 1):
            start = curve[index]
            end = curve[index + 1]
            segment_pixels = self._sample_segment(start, end, points_per_segment)
            if pixels and segment_pixels and pixels[-1] == segment_pixels[0]:
                segment_pixels = segment_pixels[1:]
            pixels.extend(segment_pixels)

        return self._bridge_diagonal_pixels(pixels)

    def _sample_segment(self, start: CurvePoint, end: CurvePoint, points_per_segment: int) -> List[Pixel]:
        sampled: List[Pixel] = []
        previous_pixel: Optional[Pixel] = None

        for step in range(points_per_segment):
            t = step / (points_per_segment - 1)
            x, y = self._cubic_bezier(start.anchor, start.control_out, end.control_in, end.anchor, t)
            pixel = (round(x), round(y))
            if pixel != previous_pixel:
                sampled.append(pixel)
                previous_pixel = pixel

        return sampled

    def _bridge_diagonal_pixels(self, pixels: Sequence[Pixel]) -> Set[Pixel]:
        bridged: Set[Pixel] = set(pixels)

        for current, next_pixel in zip(pixels, pixels[1:]):
            dx = next_pixel[0] - current[0]
            dy = next_pixel[1] - current[1]

            if abs(dx) == 1 and abs(dy) == 1:
                if dx * dy > 0:
                    bridge = (max(current[0], next_pixel[0]), min(current[1], next_pixel[1]))
                    bridged.add(bridge)
                else:
                    bridge = (max(current[0], next_pixel[0]), max(current[1], next_pixel[1]))
                    bridged.add(bridge)

        return bridged

    def add_envelope(self, distance: int = 1) -> None:
        """Add envelope pixels around each curve for railroad sleeper placement.

        For each curve, adds pixels adjacent in the perpendicular direction.
        These pixels represent positions where railroad sleepers can be placed.
            Envelope pixels are stored separately by (curve index, distance) and
            accumulated across calls, so calling this method with distance=2 after
            distance=1 will add the outer envelope without removing the inner one.

        Parameters:
            distance: Manhattan distance for envelope (currently 1 and 2 are supported).
        """
        if distance not in (1, 2):
            raise NotImplementedError("Only distance=1 and distance=2 are currently supported")

        for curve_idx, curve_points in enumerate(self.curves):
            curve_pixels_set = self._rasterize_curve(curve_points, points_per_segment=1000)
            pixels_list = [(info.x, info.y) for info in infer_pixel_infos(curve_pixels_set)]
            envelope_pixels = self._compute_envelope_for_sequence(pixels_list, distance)
            envelope_pixels = self._finalize_envelope_layer(
                curve_idx=curve_idx,
                distance=distance,
                candidates=envelope_pixels,
                curve_pixels=curve_pixels_set,
            )
            self.envelopes.setdefault((curve_idx, distance), set()).update(envelope_pixels)
        # After generating all first-distance envelopes, compute per-pixel metadata
        if distance == 1:
            self._compute_envelope1_infos()

    def _finalize_envelope_layer(
        self,
        curve_idx: int,
        distance: int,
        candidates: Set[Pixel],
        curve_pixels: Set[Pixel],
    ) -> Set[Pixel]:
        """Remove forbidden overlaps and reconnect any broken envelope fragments."""
        forbidden: Set[Pixel] = set(curve_pixels)
        for previous_distance in range(1, distance):
            forbidden.update(self.envelopes.get((curve_idx, previous_distance), set()))

        envelope = set(candidates) - forbidden
        if not envelope:
            return envelope

        return self._connect_components(envelope, forbidden)

    def _connect_components(self, pixels: Set[Pixel], blocked: Set[Pixel]) -> Set[Pixel]:
        """Connect disconnected pixel components using shortest 4-neighbor paths."""
        connected = set(pixels)
        if not connected:
            return connected

        for padding in (8, 16, 24):
            while True:
                components = self._split_components(connected)
                if len(components) <= 1:
                    return connected

                source = components[0]
                target = set().union(*components[1:])
                bounds = self._search_bounds(connected | blocked, padding)
                path = self._find_shortest_path(source, target, blocked, bounds)
                if path is None:
                    break
                connected.update(path)

        warnings.warn("Unable to fully reconnect an envelope layer without crossing blocked pixels.")
        return connected

    def _split_components(self, pixels: Set[Pixel]) -> List[Set[Pixel]]:
        """Split a pixel set into 4-connected components."""
        remaining = set(pixels)
        components: List[Set[Pixel]] = []

        while remaining:
            start = remaining.pop()
            component = {start}
            stack = [start]

            while stack:
                x, y = stack.pop()
                for neighbor in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        component.add(neighbor)
                        stack.append(neighbor)

            components.append(component)

        return components

    def _search_bounds(self, pixels: Set[Pixel], padding: int) -> Tuple[int, int, int, int]:
        """Compute a bounded search window for path finding."""
        xs = [x for x, _ in pixels]
        ys = [y for _, y in pixels]
        min_x = min(xs) - padding
        max_x = max(xs) + padding
        min_y = min(ys) - padding
        max_y = max(ys) + padding
        return min_x, max_x, min_y, max_y

    def _find_shortest_path(
        self,
        source: Set[Pixel],
        target: Set[Pixel],
        blocked: Set[Pixel],
        bounds: Tuple[int, int, int, int],
    ) -> Optional[List[Pixel]]:
        """Find a shortest 4-neighbor path from any source pixel to any target pixel."""
        min_x, max_x, min_y, max_y = bounds
        queue: deque[Pixel] = deque(source)
        previous: Dict[Pixel, Optional[Pixel]] = {pixel: None for pixel in source}

        while queue:
            x, y = queue.popleft()
            current = (x, y)
            if current in target:
                path: List[Pixel] = []
                while current is not None:
                    path.append(current)
                    current = previous[current]
                path.reverse()
                return path

            for neighbor in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if neighbor in previous or neighbor in blocked:
                    continue
                nx, ny = neighbor
                if nx < min_x or nx > max_x or ny < min_y or ny > max_y:
                    continue
                previous[neighbor] = current
                queue.append(neighbor)

        return None

    def _compute_envelope_for_sequence(self, pixels: List[Pixel], distance: int) -> Set[Pixel]:
        """Compute envelope pixels for an ordered pixel sequence.
        
        Handles corner pixels specially by computing envelope pixels for both
        incoming and outgoing directions to ensure continuity.
        """
        envelope: Set[Pixel] = set()

        for i, pixel in enumerate(pixels):
            prev_pixel = pixels[i - 1] if i > 0 else None
            next_pixel = pixels[i + 1] if i + 1 < len(pixels) else None

            # For corner pixels, compute envelope based on both incoming and outgoing directions
            if prev_pixel is not None and next_pixel is not None:
                # Check if this is a corner (direction changes significantly)
                dx_in = pixel[0] - prev_pixel[0]
                dy_in = pixel[1] - prev_pixel[1]
                dx_out = next_pixel[0] - pixel[0]
                dy_out = next_pixel[1] - pixel[1]

                # Normalize
                dx_in_norm = 1 if dx_in > 0 else (-1 if dx_in < 0 else 0)
                dy_in_norm = 1 if dy_in > 0 else (-1 if dy_in < 0 else 0)
                dx_out_norm = 1 if dx_out > 0 else (-1 if dx_out < 0 else 0)
                dy_out_norm = 1 if dy_out > 0 else (-1 if dy_out < 0 else 0)

                # If direction changes (corner detected), compute envelope for both directions
                if (dx_in_norm, dy_in_norm) != (dx_out_norm, dy_out_norm):
                    x, y = pixel
                    # Incoming direction envelope
                    perp_left_x_in, perp_left_y_in = -dy_in_norm * distance, dx_in_norm * distance
                    perp_right_x_in, perp_right_y_in = dy_in_norm * distance, -dx_in_norm * distance
                    left_in = (x + perp_left_x_in, y + perp_left_y_in)
                    right_in = (x + perp_right_x_in, y + perp_right_y_in)
                    envelope.add(left_in)
                    envelope.add(right_in)

                    # Outgoing direction envelope
                    perp_left_x_out, perp_left_y_out = -dy_out_norm * distance, dx_out_norm * distance
                    perp_right_x_out, perp_right_y_out = dy_out_norm * distance, -dx_out_norm * distance
                    left_out = (x + perp_left_x_out, y + perp_left_y_out)
                    right_out = (x + perp_right_x_out, y + perp_right_y_out)
                    envelope.add(left_out)
                    envelope.add(right_out)

                    # Add corner bridging segments to keep the envelope connected.
                    # For distance=2 this fills the extra gap that would otherwise appear.
                    right_bridge = (x + perp_right_x_out, y + perp_right_y_in)
                    left_bridge = (x + perp_left_x_out, y + perp_left_y_in)

                    self._add_axis_aligned_segment(envelope, right_in, right_bridge)
                    self._add_axis_aligned_segment(envelope, right_bridge, right_out)
                    self._add_axis_aligned_segment(envelope, left_in, left_bridge)
                    self._add_axis_aligned_segment(envelope, left_bridge, left_out)
                else:
                    # Regular pixel on straight section
                    left, right = self._get_perpendicular_neighbors(pixel, prev_pixel, next_pixel, distance)
                    if left is not None:
                        envelope.add(left)
                    if right is not None:
                        envelope.add(right)
            else:
                # Endpoint or single pixel
                left, right = self._get_perpendicular_neighbors(pixel, prev_pixel, next_pixel, distance)
                if left is not None:
                    envelope.add(left)
                if right is not None:
                    envelope.add(right)

        return envelope

    def _get_perpendicular_neighbors(
        self, pixel: Pixel, prev_pixel: Optional[Pixel], next_pixel: Optional[Pixel], distance: int
    ) -> Tuple[Optional[Pixel], Optional[Pixel]]:
        """Get perpendicular neighbors (left and right) to the flow direction."""
        x, y = pixel

        if prev_pixel is not None and next_pixel is not None:
            dx = next_pixel[0] - prev_pixel[0]
            dy = next_pixel[1] - prev_pixel[1]
        elif prev_pixel is not None:
            dx = pixel[0] - prev_pixel[0]
            dy = pixel[1] - prev_pixel[1]
        elif next_pixel is not None:
            dx = next_pixel[0] - pixel[0]
            dy = next_pixel[1] - pixel[1]
        else:
            return (x - distance, y), (x + distance, y)

        if dx != 0:
            dx = 1 if dx > 0 else -1
        if dy != 0:
            dy = 1 if dy > 0 else -1

        perp_left_x, perp_left_y = -dy * distance, dx * distance
        perp_right_x, perp_right_y = dy * distance, -dx * distance

        left = (x + perp_left_x, y + perp_left_y)
        right = (x + perp_right_x, y + perp_right_y)

        return left, right

    def _add_axis_aligned_segment(self, envelope: Set[Pixel], start: Pixel, end: Pixel) -> None:
        """Add every pixel on a horizontal or vertical segment, inclusive."""
        if start == end:
            envelope.add(start)
            return

        x0, y0 = start
        x1, y1 = end

        if x0 == x1:
            step = 1 if y1 > y0 else -1
            for y in range(y0, y1 + step, step):
                envelope.add((x0, y))
            return

        if y0 == y1:
            step = 1 if x1 > x0 else -1
            for x in range(x0, x1 + step, step):
                envelope.add((x, y0))
            return

        bridge = (x1, y0)
        self._add_axis_aligned_segment(envelope, start, bridge)
        self._add_axis_aligned_segment(envelope, bridge, end)

    def _compute_envelope1_infos(self) -> None:
        """Compute `EnvelopeInfo` for every pixel in each (curve_idx, distance=1) envelope.

        Implements unified logic for all facings by rotating/normalizing decisions
        around chosen facing. Propagates facing preferences along connected components.
        """
        from collections import deque

        def delta_to_facing(dx: int, dy: int) -> Optional[Facing]:
            for f in Facing:
                if f.vec == (dx, dy):
                    return f
            return None

        # 4-neighbor and 8-neighbor offsets
        neigh4 = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        neigh8 = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]

        for (curve_idx, dist), envelope_pixels in list(self.envelopes.items()):
            if dist != 1:
                continue

            # Recompute the source curve pixels for this curve_idx
            curve_points = self.curves[curve_idx]
            curve_pixels_set = self._rasterize_curve(curve_points, points_per_segment=1000)

            infos: Dict[Pixel, EnvelopeInfo] = {}

            # Work per-connected-component to allow propagation of preferred facing
            components = self._split_components(envelope_pixels)

            # deterministic facing preference order
            face_priority = [Facing.EAST, Facing.SOUTH, Facing.WEST, Facing.NORTH]

            for comp in components:
                # BFS traversal
                start = sorted(comp)[0]
                queue = deque([start])
                visited = {start}
                prev_facing_map: Dict[Pixel, Facing] = {}

                while queue:
                    p = queue.popleft()
                    x, y = p

                    # Count 4-neighbor original-curve pixels
                    curve_neighbors4: List[Tuple[int, int]] = []
                    for dx, dy in neigh4:
                        nb = (x + dx, y + dy)
                        if nb in curve_pixels_set:
                            curve_neighbors4.append(nb)

                    if len(curve_neighbors4) == 1:
                        cx, cy = curve_neighbors4[0]
                        fdx, fdy = cx - x, cy - y
                        facing = delta_to_facing((1 if fdx > 0 else (-1 if fdx < 0 else 0)), (1 if fdy > 0 else (-1 if fdy < 0 else 0)))
                        shape = Shape.STRAIGHT
                        if facing is None:
                            facing = face_priority[0]

                        infos[p] = EnvelopeInfo(facing=facing, shape=shape)
                    elif len(curve_neighbors4) == 0:
                        # Expect exactly one diagonal neighbor in 8-neighbors
                        diag = None
                        for dx, dy in neigh8:
                            if abs(dx) == 1 and abs(dy) == 1:
                                nb = (x + dx, y + dy)
                                if nb in curve_pixels_set:
                                    diag = nb
                                    break

                        if diag is None:
                            # Fallback: pick deterministic straight facing
                            facing = face_priority[0]
                            shape = Shape.OUTER_RIGHT
                            infos[p] = EnvelopeInfo(facing=facing, shape=shape)
                        else:
                            cx, cy = diag
                            # possible facings are cardinal directions that are adjacent to diag
                            options: List[Facing] = []
                            # if diag.x == x+1 -> EAST candidate, if diag.y == y+1 -> SOUTH candidate, etc.
                            if cx == x + 1:
                                options.append(Facing.EAST)
                            if cx == x - 1:
                                options.append(Facing.WEST)
                            if cy == y + 1:
                                options.append(Facing.SOUTH)
                            if cy == y - 1:
                                options.append(Facing.NORTH)

                            # prefer propagated facing from neighbor if available
                            pref = None
                            # try to get a previous facing from any already-assigned 4-neighbor envelope pixel
                            for dx, dy in neigh4:
                                nb = (x + dx, y + dy)
                                if nb in infos:
                                    pref = infos[nb].facing
                                    break

                            if pref in options:
                                facing = pref
                            else:
                                # else deterministic choice by priority
                                facing = next((f for f in face_priority if f in options), face_priority[0])

                            # decide left/right relative to chosen facing
                            r = (cx - x, cy - y)
                            fdx, fdy = facing.vec
                            left_perp = (-fdy, fdx)
                            right_perp = (fdy, -fdx)
                            dot_left = left_perp[0] * r[0] + left_perp[1] * r[1]
                            dot_right = right_perp[0] * r[0] + right_perp[1] * r[1]
                            side = "LEFT" if dot_left > dot_right else "RIGHT"
                            shape = Shape.OUTER_LEFT if side == "LEFT" else Shape.OUTER_RIGHT
                            infos[p] = EnvelopeInfo(facing=facing, shape=shape)
                    else:
                        # Two 4-neighbor curve pixels: find diagonal among 8-neighbors that is adjacent to both
                        diag = None
                        for dx, dy in neigh8:
                            if abs(dx) == 1 and abs(dy) == 1:
                                nb = (x + dx, y + dy)
                                if nb in curve_pixels_set:
                                    # ensure nb is adjacent (4-neighbor) to both curve_neighbors4 members
                                    adj_count = 0
                                    for cnb in curve_neighbors4:
                                        if abs(cnb[0] - nb[0]) + abs(cnb[1] - nb[1]) == 1:
                                            adj_count += 1
                                    if adj_count == 2:
                                        diag = nb
                                        break

                        if diag is None:
                            # fallback to straight
                            # pick facing toward first neighbor
                            cx, cy = curve_neighbors4[0]
                            fdx, fdy = cx - x, cy - y
                            facing = delta_to_facing((1 if fdx > 0 else (-1 if fdx < 0 else 0)), (1 if fdy > 0 else (-1 if fdy < 0 else 0)))
                            if facing is None:
                                facing = face_priority[0]
                            infos[p] = EnvelopeInfo(facing=facing, shape=Shape.STRAIGHT)
                        else:
                            cx, cy = diag
                            options: List[Facing] = []
                            if cx == x + 1:
                                options.append(Facing.EAST)
                            if cx == x - 1:
                                options.append(Facing.WEST)
                            if cy == y + 1:
                                options.append(Facing.SOUTH)
                            if cy == y - 1:
                                options.append(Facing.NORTH)

                            pref = None
                            for dx, dy in neigh4:
                                nb = (x + dx, y + dy)
                                if nb in infos:
                                    pref = infos[nb].facing
                                    break

                            if pref in options:
                                facing = pref
                            else:
                                facing = next((f for f in face_priority if f in options), face_priority[0])

                            # decide left/right similar to the 0-case, but mark INNER_* instead
                            r = (cx - x, cy - y)
                            fdx, fdy = facing.vec
                            left_perp = (-fdy, fdx)
                            right_perp = (fdy, -fdx)
                            dot_left = left_perp[0] * r[0] + left_perp[1] * r[1]
                            dot_right = right_perp[0] * r[0] + right_perp[1] * r[1]
                            side = "LEFT" if dot_left > dot_right else "RIGHT"
                            shape = Shape.INNER_LEFT if side == "LEFT" else Shape.INNER_RIGHT
                            infos[p] = EnvelopeInfo(facing=facing, shape=shape)

                    # enqueue neighbors
                    for dx, dy in neigh4:
                        nb = (x + dx, y + dy)
                        if nb in comp and nb not in visited:
                            visited.add(nb)
                            queue.append(nb)

            self.envelope_infos[(curve_idx, 1)] = infos