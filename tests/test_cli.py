"""Tests for the CLI, batch mode and the interactive menu loop."""

from __future__ import annotations

import json

import pytest

from spectertrace.cli import build_parser, main
from spectertrace.errors import InvalidTargetError, NetworkError

# --- argparse -------------------------------------------------------------

def test_version_flag(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])
    assert excinfo.value.code == 0
    assert "SpecterTrace" in capsys.readouterr().out


def test_no_args_is_menu(capsys, monkeypatch):
    monkeypatch.setattr("spectertrace.menu.run_menu", lambda opts: 0)
    assert main([]) == 0


def test_mutually_exclusive_targets():
    parser = build_parser()
    with pytest.raises(SystemExit) as excinfo:
        parser.parse_args(["--ip", "8.8.8.8", "--phone", "+911234567890"])
    assert excinfo.value.code == 2


# --- single target CLI -----------------------------------------------------

def test_ip_flag_success(monkeypatch, tmp_path):
    fake = {"ip": "8.8.8.8", "country": "United States", "city": "Mountain View"}
    monkeypatch.setattr("spectertrace.trackers.ip.lookup", lambda *a, **k: fake)
    code = main(["--ip", "8.8.8.8", "--no-save", "--no-history", "--no-color", "--output", str(tmp_path)])
    assert code == 0
    assert list(tmp_path.iterdir()) == []


def test_ip_flag_network_error_returns_1(monkeypatch):
    def _fail(*args, **kwargs):
        raise NetworkError("all sources down")

    monkeypatch.setattr("spectertrace.trackers.ip.lookup", _fail)
    assert main(["--ip", "8.8.8.8", "--no-save", "--no-history", "--no-color"]) == 1


def test_invalid_ip_input_returns_1():
    # validation happens before any network I/O
    assert main(["--ip", "999.1.1.1", "--no-save", "--no-history", "--no-color"]) == 1


def test_phone_flag_writes_report(monkeypatch, tmp_path):
    code = main(["--phone", "+919876543210", "--no-color", "--output", str(tmp_path)])
    assert code == 0
    reports = list(tmp_path.glob("phone_*.json"))
    assert len(reports) == 1
    payload = json.loads(reports[0].read_text())
    assert payload["e164"] == "+919876543210"


def test_username_flag(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "spectertrace.trackers.username.lookup",
        lambda *a, **k: [{"site": "GitHub", "status": "found", "url": "https://github.com/x"}],
    )
    code = main(["--username", "x", "--no-save", "--no-color", "--output", str(tmp_path)])
    assert code == 0


# --- batch mode ------------------------------------------------------------

def test_batch_ip_partial_failure(monkeypatch, tmp_path):
    targets = tmp_path / "ips.txt"
    targets.write_text("8.8.8.8\n# a comment\n1.1.1.1\nnot-an-ip\n\n")

    def fake_lookup(value, **kwargs):
        if value == "not-an-ip":
            raise InvalidTargetError("bad ip")
        return {"ip": value, "country": "X", "city": "Y"}

    monkeypatch.setattr("spectertrace.trackers.ip.lookup", fake_lookup)
    out_dir = tmp_path / "out"
    code = main(["--batch-ip", str(targets), "--no-color", "--output", str(out_dir)])
    assert code == 0  # partial failures still count as a completed run

    json_files = list(out_dir.glob("batch_ip_*.json"))
    assert len(json_files) == 1
    records = json.loads(json_files[0].read_text())
    assert len(records) == 3
    assert any("error" in record for record in records)
    assert list(out_dir.glob("batch_ip_*.csv"))


def test_batch_missing_file_returns_1(tmp_path):
    code = main(["--batch-ip", str(tmp_path / "nope.txt"), "--no-color"])
    assert code == 1


def test_batch_all_failed_returns_1(monkeypatch, tmp_path):
    targets = tmp_path / "ips.txt"
    targets.write_text("999.999.999.999\n")

    def fake_lookup(value, **kwargs):
        raise InvalidTargetError("bad ip")

    monkeypatch.setattr("spectertrace.trackers.ip.lookup", fake_lookup)
    code = main(
        ["--batch-ip", str(targets), "--no-color", "--no-save", "--output", str(tmp_path)]
    )
    assert code == 1


# --- email + history CLI ---------------------------------------------------

def test_email_flag(monkeypatch, tmp_path):
    fake = {
        "input": "a@b.com", "domain": "b.com", "provider": "Custom / corporate domain",
        "disposable": False, "mx_servers": ["mail.b.com"], "has_mx": True, "mx_note": "",
        "breaches": None, "breach_count": None, "breach_note": "HIBP_API_KEY not set",
        "syntax_valid": True,
    }
    monkeypatch.setattr("spectertrace.trackers.email.lookup", lambda *a, **k: fake)
    code = main(["--email", "a@b.com", "--no-save", "--no-color", "--output", str(tmp_path)])
    assert code == 0


def test_invalid_email_returns_1(tmp_path):
    code = main(
        ["--email", "not-an-email", "--no-save", "--no-history", "--no-color",
         "--output", str(tmp_path)]
    )
    assert code == 1


def test_batch_email(monkeypatch, tmp_path):
    targets = tmp_path / "emails.txt"
    targets.write_text("a@b.com\nbroken@@x\n")

    def fake_lookup(value, **kwargs):
        if value == "broken@@x":
            raise InvalidTargetError("bad email")
        return {"input": value, "domain": "b.com", "mx_servers": ["m"], "breaches": []}

    monkeypatch.setattr("spectertrace.trackers.email.lookup", fake_lookup)
    out_dir = tmp_path / "out"
    code = main(["--batch-email", str(targets), "--no-color", "--output", str(out_dir)])
    assert code == 0
    assert list(out_dir.glob("batch_email_*.json"))
    assert list(out_dir.glob("batch_email_*.csv"))


def test_lookup_is_recorded_and_viewable(tmp_path, capsys):
    out = tmp_path / "out"
    code = main(["--phone", "+919876543210", "--no-save", "--no-color", "--output", str(out)])
    assert code == 0
    assert (out / "history.db").exists()

    code = main(["--history", "--output", str(out), "--no-color"])
    assert code == 0
    captured = capsys.readouterr().out
    assert "+919876543210" in captured


def test_no_history_flag_skips_db(tmp_path):
    out = tmp_path / "out"
    code = main(
        ["--phone", "+919876543210", "--no-save", "--no-history", "--no-color",
         "--output", str(out)]
    )
    assert code == 0
    assert not (out / "history.db").exists()


def test_history_search_and_clear(tmp_path, capsys):
    out = tmp_path / "out"
    main(["--phone", "+919876543210", "--no-save", "--no-color", "--output", str(out)])
    capsys.readouterr()

    assert main(["--history-search", "919876", "--output", str(out), "--no-color"]) == 0
    assert "+919876543210" in capsys.readouterr().out

    assert main(["--history-clear", "--output", str(out), "--no-color"]) == 0
    assert "Cleared 1" in capsys.readouterr().out

    assert main(["--history", "--output", str(out), "--no-color"]) == 0
    assert "No history yet" in capsys.readouterr().out


# --- your-ip DNS fallback ---------------------------------------------------

def test_get_my_ip_falls_back_to_dns(monkeypatch):
    """When HTTP (ipify) is blocked, public IP must resolve via DNS TXT."""
    import requests as req

    from spectertrace import runners

    def _blocked(url, timeout=None, **kwargs):
        raise req.ConnectionError("http blocked")

    monkeypatch.setattr(runners.requests, "get", _blocked)
    monkeypatch.setattr(runners, "_dns_public_ip", lambda timeout=None: "203.0.113.7")
    assert runners.get_my_ip() == "203.0.113.7"


def test_get_my_ip_raises_when_both_sources_fail(monkeypatch):
    import pytest as _pytest
    import requests as req

    from spectertrace import runners
    from spectertrace.errors import TrackerError

    def _blocked(url, timeout=None, **kwargs):
        raise req.ConnectionError("http blocked")

    monkeypatch.setattr(runners.requests, "get", _blocked)
    monkeypatch.setattr(runners, "_dns_public_ip", lambda timeout=None: None)
    with _pytest.raises(TrackerError):
        runners.get_my_ip()


# --- pdf / gui / serve flags ------------------------------------------------

def test_pdf_flag_creates_pdf_and_json(tmp_path):
    code = main(["--phone", "+919876543210", "--pdf", "--no-color", "--no-history",
                 "--output", str(tmp_path)])
    assert code == 0
    assert list(tmp_path.glob("phone_*.json"))
    pdfs = list(tmp_path.glob("phone_*.pdf"))
    assert len(pdfs) == 1
    assert pdfs[0].read_bytes()[:5] == b"%PDF-"


def test_pdf_flag_without_json(tmp_path):
    code = main(["--phone", "+919876543210", "--pdf", "--no-save", "--no-color",
                 "--no-history", "--output", str(tmp_path)])
    assert code == 0
    assert not list(tmp_path.glob("phone_*.json"))
    assert list(tmp_path.glob("phone_*.pdf"))


def test_gui_flag_headless_returns_error_code(capsys):
    from spectertrace import gui

    if gui.TK_AVAILABLE:
        return  # would open a real window — skip on systems with tkinter
    code = main(["--gui"])
    assert code == 1
    assert "tkinter" in capsys.readouterr().out.lower()


def test_serve_and_port_flags_parse():
    args = build_parser().parse_args(["--serve", "--port", "9090"])
    assert args.serve is True
    assert args.port == 9090


def test_gui_flag_is_mutually_exclusive_with_targets():
    import pytest

    with pytest.raises(SystemExit):
        build_parser().parse_args(["--gui", "--ip", "8.8.8.8"])


# --- interactive menu ------------------------------------------------------

def _menu_opts(argv):
    return build_parser().parse_args(argv)


def test_menu_exits_on_zero(monkeypatch):
    inputs = iter(["0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    from spectertrace import menu

    assert menu.run_menu(_menu_opts(["--no-save"])) == 0


def test_menu_invalid_choice_does_not_hang(monkeypatch):
    """Regression test: invalid input must return to the menu, not loop forever."""
    ran = []
    monkeypatch.setattr(
        "spectertrace.menu.runners.run_ip",
        lambda *a, **k: ran.append(a) or {"ip": "8.8.8.8"},
    )
    # 1 (run IP), target, pause, junk choice, junk choice, 0 (exit)
    inputs = iter(["1", "8.8.8.8", "", "bogus", "-3", "0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    from spectertrace import menu

    code = menu.run_menu(_menu_opts(["--no-save", "--no-color"]))
    assert code == 0
    assert len(ran) == 1


def test_menu_history_option(monkeypatch, tmp_path):
    inputs = iter(["7", "", "0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    from spectertrace import menu

    code = menu.run_menu(_menu_opts(["--output", str(tmp_path), "--no-color"]))
    assert code == 0


def test_menu_tracker_error_returns_to_menu(monkeypatch):
    from spectertrace.errors import TrackerError

    def _fail(*a, **k):
        raise TrackerError("lookup failed")

    monkeypatch.setattr("spectertrace.menu.runners.run_ip", _fail)
    inputs = iter(["1", "8.8.8.8", "", "0"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))
    from spectertrace import menu

    assert menu.run_menu(_menu_opts(["--no-save"])) == 0
