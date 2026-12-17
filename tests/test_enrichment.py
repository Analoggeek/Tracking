"""Tests for deep enrichments: RDAP (IP) and Gravatar (email)."""

from __future__ import annotations

from spectertrace.trackers import email, ip

RDAP_PAYLOAD = {
    "handle": "GOGL",
    "name": "Google LLC",
    "country": "US",
    "type": "IPv4",
    "startAddress": "8.8.8.0",
    "endAddress": "8.8.8.255",
    "status": ["active"],
    "port43": "whois.arin.net",
    "entities": [
        {
            "roles": ["abuse"],
            "vcardArray": [
                "vcard",
                [
                    ["version", {}, "text", "4.0"],
                    ["fn", {}, "text", "Google LLC"],
                    ["email", {}, "text", "network-abuse@google.com"],
                ],
            ],
        }
    ],
}


# --- RDAP -------------------------------------------------------------------

def test_rdap_enrich_extracts_handle_and_abuse_email(monkeypatch):
    monkeypatch.setattr(ip, "_rdap_fetch", lambda url, timeout: RDAP_PAYLOAD)
    info = ip.rdap_enrich("8.8.8.8")
    assert info["handle"] == "GOGL"
    assert info["start_address"] == "8.8.8.0"
    assert info["abuse_emails"] == ["network-abuse@google.com"]


def test_rdap_enrich_never_raises(monkeypatch):
    import requests

    def _boom(url, timeout):
        raise requests.ConnectionError("blocked")

    monkeypatch.setattr(ip, "_rdap_fetch", _boom)
    info = ip.rdap_enrich("8.8.8.8")
    assert info["error"]
    assert "ConnectionError" in info["error"]


def test_lookup_with_rdap_attaches_block(monkeypatch):
    geo = {
        "success": True, "ip": "8.8.8.8", "country": "United States", "city": "Mountain View",
        "region": "California",
    }
    monkeypatch.setattr(ip, "_fetch", lambda url, timeout: geo)
    monkeypatch.setattr(ip, "_rdap_fetch", lambda url, timeout: RDAP_PAYLOAD)
    result = ip.lookup("8.8.8.8", with_rdns=False, with_rdap=True)
    assert result["rdap"]["handle"] == "GOGL"


def test_lookup_without_rdap_keeps_block_absent(monkeypatch):
    geo = {"success": True, "ip": "8.8.8.8", "country": "United States", "city": "M"}
    monkeypatch.setattr(ip, "_fetch", lambda url, timeout: geo)

    def _boom(url, timeout):  # pragma: no cover
        raise AssertionError("RDAP must not be called")

    monkeypatch.setattr(ip, "_rdap_fetch", _boom)
    result = ip.lookup("8.8.8.8", with_rdns=False)
    assert "rdap" not in result


# --- Gravatar ----------------------------------------------------------------

class _Resp:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


def test_gravatar_found(monkeypatch):
    payload = {
        "entry": [
            {
                "displayName": "Octo Cat",
                "preferredUsername": "octocat",
                "profileUrl": "https://github.com/octocat",
                "location": "Internet",
            }
        ]
    }
    monkeypatch.setattr(email, "_gravatar_get", lambda url, timeout: _Resp(200, payload))
    info = email.gravatar_lookup("octocat@github.com")
    assert info["found"] is True
    assert info["display_name"] == "Octo Cat"
    assert len(info["hash"]) == 32  # md5 hex


def test_gravatar_not_found_404(monkeypatch):
    monkeypatch.setattr(email, "_gravatar_get", lambda url, timeout: _Resp(404))
    info = email.gravatar_lookup("nobody@example.com")
    assert info["found"] is False


def test_gravatar_network_failure_never_raises(monkeypatch):
    import requests

    def _boom(url, timeout):
        raise requests.Timeout("slow")

    monkeypatch.setattr(email, "_gravatar_get", _boom)
    info = email.gravatar_lookup("x@y.com")
    assert info["found"] is None
    assert "unavailable" in info["error"]


def test_email_lookup_with_gravatar_flag(monkeypatch):
    monkeypatch.setattr(email, "_mx_lookup", lambda d, t: (["mx.y.com"], ""))
    monkeypatch.setattr(email, "_gravatar_get", lambda url, timeout: _Resp(404))
    monkeypatch.delenv("HIBP_API_KEY", raising=False)
    data = email.lookup("someone@y.com", with_gravatar=True)
    assert data["gravatar"]["found"] is False

    data2 = email.lookup("someone@y.com")  # default: no gravatar call
    assert data2["gravatar"] is None
