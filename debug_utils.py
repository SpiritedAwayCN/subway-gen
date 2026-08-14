from __future__ import annotations
from __future__ import annotations

from typing import Dict, List, Mapping, Optional, Set, Tuple

from PIL import Image, ImageDraw

from bezier_curve import BezierCurveGenerator
from constants import ENVELOPE_CONFLICT_VALUE
from curve_models import Envelope2FenceInfo
from envelope_types import EnvelopeInfo, Facing, Shape
from rail_orientation import PixelInfo, RailDirection

CELL_SIZE = 16
ARROW_WIDTH = 2
ARROW_COLOR = (0, 0, 255)
POWERED_RAIL_ARROW_COLOR = (179, 0, 0)
BG_COLOR = (255, 255, 255)
CURVE_FILL_COLOR = (235, 235, 235)
ENVELOPE_FILL_COLOR = (248, 244, 232)
ENVELOPE_FACING_ARROW_COLOR = (156, 184, 204)
RED_DOT_COLOR = (220, 0, 0)
ORANGE_COLOR = (255, 170, 0)
ORANGE_DARK_COLOR = (205, 120, 0)
POWERED_RAIL_ENVELOPE_FILL_COLOR = (255, 222, 222)


def visualize_rail_directions(
    pixel_infos: List[PixelInfo],
    output_filename: str = "debug_directions.png",
    padding: int = 20,
) -> None:
    """Visualize rail directions as arrows in a debug image."""
    if not pixel_infos:
        return

    min_x = min(info.x for info in pixel_infos)
    max_x = max(info.x for info in pixel_infos)
    min_y = min(info.y for info in pixel_infos)
    max_y = max(info.y for info in pixel_infos)

    width = (max_x - min_x + 1) * CELL_SIZE + padding * 2
    height = (max_y - min_y + 1) * CELL_SIZE + padding * 2

    img = Image.new("RGB", (width, height), BG_COLOR)
    draw = ImageDraw.Draw(img)

    for info in pixel_infos:
        cell_x = (info.x - min_x) * CELL_SIZE + padding
        cell_y = (info.y - min_y) * CELL_SIZE + padding

        _draw_cell_border(draw, cell_x, cell_y)
        _draw_arrow(draw, cell_x, cell_y, info.direction)

    img.save(output_filename)


def visualize_envelope_directions(
    generator: BezierCurveGenerator,
    output_filename: str = "debug_envelope_directions.png",
    padding: int = 20,
) -> None:
    """Visualize distance=1 envelope pixels with facing and shape metadata."""
    envelope_infos = _collect_distance1_envelope_infos(generator)
    if not envelope_infos:
        return

    all_pixels = _collect_all_curve_pixels(generator)
    all_pixels.update(envelope_infos.keys())
    if not all_pixels:
        return

    min_x = min(x for x, _ in all_pixels)
    max_x = max(x for x, _ in all_pixels)
    min_y = min(y for _, y in all_pixels)
    max_y = max(y for _, y in all_pixels)

    width = (max_x - min_x + 1) * CELL_SIZE + padding * 2
    height = (max_y - min_y + 1) * CELL_SIZE + padding * 2

    img = Image.new("RGB", (width, height), BG_COLOR)
    draw = ImageDraw.Draw(img)

    rail_pixels = _collect_rail_pixels(generator)
    for pixel in rail_pixels:
        _draw_curve_cell(draw, pixel, min_x, min_y, padding)

    for pixel, info in envelope_infos.items():
        cell_x = (pixel[0] - min_x) * CELL_SIZE + padding
        cell_y = (pixel[1] - min_y) * CELL_SIZE + padding
        _draw_cell_border(draw, cell_x, cell_y)
        _draw_envelope_cell(draw, cell_x, cell_y, info)

    img.save(output_filename)


def visualize_combined_directions(
    generator: BezierCurveGenerator,
    matrix: List[List[int]],
    output_filename: str = "debug_combined_directions.png",
    padding: int = 20,
) -> None:
    """Visualize curve directions and envelope content using matrix-driven cell types.

    The matrix determines which cells are empty, rail, envelope, or special values.
    `generator.curves_list` is used only for looking up rail directions and envelope metadata.
    """
    if not matrix:
        return

    height = len(matrix)
    width = len(matrix[0])
    for row in matrix:
        if len(row) != width:
            raise ValueError("matrix rows must have the same length")

    # Map matrix-relative coordinates back to original generator coordinates
    # so rail/envelope lookups (which use generator coords) work correctly.
    all_pixels = _collect_all_curve_pixels(generator)
    if all_pixels:
        min_x = min(x for x, _ in all_pixels)
        min_y = min(y for _, y in all_pixels)
    else:
        min_x = 0
        min_y = 0

    rail_directions = _build_rail_direction_lookup(generator)
    envelope_infos = _collect_distance1_envelope_infos(generator)

    img = Image.new("RGB", (width * CELL_SIZE + padding * 2, height * CELL_SIZE + padding * 2), BG_COLOR)
    draw = ImageDraw.Draw(img)

    for y in range(height):
        for x in range(width):
            value = matrix[y][x]
            cell_x = x * CELL_SIZE + padding
            cell_y = y * CELL_SIZE + padding
            # original/generator pixel corresponding to this matrix cell
            orig_pixel = (x + min_x, y + min_y)

            if value == 0:
                continue
            
            _draw_cell_border(draw, cell_x, cell_y)

            if value == 1:
                _draw_rail_like_cell(draw, cell_x, cell_y, rail_directions.get(orig_pixel), ARROW_COLOR)
                continue

            if value == -1:
                _draw_rail_like_cell(draw, cell_x, cell_y, rail_directions.get(orig_pixel), POWERED_RAIL_ARROW_COLOR)
                continue

            if value > 900:
                _draw_special_matrix_cell(draw, cell_x, cell_y, value)
                continue

            _draw_envelope_from_matrix(draw, cell_x, cell_y, orig_pixel, value, envelope_infos, generator)

    img.save(output_filename)


def _draw_special_matrix_cell(draw: ImageDraw.ImageDraw, cell_x: int, cell_y: int, value: int) -> None:
    """Special rendering entry point for matrix values greater than 900."""
    if value == 998:
        draw.rectangle(
            [cell_x, cell_y, cell_x + CELL_SIZE - 1, cell_y + CELL_SIZE - 1],
            fill=POWERED_RAIL_ENVELOPE_FILL_COLOR,
            outline=(220, 170, 170),
            width=1,
        )
        return

    # Current special case: ENVELOPE_CONFLICT_VALUE -> fully filled light gray cell.
    draw.rectangle(
        [cell_x, cell_y, cell_x + CELL_SIZE - 1, cell_y + CELL_SIZE - 1],
        fill=(228, 228, 228),
        outline=(200, 200, 200),
        width=1,
    )


def _draw_envelope_from_matrix(
    draw: ImageDraw.ImageDraw,
    cell_x: int,
    cell_y: int,
    pixel: Tuple[int, int],
    value: int,
    envelope_infos: Mapping[Tuple[int, int], EnvelopeInfo],
    generator: BezierCurveGenerator,
) -> None:
    envelope_key = _decode_envelope_value(value)
    if envelope_key is None:
        return

    curve_idx, envelope_type = envelope_key
    
    if envelope_type in ("envelope1_outer", "envelope1_inner"):
        fill_color = ENVELOPE_FILL_COLOR
    elif envelope_type in ("envelope2_outer", "envelope2_inner"):
        fill_color = None
    
    draw.rectangle(
        [cell_x, cell_y, cell_x + CELL_SIZE - 1, cell_y + CELL_SIZE - 1],
        fill=fill_color,
        outline=(200, 200, 200),
        width=1,
    )

    if envelope_type in ("envelope1_outer", "envelope1_inner"):
        info = _get_envelope_info_for_curve(generator, curve_idx, envelope_type, pixel)
        if info is None:
            info = envelope_infos.get(pixel)
        if info is not None:
            _draw_envelope_cell(draw, cell_x, cell_y, info)
    else:
        info = _get_envelope2_info_for_curve(generator, curve_idx, envelope_type, pixel)
        if info is None:
            return
        _draw_envelope2_cell(draw, cell_x, cell_y, info)
        


def _get_envelope_info_for_curve(
    generator: BezierCurveGenerator,
    curve_idx: int,
    envelope_type: str,
    pixel: Tuple[int, int],
) -> Optional[EnvelopeInfo]:
    if curve_idx < 0 or curve_idx >= len(generator.curves_list):
        return None

    curve = generator.curves_list[curve_idx]
    envelope = curve.envelope1_outer if envelope_type == "envelope1_outer" else curve.envelope1_inner
    return getattr(envelope, "envelope_infos", {}).get(pixel)


def _get_envelope2_info_for_curve(
    generator: BezierCurveGenerator,
    curve_idx: int,
    envelope_type: str,
    pixel: Tuple[int, int],
) -> Optional[Envelope2FenceInfo]:
    if curve_idx < 0 or curve_idx >= len(generator.curves_list):
        return None

    curve = generator.curves_list[curve_idx]
    envelope = curve.envelope2_outer if envelope_type == "envelope2_outer" else curve.envelope2_inner
    return getattr(envelope, "envelope_infos", {}).get(pixel)


def _collect_all_curve_pixels(generator: BezierCurveGenerator) -> Set[Tuple[int, int]]:
    pixels: Set[Tuple[int, int]] = set()
    for curve in generator.curves_list:
        pixels.update(curve.rail.get_pixels())
        pixels.update(curve.envelope1_outer.get_pixels())
        pixels.update(curve.envelope1_inner.get_pixels())
        pixels.update(curve.envelope2_outer.get_pixels())
        pixels.update(curve.envelope2_inner.get_pixels())
    return pixels


def _collect_rail_pixels(generator: BezierCurveGenerator) -> Set[Tuple[int, int]]:
    rail_pixels: Set[Tuple[int, int]] = set()
    for curve in generator.curves_list:
        rail_pixels.update(curve.rail.get_pixels())
    return rail_pixels


def _build_rail_direction_lookup(generator: BezierCurveGenerator) -> Dict[Tuple[int, int], RailDirection]:
    rail_directions: Dict[Tuple[int, int], RailDirection] = {}
    for curve in generator.curves_list:
        try:
            for pixel, info in curve.rail.pixel_infos.items():
                rail_directions[pixel] = info.direction
        except Exception:
            for pixel in curve.rail.get_pixels():
                rail_directions[pixel] = RailDirection.EAST_WEST
    return rail_directions


def _draw_cell_border(draw: ImageDraw.ImageDraw, cell_x: int, cell_y: int) -> None:
    """Draw the cell border to visualize the 16x16 area."""
    draw.rectangle(
        [cell_x, cell_y, cell_x + CELL_SIZE - 1, cell_y + CELL_SIZE - 1],
        outline=(200, 200, 200),
        width=1,
    )


def _draw_curve_cell(draw: ImageDraw.ImageDraw, pixel: Tuple[int, int], min_x: int, min_y: int, padding: int) -> None:
    cell_x = (pixel[0] - min_x) * CELL_SIZE + padding
    cell_y = (pixel[1] - min_y) * CELL_SIZE + padding
    draw.rectangle(
        [cell_x, cell_y, cell_x + CELL_SIZE - 1, cell_y + CELL_SIZE - 1],
        fill=CURVE_FILL_COLOR,
        outline=(200, 200, 200),
        width=1,
    )


def _collect_distance1_envelope_infos(generator: BezierCurveGenerator) -> Dict[Tuple[int, int], EnvelopeInfo]:
    collected: Dict[Tuple[int, int], EnvelopeInfo] = {}

    for curve in generator.curves_list:
        try:
            for pixel, info in curve.envelope1_outer.envelope_infos.items():
                collected[pixel] = info
            for pixel, info in curve.envelope1_inner.envelope_infos.items():
                collected[pixel] = info
        except Exception:
            pass

    for layer_key, infos in getattr(generator, "envelope_infos", {}).items():
        if layer_key[1] == 1:
            for pixel, info in infos.items():
                if pixel not in collected:
                    collected[pixel] = info

    return collected


def _decode_envelope_value(value: int) -> Optional[Tuple[int, str]]:
    if value < 2 or value > 900:
        return None

    type_index = (value - 2) % 4
    curve_idx = (value - 2) // 4
    envelope_type = {
        0: "envelope1_outer",
        1: "envelope1_inner",
        2: "envelope2_outer",
        3: "envelope2_inner",
    }[type_index]
    return curve_idx, envelope_type


def _draw_envelope_cell(draw: ImageDraw.ImageDraw, cell_x: int, cell_y: int, info: EnvelopeInfo) -> None:
    _draw_facing_arrow(draw, cell_x, cell_y, info.facing)

    selected_regions = _selected_subcells(info)
    for region in selected_regions:
        _draw_red_dot(draw, cell_x, cell_y, region)


def _draw_facing_arrow(draw: ImageDraw.ImageDraw, cell_x: int, cell_y: int, facing: Facing) -> None:
    center_x = cell_x + CELL_SIZE // 2
    center_y = cell_y + CELL_SIZE // 2
    direction_x, direction_y = facing.vec
    arrow_length = CELL_SIZE // 2 - 2
    head_length = 3
    head_half_width = 2

    end_x = center_x + direction_x * arrow_length
    end_y = center_y + direction_y * arrow_length
    perpendicular_x = -direction_y
    perpendicular_y = direction_x
    head_base_x = end_x - direction_x * head_length
    head_base_y = end_y - direction_y * head_length

    draw.line(
        [(center_x, center_y), (end_x, end_y)],
        fill=ENVELOPE_FACING_ARROW_COLOR,
        width=ARROW_WIDTH,
    )
    draw.line(
        [
            (head_base_x + perpendicular_x * head_half_width, head_base_y + perpendicular_y * head_half_width),
            (end_x, end_y),
            (head_base_x - perpendicular_x * head_half_width, head_base_y - perpendicular_y * head_half_width),
        ],
        fill=ENVELOPE_FACING_ARROW_COLOR,
        width=ARROW_WIDTH,
    )


def _selected_subcells(info: EnvelopeInfo) -> List[str]:
    region_vectors = {
        "tl": (-1, -1),
        "tr": (1, -1),
        "bl": (-1, 1),
        "br": (1, 1),
    }

    forward = info.facing.vec
    left = (forward[1], -forward[0])
    right = (-forward[1], forward[0])

    def dot(a: Tuple[int, int], b: Tuple[int, int]) -> int:
        return a[0] * b[0] + a[1] * b[1]

    forward_cells = [name for name, vec in region_vectors.items() if dot(vec, forward) > 0]
    backward_cells = [name for name, vec in region_vectors.items() if dot(vec, forward) < 0]

    if info.shape == Shape.STRAIGHT:
        return forward_cells

    if info.shape == Shape.OUTER_LEFT:
        return [name for name in forward_cells if dot(region_vectors[name], left) > 0]

    if info.shape == Shape.OUTER_RIGHT:
        return [name for name in forward_cells if dot(region_vectors[name], right) > 0]

    if info.shape == Shape.INNER_LEFT:
        return forward_cells + [name for name in backward_cells if dot(region_vectors[name], left) > 0]

    if info.shape == Shape.INNER_RIGHT:
        return forward_cells + [name for name in backward_cells if dot(region_vectors[name], right) > 0]

    return []


def _draw_red_dot(draw: ImageDraw.ImageDraw, cell_x: int, cell_y: int, region: str) -> None:
    half = CELL_SIZE // 2
    quarter = CELL_SIZE // 4
    radius = max(2, CELL_SIZE // 10)

    if region == "tl":
        cx = cell_x + quarter
        cy = cell_y + quarter
    elif region == "tr":
        cx = cell_x + half + quarter
        cy = cell_y + quarter
    elif region == "bl":
        cx = cell_x + quarter
        cy = cell_y + half + quarter
    else:
        cx = cell_x + half + quarter
        cy = cell_y + half + quarter

    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=RED_DOT_COLOR)


def _draw_envelope2_cell(draw: ImageDraw.ImageDraw, cell_x: int, cell_y: int, info: Envelope2FenceInfo) -> None:
    center_x = cell_x + CELL_SIZE // 2
    center_y = cell_y + CELL_SIZE // 2
    edge_margin = 2

    draw.ellipse(
        [
            center_x - 3,
            center_y - 3,
            center_x + 3,
            center_y + 3,
        ],
        fill=ORANGE_COLOR,
        outline=ORANGE_DARK_COLOR,
        width=1,
    )

    if info.EAST:
        draw.line([(center_x, center_y), (cell_x + CELL_SIZE - edge_margin, center_y)], fill=ORANGE_COLOR, width=3)
    if info.NORTH:
        draw.line([(center_x, center_y), (center_x, cell_y + edge_margin)], fill=ORANGE_COLOR, width=3)
    if info.SOUTH:
        draw.line([(center_x, center_y), (center_x, cell_y + CELL_SIZE - edge_margin)], fill=ORANGE_COLOR, width=3)
    if info.WEST:
        draw.line([(center_x, center_y), (cell_x + edge_margin, center_y)], fill=ORANGE_COLOR, width=3)


def _draw_rail_like_cell(
    draw: ImageDraw.ImageDraw,
    cell_x: int,
    cell_y: int,
    direction: Optional[RailDirection],
    line_color: Tuple[int, int, int],
) -> None:
    draw.rectangle(
        [cell_x, cell_y, cell_x + CELL_SIZE - 1, cell_y + CELL_SIZE - 1],
        fill=CURVE_FILL_COLOR,
        outline=(200, 200, 200),
        width=1,
    )
    if direction is None:
        return

    _draw_arrow_with_color(draw, cell_x, cell_y, direction, line_color)


def _draw_arrow_with_color(
    draw: ImageDraw.ImageDraw,
    cell_x: int,
    cell_y: int,
    direction: RailDirection,
    line_color: Tuple[int, int, int],
) -> None:
    """Draw an arrow within the cell using a specific line color."""
    cx = cell_x + CELL_SIZE // 2
    cy = cell_y + CELL_SIZE // 2
    margin = 3

    if direction == RailDirection.SOUTH_NORTH:
        _draw_vertical_line_with_color(draw, cx, cy, margin, line_color)
    elif direction == RailDirection.EAST_WEST:
        _draw_horizontal_line_with_color(draw, cx, cy, margin, line_color)
    elif direction == RailDirection.SOUTH_EAST:
        _draw_diagonal_line_with_color(draw, cx, cy, margin, dx=1, dy=1, line_color=line_color)
    elif direction == RailDirection.SOUTH_WEST:
        _draw_diagonal_line_with_color(draw, cx, cy, margin, dx=-1, dy=1, line_color=line_color)
    elif direction == RailDirection.NORTH_WEST:
        _draw_diagonal_line_with_color(draw, cx, cy, margin, dx=-1, dy=-1, line_color=line_color)
    elif direction == RailDirection.NORTH_EAST:
        _draw_diagonal_line_with_color(draw, cx, cy, margin, dx=1, dy=-1, line_color=line_color)


def _draw_arrow(draw: ImageDraw.ImageDraw, cell_x: int, cell_y: int, direction: RailDirection) -> None:
    """Draw an arrow within the cell representing the rail direction."""
    cx = cell_x + CELL_SIZE // 2
    cy = cell_y + CELL_SIZE // 2
    margin = 3

    if direction == RailDirection.SOUTH_NORTH:
        _draw_vertical_line(draw, cx, cy, margin)
    elif direction == RailDirection.EAST_WEST:
        _draw_horizontal_line(draw, cx, cy, margin)
    elif direction == RailDirection.SOUTH_EAST:
        _draw_diagonal_line(draw, cx, cy, margin, dx=1, dy=1)
    elif direction == RailDirection.SOUTH_WEST:
        _draw_diagonal_line(draw, cx, cy, margin, dx=-1, dy=1)
    elif direction == RailDirection.NORTH_WEST:
        _draw_diagonal_line(draw, cx, cy, margin, dx=-1, dy=-1)
    elif direction == RailDirection.NORTH_EAST:
        _draw_diagonal_line(draw, cx, cy, margin, dx=1, dy=-1)


def _draw_vertical_line_with_color(draw: ImageDraw.ImageDraw, cx: int, cy: int, margin: int, line_color: Tuple[int, int, int]) -> None:
    top = cy - (CELL_SIZE // 2 - margin)
    bottom = cy + (CELL_SIZE // 2 - margin)

    draw.line([(cx, top), (cx, bottom)], fill=line_color, width=ARROW_WIDTH)


def _draw_horizontal_line_with_color(draw: ImageDraw.ImageDraw, cx: int, cy: int, margin: int, line_color: Tuple[int, int, int]) -> None:
    left = cx - (CELL_SIZE // 2 - margin)
    right = cx + (CELL_SIZE // 2 - margin)

    draw.line([(left, cy), (right, cy)], fill=line_color, width=ARROW_WIDTH)


def _draw_diagonal_line_with_color(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    margin: int,
    dx: int,
    dy: int,
    line_color: Tuple[int, int, int],
) -> None:
    y_boundary = cy + dy * (CELL_SIZE // 2)
    x_boundary = cx + dx * (CELL_SIZE // 2)
    draw.line([(cx, y_boundary), (x_boundary, cy)], fill=line_color, width=ARROW_WIDTH)


def _draw_vertical_line(draw: ImageDraw.ImageDraw, cx: int, cy: int, margin: int) -> None:
    """Draw a vertical line (up-down)."""
    top = cy - (CELL_SIZE // 2 - margin)
    bottom = cy + (CELL_SIZE // 2 - margin)

    draw.line([(cx, top), (cx, bottom)], fill=ARROW_COLOR, width=ARROW_WIDTH)


def _draw_horizontal_line(draw: ImageDraw.ImageDraw, cx: int, cy: int, margin: int) -> None:
    """Draw a horizontal line (left-right)."""
    left = cx - (CELL_SIZE // 2 - margin)
    right = cx + (CELL_SIZE // 2 - margin)

    draw.line([(left, cy), (right, cy)], fill=ARROW_COLOR, width=ARROW_WIDTH)


def _draw_diagonal_line(
    draw: ImageDraw.ImageDraw, cx: int, cy: int, margin: int, dx: int, dy: int
) -> None:
    """Draw a diagonal line connecting opposite boundary midpoints."""
    y_boundary = cy + dy * (CELL_SIZE // 2)
    x_boundary = cx + dx * (CELL_SIZE // 2)
    draw.line([(cx, y_boundary), (x_boundary, cy)], fill=ARROW_COLOR, width=ARROW_WIDTH)
