"""Tests for the email tracker (DNS + HIBP network layers monkeypatched)."""

from __future__ import annotations

import pytest

from spectertrace import config
from spectertrace.errors import InvalidTargetError
from spectertrace.trackers import email


class _Resp:
    def __init__(self, status_code: int, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


# --- normalize -------------------------------------------------------------

def test_normalize_lowercases_domain():
    local, domain = email.normalize("SomeUser@GMAIL.com")
    assert domain == "gmail.com"
    assert local == "SomeUser"


@pytest.mark.parametrize("bad", ["", "   ", "notanemail", "a@b", "@x.com", "a b@c.com", "a@.com"])
def test_normalize_rejects_bad_input(bad):
    with pytest.raises(InvalidTargetError):
        email.normalize(bad)


# --- lookup -----------------------------------------------------------------

def test_lookup_gmail_no_key(monkeypatch):
    monkeypatch.setattr(email, "_mx_lookup", lambda d, t: (["gmail-smtp-in.l.google.com"], ""))
    monkeypatch.delenv("HIBP_API_KEY", raising=False)
    data = email.lookup("someone@gmail.com")
    assert data["provider"] == "Google Gmail"
    assert data["disposable"] is False
    assert data["has_mx"] is True
    assert data["mx_servers"] == ["gmail-smtp-in.l.google.com"]
    assert data["breaches"] is None
    assert "HIBP_API_KEY" in data["breach_note"]


def test_lookup_custom_domain_disposable(monkeypatch):
    monkeypatch.setattr(email, "_mx_lookup", lambda d, t: (["mail.x.com"], ""))
    data = email.lookup("signup@mailinator.com")
    assert data["disposable"] is True
    assert data["provider"] == "Custom / corporate domain"


def test_lookup_mx_failure_note(monkeypatch):
    monkeypatch.setattr(email, "_mx_lookup", lambda d, t: ([], "domain does not exist (NXDOMAIN)"))
    data = email.lookup("nobody@doesnotexist-xyz123.com")
    assert data["has_mx"] is False
    assert "NXDOMAIN" in data["mx_note"]


def test_lookup_breach_hits(monkeypatch):
    monkeypatch.setattr(email, "_mx_lookup", lambda d, t: (["mx.y.com"], ""))
    monkeypatch.setattr(
        email, "_hibp_get", lambda url, key, timeout: _Resp(200, [{"Name": "Adobe"}, {"Name": "LinkedIn"}])
    )
    data = email.lookup("victim@y.com", hibp_key="test-key")
    assert data["breaches"] == ["Adobe", "LinkedIn"]
    assert data["breach_count"] == 2


def test_lookup_breach_none_found(monkeypatch):
    monkeypatch.setattr(email, "_mx_lookup", lambda d, t: (["mx.y.com"], ""))
    monkeypatch.setattr(email, "_hibp_get", lambda url, key, timeout: _Resp(404))
    data = email.lookup("clean@y.com", hibp_key="test-key")
    assert data["breaches"] == []
    assert data["breach_count"] == 0


def test_lookup_breach_bad_key(monkeypatch):
    monkeypatch.setattr(email, "_mx_lookup", lambda d, t: (["mx.y.com"], ""))
    monkeypatch.setattr(email, "_hibp_get", lambda url, key, timeout: _Resp(403))
    data = email.lookup("someone@y.com", hibp_key="wrong")
    assert data["breaches"] is None
    assert "401/403" in data["breach_note"]


def test_lookup_empty_input_raises():
    with pytest.raises(InvalidTargetError):
        email.lookup("")


def test_lookup_uses_config_key(monkeypatch):
    monkeypatch.setattr(email, "_mx_lookup", lambda d, t: (["mx.y.com"], ""))
    monkeypatch.setattr(config, "get_api_key", lambda name, environ=None: "cfg-key")
    seen = {}

    def fake_hibp(url, key, timeout):
        seen["key"] = key
        return _Resp(404)

    monkeypatch.setattr(email, "_hibp_get", fake_hibp)
    data = email.lookup("x@y.com")  # no explicit hibp_key → falls back to config
    assert seen["key"] == "cfg-key"
    assert data["breaches"] == []
