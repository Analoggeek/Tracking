"""Error hierarchy for SpecterTrace.

All errors that users are allowed to see derive from TrackerError so the
CLI/menu can catch one type and print a clean, friendly message.
"""

from __future__ import annotations


class TrackerError(Exception):
    """Base error whose message is safe to show to the user."""


class InvalidTargetError(TrackerError):
    """The supplied target (IP / phone / username / file) is missing or malformed."""


class NetworkError(TrackerError):
    """A remote service is unreachable, timed out, or refused the query."""
