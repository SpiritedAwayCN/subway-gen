from __future__ import annotations

from typing import Dict, List, Set, Tuple

from PIL import Image, ImageDraw

from bezier_curve import BezierCurveGenerator
from envelope_types import EnvelopeInfo, Facing, Shape
from rail_orientation import PixelInfo, RailDirection

CELL_SIZE = 16
ARROW_WIDTH = 2
ARROW_COLOR = (0, 0, 255)
BG_COLOR = (255, 255, 255)
CURVE_FILL_COLOR = (235, 235, 235)
ENVELOPE_FILL_COLOR = (248, 244, 232)
RED_DOT_COLOR = (220, 0, 0)
SUBCELL_GAP = 2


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

    all_pixels = set(generator.pixels)
    for layer_pixels in generator.envelopes.items():
        layer_key, pixels = layer_pixels
        if layer_key[1] == 1:
            all_pixels.update(pixels)

    min_x = min(x for x, _ in all_pixels)
    max_x = max(x for x, _ in all_pixels)
    min_y = min(y for _, y in all_pixels)
    max_y = max(y for _, y in all_pixels)

    width = (max_x - min_x + 1) * CELL_SIZE + padding * 2
    height = (max_y - min_y + 1) * CELL_SIZE + padding * 2

    img = Image.new("RGB", (width, height), BG_COLOR)
    draw = ImageDraw.Draw(img)

    for pixel in generator.pixels:
        _draw_curve_cell(draw, pixel, min_x, min_y, padding)

    for pixel, info in envelope_infos.items():
        cell_x = (pixel[0] - min_x) * CELL_SIZE + padding
        cell_y = (pixel[1] - min_y) * CELL_SIZE + padding
        _draw_cell_border(draw, cell_x, cell_y)
        _draw_envelope_cell(draw, cell_x, cell_y, info)

    img.save(output_filename)


def visualize_combined_directions(
    generator: BezierCurveGenerator,
    output_filename: str = "debug_combined_directions.png",
    padding: int = 20,
) -> None:
    """Visualize curve directions and first-envelope directions on a single image.

    This implementation reads rails and envelope infos from `generator.curves_list`.
    """
    envelope_infos = _collect_distance1_envelope_infos(generator)

    # Collect all pixels from curves_list (rails + envelopes)
    all_pixels: Set[Tuple[int, int]] = set()
    rail_pixels_all: Set[Tuple[int, int]] = set()
    for curve in generator.curves_list:
        rail_pixels = set(curve.rail.get_pixels())
        rail_pixels_all.update(rail_pixels)
        all_pixels.update(rail_pixels)

        all_pixels.update(curve.envelope1_outer.get_pixels())
        all_pixels.update(curve.envelope1_inner.get_pixels())
        all_pixels.update(curve.envelope2_outer.get_pixels())
        all_pixels.update(curve.envelope2_inner.get_pixels())

    # Also include any envelope infos keys (in case some pixels not present above)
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

    # Build mapping of rail pixel -> RailDirection
    curve_pixels: Dict[Tuple[int, int], RailDirection] = {}
    for curve in generator.curves_list:
        # rail.pixel_infos may be a mapping Pixel -> RailPixelInfo
        try:
            for pixel, info in curve.rail.pixel_infos.items():
                curve_pixels[pixel] = info.direction
        except Exception:
            # Fallback: mark direction as EAST_WEST if not available
            for pixel in curve.rail.get_pixels():
                curve_pixels[pixel] = RailDirection.EAST_WEST

    for x, y in sorted(all_pixels):
        cell_x = (x - min_x) * CELL_SIZE + padding
        cell_y = (y - min_y) * CELL_SIZE + padding

        _draw_cell_border(draw, cell_x, cell_y)

        if (x, y) in rail_pixels_all:
            draw.rectangle(
                [cell_x, cell_y, cell_x + CELL_SIZE - 1, cell_y + CELL_SIZE - 1],
                fill=CURVE_FILL_COLOR,
                outline=(200, 200, 200),
                width=1,
            )

        if (x, y) in envelope_infos:
            draw.rectangle(
                [cell_x, cell_y, cell_x + CELL_SIZE - 1, cell_y + CELL_SIZE - 1],
                fill=ENVELOPE_FILL_COLOR,
                outline=(200, 200, 200),
                width=1,
            )
            _draw_envelope_cell(draw, cell_x, cell_y, envelope_infos[(x, y)])

        if (x, y) in curve_pixels:
            _draw_arrow(draw, cell_x, cell_y, curve_pixels[(x, y)])

    img.save(output_filename)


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
    # Prefer infos stored on Curve objects (new structure)
    for curve in generator.curves_list:
        try:
            for pixel, info in curve.envelope1_outer.envelope_infos.items():
                collected[pixel] = info
            for pixel, info in curve.envelope1_inner.envelope_infos.items():
                collected[pixel] = info
        except Exception:
            # Fallback to legacy mapping if present
            pass

    # Merge legacy structure if present (does not override curve-based infos)
    for layer_key, infos in getattr(generator, "envelope_infos", {}).items():
        if layer_key[1] == 1:
            for pixel, info in infos.items():
                if pixel not in collected:
                    collected[pixel] = info

    return collected


def _draw_envelope_cell(draw: ImageDraw.ImageDraw, cell_x: int, cell_y: int, info: EnvelopeInfo) -> None:
    selected_regions = _selected_subcells(info)
    for region in selected_regions:
        _draw_red_dot(draw, cell_x, cell_y, region)


def _selected_subcells(info: EnvelopeInfo) -> List[str]:
    region_vectors = {
        "tl": (-1, -1),
        "tr": (1, -1),
        "bl": (-1, 1),
        "br": (1, 1),
    }

    forward = info.facing.vec
    left = (-forward[1], forward[0])
    right = (forward[1], -forward[0])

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
    # One endpoint on the north/south boundary midpoint
    y_boundary = cy + dy * (CELL_SIZE // 2)
    x_center = cx
    
    # Other endpoint on the east/west boundary midpoint
    x_boundary = cx + dx * (CELL_SIZE // 2)
    y_center = cy
    
    draw.line([(x_center, y_boundary), (x_boundary, y_center)], fill=ARROW_COLOR, width=ARROW_WIDTH)
