#!/usr/bin/env python3
"""Test envelope2_inner conflict handling with multiple curves."""

from bezier_curve import BezierCurveGenerator

# Generate multiple curves that might create envelope2_inner conflicts
gen = BezierCurveGenerator()

# Curve 1
gen.add_curve(
    [
        {"anchor": (20, 120), "control_out": (45, 120)},
        {"anchor": (75, 92), "control_in": (45, 112), "control_out": (95, 70)},
        {"anchor": (130, 70), "control_in": (105, 82)},
    ]
)

# Curve 2 - positioned to potentially overlap with Curve 1's outer envelopes
gen.add_curve(
    [
        {"anchor": (20, 100), "control_out": (45, 100)},
        {"anchor": (75, 72), "control_in": (45, 92), "control_out": (95, 50)},
        {"anchor": (130, 50), "control_in": (105, 62)},
    ]
)

# Export matrix
matrix = gen.export_matrix()

# Analyze envelope IDs
envelope_values = set()
conflict_count = 0

for row in matrix:
    for val in row:
        if val >= 2 and val != 998:
            envelope_values.add(val)
        if val == 999:
            conflict_count += 1
            envelope_values.add(999)

print("=== Multi-curve Envelope ID Verification ===")
print(f"Unique envelope IDs found: {sorted([v for v in envelope_values if v not in (998, 999)])}")
print(f"Conflict markers (999) count: {conflict_count}")
print()

# Expected IDs for 2 curves:
# Curve 0: 2, 3, 4, 5 (base_id = 0*4 + 2 = 2)
# Curve 1: 6, 7, 8, 9 (base_id = 1*4 + 2 = 6)

expected = {2, 3, 4, 5, 6, 7, 8, 9}
actual = {v for v in envelope_values if v not in (998, 999)}

print("Expected IDs:")
for idx in range(2):
    base = idx * 4 + 2
    print(f"  Curve {idx}: {base} (envelope1_outer), {base+1} (envelope1_inner), {base+2} (envelope2_outer), {base+3} (envelope2_inner)")
print()

print("Verification:")
print(f"  Expected: {sorted(expected)}")
print(f"  Actual:   {sorted(actual)}")
print()

# Check mod4 consistency
print("Mod4 consistency check:")
mod4_groups = {
    0: [],
    1: [],
    2: [],
    3: [],
}

for val in sorted(actual):
    mod4_groups[val % 4].append(val)

for mod, vals in mod4_groups.items():
    if vals:
        print(f"  mod4={mod}: {vals}")

# Verify mod4 assignment
type_expected_mod4 = {
    'envelope1_outer': 2,
    'envelope1_inner': 3,
    'envelope2_outer': 0,
    'envelope2_inner': 1,
}

print()
print("Type-to-mod4 mapping verification:")
for curve_idx in range(2):
    base = curve_idx * 4 + 2
    print(f"  Curve {curve_idx}:")
    for type_name, expected_mod in type_expected_mod4.items():
        offset = ['envelope1_outer', 'envelope1_inner', 'envelope2_outer', 'envelope2_inner'].index(type_name)
        id_val = base + offset
        actual_mod = id_val % 4
        status = "✓" if actual_mod == expected_mod else "✗"
        print(f"    {type_name}: ID={id_val}, mod4={actual_mod} {status}")

print()
if actual == expected:
    print("✓ Multi-curve numbering scheme is CORRECT!")
else:
    missing = expected - actual
    extra = actual - expected
    if missing:
        print(f"✗ Missing IDs: {sorted(missing)}")
    if extra:
        print(f"✗ Extra IDs: {sorted(extra)}")

if conflict_count > 0:
    print(f"\nℹ  Found {conflict_count} envelope2_inner conflict markers (999)")
