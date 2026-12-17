# SpecterTrace

**Deep OSINT Toolkit — by Analoggeek**

[![CI](https://github.com/Analoggeek/Tracking/actions/workflows/ci.yml/badge.svg)](https://github.com/Analoggeek/Tracking/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue)
![Version](https://img.shields.io/badge/version-4.0.0-informational)

<img src="website/hero.png" alt="SpecterTrace — deep OSINT intelligence visual" width="900" />

One target in — **full intelligence out**. SpecterTrace is a deep
**OSINT (open-source intelligence)** toolkit for **cybersecurity research,
digital investigations and defensive analysis**. Point it at a phone number,
IP address, username or email and it aggregates every public thread of
information into a single report — exportable to **PDF**, searchable in a
local **history database**, usable from the **CLI**, a **desktop GUI** or a
**modern web app**.

```
  ____  ____  _____ ____ _____ _____ ____ _____ ____      _    ____ _____
 / ___||  _ \| ____/ ___|_   _| ____|  _ \_   _|  _ \    / \  / ___| ____|
 \___ \| |_) |  _|| |     | | |  _| | |_) || | | |_) |  / _ \| |   |  _|
  ___) |  __/| |__| |___  | | | |___|  _ < | | |  _ <  / ___ \ |___| |___
 |____/|_|   |_____\____| |_| |_____|_| \_\|_|_|_| \_\/_/   \_\____|_____|
```

---

## Highlights

| Capability | What you get |
|---|---|
| 📞 **Phone deep scan** | Carrier, line type, region, timezone, validation (libphonenumber) + footprints across search engines, WhatsApp, Truecaller, Facebook, LinkedIn and paste sites |
| 🌐 **IP deep dive** | Multi-source geolocation (ipwho.is → ipapi.co → optional ipinfo.io), reverse DNS, **RDAP/whois** with abuse contacts, maps link, Shodan · Censys · VirusTotal · GreyNoise · AbuseIPDB pivots |
| 👤 **Username sweep** | Parallel scan of **30+ platforms** (GitHub, Reddit, Instagram, Steam, Spotify, GitLab, TikTok…) with per-site live status |
| 📧 **Email analysis** | Real **MX lookup** (DNS), provider & disposable detection, **Have I Been Pwned** breach check (API key), **Gravatar** profile enrichment |
| 📄 **PDF reports** | One flag/button turns any investigation into a clean, printable PDF with details + all OSINT links |
| 🗃️ **History** | Every run (ok or error) in a local SQLite DB — review, search, clear |
| 📦 **Batch mode** | Feed whole target lists; JSON + CSV export |
| 🖥️ **Three interfaces** | CLI · Tkinter desktop GUI · **modern web app** |
| 🔗 **OSINT links** | Every result ships with ready-to-click dork/pivot links |

## Quick start

```bash
git clone https://github.com/Analoggeek/Tracking.git
cd Tracking
pip3 install -r requirements.txt

python3 SpecterTrace.py                 # interactive menu
python3 SpecterTrace.py --help          # full CLI
```

### Try the deep scan
```bash
python3 SpecterTrace.py --phone +919876543210 --pdf   # phone intel + PDF report
python3 SpecterTrace.py --ip 8.8.8.8                   # geo + rDNS + RDAP + pivots
python3 SpecterTrace.py --email someone@gmail.com      # MX + gravatar + breaches
python3 SpecterTrace.py --username octocat             # 30+ platform sweep
python3 SpecterTrace.py --your-ip                      # locate yourself
```

### Desktop GUI
```bash
sudo apt install python3-tk        # Debian/Ubuntu (bundled elsewhere)
python3 SpecterTrace.py --gui
```
Dark, friendly window: pick a type (or auto-detect), hit **Deep Scan**,
read results, **Save PDF**, browse **History**.

### Modern web app
```bash
python3 SpecterTrace.py --serve --port 8088
# → http://localhost:8088   (search everything from your browser)
```
Fully responsive dark UI with live search, history panel and **one-click PDF
export** — no external CDNs, works offline on your machine.

<img src="website/hero.png" alt="SpecterTrace web app concept" width="700" />

### Batch + reports
```bash
# targets.txt: one target per line, '#' = comment
python3 SpecterTrace.py --batch-ip targets.txt --output results
python3 SpecterTrace.py --batch-username handles.txt
python3 SpecterTrace.py --batch-email emails.txt
```

### History
```bash
python3 SpecterTrace.py --history                 # last 10 lookups
python3 SpecterTrace.py --history 50              # last 50
python3 SpecterTrace.py --history-search 8.8.8.8  # search targets + payloads
python3 SpecterTrace.py --history-clear           # wipe
```

### Optional API keys
```bash
cp .env.example .env      # .env is git-ignored
```
| Key | Unlocks |
|---|---|
| `IPINFO_TOKEN` | ipinfo.io promoted to first IP geolocation source |
| `HIBP_API_KEY` | Have I Been Pwned breach lookups in the email tracker |

## All CLI flags

| Flag | Purpose |
|---|---|
| `--ip / --phone / --username / --email / --your-ip` | single deep lookup |
| `--batch-ip / --batch-phone / --batch-username / --batch-email` | file-driven batch |
| `--gui` | desktop app (tkinter) |
| `--serve` `--port N` | modern web app (default port 8088) |
| `--pdf` | export PDF report alongside JSON |
| `--history [N]` / `--history-search T` / `--history-clear` | history tools |
| `--region CC` | default phone region (default `IN`) |
| `--output DIR` | reports + `history.db` location (default `results/`) |
| `--no-save` / `--no-history` / `--no-color` | disable writing / recording / ANSI |
| `--env-file FILE` | API key file (default `.env`) |

## Architecture

```
SpecterTrace.py            # launcher
website/                   # modern frontend (index.html · style.css · app.js · hero.png)
spectertrace/
├── cli.py                 # argparse entry (menu, targets, --serve, --gui)
├── menu.py                # interactive menu loop
├── engine.py              # unified deep lookup + auto-detect
├── runners.py             # lookup → print → JSON/PDF → history
├── gui.py                 # tkinter desktop app
├── server.py              # Flask web app + JSON API
├── pdfreport.py           # PDF report builder (fpdf2)
├── history.py             # SQLite history (recent/search/clear)
├── osint_links.py         # dork/pivot link builder per target type
├── batch.py               # batch processing (JSON + CSV)
├── output.py              # colours, presenters, export helpers
├── config.py              # timeouts, region, .env loader, API keys
├── errors.py / banner.py
└── trackers/
    ├── ip.py              # geolocation · rDNS · RDAP enrichment
    ├── phone.py           # libphonenumber intelligence
    ├── username.py        # parallel 30+ platform scan
    └── email.py           # MX · disposable · HIBP · Gravatar
tests/                     # 135 pytest tests (all network mocked)
.github/workflows/ci.yml   # ruff + pytest on 3.10 / 3.11 / 3.12
```

## Development

```bash
pip3 install -r requirements-dev.txt
ruff check .        # lint
pytest              # 135 tests, fully offline
```

CI runs lint + tests on every push and pull request.

## Keywords

`OSINT tool` · `phone number tracker` · `IP geolocation` · `username checker`
· `email lookup` · `MX lookup` · `breach check` · `reverse lookup` ·
`RDAP whois` · `cybersecurity` · `digital forensics` · `threat intelligence` ·
`investigation tools` · `deep search` · `PDF reports` · `SpecterTrace` ·
`by Analoggeek`

## Responsible use

SpecterTrace only queries **public APIs, public DNS and public web pages**.
It is built for **lawful security research, journalism, education and
defensive analysis**. Respect other people's privacy and applicable laws
(including the IT Act and data-protection rules in India). Do not use it to
stalk, harass, or collect personal data about someone without a lawful basis
or their consent.

---

<p align="center"><b>SpecterTrace — Deep OSINT Toolkit · by Analoggeek · © 2026</b></p>
