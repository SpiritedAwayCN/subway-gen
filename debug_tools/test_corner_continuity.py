from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from bezier_curve import BezierCurveGenerator


def test_corner_continuity() -> None:
    """Test if envelope pixels are continuous at corners."""
    generator = BezierCurveGenerator()

    # Simple L-shaped curve
    generator.add_curve(
        [
            {"anchor": (50, 50), "control_out": (50, 50)},
            {"anchor": (100, 50), "control_in": (100, 50), "control_out": (100, 50)},
            {"anchor": (100, 100), "control_in": (100, 100)},
        ]
    )

    generator.add_envelope()
    matrix = generator.export_matrix()

    # Extract bounding box for analysis
    min_x = min(min(x for x, _ in generator.pixels), min(x for env in generator.envelopes.values() for x, _ in env))
    min_y = min(min(y for _, y in generator.pixels), min(y for env in generator.envelopes.values() for _, y in env))

    # Analyze connectivity at corner (around 100, 50)
    envelope_pixels = set()
    for env_set in generator.envelopes.values():
        envelope_pixels.update(env_set)

    print("=== Checking envelope continuity at horizontal-to-vertical corner ===")
    print()

    # Check horizontal section right side (above the curve)
    print("Horizontal section right side (envelope above curve):")
    for x in range(96, 102):
        y = 49
        if (x, y) in envelope_pixels:
            print(f"  ({x:3}, {y:3}) ✓ envelope")
        elif (x, y) in generator.pixels:
            print(f"  ({x:3}, {y:3}) - curve")
        else:
            print(f"  ({x:3}, {y:3}) × missing")

    print()
    print("Vertical section right side (envelope to the right of curve):")
    for y in range(49, 55):
        x = 101
        if (x, y) in envelope_pixels:
            print(f"  ({x:3}, {y:3}) ✓ envelope")
        elif (x, y) in generator.pixels:
            print(f"  ({x:3}, {y:3}) - curve")
        else:
            print(f"  ({x:3}, {y:3}) × missing")

    print()
    print("Checking corner pixel connectivity:")

    # Check if (101, 49) or (101, 50) or diagonal at (101, 51) forms a connection
    corner_connectors = [(101, 49), (101, 50), (101, 51)]
    for px in corner_connectors:
        if px in envelope_pixels:
            print(f"  {px} ✓ present (connects horizontal and vertical envelopes)")
        else:
            print(f"  {px} × missing")

    print()
    print(f"Total envelope pixels: {len(envelope_pixels)}")
    print(f"Total curve pixels: {len(generator.pixels)}")


if __name__ == "__main__":
    test_corner_continuity()
