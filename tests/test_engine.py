"""Tests for the unified lookup engine (trackers monkeypatched)."""

from __future__ import annotations

import pytest

from spectertrace import engine
from spectertrace.errors import InvalidTargetError


def test_detect_kind_ip():
    assert engine.detect_kind("8.8.8.8") == "ip"
    assert engine.detect_kind("2001:4860:4860::8888") == "ip"
    assert engine.detect_kind("https://1.1.1.1/x") == "ip"


def test_detect_kind_email():
    assert engine.detect_kind("Name@Gmail.com") == "email"


def test_detect_kind_phone():
    assert engine.detect_kind("+919876543210") == "phone"
    assert engine.detect_kind("98765 43210") == "phone"


def test_detect_kind_username():
    assert engine.detect_kind("octocat") == "username"
    assert engine.detect_kind("@some_user") == "username"


def test_detect_kind_empty_raises():
    with pytest.raises(InvalidTargetError):
        engine.detect_kind("   ")


def test_lookup_auto_ip_attaches_links(monkeypatch):
    fake = {"ip": "8.8.8.8", "country": "US", "city": "X"}

    def fake_lookup(target, **kwargs):
        assert kwargs.get("with_rdap") is True  # deep mode
        return dict(fake)

    monkeypatch.setattr("spectertrace.trackers.ip.lookup", fake_lookup)
    record = engine.lookup("auto", "8.8.8.8")
    assert record["ip"] == "8.8.8.8"
    assert record["osint_links"]
    assert any("shodan" in link["url"].lower() for link in record["osint_links"])


def test_lookup_batch_mode_skips_enrichment(monkeypatch):
    def fake_lookup(target, **kwargs):
        assert kwargs.get("with_rdap") is False
        assert kwargs.get("with_rdns") is False
        return {"ip": "1.1.1.1"}

    monkeypatch.setattr("spectertrace.trackers.ip.lookup", fake_lookup)
    record = engine.lookup("ip", "1.1.1.1", deep=False)
    assert record["osint_links"]  # links are free and always attached


def test_lookup_username_wraps_results(monkeypatch):
    monkeypatch.setattr(
        "spectertrace.trackers.username.lookup",
        lambda name, **kwargs: [{"site": "GitHub", "status": "found", "url": "u"}],
    )
    record = engine.lookup("username", "@octocat")
    assert record["target"] == "octocat"
    assert len(record["results"]) == 1
    assert record["osint_links"]


def test_lookup_unknown_kind_raises(monkeypatch):
    with pytest.raises(InvalidTargetError):
        engine.lookup("bogus", "x")
