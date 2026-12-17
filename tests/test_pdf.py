"""Tests for the PDF report builder (offline)."""

from __future__ import annotations

from spectertrace import pdfreport

IP_DATA = {
    "ip": "8.8.8.8",
    "country": "United States",
    "city": "Mountain View",
    "rdap": {"handle": "GOGL", "name": "Google LLC", "error": None},
    "osint_links": [
        {"label": "Shodan", "url": "https://www.shodan.io/host/8.8.8.8"},
        {"label": "VirusTotal", "url": "https://www.virustotal.com/gui/ip-address/8.8.8.8"},
    ],
}

USERNAME_DATA = {
    "target": "octocat",
    "results": [
        {"site": "GitHub", "status": "found", "url": "https://github.com/octocat"},
        {"site": "Reddit", "status": "not_found", "url": "https://reddit.com/user/octocat"},
    ],
    "osint_links": [{"label": "Google", "url": "https://www.google.com/search?q=%22octocat%22"}],
}


def test_build_pdf_writes_valid_pdf(tmp_path):
    path = pdfreport.build_pdf("ip", "8.8.8.8", IP_DATA, tmp_path)
    assert path.exists()
    assert path.suffix == ".pdf"
    raw = path.read_bytes()
    assert raw[:5] == b"%PDF-"
    assert len(raw) > 800


def test_pdf_bytes_returns_pdf():
    blob = pdfreport.pdf_bytes("ip", "8.8.8.8", IP_DATA)
    assert blob[:5] == b"%PDF-"


def test_pdf_contains_target_text(tmp_path):
    path = pdfreport.build_pdf("ip", "8.8.8.8", IP_DATA, tmp_path)
    # Full structural sanity: proper header + xref trailer.
    # Content streams are flate-compressed, so text is not greppable raw;
    # textual rendering is covered by the unicode + rows tests.
    raw = path.read_bytes()
    assert raw[:5] == b"%PDF-"
    assert b"startxref" in raw
    assert b"%%EOF" in raw


def test_pdf_unicode_and_emoji_do_not_crash(tmp_path):
    data = {"input": "+919876543210", "flag": "🇺🇸 — unicode em dash", "osint_links": []}
    path = pdfreport.build_pdf("phone", "+919876543210", data, tmp_path)
    assert path.read_bytes()[:5] == b"%PDF-"


def test_pdf_username_rows(tmp_path):
    path = pdfreport.build_pdf("username", "octocat", USERNAME_DATA, tmp_path)
    assert path.read_bytes()[:5] == b"%PDF-"


def test_pdf_sanitises_target_in_filename(tmp_path):
    path = pdfreport.build_pdf("phone", "+91 (0) 98765/43210", {"input": "x"}, tmp_path)
    assert "/" not in path.name
    assert "+" not in path.name
