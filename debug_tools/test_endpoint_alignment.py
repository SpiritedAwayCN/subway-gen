"""Test endpoint alignment in infer_pixel_infos."""
from __future__ import annotations

from bezier_curve import BezierCurveGenerator
from rail_orientation import infer_pixel_infos


def test_endpoint_alignment() -> None:
    """Verify that pixel sequence respects anchor point order."""
    generator = BezierCurveGenerator()
    
    # Define curve with specific start and end points
    start_anchor = (20, 120)
    end_anchor = (130, 70)
    
    generator.add_curve(
        [
            {"anchor": start_anchor, "control_out": (45, 120)},
            {"anchor": (75, 92), "control_in": (45, 112), "control_out": (95, 70)},
            {"anchor": end_anchor, "control_in": (105, 82)},
        ]
    )
    
    # Get the first curve object
    curve = generator.curves_list[0]
    
    # Check rail endpoints
    rail_pixels = curve.rail.get_pixels()
    first_rail = rail_pixels[0]
    last_rail = rail_pixels[-1]
    
    print(f"Anchor points:")
    print(f"  Start: {start_anchor}")
    print(f"  End:   {end_anchor}")
    print()
    print(f"Rail pixel sequence:")
    print(f"  First pixel: {first_rail} {'✓ matches start' if first_rail == start_anchor else '✗ mismatch'}")
    print(f"  Last pixel:  {last_rail} {'✓ matches end' if last_rail == end_anchor else '✗ mismatch'}")
    print()
    
    # Test without endpoint alignment (legacy behavior)
    pixel_set = set(rail_pixels)
    unaligned = infer_pixel_infos(pixel_set)
    print(f"Without alignment:")
    print(f"  First: ({unaligned[0].x}, {unaligned[0].y})")
    print(f"  Last:  ({unaligned[-1].x}, {unaligned[-1].y})")
    print()
    
    # Test with endpoint alignment
    aligned = infer_pixel_infos(pixel_set, start_point=start_anchor, end_point=end_anchor)
    print(f"With alignment:")
    print(f"  First: ({aligned[0].x}, {aligned[0].y}) {'✓ matches start' if (aligned[0].x, aligned[0].y) == start_anchor else '✗ mismatch'}")
    print(f"  Last:  ({aligned[-1].x}, {aligned[-1].y}) {'✓ matches end' if (aligned[-1].x, aligned[-1].y) == end_anchor else '✗ mismatch'}")
    
    # Verify count is the same
    if len(rail_pixels) == len(aligned):
        print(f"\n✓ Pixel count preserved: {len(rail_pixels)}")
    else:
        print(f"\n✗ Pixel count mismatch: {len(rail_pixels)} vs {len(aligned)}")


if __name__ == "__main__":
    test_endpoint_alignment()
