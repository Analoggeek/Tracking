"""Single-target runners: lookup → pretty-print → optional JSON + history save.

Both the CLI and the interactive menu call into this module, so behaviour
stays identical regardless of how GhostTrack was started.
"""

from __future__ import annotations

from pathlib import Path

import requests

from ghosttrack import config, output
from ghosttrack.errors import TrackerError
from ghosttrack.history import History
from ghosttrack.trackers import email, ip, phone, username


def _saved_note(path: Path) -> None:
    print(
        f"\n {output.C.wh('[')} {output.C.gr('+')} {output.C.wh(']')} "
        f"report saved: {output.C.cy(str(path))}"
    )


def _record(
    history: History | None,
    kind: str,
    target: str,
    status: str,
    summary: str,
    payload: dict | None = None,
) -> None:
    if history is None:
        return
    history.record(kind=kind, target=target, status=status, summary=summary, payload=payload)


def run_ip(
    target: str,
    *,
    out_dir: Path | str,
    save: bool = True,
    with_rdns: bool = True,
    history: History | None = None,
) -> dict:
    try:
        data = ip.lookup(target, with_rdns=with_rdns)
    except TrackerError as exc:
        _record(history, "ip", target or "", "error", str(exc))
        raise
    output.print_ip(data)
    _record(
        history,
        "ip",
        data["ip"],
        "ok",
        f"{data.get('country', 'N/A')}, {data.get('city', 'N/A')} via {data.get('source', '?')}",
        data,
    )
    if save:
        _saved_note(output.save_result(data, "ip", data["ip"], out_dir))
    return data


def run_phone(
    target: str,
    *,
    out_dir: Path | str,
    save: bool = True,
    region: str | None = None,
    history: History | None = None,
) -> dict:
    try:
        data = phone.lookup(target, region=region)
    except TrackerError as exc:
        _record(history, "phone", target or "", "error", str(exc))
        raise
    output.print_phone(data)
    _record(
        history,
        "phone",
        data["e164"],
        "ok",
        f"{data.get('location', 'N/A')} ({data.get('line_type', 'N/A')}, {data.get('carrier', 'N/A')})",
        data,
    )
    if save:
        _saved_note(output.save_result(data, "phone", data["e164"], out_dir))
    return data


def run_username(
    target: str,
    *,
    out_dir: Path | str,
    save: bool = True,
    history: History | None = None,
) -> dict:
    cleaned = (target or "").strip().lstrip("@")
    try:
        results = username.lookup(cleaned)
    except TrackerError as exc:
        _record(history, "username", cleaned or target or "", "error", str(exc))
        raise
    output.print_username(cleaned, results)
    found = sum(1 for row in results if row.get("status") == "found")
    record = {"target": cleaned, "results": results}
    _record(
        history,
        "username",
        cleaned,
        "ok",
        f"{found}/{len(results)} sites found",
        record,
    )
    if save:
        _saved_note(output.save_result(record, "username", cleaned, out_dir))
    return record


def run_email(
    target: str,
    *,
    out_dir: Path | str,
    save: bool = True,
    history: History | None = None,
) -> dict:
    try:
        data = email.lookup(target)
    except TrackerError as exc:
        _record(history, "email", target or "", "error", str(exc))
        raise
    output.print_email(data)
    summary = f"{data['domain']}: {len(data['mx_servers'])} MX"
    if isinstance(data.get("breaches"), list) and data["breaches"]:
        summary += f", {len(data['breaches'])} breaches"
    _record(history, "email", data["input"], "ok", summary, data)
    if save:
        _saved_note(output.save_result(data, "email", data["input"], out_dir))
    return data


def get_my_ip(timeout: float | None = None) -> str:
    response = requests.get(
        "https://api.ipify.org/",
        timeout=timeout if timeout is not None else config.REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    text = response.text.strip()
    ip.normalize(text)  # validate before using it downstream
    return text


def run_your_ip(
    *,
    out_dir: Path | str,
    save: bool = True,
    with_rdns: bool = False,
    history: History | None = None,
) -> dict:
    try:
        mine = get_my_ip()
    except (requests.RequestException, TrackerError) as exc:
        message = f"could not determine your IP: {exc}"
        _record(history, "your-ip", "self", "error", message)
        raise TrackerError(message) from exc

    print(f"\n {output.C.wh('Your IP address')}: {output.C.cy(mine)}")
    record: dict = {"ip": mine, "geo": None, "geo_error": None}
    try:
        record["geo"] = ip.lookup(mine, with_rdns=with_rdns)
        output.print_ip(record["geo"])
        summary = f"{record['geo'].get('country', 'N/A')}, {record['geo'].get('city', 'N/A')}"
    except TrackerError as exc:
        record["geo_error"] = str(exc)
        output.print_error(f"geolocation of your own IP failed: {exc}")
        summary = f"geolocation failed: {exc}"
    _record(history, "your-ip", mine, "ok", summary, record)
    if save:
        _saved_note(output.save_result(record, "your-ip", mine, out_dir))
    return record
