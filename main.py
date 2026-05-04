from __future__ import annotations

from bezier_curve import BezierCurveGenerator
from debug_utils import visualize_combined_directions
from image_utils import save_matrix_as_png
from builder import build_schematic


def build_example() -> None:
    generator = BezierCurveGenerator()

    generator.add_curve(
        [   
            {"anchor": (16, 120), "control_out": (20, 120)},
            {"anchor": (20, 120), "control_out": (45, 120)},
            {"anchor": (75, 92), "control_in": (45, 112), "control_out": (95, 70)},
            {"anchor": (130, 70), "control_in": (105, 82), "control_out": (140, 70)},
            {"anchor": (140, 70), "control_in": (140, 70)},
        ],
        delta=1, # 下方曲线，外包线偏下
        offset=5,
    )
    
    generator.add_curve(
        [
            {"anchor": (16, 107), "control_out": (41, 107)},
            {"anchor": (71, 84), "control_in": (41, 104), "control_out": (91, 63)},
            {"anchor": (126, 66), "control_in": (101, 78), "control_out": (140, 66)},
            {"anchor": (140, 66), "control_in": (140, 66)},
        ],
        delta=-1, # 上方曲线，外包线偏上
        offset=5,
    )

    # generator.add_envelope(1)
    # generator.add_envelope(2)
    matrix = generator.export_matrix()
    save_matrix_as_png(matrix, "bezier_curve.png", padding=20)
    visualize_combined_directions(generator, matrix, "debug_combined_directions.png", padding=20)
    
    print("Generated bezier_curve.png and debug_combined_directions.png, now building schematic...")
    build_schematic("subway.litematic", matrix, generator)
    print("Generated subway.litematic")


if __name__ == "__main__":
    build_example()