"""Tests for the username tracker (network layer monkeypatched)."""

from __future__ import annotations

import pytest
import requests

from spectertrace.errors import InvalidTargetError
from spectertrace.trackers import username


class _Resp:
    def __init__(self, status_code: int):
        self.status_code = status_code


# --- site list invariants ---------------------------------------------------

def test_site_names_unique():
    names = [site.name for site in username.SITES]
    assert len(names) == len(set(names))


def test_site_urls_unique_and_have_placeholder():
    urls = [site.url for site in username.SITES]
    assert len(urls) == len(set(urls))
    for site in username.SITES:
        assert "{username}" in site.url
        assert site.url.startswith("https://")


def test_dead_sites_removed():
    names = {site.name for site in username.SITES}
    assert "Periscope" not in names
    assert "StumbleUpon" not in names


# --- lookup behaviour -------------------------------------------------------

def test_lookup_statuses(monkeypatch):
    def fake_request(url, timeout):
        assert timeout > 0
        if "github.com" in url:
            return _Resp(200)
        if "twitter.com" in url:
            raise requests.Timeout("too slow")
        return _Resp(404)

    monkeypatch.setattr(username, "_request", fake_request)
    results = username.lookup("octocat")
    by_site = {row["site"]: row for row in results}

    assert len(results) == len(username.SITES)
    assert by_site["GitHub"]["status"] == "found"
    assert by_site["Twitter"]["status"] == "error"
    assert by_site["Twitter"]["detail"] == "Timeout"
    assert by_site["Reddit"]["status"] == "not_found"


def test_lookup_strips_at_prefix(monkeypatch):
    seen = []

    def fake_request(url, timeout):
        seen.append(url)
        return _Resp(404)

    monkeypatch.setattr(username, "_request", fake_request)
    username.lookup("@octocat")
    assert any("github.com/octocat" in url for url in seen)
    assert not any("github.com/@octocat" in url for url in seen)


def test_lookup_empty_raises():
    with pytest.raises(InvalidTargetError):
        username.lookup("  ")


def test_lookup_rejects_spaces_and_slashes():
    with pytest.raises(InvalidTargetError):
        username.lookup("bad name")
    with pytest.raises(InvalidTargetError):
        username.lookup("evil/../path")


def test_lookup_small_site_subset(monkeypatch):
    monkeypatch.setattr(username, "_request", lambda url, timeout: _Resp(404))
    results = username.lookup("anyone", sites=username.SITES[:2])
    assert len(results) == 2
    assert all(row["status"] == "not_found" for row in results)
