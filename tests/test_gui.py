"""Tests for the GUI module (import safety + pure helpers; no display needed)."""

from __future__ import annotations

from spectertrace import gui


def test_module_imports_even_without_tkinter():
    # In headless/minimal Python builds tkinter is absent — import must not fail.
    assert isinstance(gui.TK_AVAILABLE, bool)


def test_detect_and_render_lines_from_dict():
    data = {
        "ip": "8.8.8.8",
        "country": "United States",
        "osint_links": [{"label": "Shodan", "url": "https://www.shodan.io/host/8.8.8.8"}],
    }
    lines = gui.detect_and_render_lines("ip", data)
    text = "\n".join(lines)
    assert "8.8.8.8" in text
    assert "United States" in text
    assert "OSINT search links" in text
    assert "shodan.io" in text


def test_detect_and_render_lines_username_table():
    data = {
        "target": "octocat",
        "results": [
            {"site": "GitHub", "status": "found", "url": "https://github.com/octocat"},
            {"site": "Reddit", "status": "not_found", "url": "https://reddit.com/u/octocat"},
            {"site": "X", "status": "error", "url": "u", "detail": "Timeout"},
        ],
    }
    lines = gui.detect_and_render_lines("username", data)
    text = "\n".join(lines)
    assert "Platform scan: 1/3 found" in text
    assert "[+] GitHub" in text or "[+] " in text
    assert "Timeout" in text


def test_run_gui_returns_1_when_tk_missing():
    """Headless environments must get a friendly message, not a traceback."""
    if gui.TK_AVAILABLE:
        # tkinter present: launching would open a window — skip.
        return
    code = gui.run_gui()
    assert code == 1
