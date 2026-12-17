"""Tests for .env loading and API key access."""

from __future__ import annotations

from spectertrace import config


def test_load_env_parses_file(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comment\n"
        "FOO=bar\n"
        "QUOTED='baz qux'\n"
        "SPACED =  padded  \n"
        "no equals here\n"
        "\n"
    )
    env: dict = {}
    loaded = config.load_env(env_file, environ=env)
    assert env["FOO"] == "bar"
    assert env["QUOTED"] == "baz qux"
    assert env["SPACED"] == "padded"
    assert loaded == {"FOO", "QUOTED", "SPACED"}


def test_load_env_never_overrides(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("KEY=from-file\n")
    env = {"KEY": "from-environment"}
    loaded = config.load_env(env_file, environ=env)
    assert env["KEY"] == "from-environment"
    assert loaded == set()


def test_load_env_missing_file(tmp_path):
    assert config.load_env(tmp_path / "nope.env", environ={}) == set()


def test_get_api_key():
    assert config.get_api_key("X", environ={"X": "  abc  "}) == "abc"
    assert config.get_api_key("MISSING", environ={}) is None
    assert config.get_api_key("BLANK", environ={"BLANK": "   "}) is None
