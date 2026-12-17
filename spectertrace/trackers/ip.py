"""IP geolocation: ipwho.is primary with ipapi.co fallback, plus reverse DNS."""

from __future__ import annotations

import ipaddress
import socket
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from typing import Any
from urllib.parse import urlparse

import requests

from spectertrace import config
from spectertrace.errors import InvalidTargetError, NetworkError

# (source name, URL template) tried in order; ipinfo.io is prepended when
# IPINFO_TOKEN is configured via .env
SOURCES = (
    ("ipwho.is", "https://ipwho.is/{ip}"),
    ("ipapi.co", "https://ipapi.co/{ip}/json/"),
)


def _source_list() -> list[tuple[str, str]]:
    sources = list(SOURCES)
    token = config.get_api_key("IPINFO_TOKEN")
    if token:
        sources.insert(0, ("ipinfo.io", f"https://ipinfo.io/{{ip}}/json?token={token}"))
    return sources


def _adapt(source: str, data: dict) -> dict:
    """Map source-specific payloads (currently ipinfo.io) onto our schema."""
    if source != "ipinfo.io":
        return data
    out = dict(data)
    loc = out.get("loc")
    if isinstance(loc, str) and "," in loc:
        parts = loc.split(",", 1)
        out.setdefault("latitude", parts[0].strip())
        out.setdefault("longitude", parts[1].strip())
    country = out.get("country")
    if isinstance(country, str) and len(country) == 2:
        out.setdefault("country_code", country)
    if out.get("hostname"):
        out.setdefault("domain", out["hostname"])
    return out


def normalize(value: str | None) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    """Parse user input (bare IP, bracketed IPv6, or URL) into an IP address."""
    text = (value or "").strip()
    if not text:
        raise InvalidTargetError("IP address is required (example: 8.8.8.8)")
    host = text
    if "://" in text:
        host = urlparse(text).hostname or ""
    try:
        return ipaddress.ip_address(host.strip().strip("[]"))
    except ValueError as exc:
        raise InvalidTargetError(f"'{value}' is not a valid IP address") from exc


def _require_public(addr) -> None:
    special = (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_unspecified
    )
    if special:
        raise InvalidTargetError(
            f"{addr} is a private/reserved address — public geolocation needs a public IP"
        )


def maps_link(lat: float | None, lon: float | None, zoom: int = 15) -> str | None:
    if lat is None or lon is None:
        return None
    return f"https://www.google.com/maps/@{lat},{lon},{zoom}z"


def reverse_dns(addr, timeout: float | None = None) -> str | None:
    """Best-effort PTR lookup with a hard time budget; never raises."""
    budget = timeout if timeout is not None else config.RDNS_TIMEOUT
    ip_text = str(addr)

    def _resolve() -> str | None:
        try:
            return socket.gethostbyaddr(ip_text)[0]
        except (socket.herror, socket.gaierror, OSError):
            return None

    pool = ThreadPoolExecutor(max_workers=1)
    try:
        return pool.submit(_resolve).result(timeout=budget)
    except FuturesTimeoutError:
        return None
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def _fetch(url: str, timeout: float) -> dict:
    """Perform one HTTP JSON GET. Split out so tests can monkeypatch it."""
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError("payload is not a JSON object")
    return data


def _pick(data: dict, *keys: str, default: Any = "N/A") -> Any:
    for key in keys:
        value = data.get(key)
        if value not in (None, ""):
            return value
    return default


def _dct(value) -> dict:
    return value if isinstance(value, dict) else {}


def _normalize(source: str, addr, data: dict) -> dict:
    try:
        lat = float(data["latitude"]) if data.get("latitude") is not None else None
        lon = float(data["longitude"]) if data.get("longitude") is not None else None
    except (KeyError, TypeError, ValueError):
        lat = lon = None

    conn = _dct(data.get("connection"))
    tz = _dct(data.get("timezone"))
    flag = _dct(data.get("flag"))

    return {
        "source": source,
        "ip": str(addr),
        "version": _pick(data, "version", "type", default=f"IPv{addr.version}"),
        "continent": _pick(data, "continent"),
        "continent_code": _pick(data, "continent_code"),
        "country": _pick(data, "country", "country_name"),
        "country_code": _pick(data, "country_code"),
        "region": _pick(data, "region", "region_name"),
        "region_code": _pick(data, "region_code"),
        "city": _pick(data, "city"),
        "postal": _pick(data, "postal", "zip"),
        "latitude": lat,
        "longitude": lon,
        "maps": maps_link(lat, lon),
        "calling_code": _pick(data, "calling_code", "country_calling_code"),
        "capital": _pick(data, "capital"),
        "flag": _pick(flag, "emoji"),
        "asn": _pick(conn, "asn", default=_pick(data, "asn", default="N/A")),
        "org": _pick(conn, "org", default=_pick(data, "org", default="N/A")),
        "isp": _pick(conn, "isp", default=_pick(data, "isp", "network", default="N/A")),
        "domain": _pick(conn, "domain", default=_pick(data, "domain", "hostname", default="N/A")),
        "timezone": _pick(tz, "id", default=_pick(data, "timezone", "time_zone", default="N/A")),
        "utc": _pick(tz, "utc"),
        "current_time": _pick(tz, "current_time"),
        "private": bool(addr.is_private),
        "reverse_dns": None,
    }


def _rdap_fetch(url: str, timeout: float) -> dict:
    """RDAP HTTP GET — split out so tests can monkeypatch it."""
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError("RDAP payload is not a JSON object")
    return data


def _abuse_emails(entities) -> list[str]:
    emails: set[str] = set()
    for entity in entities or []:
        if not isinstance(entity, dict):
            continue
        roles = [str(role).lower() for role in entity.get("roles") or []]
        vcard = entity.get("vcardArray")
        if "abuse" not in roles and "registrant" not in roles:
            continue
        if not (isinstance(vcard, list) and len(vcard) >= 2 and isinstance(vcard[1], list)):
            continue
        for item in vcard[1]:
            if isinstance(item, (list, tuple)) and len(item) >= 4 and item[0] == "email":
                value = str(item[3]).strip()
                if value:
                    emails.add(value)
    return sorted(emails)


def rdap_enrich(addr, timeout: float | None = None) -> dict | None:
    """Deep RDAP/whois enrichment (registry, handle, range, abuse contact).

    Never raises — failures come back as ``{"error": ...}`` so the main
    geolocation result is still delivered.
    """
    budget = timeout if timeout is not None else config.REQUEST_TIMEOUT
    url = f"https://rdap.org/ip/{addr}"
    try:
        data = _rdap_fetch(url, budget)
    except requests.RequestException as exc:
        return {"error": f"RDAP unavailable ({exc.__class__.__name__})"}
    except ValueError as exc:
        return {"error": f"RDAP bad payload ({exc})"}
    return {
        "handle": data.get("handle"),
        "name": data.get("name"),
        "country": data.get("country"),
        "type": data.get("type"),
        "start_address": data.get("startAddress"),
        "end_address": data.get("endAddress"),
        "cidr0_cidrs": [
            cidr.get("v4prefix") or cidr.get("v6prefix")
            for cidr in data.get("cidr0_cidrs") or []
            if isinstance(cidr, dict)
        ]
        or None,
        "status": data.get("status") or None,
        "abuse_emails": _abuse_emails(data.get("entities")),
        "port43": data.get("port43"),
    }


def lookup(
    ip: str | None,
    *,
    timeout: float | None = None,
    with_rdns: bool = True,
    with_rdap: bool = False,
) -> dict:
    """Geolocate ``ip``; raises TrackerError subclasses on failure."""
    addr = normalize(ip)
    _require_public(addr)
    budget = timeout if timeout is not None else config.REQUEST_TIMEOUT

    errors: list[str] = []
    for source, template in _source_list():
        url = template.format(ip=addr)
        try:
            data = _fetch(url, budget)
        except requests.RequestException as exc:
            errors.append(f"{source}: {exc.__class__.__name__}")
            continue
        except ValueError as exc:
            errors.append(f"{source}: bad payload ({exc})")
            continue
        data = _adapt(source, data)

        if data.get("success") is False or data.get("error"):
            reason = data.get("message") or data.get("reason") or "lookup refused"
            errors.append(f"{source}: {reason}")
            continue
        if not any(data.get(key) for key in ("country", "country_name", "city", "region")):
            errors.append(f"{source}: empty geolocation payload")
            continue

        result = _normalize(source, addr, data)
        if with_rdns:
            result["reverse_dns"] = reverse_dns(addr)
        if with_rdap:
            result["rdap"] = rdap_enrich(addr, budget)
        return result

    detail = "; ".join(errors) or "no sources attempted"
    raise NetworkError(f"IP geolocation failed for {addr} — {detail}")
