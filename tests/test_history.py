"""Tests for the SQLite lookup history."""

from __future__ import annotations

from spectertrace.cli import build_parser
from spectertrace.history import History, make_history


def test_record_and_recent_roundtrip(tmp_path):
    history = History(tmp_path / "h.db")
    assert history.record(
        kind="ip", target="8.8.8.8", status="ok", summary="US, Mountain View",
        payload={"ip": "8.8.8.8"},
    )
    assert history.record(kind="phone", target="+911", status="error", summary="bad input")

    rows = history.recent(limit=10)
    assert len(rows) == 2
    assert rows[0]["kind"] == "phone"  # newest first
    assert rows[0]["status"] == "error"
    assert rows[1]["payload"]["ip"] == "8.8.8.8"
    assert history.count() == 2


def test_recent_filter_by_kind(tmp_path):
    history = History(tmp_path / "h.db")
    history.record(kind="ip", target="1.1.1.1", status="ok")
    history.record(kind="email", target="a@b.com", status="ok")
    rows = history.recent(limit=10, kind="email")
    assert len(rows) == 1
    assert rows[0]["target"] == "a@b.com"


def test_disabled_history_writes_nothing(tmp_path):
    db = tmp_path / "h.db"
    history = History(db, enabled=False)
    assert history.record(kind="ip", target="8.8.8.8", status="ok") is False
    assert not db.exists()


def test_search(tmp_path):
    history = History(tmp_path / "h.db")
    history.record(kind="ip", target="8.8.8.8", status="ok", payload={"city": "Mountain View"})
    history.record(kind="ip", target="1.1.1.1", status="ok", payload={"city": "Brisbane"})
    assert len(history.search("8.8")) == 1
    assert len(history.search("Brisbane")) == 1
    assert history.search("") == []


def test_clear(tmp_path):
    history = History(tmp_path / "h.db")
    history.record(kind="ip", target="8.8.8.8", status="ok")
    assert history.clear() == 1
    assert history.count() == 0
    assert history.clear() == 0  # idempotent


def test_corrupt_db_degrades_gracefully(tmp_path):
    db = tmp_path / "h.db"
    db.write_text("this is not a sqlite database")
    history = History(db)
    assert history.record(kind="ip", target="8.8.8.8", status="ok") is False
    assert history.recent() == []
    assert history.count() == 0


def test_missing_db_returns_empty(tmp_path):
    history = History(tmp_path / "nope.db")
    assert history.recent() == []
    assert history.count() == 0
    assert not (tmp_path / "nope.db").exists()


def test_make_history_from_args(tmp_path):
    args = build_parser().parse_args(["--output", str(tmp_path), "--no-history"])
    history = make_history(args)
    assert history.enabled is False
    assert history.db_path == tmp_path / "history.db"

    args = build_parser().parse_args(["--output", str(tmp_path)])
    history = make_history(args)
    assert history.enabled is True
