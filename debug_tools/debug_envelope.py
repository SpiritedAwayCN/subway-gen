from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from bezier_curve import BezierCurveGenerator
from image_utils import save_matrix_as_png


def debug_envelope_corners() -> None:
    """Visualize envelope pixels to detect corner discontinuities."""
    generator = BezierCurveGenerator()

    # Simple L-shaped curve with a clear corner
    generator.add_curve(
        [
            {"anchor": (50, 50), "control_out": (50, 50)},
            {"anchor": (100, 50), "control_in": (100, 50), "control_out": (100, 50)},
            {"anchor": (100, 100), "control_in": (100, 100)},
        ]
    )

    generator.add_envelope()
    matrix = generator.export_matrix()

    # Print detailed matrix info
    print("Matrix values:")
    for row_idx, row in enumerate(matrix):
        print(f"Row {row_idx}: {row}")

    print(f"\nMatrix dimensions: {len(matrix)} rows x {len(matrix[0]) if matrix else 0} cols")
    
    # Count pixels by type
    curve_pixels = sum(1 for row in matrix for val in row if val == 1)
    envelope_pixels = sum(1 for row in matrix for val in row if val >= 2)
    print(f"Curve pixels: {curve_pixels}, Envelope pixels: {envelope_pixels}")

    # Save visualization
    save_matrix_as_png(matrix, "debug_envelope.png", padding=10)
    print("Saved to debug_envelope.png")

    # Print pixel lists for manual inspection
    print("\n--- Curve pixels (sorted) ---")
    curve_set = set()
    envelope_set = set()
    for y, row in enumerate(matrix):
        for x, val in enumerate(row):
            if val == 1:
                curve_set.add((x, y))
            elif val >= 2:
                envelope_set.add((x, y))

    for px in sorted(curve_set):
        print(f"  Curve: {px}")
    
    print("\n--- Envelope pixels (sorted) ---")
    for px in sorted(envelope_set):
        print(f"  Envelope: {px}")


if __name__ == "__main__":
    debug_envelope_corners()
