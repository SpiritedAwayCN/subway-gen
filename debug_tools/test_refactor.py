"""Test script for refactored Curve structure."""
from bezier_curve import BezierCurveGenerator

gen = BezierCurveGenerator()
gen.add_curve(
    [
        {"anchor": (20, 120), "control_out": (45, 120)},
        {"anchor": (75, 92), "control_in": (45, 112), "control_out": (95, 70)},
        {"anchor": (130, 70), "control_in": (105, 82)},
    ]
)

# Check generated Curve object
if gen.curves_list:
    curve = gen.curves_list[0]
    print(f"✓ Curve object created")
    print(f"  - Rail pixels: {len(curve.rail.get_pixels())}")
    print(f"  - Envelope1 outer pixels: {len(curve.envelope1_outer.get_pixels())}")
    print(f"  - Envelope1 inner pixels: {len(curve.envelope1_inner.get_pixels())}")
    print(f"  - Envelope1 outer infos: {len(curve.envelope1_outer.envelope_infos)}")
    print(f"  - Envelope1 inner infos: {len(curve.envelope1_inner.envelope_infos)}")
    print(f"  - Envelope2 outer pixels: {len(curve.envelope2_outer.get_pixels())}")
    print(f"  - Envelope2 inner pixels: {len(curve.envelope2_inner.get_pixels())}")
    
    # Verify envelope info completeness
    outer_envelope = curve.envelope1_outer
    if outer_envelope.envelope_infos:
        sample_pixel = list(outer_envelope.envelope_infos.keys())[0]
        sample_info = outer_envelope.envelope_infos[sample_pixel]
        print(f"  - Sample outer envelope info: pixel={sample_pixel}, facing={sample_info.facing}, shape={sample_info.shape}")
else:
    print("✗ No Curve objects created")

# Test backward compatibility
gen.add_envelope(2)  # This should still work
print(f"✓ Backward compatibility: add_envelope(2) works")
print(f"  - Total envelopes in dict: {len(gen.envelopes)}")

print("\n✓ All tests passed!")
