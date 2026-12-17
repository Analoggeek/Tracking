"""Terminal presentation and result export (JSON / CSV)."""

from __future__ import annotations

import csv
import json
import os
import sys
import time
from pathlib import Path
from typing import Any


class _Colors:
    """ANSI colour helper with an enable/disable switch (for --no-color)."""

    enabled = True

    def _wrap(self, code: str, text: Any) -> str:
        if not self.enabled:
            return str(text)
        return f"\033[{code}m{text}\033[0m"

    # shorthand helpers matching the original tool's colour variables
    def bl(self, text: Any) -> str:
        return self._wrap("30", text)

    def re(self, text: Any) -> str:
        return self._wrap("1;31", text)

    def gr(self, text: Any) -> str:
        return self._wrap("1;32", text)

    def ye(self, text: Any) -> str:
        return self._wrap("1;33", text)

    def blu(self, text: Any) -> str:
        return self._wrap("1;34", text)

    def mage(self, text: Any) -> str:
        return self._wrap("1;35", text)

    def cy(self, text: Any) -> str:
        return self._wrap("1;36", text)

    def wh(self, text: Any) -> str:
        return self._wrap("1;37", text)

    def disable(self) -> None:
        self.enabled = False

    def enable(self) -> None:
        self.enabled = True

    def init_platform(self) -> None:
        """Enable ANSI on legacy Windows terminals when colorama is present."""
        if os.name == "nt":
            try:
                import colorama

                colorama.init()
            except ImportError:
                pass


C = _Colors()


# --- basic printing -------------------------------------------------------

def print_error(message: Any) -> None:
    print(f" {C.re('[!]')} {message}", file=sys.stderr)


def print_ok(message: Any) -> None:
    print(f" {C.gr('[+]')} {message}")


def _pair(label: str, value: Any, color: str = "gr") -> None:
    if value in (None, "", [], {}):
        return
    painted = getattr(C, color)(value)
    print(f" {C.wh(label.ljust(16))}: {painted}")


def _header(text: str) -> None:
    print(f"\n {C.wh('==========')}{C.gr(text)}{C.wh('==========')}")


# --- presenters -----------------------------------------------------------

def print_ip(data: dict) -> None:
    _header(" SHOW INFORMATION IP ADDRESS ")
    pairs = [
        ("IP address", "ip", "gr"),
        ("Version", "version", "gr"),
        ("Country", "country", "gr"),
        ("Country Code", "country_code", "gr"),
        ("City", "city", "gr"),
        ("Continent", "continent", "gr"),
        ("Region", "region", "gr"),
        ("Region Code", "region_code", "gr"),
        ("Latitude", "latitude", "gr"),
        ("Longitude", "longitude", "gr"),
        ("Maps", "maps", "cy"),
        ("Postal", "postal", "gr"),
        ("Calling Code", "calling_code", "gr"),
        ("Capital", "capital", "gr"),
        ("Flag", "flag", "ye"),
        ("ASN", "asn", "gr"),
        ("ORG", "org", "gr"),
        ("ISP", "isp", "gr"),
        ("Domain", "domain", "gr"),
        ("Timezone", "timezone", "gr"),
        ("UTC", "utc", "gr"),
        ("Current Time", "current_time", "gr"),
        ("Reverse DNS", "reverse_dns", "cy"),
        ("Source", "source", "blu"),
    ]
    for label, key, color in pairs:
        _pair(label, data.get(key), color)
    private = data.get("private")
    if private is not None:
        _pair("Private IP", private, "ye")
    rdap = data.get("rdap")
    if isinstance(rdap, dict):
        if rdap.get("error"):
            _pair("RDAP", rdap.get("error"), "ye")
        else:
            _pair("RDAP handle", rdap.get("handle"), "cy")
            _pair("RDAP name", rdap.get("name"), "cy")
            _pair("RDAP range", f"{rdap.get('start_address')} - {rdap.get('end_address')}", "cy")
            emails = rdap.get("abuse_emails") or []
            if emails:
                _pair("Abuse contact", ", ".join(emails), "re")


def print_phone(data: dict) -> None:
    _header(" SHOW INFORMATION PHONE NUMBERS ")
    pairs = [
        ("Input", "input", "gr"),
        ("Location", "location", "gr"),
        ("Region Code", "region_code", "gr"),
        ("Country", "country", "gr"),
        ("Timezone", "timezone", "gr"),
        ("Operator", "carrier", "gr"),
        ("Valid number", "valid", "ye"),
        ("Possible number", "possible", "ye"),
        ("Line type", "line_type", "ye"),
        ("International", "international", "gr"),
        ("E.164", "e164", "cy"),
        ("National", "national", "gr"),
        ("Mobile format", "mobile_format", "gr"),
        ("Country code", "country_code", "gr"),
    ]
    for label, key, color in pairs:
        _pair(label, data.get(key), color)


def print_username(username: str, results: list) -> None:
    found = sum(1 for r in results if r.get("status") == "found")
    errors = sum(1 for r in results if r.get("status") == "error")
    _header(f" SHOW INFORMATION USERNAME @{username} ")
    marks = {"found": C.gr("+"), "not_found": C.ye("-"), "error": C.re("!")}
    print()
    for row in results:
        mark = marks.get(row.get("status"), C.re("?"))
        line = f" {C.wh('[')} {mark} {C.wh(']')} {row.get('site', '?')}: {C.gr(row.get('url', ''))}"
        if row.get("status") == "error":
            line += f" {C.re(row.get('detail', ''))}"
        print(line)
    summary = f" {found}/{len(results)} found"
    if errors:
        summary += f" ({errors} lookup errors)"
    print(f"\n {C.wh('Summary:')}{C.gr(summary)}")


def print_email(data: dict) -> None:
    _header(" SHOW INFORMATION EMAIL ")
    _pair("Input", data.get("input"), "gr")
    _pair("Domain", data.get("domain"), "gr")
    _pair("Provider", data.get("provider"), "gr")
    _pair("Disposable", data.get("disposable"), "ye" if data.get("disposable") else "gr")
    _pair("Syntax valid", data.get("syntax_valid"), "gr")
    mx_servers = data.get("mx_servers") or []
    _pair("Has MX", data.get("has_mx"), "gr")
    if mx_servers:
        for index, host in enumerate(mx_servers, start=1):
            _pair(f"MX {index}", host, "cy")
    if data.get("mx_note"):
        _pair("MX note", data.get("mx_note"), "ye")
    breaches = data.get("breaches")
    if isinstance(breaches, list):
        if breaches:
            _pair("Breaches", f"{len(breaches)} found", "re")
            for name in breaches:
                _pair("", name, "re")
        else:
            _pair("Breaches", "none found", "gr")
    elif breaches is None:
        _pair("Breaches", f"skipped ({data.get('breach_note', 'n/a')})", "ye")
    if data.get("breach_note") and isinstance(breaches, list):
        _pair("Breach note", data.get("breach_note"), "ye")
    gravatar = data.get("gravatar")
    if isinstance(gravatar, dict):
        if gravatar.get("found"):
            _pair("Gravatar", f"yes — {gravatar.get('display_name') or gravatar.get('profile_url')}", "cy")
            if gravatar.get("location"):
                _pair("Gravatar loc", gravatar.get("location"), "gr")
        elif gravatar.get("found") is False:
            _pair("Gravatar", "no profile for this email", "gr")
        else:
            _pair("Gravatar", gravatar.get("error", "unavailable"), "ye")


def print_links(data: dict) -> None:
    links = data.get("osint_links") or []
    if not links:
        return
    print(f"\n {C.wh('==========')}{C.mage('OSINT SEARCH LINKS')}{C.wh('==========')}")
    for link in links:
        print(f" {C.wh('[')} {C.cy('+')} {C.wh(']')} {link.get('label')}: {C.blu(link.get('url'))}")


def print_history(rows: list, heading: str = " HISTORY ") -> None:
    _header(heading)
    if not rows:
        print(f"\n {C.ye('No history yet — run some lookups first.')}")
        return
    print()
    for row in rows:
        status = str(row.get("status", ""))
        mark = C.gr("ok") if status == "ok" else C.re(status or "?")
        kind = str(row.get("kind", "")).ljust(9)
        print(
            f" {C.bl(row.get('ts', ''))} {C.cy(kind)} {mark} "
            f"{C.wh(row.get('target', ''))} {C.wh('—')} {C.gr(row.get('summary', ''))}"
        )


def print_your_ip(ip_text: str, geo: dict | None, geo_error: str | None) -> None:
    _header(" SHOW INFORMATION YOUR IP ")
    _pair("Your IP", ip_text, "cy")
    if geo:
        for label, key in (("Country", "country"), ("City", "city"), ("ISP", "isp"), ("Maps", "maps")):
            value = geo.get(key)
            _pair(label, value, "cy" if key == "maps" else "gr")
    elif geo_error:
        _pair("Geolocation", f"unavailable ({geo_error})", "ye")


# --- export ---------------------------------------------------------------

def flatten(data: dict, prefix: str = "") -> dict:
    """Flatten nested dicts into dotted keys (lists are stringified)."""
    flat: dict = {}
    for key, value in data.items():
        name = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict):
            flat.update(flatten(value, name))
        elif isinstance(value, list):
            flat[name] = "; ".join(str(item) for item in value)
        else:
            flat[name] = value
    return flat


def _safe_target(target: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in str(target))
    return cleaned.strip("_")[:48] or "target"


def save_result(data: dict, kind: str, target: str, out_dir: Path | str) -> Path:
    """Write a single lookup result as pretty JSON; returns the file path."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = out / f"{kind}_{_safe_target(target)}_{stamp}.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return path


def save_batch(records: list, kind: str, out_dir: Path | str) -> tuple[Path, Path]:
    """Write batch records as JSON + CSV; returns (json_path, csv_path)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    json_path = out / f"batch_{kind}_{stamp}.json"
    csv_path = out / f"batch_{kind}_{stamp}.csv"
    json_path.write_text(json.dumps(records, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    rows: list[dict] = []
    for record in records:
        if kind == "username" and isinstance(record.get("results"), list):
            base = {"target": record.get("target"), "error": record.get("error", "")}
            for sub in record["results"]:
                rows.append({**base, **flatten(sub)})
        else:
            rows.append(flatten(record))
    fieldnames: list[str] = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return json_path, csv_path
