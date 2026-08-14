from bezier_curve import BezierCurveGenerator
from curve_models import Envelope1
from envelope_types import Facing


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