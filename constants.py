from math import sqrt
import datetime

ENVELOPE_CONFLICT_VALUE = 999
POWERED_RAIL_VALUE = -1
POWERED_RAIL_ENVELOPE_VALUE = 998
POWERED_RAIL_INTERVAL_DIVISOR = 12.0
RAIL_CORNER_LENGTH = sqrt(2) / 2

author = "Spirited_Away_"
description = "Auto-generate Bézier curve rails and envelopes for Minecraft subway systems."
sche_name = "rail_curve" + datetime.datetime.now().strftime("_%Y%m%d_%H%M%S")

minecraft_dataversion = 3700
version = 6
subversion = 1