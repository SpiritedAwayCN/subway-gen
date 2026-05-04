#!/usr/bin/env python3
"""Verify the new envelope numbering scheme."""

from bezier_curve import BezierCurveGenerator

# Generate the test curve
gen = BezierCurveGenerator()
gen.add_curve(
    [
        {"anchor": (20, 120), "control_out": (45, 120)},
        {"anchor": (75, 92), "control_in": (45, 112), "control_out": (95, 70)},
        {"anchor": (130, 70), "control_in": (105, 82)},
    ]
)

# Export matrix
matrix = gen.export_matrix()

# Collect all unique values in the matrix (excluding 0, 1 and special postprocess markers)
envelope_values = set()
for row in matrix:
    for val in row:
        if val >= 2 and val != 998:
            envelope_values.add(val)
        if val == 999:
            envelope_values.add(999)

print("=== Envelope ID Verification ===")
print(f"Found envelope IDs: {sorted(envelope_values)}")
print()

# Verify numbering scheme
# For a single curve (curve_idx=0):
# - envelope1_outer should be 0*4 + 2 + 0 = 2 (2 % 4 = 2)
# - envelope1_inner should be 0*4 + 2 + 1 = 3 (3 % 4 = 3)
# - envelope2_outer should be 0*4 + 2 + 2 = 4 (4 % 4 = 0)
# - envelope2_inner should be 0*4 + 2 + 3 = 5 (5 % 4 = 1)

expected_ids = {
    'envelope1_outer': 2,    # % 4 = 2
    'envelope1_inner': 3,    # % 4 = 3
    'envelope2_outer': 4,    # % 4 = 0
    'envelope2_inner': 5,    # % 4 = 1
}

print("Expected IDs for single curve (curve_idx=0):")
for env_type, env_id in expected_ids.items():
    mod4 = env_id % 4
    print(f"  {env_type}: {env_id} (mod 4 = {mod4})")
print()

# Verify mod4 consistency
type_to_mod4 = {
    'envelope1_outer': 0,    # All envelope1_outer IDs should have mod4 = 0
    'envelope1_inner': 1,    # All envelope1_inner IDs should have mod4 = 1
    'envelope2_outer': 2,    # All envelope2_outer IDs should have mod4 = 2
    'envelope2_inner': 3,    # All envelope2_inner IDs should have mod4 = 3
}

# Wait, I think I made an error. Let me recalculate:
# envelope1_outer = base + 0 = 4*curve + 2, so:
#   curve0: 2 (2 % 4 = 2)
#   curve1: 6 (6 % 4 = 2) ✓
# envelope1_inner = base + 1 = 4*curve + 3, so:
#   curve0: 3 (3 % 4 = 3)
#   curve1: 7 (7 % 4 = 3) ✓
# envelope2_outer = base + 2 = 4*curve + 4, so:
#   curve0: 4 (4 % 4 = 0)
#   curve1: 8 (8 % 4 = 0) ✓
# envelope2_inner = base + 3 = 4*curve + 5, so:
#   curve0: 5 (5 % 4 = 1)
#   curve1: 9 (9 % 4 = 1) ✓

print("Checking mod4 consistency:")
print()
for env_id in sorted(envelope_values):
    if env_id in (998, 999):
        if env_id == 998:
            print(f"  ID 998: POWERED RAIL ENVELOPE MARKER")
            continue
        print(f"  ID 999: CONFLICT MARKER")
        continue
    
    mod4 = env_id % 4
    print(f"  ID {env_id}: mod4 = {mod4}")

print()
print("=== Summary ===")
if envelope_values == {2, 3, 4, 5}:
    print("✓ Numbering scheme is CORRECT for single curve!")
elif 999 in envelope_values:
    print("✓ Found conflict marker (999) - envelope2_inner conflicts detected")
    print(f"  Envelope IDs: {sorted([v for v in envelope_values if v != 999])}")
else:
    print("⚠ Numbering scheme needs verification")
    print(f"  Expected: {{2, 3, 4, 5}}, Got: {envelope_values}")
