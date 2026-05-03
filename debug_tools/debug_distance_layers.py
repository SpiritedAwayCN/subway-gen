from __future__ import annotations

import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from bezier_curve import BezierCurveGenerator
from image_utils import save_matrix_as_png


def _component_count(points: set[tuple[int, int]]) -> int:
    remaining = set(points)
    count = 0

    while remaining:
        count += 1
        start = remaining.pop()
        stack = [start]

        while stack:
            x, y = stack.pop()
            for neighbor in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    stack.append(neighbor)

    return count


def main() -> None:
    generator = BezierCurveGenerator()
    generator.add_curve(
        [
            {"anchor": (50, 50), "control_out": (50, 50)},
            {"anchor": (100, 50), "control_in": (100, 50), "control_out": (100, 50)},
            {"anchor": (100, 100), "control_in": (100, 100)},
        ]
    )

    generator.add_envelope(1)
    generator.add_envelope(2)

    env1 = generator.envelopes[(0, 1)]
    env2 = generator.envelopes[(0, 2)]
    curve = generator.pixels

    print("Distance-1 envelope:")
    print(f"  pixels: {len(env1)}")
    print(f"  overlaps curve: {len(env1 & curve)}")
    print(f"  components: {_component_count(env1)}")

    print("Distance-2 envelope:")
    print(f"  pixels: {len(env2)}")
    print(f"  overlaps curve: {len(env2 & curve)}")
    print(f"  overlaps distance-1: {len(env2 & env1)}")
    print(f"  components: {_component_count(env2)}")

    matrix = generator.export_matrix()
    output_path = os.path.join(SCRIPT_DIR, "debug_distance_layers.png")
    save_matrix_as_png(matrix, output_path, padding=12)
    print("Saved debug_tools/debug_distance_layers.png")


if __name__ == "__main__":
    main()
