"""Username availability scan across social platforms (parallel, timeout-safe)."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import requests

from spectertrace import config
from spectertrace.errors import InvalidTargetError


@dataclass(frozen=True)
class Site:
    name: str
    url: str  # must contain "{username}"

    def for_user(self, username: str) -> str:
        return self.url.format(username=username)


# Curated list: original sites minus dead/duplicates (Periscope, StumbleUpon,
# double Snapchat) plus widely used modern platforms.
SITES: tuple[Site, ...] = (
    Site("Facebook", "https://www.facebook.com/{username}"),
    Site("Twitter", "https://twitter.com/{username}"),
    Site("Instagram", "https://www.instagram.com/{username}"),
    Site("LinkedIn", "https://www.linkedin.com/in/{username}"),
    Site("GitHub", "https://github.com/{username}"),
    Site("GitLab", "https://gitlab.com/{username}"),
    Site("Reddit", "https://www.reddit.com/user/{username}"),
    Site("Pinterest", "https://www.pinterest.com/{username}"),
    Site("Tumblr", "https://www.tumblr.com/{username}"),
    Site("YouTube", "https://www.youtube.com/@{username}"),
    Site("SoundCloud", "https://soundcloud.com/{username}"),
    Site("Snapchat", "https://www.snapchat.com/add/{username}"),
    Site("TikTok", "https://www.tiktok.com/@{username}"),
    Site("Twitch", "https://www.twitch.tv/{username}"),
    Site("Behance", "https://www.behance.net/{username}"),
    Site("Dribbble", "https://dribbble.com/{username}"),
    Site("Medium", "https://medium.com/@{username}"),
    Site("Quora", "https://www.quora.com/profile/{username}"),
    Site("Flickr", "https://www.flickr.com/people/{username}"),
    Site("Telegram", "https://t.me/{username}"),
    Site("Product Hunt", "https://www.producthunt.com/@{username}"),
    Site("Steam", "https://steamcommunity.com/id/{username}"),
    Site("Spotify", "https://open.spotify.com/user/{username}"),
    Site("npm", "https://www.npmjs.com/~{username}"),
    Site("dev.to", "https://dev.to/{username}"),
    Site("Keybase", "https://keybase.io/{username}"),
    Site("About.me", "https://about.me/{username}"),
    Site("We Heart It", "https://weheartit.com/{username}"),
    Site("Ello", "https://www.ello.co/{username}"),
)

_local = threading.local()


def _session() -> requests.Session:
    """One Session per worker thread (requests.Session is not thread-safe)."""
    session = getattr(_local, "session", None)
    if session is None:
        session = requests.Session()
        session.headers.update({"User-Agent": config.USER_AGENT})
        _local.session = session
    return session


def _request(url: str, timeout: float) -> requests.Response:
    """GET wrapper split out so tests can monkeypatch it."""
    return _session().get(url, timeout=timeout, allow_redirects=True)


def _check(site: Site, username: str, timeout: float) -> dict:
    url = site.for_user(username)
    try:
        response = _request(url, timeout)
    except requests.RequestException as exc:
        return {
            "site": site.name,
            "status": "error",
            "url": url,
            "detail": exc.__class__.__name__,
        }
    if response.status_code == 200:
        return {"site": site.name, "status": "found", "url": url, "detail": ""}
    return {
        "site": site.name,
        "status": "not_found",
        "url": url,
        "detail": f"HTTP {response.status_code}",
    }


def lookup(
    username: str | None,
    *,
    sites: tuple[Site, ...] | list[Site] = SITES,
    timeout: float | None = None,
    max_workers: int | None = None,
) -> list[dict]:
    """Check ``username`` on every site in parallel; returns per-site dicts."""
    cleaned = (username or "").strip().lstrip("@")
    if not cleaned:
        raise InvalidTargetError("Username is required (example: octocat)")
    if any(char.isspace() for char in cleaned) or "/" in cleaned:
        raise InvalidTargetError(f"'{cleaned}' is not a valid username")

    budget = timeout if timeout is not None else config.USERNAME_TIMEOUT
    workers = max_workers if max_workers is not None else config.MAX_WORKERS

    with ThreadPoolExecutor(max_workers=min(workers, len(sites))) as pool:
        return list(pool.map(lambda site: _check(site, cleaned, budget), sites))
