from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from bezier_curve import BezierCurveGenerator


def analyze_envelope_corners() -> None:
    """Analyze the envelope discontinuities at corners."""
    generator = BezierCurveGenerator()

    # Simple L-shaped curve with a clear corner
    generator.add_curve(
        [
            {"anchor": (50, 50), "control_out": (50, 50)},
            {"anchor": (100, 50), "control_in": (100, 50), "control_out": (100, 50)},
            {"anchor": (100, 100), "control_in": (100, 100)},
        ]
    )

    # Get the rasterized curve
    curve_points = generator.curves[0]
    curve_pixels = generator._rasterize_curve(curve_points, points_per_segment=1000)
    pixels_list = sorted(curve_pixels, key=lambda p: (p[1], p[0]))

    print("=== Curve pixels near corner ===")
    corner_start = next(i for i, p in enumerate(pixels_list) if p[0] > 45)
    for i in range(max(0, corner_start - 5), min(len(pixels_list), corner_start + 15)):
        p = pixels_list[i]
        prev_p = pixels_list[i - 1] if i > 0 else None
        next_p = pixels_list[i + 1] if i + 1 < len(pixels_list) else None
        print(f"  [{i}] {p}  prev={prev_p}  next={next_p}")

    print("\n=== Envelope calculation at corner ===")
    for i in range(max(0, corner_start - 2), min(len(pixels_list), corner_start + 8)):
        pixel = pixels_list[i]
        prev_pixel = pixels_list[i - 1] if i > 0 else None
        next_pixel = pixels_list[i + 1] if i + 1 < len(pixels_list) else None

        # Calculate direction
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
            dx, dy = 1, 0

        if dx != 0:
            dx = 1 if dx > 0 else -1
        if dy != 0:
            dy = 1 if dy > 0 else -1

        perp_left_x, perp_left_y = -dy, dx
        perp_right_x, perp_right_y = dy, -dx

        x, y = pixel
        left = (x + perp_left_x, y + perp_left_y)
        right = (x + perp_right_x, y + perp_right_y)

        print(f"  {pixel}  dir=({dx}, {dy})  left={left}  right={right}")


if __name__ == "__main__":
    analyze_envelope_corners()
