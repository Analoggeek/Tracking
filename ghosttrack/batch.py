"""Batch lookups: process a file with one target per line (# = comment)."""

from __future__ import annotations

from pathlib import Path

from ghosttrack import output
from ghosttrack.errors import InvalidTargetError, TrackerError
from ghosttrack.history import History
from ghosttrack.trackers import email, ip, phone, username

_KINDS = ("ip", "phone", "username", "email")


def read_targets(path: str | Path) -> list[str]:
    file_path = Path(path)
    if not file_path.is_file():
        raise InvalidTargetError(f"Target file not found: {path}")
    try:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise InvalidTargetError(f"Could not read {path}: {exc}") from exc
    targets = [line.strip() for line in lines]
    targets = [target for target in targets if target and not target.startswith("#")]
    if not targets:
        raise InvalidTargetError(f"No targets found in {path}")
    return targets


def _run_one(kind: str, target: str, *, region: str | None) -> dict:
    if kind == "ip":
        return ip.lookup(target, with_rdns=False)
    if kind == "phone":
        return phone.lookup(target, region=region)
    if kind == "email":
        return {"target": target, "email": email.lookup(target)}
    return {"target": target, "results": username.lookup(target)}


def _row_label(kind: str, record: dict) -> str:
    if "error" in record:
        return ""
    if kind == "ip":
        return f"{record.get('city', 'N/A')}, {record.get('country', 'N/A')}"
    if kind == "phone":
        return f"{record.get('location', 'N/A')} ({record.get('line_type', 'N/A')})"
    if kind == "email":
        data = record.get("email", {})
        label = f"{data.get('domain', '?')}: {len(data.get('mx_servers') or [])} MX"
        if isinstance(data.get("breaches"), list) and data["breaches"]:
            label += f", {len(data['breaches'])} breaches"
        return label
    results = record.get("results", [])
    found = sum(1 for row in results if row.get("status") == "found")
    return f"{found}/{len(results)} sites found"


def run(
    kind: str,
    path: str | Path,
    *,
    out_dir: Path | str,
    save: bool = True,
    region: str | None = None,
    history: History | None = None,
) -> int:
    """Run every target from ``path``; returns a process exit code."""
    if kind not in _KINDS:
        raise InvalidTargetError(f"Unknown batch kind '{kind}'")

    targets = read_targets(path)
    records: list[dict] = []
    failures = 0
    for target in targets:
        try:
            record = _run_one(kind, target, region=region)
            label = _row_label(kind, record)
            output.print_ok(f"{target} — {label}")
            if history is not None:
                history.record(kind=kind, target=target, status="ok", summary=label, payload=record)
        except TrackerError as exc:
            failures += 1
            record = {"target": target, "error": str(exc)}
            output.print_error(f"{target} — {exc}")
            if history is not None:
                history.record(kind=kind, target=target, status="error", summary=str(exc))
        records.append(record)

    output.print_ok(
        f"Batch done: {len(records) - failures}/{len(records)} succeeded"
        + (f", {failures} failed" if failures else "")
    )
    if save:
        json_path, csv_path = output.save_batch(records, kind, out_dir)
        print(
            f" {output.C.wh('Reports:')}{output.C.cy(str(json_path))}"
            f" {output.C.wh('&')}{output.C.cy(str(csv_path))}"
        )
    return 1 if failures == len(records) else 0
