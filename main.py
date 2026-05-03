from __future__ import annotations

from bezier_curve import BezierCurveGenerator
from debug_utils import visualize_combined_directions
from image_utils import save_matrix_as_png


def build_example() -> None:
    generator = BezierCurveGenerator()

    generator.add_curve(
        [
            {"anchor": (20, 120), "control_out": (45, 120)},
            {"anchor": (75, 92), "control_in": (45, 112), "control_out": (95, 70)},
            {"anchor": (130, 70), "control_in": (105, 82)},
        ]
    )
    
    # generator.add_curve(
    #     [
    #         {"anchor": (20, 100), "control_out": (45, 100)},
    #         {"anchor": (75, 72), "control_in": (45, 92), "control_out": (95, 50)},
    #         {"anchor": (130, 50), "control_in": (105, 62)},
    #     ]
    # )

    # generator.add_curve(
    #     [
    #         {"anchor": (45, 90), "control_out": (170, 88)},
    #         # {"anchor": (105, 62), "control_in": (172, 78), "control_out": (115, 54)},
    #         {"anchor": (170, 48), "control_in": (115, 54)},
    #     ]
    # )

    generator.add_envelope(1)
    generator.add_envelope(2)
    pixel_infos = generator.export_pixel_infos()
    matrix = generator.export_matrix()
    save_matrix_as_png(matrix, "bezier_curve.png", padding=20)
    visualize_combined_directions(generator, pixel_infos, "debug_combined_directions.png", padding=20)


if __name__ == "__main__":
    build_example()