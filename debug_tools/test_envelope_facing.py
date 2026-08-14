from PIL import Image, ImageDraw

from bezier_curve import BezierCurveGenerator
from curve_models import Envelope1
from debug_utils import CELL_SIZE, ENVELOPE_FACING_ARROW_COLOR, _draw_facing_arrow
from envelope_types import Facing


def test_facing_arrow_points_from_center_to_facing_edge() -> None:
    cases = [
        (Facing.NORTH, (8, 2), (8, 14)),
        (Facing.SOUTH, (8, 14), (8, 2)),
        (Facing.EAST, (14, 8), (2, 8)),
        (Facing.WEST, (2, 8), (14, 8)),
    ]

    for facing, expected_endpoint, opposite_point in cases:
        image = Image.new("RGB", (CELL_SIZE, CELL_SIZE), (255, 255, 255))
        _draw_facing_arrow(ImageDraw.Draw(image), 0, 0, facing)

        assert image.getpixel((CELL_SIZE // 2, CELL_SIZE // 2)) == ENVELOPE_FACING_ARROW_COLOR
        assert image.getpixel(expected_endpoint) == ENVELOPE_FACING_ARROW_COLOR
        assert image.getpixel(opposite_point) == (255, 255, 255)


def test_outer_corner_prefers_facing_different_from_previous_info() -> None:
    envelope = Envelope1("outer")
    envelope.add_pixel((0, 0))
    envelope.add_pixel((0, 1))

    BezierCurveGenerator()._compute_envelope_infos_for_envelope(envelope, {(1, 0)})

    assert envelope.envelope_infos[(0, 0)].facing is Facing.EAST
    assert envelope.envelope_infos[(0, 1)].facing is Facing.NORTH


def test_inner_corner_prefers_facing_different_from_previous_info() -> None:
    envelope = Envelope1("inner")
    envelope.add_pixel((0, 0))
    envelope.add_pixel((0, 1))

    rail_pixels = {(1, 0), (1, 1), (0, 0)}
    BezierCurveGenerator()._compute_envelope_infos_for_envelope(envelope, rail_pixels)

    assert envelope.envelope_infos[(0, 0)].facing is Facing.EAST
    assert envelope.envelope_infos[(0, 1)].facing is Facing.NORTH