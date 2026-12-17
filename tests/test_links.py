"""Tests for OSINT search-link generation (pure functions, no network)."""

from __future__ import annotations

from urllib.parse import quote_plus

from spectertrace import osint_links


def test_ip_links_contain_shodan_and_encoded_target():
    links = osint_links.build("ip", "8.8.8.8", {"ip": "8.8.8.8"})
    labels = [link["label"] for link in links]
    assert any("Shodan" in label for label in labels)
    assert any("VirusTotal" in label for label in labels)
    assert all(link["url"].startswith("https://") for link in links)
    assert any("8.8.8.8" in link["url"] for link in links)


def test_phone_links_use_e164_digits_and_wa_me():
    data = {"e164": "+919876543210", "international": "+91 98765 43210", "national": "098765 43210"}
    links = osint_links.build("phone", "+919876543210", data)
    urls = [link["url"] for link in links]
    assert any(url.startswith("https://wa.me/919876543210") for url in urls)
    assert any(quote_plus("+919876543210") in url for url in urls)
    assert any("truecaller" in url for url in urls)


def test_email_links_include_rep_and_pwned():
    links = osint_links.build("email", "a@b.com", {"input": "a@b.com"})
    urls = [link["url"] for link in links]
    assert any("emailrep.io" in url for url in urls)
    assert any("haveibeenpwned.com" in url for url in urls)


def test_username_links_include_telegram_and_google():
    links = osint_links.build("username", "@octocat", {"target": "octocat"})
    urls = [link["url"] for link in links]
    assert any("t.me/octocat" in url for url in urls)
    assert any("google.com/search" in url for url in urls)


def test_unknown_kind_returns_empty():
    assert osint_links.build("bogus", "x") == []


def test_every_link_has_label_and_url():
    for kind, target, data in (
        ("ip", "1.1.1.1", {}),
        ("phone", "+12025550123", {"e164": "+12025550123"}),
        ("email", "x@y.com", {}),
        ("username", "someone", {}),
    ):
        for link in osint_links.build(kind, target, data):
            assert link["label"] and link["url"]
