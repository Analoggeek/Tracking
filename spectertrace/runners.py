"""Single-target runners: lookup → pretty-print → optional JSON/PDF + history.

Both the CLI and the interactive menu call into this module, so behaviour
stays identical regardless of how SpecterTrace was started.
"""

from __future__ import annotations

from pathlib import Path

import requests

from spectertrace import config, engine, output, pdfreport
from spectertrace.errors import TrackerError
from spectertrace.history import History
from spectertrace.trackers import ip


def _saved_note(path: Path, what: str = "report saved") -> None:
    print(
        f"\n {output.C.wh('[')} {output.C.gr('+')} {output.C.wh(']')} "
        f"{what}: {output.C.cy(str(path))}"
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


def _persist(
    data: dict,
    kind: str,
    file_target: str,
    *,
    out_dir: Path | str,
    save: bool,
    pdf: bool,
) -> None:
    if save:
        _saved_note(output.save_result(data, kind, file_target, out_dir))
    if pdf:
        _saved_note(
            pdfreport.build_pdf(kind, file_target, data, out_dir), what="PDF saved"
        )


def run_ip(
    target: str,
    *,
    out_dir: Path | str,
    save: bool = True,
    pdf: bool = False,
    with_rdns: bool = True,
    history: History | None = None,
) -> dict:
    try:
        data = engine.lookup("ip", target, deep=True)
    except TrackerError as exc:
        _record(history, "ip", target or "", "error", str(exc))
        raise
    output.print_ip(data)
    output.print_links(data)
    _record(
        history,
        "ip",
        data["ip"],
        "ok",
        f"{data.get('country', 'N/A')}, {data.get('city', 'N/A')} via {data.get('source', '?')}",
        data,
    )
    _persist(data, "ip", data["ip"], out_dir=out_dir, save=save, pdf=pdf)
    return data


def run_phone(
    target: str,
    *,
    out_dir: Path | str,
    save: bool = True,
    pdf: bool = False,
    region: str | None = None,
    history: History | None = None,
) -> dict:
    try:
        data = engine.lookup("phone", target, region=region, deep=True)
    except TrackerError as exc:
        _record(history, "phone", target or "", "error", str(exc))
        raise
    output.print_phone(data)
    output.print_links(data)
    _record(
        history,
        "phone",
        data["e164"],
        "ok",
        f"{data.get('location', 'N/A')} ({data.get('line_type', 'N/A')}, {data.get('carrier', 'N/A')})",
        data,
    )
    _persist(data, "phone", data["e164"], out_dir=out_dir, save=save, pdf=pdf)
    return data


def run_username(
    target: str,
    *,
    out_dir: Path | str,
    save: bool = True,
    pdf: bool = False,
    history: History | None = None,
) -> dict:
    cleaned = (target or "").strip().lstrip("@")
    try:
        record = engine.lookup("username", cleaned, deep=True)
    except TrackerError as exc:
        _record(history, "username", cleaned or target or "", "error", str(exc))
        raise
    results = record.get("results", [])
    output.print_username(cleaned, results)
    output.print_links(record)
    found = sum(1 for row in results if row.get("status") == "found")
    _record(history, "username", cleaned, "ok", f"{found}/{len(results)} sites found", record)
    _persist(record, "username", cleaned, out_dir=out_dir, save=save, pdf=pdf)
    return record


def run_email(
    target: str,
    *,
    out_dir: Path | str,
    save: bool = True,
    pdf: bool = False,
    history: History | None = None,
) -> dict:
    try:
        data = engine.lookup("email", target, deep=True)
    except TrackerError as exc:
        _record(history, "email", target or "", "error", str(exc))
        raise
    output.print_email(data)
    output.print_links(data)
    summary = f"{data['domain']}: {len(data['mx_servers'])} MX"
    if isinstance(data.get("breaches"), list) and data["breaches"]:
        summary += f", {len(data['breaches'])} breaches"
    _record(history, "email", data["input"], "ok", summary, data)
    _persist(data, "email", data["input"], out_dir=out_dir, save=save, pdf=pdf)
    return data


def _dns_public_ip(timeout: float | None = None) -> str | None:
    """Fallback public-IP discovery via DNS TXT (works when HTTP is blocked)."""
    try:
        import ipaddress

        import dns.resolver
    except ImportError:  # pragma: no cover
        return None
    budget = timeout if timeout is not None else config.REQUEST_TIMEOUT
    for name in ("o-o.myaddr.l.google.com", "whoami.ds.akahelp.net"):
        try:
            answers = dns.resolver.resolve(name, "TXT", lifetime=budget)
        except Exception:  # noqa: BLE001 - any DNS failure just moves to next source
            continue
        for rdata in answers:
            chunks = getattr(rdata, "strings", None) or []
            for chunk in chunks:
                text = chunk.decode() if isinstance(chunk, bytes) else str(chunk)
                text = text.strip().strip('"').split()[0] if text.strip() else ""
                try:
                    ipaddress.ip_address(text)
                    return text
                except ValueError:
                    continue
    return None


def get_my_ip(timeout: float | None = None) -> str:
    budget = timeout if timeout is not None else config.REQUEST_TIMEOUT
    try:
        response = requests.get("https://api.ipify.org/", timeout=budget)
        response.raise_for_status()
        text = response.text.strip()
        ip.normalize(text)  # validate before using it downstream
        return text
    except (requests.RequestException, TrackerError):
        dns_ip = _dns_public_ip(budget)
        if dns_ip:
            return dns_ip
        raise TrackerError("could not determine your IP (HTTP + DNS lookups failed)")


def run_your_ip(
    *,
    out_dir: Path | str,
    save: bool = True,
    pdf: bool = False,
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
        record["geo"] = engine.lookup("ip", mine, deep=False)
        output.print_ip(record["geo"])
        output.print_links(record["geo"])
        summary = f"{record['geo'].get('country', 'N/A')}, {record['geo'].get('city', 'N/A')}"
    except TrackerError as exc:
        record["geo_error"] = str(exc)
        output.print_error(f"geolocation of your own IP failed: {exc}")
        summary = f"geolocation failed: {exc}"
    _record(history, "your-ip", mine, "ok", summary, record)
    _persist(record, "your-ip", mine, out_dir=out_dir, save=save, pdf=pdf)
    return record
