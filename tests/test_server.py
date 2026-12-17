"""Tests for the Flask web app (Flask test client — no live server needed)."""

from __future__ import annotations

import pytest

from spectertrace.history import History
from spectertrace.server import WEBSITE_DIR, create_app


@pytest.fixture()
def client(tmp_path):
    app = create_app(history_store=History(tmp_path / "hist.db"))
    app.testing = True
    return app.test_client()


def test_index_serves_modern_site(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "SpecterTrace" in html
    assert "Analoggeek" in html
    assert 'name="keywords"' in html  # SEO keywords present
    assert "About" in html


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.get_json()
    assert body["ok"] is True
    assert body["name"] == "SpecterTrace"


def test_lookup_success(client, monkeypatch):
    fake = {
        "ip": "8.8.8.8", "country": "United States", "city": "Mountain View",
        "osint_links": [{"label": "Shodan", "url": "https://www.shodan.io/host/8.8.8.8"}],
    }
    monkeypatch.setattr("spectertrace.trackers.ip.lookup", lambda *a, **k: fake)
    res = client.post("/api/lookup", json={"kind": "ip", "target": "8.8.8.8"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["ok"] is True
    assert body["kind"] == "ip"
    assert body["data"]["country"] == "United States"
    assert body["data"]["osint_links"]


def test_lookup_auto_detects_kind(client, monkeypatch):
    monkeypatch.setattr(
        "spectertrace.trackers.phone.lookup",
        lambda *a, **k: {"e164": "+919876543210", "input": "+919876543210"},
    )
    res = client.post("/api/lookup", json={"kind": "auto", "target": "+919876543210"})
    body = res.get_json()
    assert body["ok"] is True
    assert body["kind"] == "phone"


def test_lookup_tracker_error_returns_ok_false(client, monkeypatch):
    from spectertrace.errors import NetworkError

    def _fail(*a, **k):
        raise NetworkError("all sources down")

    monkeypatch.setattr("spectertrace.trackers.ip.lookup", _fail)
    res = client.post("/api/lookup", json={"kind": "ip", "target": "8.8.8.8"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["ok"] is False
    assert "all sources down" in body["error"]


def test_lookup_empty_target(client):
    res = client.post("/api/lookup", json={"kind": "ip", "target": ""})
    assert res.get_json()["ok"] is False


def test_lookup_records_history(client, monkeypatch):
    monkeypatch.setattr(
        "spectertrace.trackers.phone.lookup",
        lambda *a, **k: {"e164": "+919876543210", "location": "India", "line_type": "Mobile",
                         "input": "+919876543210"},
    )
    client.post("/api/lookup", json={"kind": "phone", "target": "+919876543210"})
    res = client.get("/api/history")
    rows = res.get_json()["rows"]
    assert len(rows) == 1
    assert rows[0]["target"] == "+919876543210"
    assert rows[0]["status"] == "ok"
    # payload is stripped from the HTTP response for size
    assert "payload" not in rows[0]


def test_pdf_route_returns_pdf(client):
    res = client.post(
        "/api/pdf",
        json={"kind": "ip", "target": "8.8.8.8", "data": {"ip": "8.8.8.8", "country": "US"}},
    )
    assert res.status_code == 200
    assert res.mimetype == "application/pdf"
    assert res.data[:5] == b"%PDF-"
    assert "attachment" in res.headers.get("Content-Disposition", "")


def test_pdf_route_missing_data(client):
    res = client.post("/api/pdf", json={"kind": "ip"})
    assert res.status_code == 400


def test_website_assets_live_at_repo_root():
    """The website must sit at the repo root (not inside a subfolder)."""
    assert (WEBSITE_DIR / "index.html").is_file()
    assert (WEBSITE_DIR / "style.css").is_file()
    assert (WEBSITE_DIR / "app.js").is_file()
    assert (WEBSITE_DIR / "hero.png").is_file()
    assert not (WEBSITE_DIR / "website" / "index.html").exists()


def test_asset_routes_serve_website_files(client):
    for path, fragment in (("/style.css", ":root"), ("/app.js", "SpecterTrace"), ("/", "SpecterTrace")):
        res = client.get(path)
        assert res.status_code == 200, path
        assert fragment in res.get_data(as_text=True)


def test_asset_routes_do_not_expose_source(client):
    """Repo-root hosting must never serve source or config files."""
    for path in ("/requirements.txt", "/README.md", "/SpecterTrace.py", "/secret.env", "/.env"):
        assert client.get(path).status_code == 404, path
    assert client.get("/spectertrace/cli.py").status_code == 404
