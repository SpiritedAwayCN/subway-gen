from __future__ import annotations

from bezier_curve import BezierCurveGenerator
from debug_utils import visualize_combined_directions
from image_utils import save_matrix_as_png
from builder import build_schematic
import constants as c


def build_example() -> None:
    generator = BezierCurveGenerator()

    # generator.add_curve(
    #     [   
    #         {"anchor": (16, 120), "control_out": (20, 120)},
    #         {"anchor": (20, 120), "control_out": (45, 120)},
    #         {"anchor": (75, 92), "control_in": (45, 112), "control_out": (95, 70)},
    #         {"anchor": (130, 70), "control_in": (105, 82), "control_out": (140, 70)},
    #         {"anchor": (140, 70), "control_in": (140, 70)},
    #     ],
    #     delta=1, # 下方曲线，外包线偏下
    #     offset=5,
    # )
    
    # generator.add_curve(
    #     [
    #         {"anchor": (16, 107), "control_out": (41, 107)},
    #         {"anchor": (71, 84), "control_in": (41, 104), "control_out": (91, 63)},
    #         {"anchor": (126, 66), "control_in": (101, 78), "control_out": (140, 66)},
    #         {"anchor": (140, 66), "control_in": (140, 66)},
    #     ],
    #     delta=-1, # 上方曲线，外包线偏上
    #     offset=5,
    # )
    
    generator.add_curve(
        [   
            {"anchor": (-2318, -1720)},
            {"anchor": (-2318, -1724), "control_out": (-2318, -1759)},
            {"anchor": (-2358, -1764), "control_in": (-2323, -1764)},
            {"anchor": (-2362, -1764)},
        ],
        delta=1,
        offset=3,
    )
    
    generator.add_curve(
        [   
            # {"anchor": (-2268, 285)},
            {"anchor": (-2322, -1720), "control_out": (-2322, -1755)},
            {"anchor": (-2362, -1760), "control_in": (-2327, -1760)},
            # {"anchor": (-2322, 231)},
        ],
        delta=-1,
        offset=3,
    )
    
    # generator.add_curve(
    #     [
    #         {"anchor": (16, 107), "control_out": (41, 107)},
    #         {"anchor": (71, 84), "control_in": (41, 104), "control_out": (91, 63)},
    #         {"anchor": (126, 66), "control_in": (101, 78), "control_out": (140, 66)},
    #         {"anchor": (140, 66), "control_in": (140, 66)},
    #     ],
    #     delta=-1, # 上方曲线，外包线偏上
    #     offset=5,
    # )

    # generator.add_envelope(1)
    # generator.add_envelope(2)
    matrix = generator.export_matrix()
    # save_matrix_as_png(matrix, "bezier_curve.png", padding=20)
    visualize_combined_directions(generator, matrix, "debug_combined_directions.png", padding=20)
    
    # user confirm
    print("Please check debug_combined_directions.png to confirm the curve looks correct. If not, please adjust the control points and try again.")
    print(f"export_matrix crop offsets (推荐原点): x={generator.export_min_x}, z={generator.export_min_y}")
    input("Press Enter to continue...")
    
    file_name = c.sche_name + '.litematic'
    print("Generated debug_combined_directions.png, now building schematic...")
    build_schematic(file_name, matrix, generator)
    print("Generated " + file_name)


if __name__ == "__main__":
    build_example()