"""Tests for the phone number tracker (fully offline — no network)."""

from __future__ import annotations

import pytest

from spectertrace.errors import InvalidTargetError
from spectertrace.trackers import phone


def test_indian_mobile_e164():
    data = phone.lookup("+919876543210")
    assert data["valid"] is True
    assert data["e164"] == "+919876543210"
    assert data["country_code"] == 91
    assert data["line_type"] == "Mobile"
    assert data["international"].startswith("+91 ")


def test_local_number_uses_default_region_in():
    data = phone.lookup("9876543210")
    assert data["e164"] == "+919876543210"
    assert data["region"] == "IN"


def test_region_override():
    data = phone.lookup("07911123456", region="GB")
    assert data["e164"] == "+447911123456"
    assert data["country_code"] == 44


def test_empty_input_raises():
    with pytest.raises(InvalidTargetError):
        phone.lookup("   ")


def test_unparseable_input_raises():
    with pytest.raises(InvalidTargetError):
        phone.lookup("abc")


def test_parseable_but_invalid_number_returns_valid_false():
    data = phone.lookup("+91123")
    assert data["valid"] is False


def test_carrier_and_timezone_fields_present():
    data = phone.lookup("+919876543210")
    assert "carrier" in data
    assert "timezone" in data
    assert "location" in data
