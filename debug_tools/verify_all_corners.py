from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from bezier_curve import BezierCurveGenerator


def find_and_verify_all_corners() -> None:
    """Find all corners in the curve and verify envelope continuity at each."""
    generator = BezierCurveGenerator()

    # A more complex curve with multiple corners
    generator.add_curve(
        [
            {"anchor": (50, 100), "control_out": (50, 100)},
            {"anchor": (100, 50), "control_in": (100, 50), "control_out": (100, 50)},
            {"anchor": (150, 100), "control_in": (150, 100), "control_out": (150, 100)},
            {"anchor": (150, 150), "control_in": (150, 150)},
        ]
    )

    generator.add_envelope()

    # Get curve pixels and identify corners
    curve_pixels = sorted(generator.pixels, key=lambda p: (p[1], p[0]))
    envelope_pixels = set()
    for env_set in generator.envelopes.values():
        envelope_pixels.update(env_set)

    print("=== Finding direction changes (corners) ===\n")

    corners = []
    for i in range(1, len(curve_pixels) - 1):
        prev_p = curve_pixels[i - 1]
        curr_p = curve_pixels[i]
        next_p = curve_pixels[i + 1]

        # Compute directions
        dx_in = curr_p[0] - prev_p[0]
        dy_in = curr_p[1] - prev_p[1]
        dx_out = next_p[0] - curr_p[0]
        dy_out = next_p[1] - curr_p[1]

        # Normalize
        dx_in_norm = 1 if dx_in > 0 else (-1 if dx_in < 0 else 0)
        dy_in_norm = 1 if dy_in > 0 else (-1 if dy_in < 0 else 0)
        dx_out_norm = 1 if dx_out > 0 else (-1 if dx_out < 0 else 0)
        dy_out_norm = 1 if dy_out > 0 else (-1 if dy_out < 0 else 0)

        # Check for corner
        if (dx_in_norm, dy_in_norm) != (dx_out_norm, dy_out_norm):
            corners.append((i, curr_p))
            print(f"Corner at curve[{i}] = {curr_p}")
            print(f"  Direction in:  {(dx_in_norm, dy_in_norm)}")
            print(f"  Direction out: {(dx_out_norm, dy_out_norm)}")

            # Check envelope continuity around this corner
            x, y = curr_p
            perp_left_x_in = -dy_in_norm
            perp_left_y_in = dx_in_norm
            perp_right_x_in = dy_in_norm
            perp_right_y_in = -dx_in_norm

            perp_left_x_out = -dy_out_norm
            perp_left_y_out = dx_out_norm
            perp_right_x_out = dy_out_norm
            perp_right_y_out = -dx_out_norm

            left_in = (x + perp_left_x_in, y + perp_left_y_in)
            right_in = (x + perp_right_x_in, y + perp_right_y_in)
            left_out = (x + perp_left_x_out, y + perp_left_y_out)
            right_out = (x + perp_right_x_out, y + perp_right_y_out)

            # Check for diagonal bridging pixels
            right_bridge = (x + perp_right_x_out, y + perp_right_y_in)
            left_bridge = (x + perp_left_x_out, y + perp_left_y_in)

            print(f"  Envelope pixels:")
            for label, px in [("left_in", left_in), ("right_in", right_in), ("left_out", left_out), ("right_out", right_out)]:
                status = "OK" if px in envelope_pixels else "MISS"
                print(f"    [{status}] {label}: {px}")

            print(f"  Bridging pixels:")
            for label, px in [("right_bridge", right_bridge), ("left_bridge", left_bridge)]:
                status = "OK" if px in envelope_pixels else "MISS"
                print(f"    [{status}] {label}: {px}")
            print()

    print(f"\nTotal corners found: {len(corners)}")
    print(f"Total envelope pixels: {len(envelope_pixels)}")


if __name__ == "__main__":
    find_and_verify_all_corners()
