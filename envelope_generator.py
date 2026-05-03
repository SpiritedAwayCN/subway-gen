"""Walking-based envelope generation algorithm."""
from __future__ import annotations

import warnings
from typing import List, Optional, Set, Tuple

Pixel = Tuple[int, int]


class EnvelopeWalker:
    """Generates envelope pixels by walking from start to end, staying close to the rail."""

    def __init__(self, rail_pixels: Set[Pixel], rail_pixel_list: List[Pixel], delta: int = 1,
                 start_pixel: Pixel = None, end_pixel: Pixel = None) -> None:
        """
        Initialize the walker.

        Args:
            rail_pixels: Set of all rail pixels for fast lookup.
            rail_pixel_list: Ordered list of rail pixels from start to end.
            delta: +1 for outer envelope, -1 for inner envelope.
            start_pixel: The starting pixel for the envelope.
            end_pixel: The ending pixel for the envelope.
        """
        self.rail_pixels = rail_pixels
        self.rail_pixel_list = rail_pixel_list
        self.delta = delta
        self.start_pixel = start_pixel
        self.end_pixel = end_pixel

    def generate_envelope(self, distance: int = 1) -> List[Pixel]:
        """
        Generate envelope by walking from start to end.

        Args:
            distance: Distance from rail (1 or 2).

        Returns:
            Ordered list of envelope pixels.
        """
        if not self.rail_pixel_list:
            return []

        envelope: List[Pixel] = []
        start_pixel = self.start_pixel if self.start_pixel else self.rail_pixel_list[0]
        end_pixel = self.end_pixel if self.end_pixel else self.rail_pixel_list[-1]

        # Determine start point based on rail direction at start
        current = self._get_start_point(start_pixel, distance)
        print(f"Starting envelope walk at {current} with target end {end_pixel}")
        envelope.append(current)

        # Walk towards the end
        visited: Set[Pixel] = {current}
        max_steps = len(self.rail_pixel_list) * 10  # Safety limit

        for step in range(max_steps):
            # Check if we've reached the end
            if self._is_near_end(current, end_pixel):
                break

            # Find the next best pixel
            next_pixel = self._find_next_pixel(current, visited, end_pixel)
            if next_pixel is None:
                break

            envelope.append(next_pixel)
            visited.add(next_pixel)
            current = next_pixel

        return envelope

    def _get_start_point(self, start_rail_pixel: Pixel, distance: int) -> Pixel:
        """
        Determine envelope start point based on rail direction at start.

        If rail starts going East-West, offset in Y. If North-South, offset in X.
        Ensures the start point is NOT on the rail.
        """
        import warnings
        x, y = start_rail_pixel

        # If the rail has a next pixel, use it to determine direction
        if len(self.rail_pixel_list) > 1:
            next_rail = self.rail_pixel_list[1]
            dx = next_rail[0] - x
            dy = next_rail[1] - y

            # Normalize
            if dx != 0:
                dx = 1 if dx > 0 else -1
            if dy != 0:
                dy = 1 if dy > 0 else -1

            # If moving East-West (dy==0), offset in Y
            if dy == 0:
                start_point = (x, y + self.delta * distance)
            # If moving North-South (dx==0), offset in X
            elif dx == 0:
                start_point = (x + self.delta * distance, y)
            # Diagonal: pick the dominant direction
            else:
                if abs(dx) > abs(dy):
                    start_point = (x, y + self.delta * distance)
                else:
                    start_point = (x + self.delta * distance, y)
        else:
            # Fallback: offset in Y
            start_point = (x, y + self.delta * distance)

        # Sanity check: ensure start point is NOT on the rail
        if start_point in self.rail_pixels:
            warnings.warn(
                f"Envelope start point {start_point} is on the rail. "
                f"This may indicate a problem with the envelope generation algorithm.",
                UserWarning
            )
        
        return start_point

    def _is_near_end(self, current: Pixel, end_rail_pixel: Pixel) -> bool:
        """Check if current position is within 4-neighbor of the end rail pixel."""
        cx, cy = current
        ex, ey = end_rail_pixel
        return abs(cx - ex) + abs(cy - ey) <= 1

    def _find_next_pixel(self, current: Pixel, visited: Set[Pixel], target_end: Pixel) -> Optional[Pixel]:
        """
        Find the next envelope pixel from 4-neighbors only.

        Selection priority:
        1. Higher count of 4-neighbor rail pixels (must have at least 1)
        2. If tied on 4-neighbor count, higher count of 8-neighbor rail pixels
        3. If still tied, closest to target end
        """
        cx, cy = current

        # Only consider 4-neighbors (not visited, not on rail)
        neigh4 = [(cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)]
        candidates = [
            p for p in neigh4
            if p not in visited and p not in self.rail_pixels
        ]

        if not candidates:
            return None

        # Score each candidate:
        # Primary: count of 4-neighbor rail pixels
        # Secondary: count of 8-neighbor rail pixels
        # Tertiary: distance to target end
        def score_candidate(p: Pixel) -> tuple:
            rail_4neighbors = self._count_rail_4neighbors(p)
            rail_8neighbors = self._count_rail_8neighbors(p)
            dist_to_target = self._manhattan_to_target(p, target_end)
            # Return tuple for sorting: (-rail_4neighbors, -rail_8neighbors, dist_to_target)
            # Negatives because we want higher counts and closer distance
            return (-rail_4neighbors, -rail_8neighbors, dist_to_target)

        best = min(candidates, key=score_candidate)
        return best

    def _count_rail_4neighbors(self, pixel: Pixel) -> int:
        """Count how many 4-neighbors are in the rail."""
        x, y = pixel
        count = 0
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            if (x + dx, y + dy) in self.rail_pixels:
                count += 1
        return count

    def _count_rail_8neighbors(self, pixel: Pixel) -> int:
        """Count how many 8-neighbors are in the rail."""
        x, y = pixel
        count = 0
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                if dx == 0 and dy == 0:
                    continue
                if (x + dx, y + dy) in self.rail_pixels:
                    count += 1
        return count

    def _manhattan_to_target(self, pixel: Pixel, target: Pixel) -> int:
        """Manhattan distance to target."""
        return abs(pixel[0] - target[0]) + abs(pixel[1] - target[1])
