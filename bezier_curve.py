from __future__ import annotations

import warnings
from collections import deque
from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Sequence, Set, Tuple
from enum import Enum

from rail_orientation import PixelInfo, infer_pixel_infos
from envelope_types import EnvelopeInfo, Facing, Shape
from curve_models import Curve, Rail, Envelope1, Envelope2, RailPixelInfo, Envelope2FenceInfo
from envelope_generator import EnvelopeWalker
from constants import (
    ENVELOPE_CONFLICT_VALUE,
    POWERED_RAIL_ENVELOPE_VALUE,
    POWERED_RAIL_INTERVAL_DIVISOR,
    POWERED_RAIL_VALUE,
)

Point = Tuple[float, float]
Pixel = Tuple[int, int]


@dataclass(frozen=True)
class CurvePoint:
    anchor: Point
    control_in: Point
    control_out: Point


class BezierCurveGenerator:
    """Generate 1-pixel-wide Bezier curves and export them as a matrix."""

    def __init__(self) -> None:
        self.curves_list: List[Curve] = []
        self.export_min_x: Optional[int] = None
        self.export_min_y: Optional[int] = None

    def add_curve(
        self,
        points: Sequence[Dict[str, Point]],
        delta: int = 1,
        points_per_segment: int = 1000,
        offset: float = 0.0,
    ) -> None:
        """Add one curve defined by multiple anchor points.
        
        Args:
            points: Sequence of anchor/control point dicts.
            delta: +1 for outer envelope orientation, -1 for inner (when generating both).
            points_per_segment: Sampling density for Bézier evaluation.
            offset: Offset to apply to the curve length for powered rail placement.
        """
        curve = [self._normalize_point(point) for point in points]
        if len(curve) < 2:
            raise ValueError("A curve needs at least two points.")

        rail_pixels_set = self._rasterize_curve(curve, points_per_segment)
        
        # Extract start and end points for endpoint alignment
        if len(curve) > 0:
            start_point = curve[0].anchor
            end_point = curve[-1].anchor
        
        # Generate new Curve object with all components, aligned to anchor points
        curve_obj = self._generate_curve_object(
            rail_pixels_set,
            delta,
            start_point=start_point,
            end_point=end_point,
            offset=offset,
        )
        self.curves_list.append(curve_obj)

    def export_matrix(self) -> List[List[int]]:
        """Export curves and envelopes as a matrix with conflict resolution.
        
        Returns a matrix where:
        - -1 = powered rail
        - 0 = background
        - 1 = original curve pixel
        - 2+ = envelope pixel (each curve/envelope-type gets a unique value)
        - 998 = powered rail envelope neighbor (the lever)
        - 999 = envelope2_inner conflict marker
        
        Envelope ID assignment:
        - Each curve gets base_id = curve_idx * 4 + 2
        - Type offsets: envelope1_outer=0, envelope1_inner=1, envelope2_outer=2, envelope2_inner=3
        - Final ID = base_id + type_offset
        - All IDs of the same type have consistent (mod 4) value
        
        Conflict resolution:
        - original curves > envelopes
        - among envelopes, oldest layer wins
        - direct envelope2_inner conflicts across curves are marked as 999
        - after matrix construction, any envelope2_inner whose 8-neighborhood is fully non-zero is marked as 999
        """
        
        # Build separate envelope layers by type, not combined by distance
        all_pixels: Set[Pixel] = set()
        envelope_layers: Dict[Tuple[int, str], Set[Pixel]] = {}  # (curve_idx, envelope_type) -> pixels
        
        # Map envelope types to their type offsets (for mod4 consistency)
        envelope_type_offset = {
            'envelope1_outer': 0,
            'envelope1_inner': 1,
            'envelope2_outer': 2,
            'envelope2_inner': 3,
        }

        for curve_idx, curve in enumerate(self.curves_list):
            # rail pixels
            rail_pixels = set(curve.rail.get_pixels())
            all_pixels.update(rail_pixels)

            # Separate each envelope type
            env1_outer = set(curve.envelope1_outer.get_pixels())
            env1_inner = set(curve.envelope1_inner.get_pixels())
            env2_outer = set(curve.envelope2_outer.get_pixels())
            env2_inner = set(curve.envelope2_inner.get_pixels())
            
            envelope_layers[(curve_idx, 'envelope1_outer')] = env1_outer
            envelope_layers[(curve_idx, 'envelope1_inner')] = env1_inner
            envelope_layers[(curve_idx, 'envelope2_outer')] = env2_outer
            envelope_layers[(curve_idx, 'envelope2_inner')] = env2_inner
            
            all_pixels.update(env1_outer)
            all_pixels.update(env1_inner)
            all_pixels.update(env2_outer)
            all_pixels.update(env2_inner)

        if not all_pixels:
            self.export_min_x = None
            self.export_min_y = None
            return []

        min_x = min(x for x, _ in all_pixels)
        max_x = max(x for x, _ in all_pixels)
        min_y = min(y for _, y in all_pixels)
        max_y = max(y for _, y in all_pixels)

        self.export_min_x = min_x
        self.export_min_y = min_y

        width = max_x - min_x + 1
        height = max_y - min_y + 1
        matrix = [[0 for _ in range(width)] for _ in range(height)]

        # Assign IDs to all envelope layers using new numbering scheme
        envelope_layer_ids: Dict[Tuple[int, str], int] = {}
        for curve_idx, envelope_type in envelope_layers.keys():
            base_id = curve_idx * 4 + 2
            type_offset = envelope_type_offset[envelope_type]
            envelope_id = base_id + type_offset
            envelope_layer_ids[(curve_idx, envelope_type)] = envelope_id
        
        # Track pixel ownership for envelope2_inner conflict detection
        pixel_owner: Dict[Pixel, Tuple[int, str]] = {}  # pixel -> (curve_idx, envelope_type)
        
        # Place envelope pixels first (lower priority). Sorted order for deterministic placement.
        sorted_layers = sorted(envelope_layers.keys())
        for layer_key in sorted_layers:
            curve_idx, envelope_type = layer_key
            envelope_id = envelope_layer_ids[layer_key]
            envelope_pixels = envelope_layers[layer_key]
            
            for x, y in envelope_pixels:
                mx, my = x - min_x, y - min_y
                if matrix[my][mx] == 0:
                    matrix[my][mx] = envelope_id
                    pixel_owner[(x, y)] = (curve_idx, envelope_type)
                elif matrix[my][mx] >= 2:
                    # Conflict with another envelope - keep existing (first-come wins)
                    pass

        # Place rail pixels (highest priority). Use rails from curves_list.
        for curve in self.curves_list:
            for x, y in curve.rail.get_pixels():
                mx, my = x - min_x, y - min_y
                if 0 <= mx < width and 0 <= my < height:
                    if matrix[my][mx] != 1:
                        if matrix[my][mx] >= 2:
                            warnings.warn(f"Envelope pixel at {(x, y)} overridden by original curve.")
                        matrix[my][mx] = 1

        # Post-process: handle envelope2_inner direct conflicts
        envelope2_inner_conflicts: Dict[Pixel, int] = {}  # pixel -> owner_curve for conflict pixels
        
        for (x, y), (owner_curve, owner_type) in pixel_owner.items():
            if owner_type == 'envelope2_inner':
                current_value = matrix[y - min_y][x - min_x]

                for other_curve_idx in range(len(self.curves_list)):
                    if other_curve_idx != owner_curve:
                        other_id = envelope_layer_ids.get((other_curve_idx, 'envelope2_inner'))
                        if other_id is not None and current_value == other_id:
                            envelope2_inner_conflicts[(x, y)] = owner_curve
                            break

        for x, y in envelope2_inner_conflicts:
            mx, my = x - min_x, y - min_y
            if 0 <= mx < width and 0 <= my < height:
                matrix[my][mx] = ENVELOPE_CONFLICT_VALUE

        # Final pass: mark envelope2_inner pixels whose 8-neighborhood is fully non-zero.
        envelope2_inner_id_set = {
            envelope_layer_ids[(curve_idx, 'envelope2_inner')]
            for curve_idx in range(len(self.curves_list))
        }
        neighbor_offsets_8 = [
            (-1, -1), (0, -1), (1, -1),
            (-1, 0),            (1, 0),
            (-1, 1),  (0, 1),   (1, 1),
        ]

        pixels_to_mark_999: Set[Pixel] = set()
        for y in range(height):
            for x in range(width):
                if matrix[y][x] not in envelope2_inner_id_set:
                    continue

                all_neighbors_nonzero = True
                for dx, dy in neighbor_offsets_8:
                    nx, ny = x + dx, y + dy
                    if (0 <= nx < width and 0 <= ny < height) and matrix[ny][nx] == 0:
                        all_neighbors_nonzero = False
                        break

                if all_neighbors_nonzero:
                    pixels_to_mark_999.add((x, y))

        for x, y in pixels_to_mark_999:
            matrix[y][x] = ENVELOPE_CONFLICT_VALUE

        # Final pass: populate Envelope2 fence-connection metadata only for pixels
        # that still belong to an Envelope2 layer after conflict resolution.
        envelope2_id_set = {
            envelope_layer_ids[(curve_idx, envelope_type)]
            for curve_idx, envelope_type in envelope_layer_ids
            if envelope_type in ('envelope2_outer', 'envelope2_inner')
        }

        def has_envelope2_neighbor(mx: int, my: int) -> bool:
            return 0 <= mx < width and 0 <= my < height and matrix[my][mx] in envelope2_id_set

        neighbor_checks = (
            (1, 0, 'EAST'),
            (0, -1, 'NORTH'),
            (0, 1, 'SOUTH'),
            (-1, 0, 'WEST'),
        )

        for curve_idx, curve in enumerate(self.curves_list):
            for envelope_type, envelope in (
                ('envelope2_outer', curve.envelope2_outer),
                ('envelope2_inner', curve.envelope2_inner),
            ):
                envelope_id = envelope_layer_ids[(curve_idx, envelope_type)]

                for pixel in envelope.get_pixels():
                    x, y = pixel
                    mx, my = x - min_x, y - min_y
                    if not (0 <= mx < width and 0 <= my < height):
                        continue
                    if matrix[my][mx] != envelope_id:
                        continue

                    connections = {
                        name: has_envelope2_neighbor(mx + dx, my + dy)
                        for dx, dy, name in neighbor_checks
                    }
                    envelope.set_envelope_info(
                        pixel,
                        Envelope2FenceInfo(
                            EAST=connections['EAST'],
                            NORTH=connections['NORTH'],
                            SOUTH=connections['SOUTH'],
                            WEST=connections['WEST'],
                        ),
                    )

        return self.postprocess_matrix(matrix)

    def postprocess_matrix(self, matrix: List[List[int]]) -> List[List[int]]:
        """Run matrix postprocessing passes in order."""
        if not matrix or not self.curves_list:
            return matrix

        self._apply_powered_rail_postprocess(matrix)
        return matrix

    def _apply_powered_rail_postprocess(self, matrix: List[List[int]]) -> None:
        """Mark powered rails and their adjacent first-envelope cells."""
        rail_curves = [curve for curve in self.curves_list if curve.rail.get_pixels()]
        if not rail_curves:
            return

        all_lengths = [curve.length for curve in rail_curves]
        average_length = sum(all_lengths) / len(all_lengths)
        if average_length <= 0:
            return

        segment_count = average_length / POWERED_RAIL_INTERVAL_DIVISOR
        if segment_count <= 0:
            return

        straight_directions = {0, 1}  # SOUTH_NORTH, EAST_WEST

        for curve in rail_curves:
            rail_pixels = curve.rail.get_pixels()
            if not rail_pixels:
                continue

            interval = curve.length / segment_count if segment_count else curve.length
            if interval <= 0:
                continue

            cumulative_midpoints: List[float] = []
            running_length = 0.0
            for index, _pixel in enumerate(rail_pixels):
                contribution = curve.rail.get_pixel_length(index)
                cumulative_midpoints.append(running_length + contribution / 2.0)
                running_length += contribution

            straight_candidates: List[int] = [
                index
                for index, pixel in enumerate(rail_pixels)
                if curve.rail.pixel_infos.get(pixel) is not None
                and curve.rail.pixel_infos[pixel].direction in straight_directions
            ]
            if not straight_candidates:
                continue

            selected_indices: Set[int] = set()
            target_distance = curve.offset
            while target_distance < curve.length:
                target_distance += interval
                if target_distance >= curve.length:
                    break

                closest_index = min(
                    straight_candidates,
                    key=lambda index: abs(cumulative_midpoints[index] - target_distance),
                )
                selected_indices.add(closest_index)

            for index in selected_indices:
                self._mark_powered_rail_component(
                    matrix=matrix,
                    curve=curve,
                    start_pixel=rail_pixels[index],
                )

    def _mark_powered_rail_component(self, matrix: List[List[int]], curve: Curve, start_pixel: Pixel) -> None:
        rail_pixels = set(curve.rail.get_pixels())
        if start_pixel not in rail_pixels:
            return

        straight_directions = {0, 1}  # SOUTH_NORTH, EAST_WEST
        component: Set[Pixel] = set()
        queue: List[Pixel] = [start_pixel]

        while queue:
            pixel = queue.pop()
            if pixel in component:
                continue
            if pixel not in rail_pixels:
                continue

            info = curve.rail.pixel_infos.get(pixel)
            if info is None or info.direction not in straight_directions:
                continue

            component.add(pixel)
            x, y = pixel
            for neighbor in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if neighbor in rail_pixels and neighbor not in component:
                    neighbor_info = curve.rail.pixel_infos.get(neighbor)
                    if neighbor_info is not None and neighbor_info.direction in straight_directions:
                        queue.append(neighbor)

        if not component:
            return

        all_pixels = self._collect_curve_pixels()
        min_x = min(x for x, _ in all_pixels)
        min_y = min(y for _, y in all_pixels)

        for x, y in component:
            mx = x - min_x
            my = y - min_y
            if 0 <= my < len(matrix) and 0 <= mx < len(matrix[0]):
                matrix[my][mx] = POWERED_RAIL_VALUE

        self._mark_powered_rail_envelope_neighbors(matrix, start_pixel, min_x, min_y)

    def _mark_powered_rail_envelope_neighbors(
        self,
        matrix: List[List[int]],
        selected_pixel: Pixel,
        min_x: int,
        min_y: int,
    ) -> None:
        """Mark only the first-envelope neighbors of the selected powered-rail seed pixel."""
        x, y = selected_pixel
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            mx = nx - min_x
            my = ny - min_y
            if 0 <= my < len(matrix) and 0 <= mx < len(matrix[0]):
                if self._is_envelope1_outer_value(matrix[my][mx]):
                    matrix[my][mx] = POWERED_RAIL_ENVELOPE_VALUE

    def _collect_curve_pixels(self) -> Set[Pixel]:
        pixels: Set[Pixel] = set()
        for curve in self.curves_list:
            pixels.update(curve.rail.get_pixels())
            pixels.update(curve.envelope1_inner.get_pixels())
            pixels.update(curve.envelope1_outer.get_pixels())
            pixels.update(curve.envelope2_inner.get_pixels())
            pixels.update(curve.envelope2_outer.get_pixels())
        return pixels

    def _is_envelope1_outer_value(self, value: int) -> bool:
        if value < 2:
            return False
        return (value - 2) % 4 == 0

    def _generate_curve_object(
        self,
        rail_pixels_set: Set[Pixel],
        delta: int,
        start_point: Point | None = None,
        end_point: Point | None = None,
        offset: float = 0.0,
    ) -> Curve:
        """Generate a Curve object with Rail and Envelopes using the new walking algorithm."""
        # Infer rail direction and create ordered pixel list
        pixel_infos = infer_pixel_infos(rail_pixels_set, start_point=start_point, end_point=end_point)
        rail_ordered = [(info.x, info.y) for info in pixel_infos]

        # Create Rail and populate with direction info
        rail = Rail()
        for info in pixel_infos:
            pixel = (info.x, info.y)
            rail.add_pixel(pixel)
            rail_pixel_info = RailPixelInfo(x=info.x, y=info.y, direction=info.direction)
            rail.set_pixel_info(pixel, rail_pixel_info)

        # Generate envelopes using walker algorithm
        walker = EnvelopeWalker(rail_pixels_set, rail_ordered, delta=delta)
        env1_outer_pixels = walker.generate_envelope(distance=1)
        env1_outer = Envelope1("outer")
        for pixel in env1_outer_pixels:
            env1_outer.add_pixel(pixel)
        # Compute and attach envelope direction info
        self._compute_envelope_infos_for_envelope(env1_outer, rail_pixels_set)
        
        walker_inner = EnvelopeWalker(rail_pixels_set, rail_ordered, delta=-delta)
        env1_inner_pixels = walker_inner.generate_envelope(distance=1)
        env1_inner = Envelope1("inner")
        for pixel in env1_inner_pixels:
            env1_inner.add_pixel(pixel)
        # Compute and attach envelope direction info
        self._compute_envelope_infos_for_envelope(env1_inner, rail_pixels_set)

        # Generate second-distance envelopes
        # IMPORTANT: must include both rail_pixels_set AND env1_outer_pixels in the "rail" to avoid
        # walking back into the curve or first envelope
        walker2_outer = EnvelopeWalker(set(env1_outer_pixels), env1_outer_pixels, delta=delta)
        env2_outer_pixels = walker2_outer.generate_envelope(distance=1)
        env2_outer = Envelope2("outer")
        for pixel in env2_outer_pixels:
            env2_outer.add_pixel(pixel)

        # Similarly for inner envelope
        # rail_and_env1_inner = rail_pixels_set | set(env1_inner_pixels)
        walker2_inner = EnvelopeWalker(set(env1_inner_pixels), env1_inner_pixels, delta=-delta)
        env2_inner_pixels = walker2_inner.generate_envelope(distance=1)
        env2_inner = Envelope2("inner")
        for pixel in env2_inner_pixels:
            env2_inner.add_pixel(pixel)

        rail_length = rail.get_length()
        return Curve(
            rail=rail,
            envelope1_inner=env1_inner,
            envelope1_outer=env1_outer,
            envelope2_inner=env2_inner,
            envelope2_outer=env2_outer,
            offset=offset,
            length=rail_length - offset,
        )

    def _compute_envelope_infos_for_envelope(self, envelope: Envelope1, rail_pixels_set: Set[Pixel]) -> None:
        """Compute and attach facing/shape metadata to all pixels in an envelope.
        
        Uses the unified logic from the previous implementation, adapted to work
        with ordered envelope pixel lists.
        """
        envelope_pixels_set = set(envelope.get_pixels())
        envelope_pixels_list = envelope.get_pixels()
        
        if not envelope_pixels_list:
            return

        def delta_to_facing(dx: int, dy: int) -> Optional[Facing]:
            """Map a delta vector to a Facing direction."""
            dx_norm = 1 if dx > 0 else (-1 if dx < 0 else 0)
            dy_norm = 1 if dy > 0 else (-1 if dy < 0 else 0)
            for f in Facing:
                if f.vec == (dx_norm, dy_norm):
                    return f
            return None

        def choose_facing(options: Sequence[Facing], previous_facing: Optional[Facing]) -> Facing:
            if not options:
                return Facing.EAST
            if len(options) > 1 and previous_facing is not None:
                return next((option for option in options if option != previous_facing), options[0])
            return options[0]

        neigh4 = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        neigh8 = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
        previous_facing: Optional[Facing] = None

        # Process each pixel and compute facing/shape
        for pixel in envelope_pixels_list:
            x, y = pixel

            # Count 4-neighbor rail pixels
            curve_neighbors4 = [(x + dx, y + dy) for dx, dy in neigh4 if (x + dx, y + dy) in rail_pixels_set]

            if len(curve_neighbors4) == 1:
                # STRAIGHT case
                cx, cy = curve_neighbors4[0]
                facing = delta_to_facing(cx - x, cy - y)
                if facing is None:
                    facing = Facing.EAST
                info = EnvelopeInfo(facing=facing, shape=Shape.STRAIGHT)
                envelope.set_envelope_info(pixel, info)
                previous_facing = info.facing

            elif len(curve_neighbors4) == 0:
                # OUTER_LEFT/RIGHT case
                diag = None
                for dx, dy in neigh8:
                    if abs(dx) == 1 and abs(dy) == 1:
                        nb = (x + dx, y + dy)
                        if nb in rail_pixels_set:
                            diag = nb
                            break

                if diag is None:
                    # Fallback
                    facing = Facing.EAST
                    shape = Shape.OUTER_RIGHT
                else:
                    cx, cy = diag
                    options = []
                    if cx == x + 1:
                        options.append(Facing.EAST)
                    if cx == x - 1:
                        options.append(Facing.WEST)
                    if cy == y + 1:
                        options.append(Facing.SOUTH)
                    if cy == y - 1:
                        options.append(Facing.NORTH)

                    facing = choose_facing(options, previous_facing)
                    
                    # Determine left/right
                    r = (cx - x, cy - y)
                    fdx, fdy = facing.vec
                    left_perp = (fdy, -fdx)
                    right_perp = (-fdy, fdx)
                    dot_left = left_perp[0] * r[0] + left_perp[1] * r[1]
                    dot_right = right_perp[0] * r[0] + right_perp[1] * r[1]
                    shape = Shape.OUTER_LEFT if dot_left > dot_right else Shape.OUTER_RIGHT

                info = EnvelopeInfo(facing=facing, shape=shape)
                envelope.set_envelope_info(pixel, info)
                previous_facing = info.facing

            else:
                # 2 case: INNER_LEFT/RIGHT
                diag = None
                for dx, dy in neigh8:
                    if abs(dx) == 1 and abs(dy) == 1:
                        nb = (x + dx, y + dy)
                        if nb in rail_pixels_set:
                            adj_count = sum(1 for cnb in curve_neighbors4 if abs(cnb[0] - nb[0]) + abs(cnb[1] - nb[1]) == 1)
                            if adj_count == 2:
                                diag = nb
                                break

                if diag is None:
                    # Fallback to straight
                    cx, cy = curve_neighbors4[0]
                    facing = delta_to_facing(cx - x, cy - y)
                    if facing is None:
                        facing = Facing.EAST
                    info = EnvelopeInfo(facing=facing, shape=Shape.STRAIGHT)
                else:
                    cx, cy = diag
                    options = []
                    if cx == x + 1:
                        options.append(Facing.EAST)
                    if cx == x - 1:
                        options.append(Facing.WEST)
                    if cy == y + 1:
                        options.append(Facing.SOUTH)
                    if cy == y - 1:
                        options.append(Facing.NORTH)

                    facing = choose_facing(options, previous_facing)
                    
                    # Determine left/right
                    r = (cx - x, cy - y)
                    fdx, fdy = facing.vec
                    left_perp = (fdy, -fdx)
                    right_perp = (-fdy, fdx)
                    dot_left = left_perp[0] * r[0] + left_perp[1] * r[1]
                    dot_right = right_perp[0] * r[0] + right_perp[1] * r[1]
                    shape = Shape.INNER_LEFT if dot_left > dot_right else Shape.INNER_RIGHT

                    info = EnvelopeInfo(facing=facing, shape=shape)
                    envelope.set_envelope_info(pixel, info)
                    previous_facing = info.facing

    def _normalize_point(self, point: Dict[str, Point]) -> CurvePoint:
        anchor = point["anchor"]
        control_in = point.get("control_in", anchor)
        control_out = point.get("control_out", anchor)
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
