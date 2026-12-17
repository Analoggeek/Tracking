"""Unified deep-lookup engine used by the CLI, GUI and web app.

``engine.lookup(kind, target)`` runs the right tracker, adds OSINT search
links, and (in deep mode) the heavy enrichments — RDAP for IPs, Gravatar for
emails. Batch mode passes ``deep=False`` for speed.
"""

from __future__ import annotations

import ipaddress
import re

from spectertrace import osint_links
from spectertrace.errors import InvalidTargetError
from spectertrace.trackers import email, ip, phone, username

KINDS = ("ip", "phone", "username", "email")

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_PHONEISH_RE = re.compile(r"^\+?[\d\s().\-]{6,}$")


def detect_kind(target: str) -> str:
    """Best-effort target type guess: ip / phone / email / username."""
    text = (target or "").strip()
    if not text:
        raise InvalidTargetError("Enter a target to search")
    try:
        ipaddress.ip_address(text.strip("[]"))
        return "ip"
    except ValueError:
        pass
    if "://" in text:
        return "ip"
    if _EMAIL_RE.match(text):
        return "email"
    if _PHONEISH_RE.match(text) and sum(ch.isdigit() for ch in text) >= 6:
        return "phone"
    return "username"


def lookup(kind: str, target: str, *, region: str | None = None, deep: bool = True) -> dict:
    """Run a lookup and return the enriched record (raises TrackerError)."""
    if kind == "auto":
        kind = detect_kind(target)
    if kind not in KINDS:
        raise InvalidTargetError(f"Unknown target kind '{kind}'")

    if kind == "ip":
        data: dict = ip.lookup(target, with_rdns=deep, with_rdap=deep)
        record = data
    elif kind == "phone":
        record = phone.lookup(target, region=region)
    elif kind == "email":
        record = email.lookup(target, with_gravatar=deep)
    else:  # username
        cleaned = (target or "").strip().lstrip("@")
        record = {"target": cleaned, "results": username.lookup(cleaned)}

    links = osint_links.build(kind, target, record)
    if links:
        record["osint_links"] = links
    return record
