# Distance-Layer Envelope Fix Report

## Problem
The first and second envelope layers had two issues:
- A few corner pixels in the second layer overlapped the first layer.
- The second layer could break into disconnected fragments at sharp turns.

## Root Cause
The envelope was being generated directly from local pixel neighborhoods, then sorted by position. That was not stable enough for corner geometry, and the post-processing did not enforce both of the required invariants:
- no overlap with the curve or lower envelope layers
- one connected component per envelope layer

## Fix
The envelope generation pipeline now does three things:
1. Build the candidate layer from the ordered curve path.
2. Remove any pixel that conflicts with the curve or a lower envelope layer.
3. Reconnect any remaining fragments with shortest 4-neighbor paths that avoid blocked pixels.

For distance 2, the blocked set includes the curve plus distance 1, so the second layer is effectively expanded outside the first layer instead of reusing inner pixels.

## Verification
The debug script in this folder checks the L-shaped corner case and confirms:
- distance 1 does not overlap the curve
- distance 2 does not overlap the curve
- distance 2 does not overlap distance 1
- both layers remain 4-connected

## Files
- `debug_distance_layers.py`
- `debug_distance_layers.png`
