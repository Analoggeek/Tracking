"""Tests for the IP geolocation tracker (all network calls are mocked)."""

from __future__ import annotations

import pytest
import requests

from spectertrace.errors import InvalidTargetError, NetworkError
from spectertrace.trackers import ip

IPWHO_PAYLOAD = {
    "success": True,
    "ip": "8.8.8.8",
    "type": "IPv4",
    "continent": "North America",
    "continent_code": "NA",
    "country": "United States",
    "country_code": "US",
    "region": "California",
    "region_code": "CA",
    "city": "Mountain View",
    "latitude": 37.3860517,
    "longitude": -122.0838511,
    "postal": "94035",
    "calling_code": "US",
    "capital": "Washington D.C.",
    "flag": {"emoji": "US_FLAG"},
    "connection": {"asn": 15169, "org": "Google LLC", "isp": "Google LLC", "domain": "google.com"},
    "timezone": {"id": "America/Los_Angeles", "utc": "-08:00", "current_time": "now"},
}

IPAPI_PAYLOAD = {
    "ip": "1.1.1.1",
    "city": "Brisbane",
    "region": "Queensland",
    "country": "Australia",
    "country_code": "AU",
    "latitude": -27.4766,
    "longitude": 153.0166,
    "org": "Cloudflare",
}


# --- normalize -------------------------------------------------------------

def test_normalize_bare_ipv4():
    assert str(ip.normalize("8.8.8.8")) == "8.8.8.8"


def test_normalize_from_url():
    assert str(ip.normalize("https://1.1.1.1/some/path")) == "1.1.1.1"


def test_normalize_bracketed_ipv6():
    assert str(ip.normalize("[2001:4860:4860::8888]")) == "2001:4860:4860::8888"


def test_normalize_empty_raises():
    with pytest.raises(InvalidTargetError):
        ip.normalize("")


def test_normalize_garbage_raises():
    with pytest.raises(InvalidTargetError):
        ip.normalize("not-an-ip")


# --- private addresses -----------------------------------------------------

@pytest.mark.parametrize("addr", ["192.168.1.1", "10.0.0.5", "127.0.0.1", "169.254.1.1"])
def test_private_addresses_rejected_without_network(monkeypatch, addr):
    def _boom(url, timeout):  # pragma: no cover - must never run
        raise AssertionError("network must not be touched for private IPs")

    monkeypatch.setattr(ip, "_fetch", _boom)
    with pytest.raises(InvalidTargetError):
        ip.lookup(addr)


# --- lookup flow -----------------------------------------------------------

def test_lookup_success(monkeypatch):
    def fake_fetch(url, timeout):
        assert url.startswith("https://")
        assert "8.8.8.8" in url
        assert timeout > 0
        return IPWHO_PAYLOAD

    monkeypatch.setattr(ip, "_fetch", fake_fetch)
    result = ip.lookup("8.8.8.8", with_rdns=False)

    assert result["source"] == "ipwho.is"
    assert result["country"] == "United States"
    assert result["city"] == "Mountain View"
    assert result["asn"] == 15169
    assert result["isp"] == "Google LLC"
    assert result["latitude"] == pytest.approx(37.3860517)
    assert "google.com/maps" in result["maps"]
    assert result["private"] is False


def test_lookup_falls_back_to_second_source(monkeypatch):
    calls = []

    def fake_fetch(url, timeout):
        calls.append(url)
        if "ipwho.is" in url:
            raise requests.ConnectionError("primary down")
        return IPAPI_PAYLOAD

    monkeypatch.setattr(ip, "_fetch", fake_fetch)
    result = ip.lookup("1.1.1.1", with_rdns=False)

    assert len(calls) == 2
    assert result["source"] == "ipapi.co"
    assert result["country"] == "Australia"


def test_lookup_reports_api_error_message(monkeypatch):
    def fake_fetch(url, timeout):
        return {"success": False, "message": "Invalid IP"}

    monkeypatch.setattr(ip, "_fetch", fake_fetch)
    with pytest.raises(NetworkError) as excinfo:
        ip.lookup("8.8.8.8", with_rdns=False)
    assert "Invalid IP" in str(excinfo.value)


def test_lookup_all_sources_down(monkeypatch):
    def fake_fetch(url, timeout):
        raise requests.Timeout("slow")

    monkeypatch.setattr(ip, "_fetch", fake_fetch)
    with pytest.raises(NetworkError):
        ip.lookup("8.8.8.8", with_rdns=False)


def test_lookup_rejects_empty_payload(monkeypatch):
    def fake_fetch(url, timeout):
        return {}

    monkeypatch.setattr(ip, "_fetch", fake_fetch)
    with pytest.raises(NetworkError):
        ip.lookup("8.8.8.8", with_rdns=False)


def test_ipinfo_token_promoted_to_first_source(monkeypatch):
    from spectertrace import config

    INFO_PAYLOAD = {
        "ip": "8.8.8.8",
        "hostname": "dns.google",
        "city": "Mountain View",
        "region": "California",
        "country": "US",
        "loc": "37.3860517,-122.0838511",
        "org": "AS15169 Google LLC",
        "timezone": "America/Los_Angeles",
    }
    urls = []

    def fake_fetch(url, timeout):
        urls.append(url)
        return INFO_PAYLOAD

    monkeypatch.setattr(config, "get_api_key", lambda name, environ=None: "TOKEN123")
    monkeypatch.setattr(ip, "_fetch", fake_fetch)
    result = ip.lookup("8.8.8.8", with_rdns=False)

    assert urls[0].startswith("https://ipinfo.io/8.8.8.8/json?token=TOKEN123")
    assert result["source"] == "ipinfo.io"
    assert result["latitude"] == pytest.approx(37.3860517)
    assert result["country_code"] == "US"
    assert result["domain"] == "dns.google"
    assert result["org"] == "AS15169 Google LLC"


def test_maps_link_precision_kept():
    link = ip.maps_link(37.3860517, -122.0838511, zoom=15)
    assert link == "https://www.google.com/maps/@37.3860517,-122.0838511,15z"


def test_maps_link_without_coords():
    assert ip.maps_link(None, None) is None
