#!/usr/bin/env python3
# Original GhostTrack code by HUNX04 / HunxByts — https://github.com/HunxByts/GhostTrack
# The author asks that derivatives credit the original account (see README).
#
# v3 rework: the logic now lives in the `ghosttrack` package (modular, tested,
# batch mode, result export). This file stays as the familiar entry point.

"""GhostTrack launcher — interactive menu by default, CLI flags for scripting."""

from ghosttrack.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
