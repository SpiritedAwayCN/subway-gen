# Debug Tools

This directory contains debugging and analysis scripts used during development and troubleshooting of the subway-gen project.

## Contents

### Analysis Scripts

- **analyze_corner.py**: Analyzes envelope pixel calculations at curve corners
- **verify_all_corners.py**: Finds and verifies envelope continuity at all corners in a multi-corner curve
- **test_corner_continuity.py**: Tests whether envelope pixels form continuous lines at horizontal-to-vertical transitions

### Debug Utilities

- **debug_envelope.py**: Visualizes envelope pixel generation to detect discontinuities
- **CORNER_FIX_REPORT.md**: Detailed report on the envelope corner discontinuity problem and its solution

### Generated Outputs

- **debug_envelope.png**: Visualization of envelope pixels showing discontinuities
- **debug_directions.png**: Debug visualization of rail directions
- **test_corner_fix.png**: Test output showing fixed corner envelopes

## Usage

These scripts can be run from the project root directory:

```bash
python debug_tools/analyze_corner.py
python debug_tools/verify_all_corners.py
python debug_tools/test_corner_continuity.py
python debug_tools/debug_envelope.py
```

All scripts automatically adjust their import paths to reference the parent directory modules.

## Problem Fixed

These tools were created to debug and fix the **envelope corner discontinuity** issue where sleeper lines (envelopes) were missing pixels at curve corners. The fix involved modifying the `_compute_envelope_for_sequence()` method in `bezier_curve.py` to:

1. Detect direction changes (corners)
2. Compute envelopes for both incoming and outgoing directions
3. Add diagonal bridging pixels to ensure continuity

See CORNER_FIX_REPORT.md for detailed technical information.
