"""Prebuilt OSINT search links (dork-style footprints) for every target type.

These are plain search-engine / service deep links — no API keys, no network
calls. They are attached to every lookup result so reports, PDFs and the web
app all carry ready-to-click investigation paths.
"""

from __future__ import annotations

from urllib.parse import quote_plus


def _google(query: str) -> str:
    return f"https://www.google.com/search?q={quote_plus(query)}"


def _bing(query: str) -> str:
    return f"https://www.bing.com/search?q={quote_plus(query)}"


def _duck(query: str) -> str:
    return f"https://duckduckgo.com/?q={quote_plus(query)}"


def _link(label: str, url: str) -> dict:
    return {"label": label, "url": url}


def _ip_links(ip: str) -> list[dict]:
    return [
        _link("Shodan host", f"https://www.shodan.io/host/{ip}"),
        _link("Censys hosts", f"https://search.censys.io/hosts/{ip}"),
        _link("VirusTotal", f"https://www.virustotal.com/gui/ip-address/{ip}"),
        _link("AbuseIPDB check", f"https://www.abuseipdb.com/check/{ip}"),
        _link("GreyNoise", f"https://viz.greynoise.io/ip/{ip}"),
        _link("urlscan.io", f"https://urlscan.io/search/#ip%3A{ip}"),
        _link("RDAP / whois", f"https://rdap.org/ip/{ip}"),
        _link("BGPMon / BGPView", f"https://bgpview.io/ip/{ip}"),
        _link(f'Google "{ip}"', _google(f'"{ip}"')),
        _link(f'Bing "{ip}"', _bing(f'"{ip}"')),
    ]


def _phone_links(data: dict) -> list[dict]:
    e164 = str(data.get("e164") or data.get("input") or "")
    digits = "".join(ch for ch in e164 if ch.isdigit())
    intl = str(data.get("international") or e164)
    national = str(data.get("national") or digits)
    links = [
        _link("WhatsApp profile", f"https://wa.me/{digits}"),
        _link("Truecaller search", f"https://www.truecaller.com/search/{e164}"),
        _link(f'Google "{e164}"', _google(f'"{e164}"')),
        _link(f'Google "{intl}"', _google(f'"{intl}"')),
        _link(f'Google "{national}"', _google(f'"{national}"')),
        _link(f'Google "{digits}" (pasted leaks)', _google(f'"{digits}" site:pastebin.com OR site:ghostbin.com')),
        _link(f'Google "{e164}" on Facebook', _google(f'"{e164}" site:facebook.com')),
        _link(f'Google "{e164}" on LinkedIn', _google(f'"{e164}" site:linkedin.com/in')),
        _link(f'Bing "{digits}"', _bing(f'"{digits}"')),
        _link(f'DuckDuckGo "{digits}"', _duck(f'"{digits}"')),
    ]
    return links


def _email_links(email: str) -> list[dict]:
    return [
        _link("EmailRep reputation", f"https://emailrep.io/{email}"),
        _link("Have I Been Pwned", f"https://haveibeenpwned.com/account/{email}"),
        _link("Gravatar profile", "https://en.gravatar.com/"),
        _link("Google (quoted)", _google(f'"{email}"')),
        _link("Google paste leaks", _google(f'"{email}" site:pastebin.com')),
        _link("Google GitHub code", _google(f'"{email}" site:github.com')),
        _link("Google LinkedIn", _google(f'"{email}" site:linkedin.com')),
        _link("Bing (quoted)", _bing(f'"{email}"')),
        _link("DuckDuckGo (quoted)", _duck(f'"{email}"')),
    ]


def _username_links(username: str) -> list[dict]:
    return [
        _link("Google (quoted)", _google(f'"{username}"')),
        _link("Google dork: people", _google(f'"{username}" (inurl:profile OR intitle:profile)')),
        _link("Bing (quoted)", _bing(f'"{username}"')),
        _link("DuckDuckGo (quoted)", _duck(f'"{username}"')),
        _link("GitHub user search", f"https://github.com/search?q={quote_plus(username)}&type=users"),
        _link("Telegram public", f"https://t.me/{username}"),
    ]


def build(kind: str, target: str, data: dict | None = None) -> list[dict]:
    """Return labelled OSINT links for ``kind`` ('ip'|'phone'|'username'|'email')."""
    data = data or {}
    if kind == "ip":
        return _ip_links(str(data.get("ip") or target))
    if kind == "phone":
        return _phone_links({**data, "input": target})
    if kind == "email":
        address = str(data.get("input") or target).strip()
        return _email_links(address)
    if kind == "username":
        return _username_links(str(data.get("target") or target).strip().lstrip("@"))
    if kind == "your-ip":
        return _ip_links(str(data.get("ip") or target))
    return []
