"""SpecterTrace web app — Flask API + modern frontend.

Serves ``website/`` and exposes JSON endpoints for deep lookups, history and
PDF report download. Binds to 0.0.0.0 so container/preview hosts work.
"""

from __future__ import annotations

import io
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file, send_from_directory

from spectertrace import __version__, engine, history, pdfreport
from spectertrace.errors import TrackerError

# The website lives at the repository root: index.html, style.css, app.js, hero.png
WEBSITE_DIR = Path(__file__).resolve().parent.parent
_ASSETS = {
    "style.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
    "hero.png": "image/png",
}


def _json_safe(value):
    import json

    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def create_app(history_store: history.History | None = None) -> Flask:
    # No blanket static folder: the repo root also holds source code, so only
    # the known website assets are served (plus the index page).
    app = Flask(__name__)
    store = history_store or history.History()

    @app.get("/")
    def index():
        return send_from_directory(WEBSITE_DIR, "index.html")

    @app.get("/<name>")
    def asset(name: str):
        if name in _ASSETS:
            return send_from_directory(WEBSITE_DIR, name, mimetype=_ASSETS[name])
        abort(404)

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True, "name": "SpecterTrace", "version": __version__})

    @app.post("/api/lookup")
    def lookup():
        body = request.get_json(silent=True) or {}
        kind = str(body.get("kind") or "auto").strip().lower()
        target = str(body.get("target") or "").strip()
        region = str(body.get("region") or "").strip() or None
        if not target:
            return jsonify({"ok": False, "error": "Enter a target to search"}), 200
        try:
            resolved = engine.detect_kind(target) if kind == "auto" else kind
            data = engine.lookup(kind, target, region=region, deep=True)
        except TrackerError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 200
        store.record(
            kind=resolved,
            target=str(data.get("input") or data.get("ip") or data.get("target") or target),
            status="ok",
            summary=_summary(resolved, data),
            payload=data,
        )
        return jsonify({"ok": True, "kind": resolved, "data": _json_safe(data)})

    @app.get("/api/history")
    def history_route():
        limit = request.args.get("limit", default=20, type=int)
        limit = max(1, min(limit, 100))
        rows = store.recent(limit=limit)
        slim = [
            {key: row.get(key) for key in ("ts", "kind", "target", "status", "summary")}
            for row in rows
        ]
        return jsonify({"ok": True, "rows": slim})

    @app.post("/api/pdf")
    def pdf_route():
        body = request.get_json(silent=True) or {}
        kind = str(body.get("kind") or "report").strip()
        target = str(body.get("target") or "target").strip()
        data = body.get("data")
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "missing report data"}), 400
        try:
            blob = pdfreport.pdf_bytes(kind, target, data)
        except Exception as exc:  # pragma: no cover - defensive
            return jsonify({"ok": False, "error": f"PDF build failed: {exc}"}), 500
        filename = f"spectertrace_{kind}_{target}".replace("/", "_")[:60] + ".pdf"
        return send_file(
            io.BytesIO(blob),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=filename,
        )

    return app


def _summary(kind: str, data: dict) -> str:
    if kind == "ip":
        return f"{data.get('country', 'N/A')}, {data.get('city', 'N/A')}"
    if kind == "phone":
        return f"{data.get('location', 'N/A')} ({data.get('line_type', 'N/A')})"
    if kind == "email":
        found = data.get("breaches")
        text = f"{data.get('domain', '?')}: {len(data.get('mx_servers') or [])} MX"
        if isinstance(found, list) and found:
            text += f", {len(found)} breaches"
        return text
    results = data.get("results") or []
    found = sum(1 for row in results if row.get("status") == "found")
    return f"{found}/{len(results)} sites found"


def run_server(host: str = "0.0.0.0", port: int = 8088) -> int:
    app = create_app()
    print("\n  SPECTERTRACE web app — by Analoggeek")
    print(f"  → http://localhost:{port}/   (bound on {host})\n")
    app.run(host=host, port=port, debug=False, threaded=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_server())
