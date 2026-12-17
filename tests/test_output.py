"""Tests for output helpers: colour switch, flatten, JSON/CSV export."""

from __future__ import annotations

import json

from spectertrace import output


def test_color_disable_makes_plain_text():
    output.C.enable()
    painted = output.C.gr("hello")
    assert "\033[" in painted
    output.C.disable()
    assert output.C.gr("hello") == "hello"
    output.C.enable()


def test_flatten_nested_dict():
    flat = output.flatten({"a": {"b": {"c": 1}}, "d": [1, 2], "e": "x"})
    assert flat["a.b.c"] == 1
    assert flat["d"] == "1; 2"
    assert flat["e"] == "x"


def test_save_result_writes_json(tmp_path):
    data = {"ip": "8.8.8.8", "city": "Mountain View"}
    path = output.save_result(data, "ip", "8.8.8.8", tmp_path)
    assert path.parent == tmp_path
    assert path.name.startswith("ip_8.8.8.8_")
    assert json.loads(path.read_text()) == data


def test_save_result_sanitizes_target(tmp_path):
    path = output.save_result({"x": 1}, "phone", "+91 (0) 98765/43210", tmp_path)
    assert "/" not in path.name
    assert "+" not in path.name


def test_save_batch_json_and_csv(tmp_path):
    records = [
        {"ip": "8.8.8.8", "city": "Mountain View", "connection": {"isp": "Google"}},
        {"target": "1.1.1.1", "error": "network down"},
    ]
    json_path, csv_path = output.save_batch(records, "ip", tmp_path)
    assert json_path.exists() and csv_path.exists()
    loaded = json.loads(json_path.read_text())
    assert loaded == records
    csv_text = csv_path.read_text()
    assert "8.8.8.8" in csv_text
    assert "connection.isp" in csv_text
    assert "network down" in csv_text


def test_save_batch_username_expands_results(tmp_path):
    records = [
        {
            "target": "octocat",
            "results": [
                {"site": "GitHub", "status": "found", "url": "https://github.com/octocat"},
                {"site": "Reddit", "status": "not_found", "url": "https://reddit.com/u/octocat"},
            ],
        }
    ]
    _, csv_path = output.save_batch(records, "username", tmp_path)
    csv_text = csv_path.read_text()
    assert "GitHub" in csv_text
    assert "Reddit" in csv_text
    assert "octocat" in csv_text
