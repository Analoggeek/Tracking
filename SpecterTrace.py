#!/usr/bin/env python3
"""SpecterTrace — deep OSINT toolkit.  by Analoggeek

Entry point: interactive menu by default, CLI flags for scripting,
--gui for the desktop app, --serve for the web app.
"""

from spectertrace.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
