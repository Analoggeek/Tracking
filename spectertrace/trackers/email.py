"""Email OSINT tracker: syntax, provider, disposable check, MX records, breaches."""

from __future__ import annotations

import re

import requests

from spectertrace import config
from spectertrace.errors import InvalidTargetError

try:  # dnspython is a hard dependency, but degrade gracefully if missing
    import dns.exception
    import dns.resolver
except ImportError:  # pragma: no cover
    dns = None

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@([A-Za-z0-9.\-]+\.[A-Za-z]{2,})$")

FREE_PROVIDERS = {
    "gmail.com": "Google Gmail",
    "googlemail.com": "Google Gmail",
    "outlook.com": "Microsoft Outlook",
    "hotmail.com": "Microsoft Outlook",
    "live.com": "Microsoft Outlook",
    "yahoo.com": "Yahoo Mail",
    "ymail.com": "Yahoo Mail",
    "proton.me": "Proton Mail",
    "protonmail.com": "Proton Mail",
    "icloud.com": "Apple iCloud",
    "me.com": "Apple iCloud",
    "aol.com": "AOL Mail",
    "zoho.com": "Zoho Mail",
    "yandex.com": "Yandex Mail",
    "gmx.com": "GMX Mail",
    "mail.com": "Mail.com",
}

DISPOSABLE_DOMAINS = {
    "mailinator.com", "guerrillamail.com", "guerrillamail.info", "10minutemail.com",
    "tempmail.com", "temp-mail.org", "yopmail.com", "trashmail.com", "sharklasers.com",
    "getnada.com", "dispostable.com", "throwawaymail.com", "maildrop.cc", "fakeinbox.com",
    "mailnesia.com", "moakt.com", "tempr.email", "linshiyouxiang.net", "mailcatch.com",
}


def normalize(value: str | None) -> tuple[str, str]:
    """Split an email into (local, domain); raises InvalidTargetError."""
    raw = (value or "").strip()
    if not raw:
        raise InvalidTargetError("Email address is required (example: name@gmail.com)")
    match = _EMAIL_RE.match(raw)
    if not match:
        raise InvalidTargetError(f"'{raw}' is not a valid email address")
    domain = match.group(1).lower()
    local = raw[: raw.rindex("@")]
    return local, domain


def _mx_lookup(domain: str, timeout: float) -> tuple[list[str], str]:
    """Resolve MX hosts for ``domain``; returns (servers, note). Never raises."""
    if dns is None:
        return [], "dnspython not installed"
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=timeout)
        servers = sorted(
            (str(answer.exchange).rstrip(".") for answer in answers if str(answer.exchange).strip(".")),
            key=str.lower,
        )
        return servers, ""
    except dns.resolver.NXDOMAIN:
        return [], "domain does not exist (NXDOMAIN)"
    except (dns.resolver.NoAnswer, dns.resolver.NoNameservers):
        return [], "no MX record published"
    except (dns.exception.Timeout, dns.resolver.LifetimeTimeout):
        return [], "MX lookup timed out"
    except (dns.exception.DNSException, OSError):
        return [], "MX lookup failed"


def _hibp_get(url: str, *, key: str, timeout: float) -> requests.Response:
    """HIBP API call — split out so tests can monkeypatch it."""
    return requests.get(
        url,
        params={"truncateResponse": "true"},
        headers={"hibp-api-key": key, "User-Agent": config.USER_AGENT},
        timeout=timeout,
    )


def _gravatar_get(url: str, timeout: float) -> requests.Response:
    """Gravatar profile call — split out so tests can monkeypatch it."""
    return requests.get(url, timeout=timeout, headers={"User-Agent": config.USER_AGENT})


def gravatar_lookup(email_addr: str, timeout: float | None = None) -> dict:
    """Check the Gravatar account tied to an email (by MD5 hash). Never raises."""
    import hashlib

    budget = timeout if timeout is not None else config.REQUEST_TIMEOUT
    digest = hashlib.md5(email_addr.strip().lower().encode("utf-8")).hexdigest()
    url = f"https://www.gravatar.com/{digest}.json"
    try:
        response = _gravatar_get(url, budget)
    except requests.RequestException as exc:
        return {"found": None, "error": f"Gravatar unavailable ({exc.__class__.__name__})"}
    if response.status_code == 404:
        return {"found": False, "hash": digest, "profile_url": f"https://gravatar.com/{digest}"}
    if response.status_code != 200:
        return {"found": None, "error": f"Gravatar responded with HTTP {response.status_code}"}
    try:
        payload = response.json()
    except ValueError:
        return {"found": None, "error": "Gravatar returned invalid JSON"}
    entries = payload.get("entry") if isinstance(payload, dict) else None
    entry = entries[0] if isinstance(entries, list) and entries and isinstance(entries[0], dict) else {}
    return {
        "found": True,
        "hash": digest,
        "display_name": entry.get("displayName") or None,
        "preferred_username": entry.get("preferredUsername") or None,
        "profile_url": entry.get("profileUrl") or f"https://gravatar.com/{digest}",
        "location": entry.get("location") or None,
        "about": entry.get("aboutMe") or None,
    }


def _breaches(email: str, key: str | None, timeout: float) -> tuple[list | None, str]:
    if not key:
        return None, "HIBP_API_KEY not set (copy .env.example to .env)"
    url = f"https://haveibeenpwned.com/api/v3/breachedaccount/{email}"
    try:
        response = _hibp_get(url, key=key, timeout=timeout)
    except requests.RequestException as exc:
        return None, f"HIBP request failed ({exc.__class__.__name__})"
    if response.status_code == 200:
        try:
            data = response.json()
        except ValueError:
            return None, "HIBP returned invalid JSON"
        if isinstance(data, list):
            names = [entry.get("Name", str(entry)) if isinstance(entry, dict) else str(entry)
                     for entry in data]
            return names, ""
        return None, "unexpected HIBP payload"
    if response.status_code == 404:
        return [], ""
    if response.status_code in (401, 403):
        return None, "HIBP rejected the API key (401/403)"
    if response.status_code == 429:
        return None, "HIBP rate limited us (429)"
    return None, f"HIBP responded with HTTP {response.status_code}"


def lookup(
    email: str | None,
    *,
    timeout: float | None = None,
    hibp_key: str | None = None,
    with_gravatar: bool = False,
) -> dict:
    """Analyse an email address; raises TrackerError subclasses on bad input."""
    local, domain = normalize(email)
    budget = timeout if timeout is not None else config.REQUEST_TIMEOUT
    key = hibp_key if hibp_key is not None else config.get_api_key("HIBP_API_KEY")

    mx_servers, mx_note = _mx_lookup(domain, budget)
    breaches, breach_note = _breaches(f"{local}@{domain}", key, budget)
    gravatar = gravatar_lookup(f"{local}@{domain}", budget) if with_gravatar else None

    return {
        "gravatar": gravatar,
        "input": f"{local}@{domain}",
        "domain": domain,
        "local_part": local,
        "provider": FREE_PROVIDERS.get(domain, "Custom / corporate domain"),
        "disposable": domain in DISPOSABLE_DOMAINS,
        "mx_servers": mx_servers,
        "has_mx": bool(mx_servers),
        "mx_note": mx_note,
        "breaches": breaches,
        "breach_count": len(breaches) if isinstance(breaches, list) else None,
        "breach_note": breach_note,
        "syntax_valid": True,
    }
