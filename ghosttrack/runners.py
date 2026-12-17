"""Single-target runners: lookup → pretty-print → optional JSON save.

Both the CLI and the interactive menu call into this module, so behaviour
stays identical regardless of how GhostTrack was started.
"""

from __future__ import annotations

from pathlib import Path

import requests

from ghosttrack import config, output
from ghosttrack.errors import TrackerError
from ghosttrack.trackers import ip, phone, username


def _saved_note(path: Path) -> None:
    print(
        f"\n {output.C.wh('[')} {output.C.gr('+')} {output.C.wh(']')} "
        f"report saved: {output.C.cy(str(path))}"
    )


def run_ip(target: str, *, out_dir: Path | str, save: bool = True, with_rdns: bool = True) -> dict:
    data = ip.lookup(target, with_rdns=with_rdns)
    output.print_ip(data)
    if save:
        _saved_note(output.save_result(data, "ip", data["ip"], out_dir))
    return data


def run_phone(
    target: str,
    *,
    out_dir: Path | str,
    save: bool = True,
    region: str | None = None,
) -> dict:
    data = phone.lookup(target, region=region)
    output.print_phone(data)
    if save:
        _saved_note(output.save_result(data, "phone", data["e164"], out_dir))
    return data


def run_username(target: str, *, out_dir: Path | str, save: bool = True) -> dict:
    results = username.lookup(target)
    cleaned = (target or "").strip().lstrip("@")
    output.print_username(cleaned, results)
    record = {"target": cleaned, "results": results}
    if save:
        _saved_note(output.save_result(record, "username", cleaned, out_dir))
    return record


def get_my_ip(timeout: float | None = None) -> str:
    response = requests.get(
        "https://api.ipify.org/",
        timeout=timeout if timeout is not None else config.REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    text = response.text.strip()
    ip.normalize(text)  # validate before using it downstream
    return text


def run_your_ip(*, out_dir: Path | str, save: bool = True, with_rdns: bool = False) -> dict:
    mine = get_my_ip()
    print(f"\n {output.C.wh('Your IP address')}: {output.C.cy(mine)}")
    record: dict = {"ip": mine, "geo": None, "geo_error": None}
    try:
        record["geo"] = ip.lookup(mine, with_rdns=with_rdns)
        output.print_ip(record["geo"])
    except TrackerError as exc:
        record["geo_error"] = str(exc)
        output.print_error(f"geolocation of your own IP failed: {exc}")
    if save:
        _saved_note(output.save_result(record, "your-ip", mine, out_dir))
    return record
