"""Central configuration for SpecterTrace (plus optional .env loading for API keys)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping, MutableMapping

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
ENV_FILE = ".env"

# Optional API keys (set them in .env — see .env.example):
#   IPINFO_TOKEN  — extra IP geolocation source (https://ipinfo.io/ip)
#   HIBP_API_KEY  — breach lookup for the email tracker (https://haveibeenpwned.com/API/Key)
API_KEYS = ("IPINFO_TOKEN", "HIBP_API_KEY")


def load_env(path: str | Path = ENV_FILE, environ: MutableMapping | None = None) -> set[str]:
    """Minimal .env loader: KEY=VALUE lines, '#' comments.

    Existing environment variables are never overridden. Returns the set of
    keys newly loaded. Pass ``environ`` to test without touching os.environ.
    """
    env = os.environ if environ is None else environ
    file_path = Path(path)
    if not file_path.is_file():
        return set()
    loaded: set[str] = set()
    try:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return set()
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'\"")
        if key and key not in env:
            env[key] = value
            loaded.add(key)
    return loaded


def get_api_key(name: str, environ: Mapping | None = None) -> str | None:
    """Read an API key from the environment; None when unset/blank."""
    env = os.environ if environ is None else environ
    value = str(env.get(name, "")).strip()
    return value or None
