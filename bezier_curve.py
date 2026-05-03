from __future__ import annotations

import warnings
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Set, Tuple
from enum import Enum

from rail_orientation import PixelInfo, infer_pixel_infos
from envelope_types import EnvelopeInfo, Facing, Shape
from curve_models import Curve, Rail, Envelope1, Envelope2, RailPixelInfo
from envelope_generator import EnvelopeWalker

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
        self.curves: List[List[CurvePoint]] = []
        self.pixels: Set[Pixel] = set()
        self.envelopes: Dict[Tuple[int, int], Set[Pixel]] = {}
        # Per-pixel metadata for envelope layers: key = (curve_idx, distance)
        # value = mapping Pixel -> EnvelopeInfo
        self.envelope_infos: Dict[Tuple[int, int], Dict[Pixel, "EnvelopeInfo"]] = {}
        # New refactored structure: list of Curve objects
        self.curves_list: List[Curve] = []

    def add_curve(self, points: Sequence[Dict[str, Point]], delta: int = 1, points_per_segment: int = 1000) -> None:
        """Add one curve defined by multiple anchor points.
        
        Args:
            points: Sequence of anchor/control point dicts.
            delta: +1 for outer envelope orientation, -1 for inner (when generating both).
            points_per_segment: Sampling density for Bézier evaluation.
        """
        curve = [self._normalize_point(point) for point in points]
        if len(curve) < 2:
            raise ValueError("A curve needs at least two points.")

        self.curves.append(curve)
        rail_pixels_set = self._rasterize_curve(curve, points_per_segment)
        self.pixels.update(rail_pixels_set)
        
        # Extract start and end points for endpoint alignment
        if len(curve) > 0:
            start_point = curve[0].anchor
            end_point = curve[-1].anchor
        
        # Generate new Curve object with all components, aligned to anchor points
        curve_obj = self._generate_curve_object(rail_pixels_set, delta, start_point=start_point, end_point=end_point)
        self.curves_list.append(curve_obj)
        
        # Maintain backward compatibility by populating old structures
        self._populate_legacy_structures(curve_obj)

    def export_matrix(self) -> List[List[int]]:
        """Export curves and envelopes as a matrix with conflict resolution.
        
        Returns a matrix where:
        - 0 = background
        - 1 = original curve pixel
        - 2+ = envelope pixel (each curve/distance layer gets a unique value)
        
        Conflict resolution: original curves > envelopes; among envelopes, smallest ID wins.
        """
        # Build envelope layers and rail pixels exclusively from self.curves_list.
        # Legacy attributes (self.pixels, self.envelopes) are ignored and will be
        # removed in future versions.
        all_pixels: Set[Pixel] = set()
        envelope_layers: Dict[Tuple[int, int], Set[Pixel]] = {}

        for curve_idx, curve in enumerate(self.curves_list):
            # rail pixels
            rail_pixels = set(curve.rail.get_pixels())
            all_pixels.update(rail_pixels)

            # envelope outer layers map to distance=1 and distance=2 for backward compat
            env1_outer = set(curve.envelope1_outer.get_pixels())
            env1_inner = set(curve.envelope1_inner.get_pixels())
            envelope_layers[(curve_idx, 1)] = env1_inner | env1_outer
            all_pixels.update(envelope_layers[(curve_idx, 1)])

            env2_outer = set(curve.envelope2_outer.get_pixels())
            env2_inner = set(curve.envelope2_inner.get_pixels())
            envelope_layers[(curve_idx, 2)] = env2_outer | env2_inner
            all_pixels.update(envelope_layers[(curve_idx, 2)])

        if not all_pixels:
            return []

        min_x = min(x for x, _ in all_pixels)
        max_x = max(x for x, _ in all_pixels)
        min_y = min(y for _, y in all_pixels)
        max_y = max(y for _, y in all_pixels)

        width = max_x - min_x + 1
        height = max_y - min_y + 1
        matrix = [[0 for _ in range(width)] for _ in range(height)]

        # Place envelope pixels first (lower priority). Assign stable ids based on
        # sorted (curve_idx, distance) order so behavior matches previous implementation.
        envelope_conflicts: Dict[Pixel, Set[Tuple[int, int]]] = {}
        sorted_layers = sorted(envelope_layers.keys())
        envelope_layer_ids = {layer_key: index + 2 for index, layer_key in enumerate(sorted_layers)}

        for layer_key in sorted_layers:
            print(f"Placing envelope layer {layer_key} with {len(envelope_layers[layer_key])} pixels.")
            envelope_id = envelope_layer_ids[layer_key]
            envelope_pixels = envelope_layers[layer_key]
            for x, y in envelope_pixels:
                mx, my = x - min_x, y - min_y
                if matrix[my][mx] == 0:
                    matrix[my][mx] = envelope_id
                elif matrix[my][mx] >= 2:
                    if (x, y) not in envelope_conflicts:
                        envelope_conflicts[(x, y)] = set()
                    envelope_conflicts[(x, y)].add(layer_key)
                    existing_layer_index = matrix[my][mx] - 2
                    existing_layer_key = sorted_layers[existing_layer_index]
                    envelope_conflicts[(x, y)].add(existing_layer_key)

        # Place rail pixels (highest priority). Use rails from curves_list.
        for curve in self.curves_list:
            for x, y in curve.rail.get_pixels():
                mx, my = x - min_x, y - min_y
                if mx < 0 or my < 0 or mx >= width or my >= height:
                    # Shouldn't happen, but guard against bad data
                    continue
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

        # debug: print matrix
        # print("Final matrix:")
        # for row in matrix:
        #     print("".join(str(cell) for cell in row))
        
        return matrix

    def _generate_curve_object(self, rail_pixels_set: Set[Pixel], delta: int, start_point: Pixel | None = None, end_point: Pixel | None = None) -> Curve:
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
        walker = EnvelopeWalker(rail_pixels_set, rail_ordered, delta=1)
        env1_outer_pixels = walker.generate_envelope(distance=1)
        env1_outer = Envelope1("outer")
        for pixel in env1_outer_pixels:
            env1_outer.add_pixel(pixel)
        # Compute and attach envelope direction info
        self._compute_envelope_infos_for_envelope(env1_outer, rail_pixels_set)
        
        walker_inner = EnvelopeWalker(rail_pixels_set, rail_ordered, delta=-1)
        env1_inner_pixels = walker_inner.generate_envelope(distance=1)
        env1_inner = Envelope1("inner")
        for pixel in env1_inner_pixels:
            env1_inner.add_pixel(pixel)
        # Compute and attach envelope direction info
        self._compute_envelope_infos_for_envelope(env1_inner, rail_pixels_set)

        # Generate second-distance envelopes
        # IMPORTANT: must include both rail_pixels_set AND env1_outer_pixels in the "rail" to avoid
        # walking back into the curve or first envelope
        # rail_and_env1_outer = rail_pixels_set | set(env1_outer_pixels)
        print(f"Generating second-distance envelopes: \nenv1_outer_pixels={env1_outer_pixels}\nenv1_inner_pixels={env1_inner_pixels}")
        walker2_outer = EnvelopeWalker(set(env1_outer_pixels), env1_outer_pixels, delta=1)
        env2_outer_pixels = walker2_outer.generate_envelope(distance=1)
        env2_outer = Envelope2("outer")
        for pixel in env2_outer_pixels:
            env2_outer.add_pixel(pixel)

        # Similarly for inner envelope
        # rail_and_env1_inner = rail_pixels_set | set(env1_inner_pixels)
        walker2_inner = EnvelopeWalker(set(env1_inner_pixels), env1_inner_pixels, delta=-1)
        env2_inner_pixels = walker2_inner.generate_envelope(distance=1)
        env2_inner = Envelope2("inner")
        for pixel in env2_inner_pixels:
            env2_inner.add_pixel(pixel)

        return Curve(
            rail=rail,
            envelope1_inner=env1_inner,
            envelope1_outer=env1_outer,
            envelope2_inner=env2_inner,
            envelope2_outer=env2_outer,
        )

    def _populate_legacy_structures(self, curve: Curve) -> None:
        """Populate the old self.envelopes and self.envelope_infos for backward compatibility."""
        curve_idx = len(self.curves_list) - 1

        # Populate envelope1 outer (currently stored as distance=1, curve_idx=0, layer=0)
        env1_outer_pixels = set(curve.envelope1_outer.get_pixels())
        self.envelopes.setdefault((curve_idx, 1), set()).update(env1_outer_pixels)
        # Store envelope infos (placeholder for now, will be computed later)
        self.envelope_infos.setdefault((curve_idx, 1), {})
        for pixel in env1_outer_pixels:
            if pixel in curve.envelope1_outer.envelope_infos:
                self.envelope_infos[(curve_idx, 1)][pixel] = curve.envelope1_outer.envelope_infos[pixel]

        # Populate envelope2 outer
        env2_outer_pixels = set(curve.envelope2_outer.get_pixels())
        self.envelopes.setdefault((curve_idx, 2), set()).update(env2_outer_pixels)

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

        neigh4 = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        neigh8 = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]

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

                    facing = options[0] if options else Facing.EAST
                    
                    # Determine left/right
                    r = (cx - x, cy - y)
                    fdx, fdy = facing.vec
                    left_perp = (-fdy, fdx)
                    right_perp = (fdy, -fdx)
                    dot_left = left_perp[0] * r[0] + left_perp[1] * r[1]
                    dot_right = right_perp[0] * r[0] + right_perp[1] * r[1]
                    shape = Shape.OUTER_LEFT if dot_left > dot_right else Shape.OUTER_RIGHT

                info = EnvelopeInfo(facing=facing, shape=shape)
                envelope.set_envelope_info(pixel, info)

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

                    facing = options[0] if options else Facing.EAST
                    
                    # Determine left/right
                    r = (cx - x, cy - y)
                    fdx, fdy = facing.vec
                    left_perp = (-fdy, fdx)
                    right_perp = (fdy, -fdx)
                    dot_left = left_perp[0] * r[0] + left_perp[1] * r[1]
                    dot_right = right_perp[0] * r[0] + right_perp[1] * r[1]
                    shape = Shape.INNER_LEFT if dot_left > dot_right else Shape.INNER_RIGHT

                    info = EnvelopeInfo(facing=facing, shape=shape)
                    envelope.set_envelope_info(pixel, info)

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
