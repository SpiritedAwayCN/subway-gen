from __future__ import annotations

import colorsys
from typing import Dict, Sequence, Tuple

from PIL import Image

from constants import ENVELOPE_CONFLICT_VALUE, POWERED_RAIL_ENVELOPE_VALUE, POWERED_RAIL_VALUE


def save_matrix_as_png(
    matrix: Sequence[Sequence[int]],
    filename: str,
    padding: int = 20,
    foreground_color: Tuple[int, int, int] = (0, 0, 0),
    background_color: Tuple[int, int, int] = (255, 255, 255),
) -> None:
    """Save a matrix as a PNG image with support for multiple pixel values.
    
    Pixel value 0 = background
    Pixel value 1 = original curve (foreground_color)
    Pixel value 2+ = envelope pixels with different colors
    """
    if not matrix:
        raise ValueError("matrix cannot be empty")

    envelope_colors: Dict[int, Tuple[int, int, int]] = {
        2: (0, 255, 0),      # Green for envelope 0
        3: (0, 0, 255),      # Blue for envelope 1
        4: (255, 0, 0),      # Red for envelope 2
        5: (255, 255, 0),    # Yellow for envelope 3
        6: (255, 0, 255),    # Magenta for envelope 4
        7: (0, 255, 255),    # Cyan for envelope 5
        8: (128, 0, 128),    # Purple for envelope 6
        9: (128, 128, 0),    # Olive for envelope 7
        10: (0, 128, 128),   # Teal for envelope 8
        11: (128, 128, 128), # Gray for envelope 9
        POWERED_RAIL_VALUE: (32, 32, 32),
        POWERED_RAIL_ENVELOPE_VALUE: (255, 160, 64),
        ENVELOPE_CONFLICT_VALUE: (64, 64, 64) # Dark gray for conflicts
    }

    def envelope_color_for_value(value: int) -> Tuple[int, int, int]:
        if value in envelope_colors:
            return envelope_colors[value]

        # Deterministic fallback palette for additional envelope layers.
        # Uses evenly spaced hues and fixed saturation/value to keep colors distinct.
        hue = ((value - 2) * 0.6180339887498949) % 1.0
        saturation = 0.72
        brightness = 0.95
        red, green, blue = colorsys.hsv_to_rgb(hue, saturation, brightness)
        return (int(red * 255), int(green * 255), int(blue * 255))

    height = len(matrix)
    width = len(matrix[0])
    img = Image.new("RGB", (width + padding * 2, height + padding * 2), background_color)

    for y, row in enumerate(matrix):
        if len(row) != width:
            raise ValueError("matrix rows must have the same length")
        for x, value in enumerate(row):
            if value == 0:
                continue
            elif value == 1:
                color = foreground_color
            else:
                color = envelope_color_for_value(value)
            img.putpixel((x + padding, y + padding), color)

    img.save(filename)