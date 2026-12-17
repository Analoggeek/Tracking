"""Central configuration for GhostTrack."""

from __future__ import annotations

from pathlib import Path

# --- Networking -----------------------------------------------------------
REQUEST_TIMEOUT = 10.0      # seconds before any HTTP call is aborted
RDNS_TIMEOUT = 3.0          # seconds budget for reverse-DNS resolution
USERNAME_TIMEOUT = 8.0      # per-site timeout for username checks
MAX_WORKERS = 12            # parallel workers for username scan
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

# --- Phone defaults -------------------------------------------------------
DEFAULT_PHONE_REGION = "IN"  # used when a number has no +CC prefix

# --- Output ---------------------------------------------------------------
RESULTS_DIR = Path("results")
