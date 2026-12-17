# GhostTrack

[![CI](https://github.com/Analoggeek/Tracking/actions/workflows/ci.yml/badge.svg)](https://github.com/Analoggeek/Tracking/actions/workflows/ci.yml)

OSINT / information-gathering tool to look up **IP addresses**, **phone numbers**, **usernames** and **email addresses** — with a searchable lookup history.

<img src="https://github.com/HunxByts/GhostTrack/blob/main/asset/bn.png"/>

> **Provenance** — this repository is a reworked copy of
> [HunxByts/GhostTrack](https://github.com/HunxByts/GhostTrack) (original code by **HUNX04**,
> `Version 2.2`). The original author asks that derivatives credit their GitHub account —
> please keep this notice and the credit inside `GhostTR.py` intact, or fork upstream instead.

---

## What's new in this edition (v3)

The single 315-line script was reworked into a tested, modular package:

| Area | Before (v2.2) | Now (v3) |
|---|---|---|
| Structure | one monolithic script | `ghosttrack/` package (trackers, CLI, menu, batch) |
| Network calls | no timeouts — could hang forever | 10 s timeouts everywhere, friendly errors |
| Error handling | crash on invalid IP / phone | graceful messages, correct exit codes |
| Invalid menu input | infinite loop bug | proper loop, returns to menu |
| IP lookup | single API, over `http://` | `https`, ipwho.is → ipapi.co fallback, reverse DNS, private-IP guard |
| Phone tracker | default region hardcoded to Indonesia | default region `IN` (configurable `--region`), no parse crashes |
| Username scan | 24 sequential requests, no User-Agent, dead sites | **parallel** (12 workers), browser UA, dead/duplicate sites removed + Reddit, Steam, Spotify, GitLab, npm, dev.to, Keybase… |
| Results | printed then lost | saved as **JSON/CSV reports** in `results/` |
| History | none | **SQLite lookup history** — review, search, clear (`--history`) |
| Batch mode | none | `--batch-ip / --batch-phone / --batch-username / --batch-email` from a file |
| Scripting | interactive only | full CLI (`--ip`, `--phone`, `--username`, `--email`, `--your-ip`, `--no-save`, `--no-color`) |
| API keys | none | optional **`.env`** keys: `IPINFO_TOKEN`, `HIBP_API_KEY` (see `.env.example`) |
| Quality | no tests, unpinned deps | **87 tests**, ruff lint, GitHub Actions CI, pinned requirements |

## Features

1. **IP Tracker** — country, city, region, coordinates + Google Maps link, ASN/ORG/ISP, timezone, reverse DNS (ipwho.is → ipapi.co fallback, plus ipinfo.io when `IPINFO_TOKEN` is set)
2. **Show Your IP** — your public IP via ipify, with geolocation
3. **Phone Number Tracker** — validation, carrier, line type, region, timezone, E.164/international formats (offline, via libphonenumber)
4. **Username Tracker** — parallel availability scan across ~30 platforms
5. **Email Tracker** — syntax, provider, disposable-domain check, **MX records** (real DNS), and **breach lookup** via Have I Been Pwned when `HIBP_API_KEY` is set
6. **History** — every lookup (ok or error) is recorded in `results/history.db`; view/search/clear from menu or CLI
7. **Batch mode** — process a whole file of targets, export JSON **and** CSV

## Installation

### Linux (deb)
```bash
sudo apt-get install git python3
```

### Termux
```bash
pkg install git python3
```

### Setup
```bash
git clone https://github.com/Analoggeek/Tracking.git
cd Tracking
pip3 install -r requirements.txt
```

## Usage

### Interactive menu (same as always)
```bash
python3 GhostTR.py
```

<img src="https://github.com/HunxByts/GhostTrack/blob/main/asset/ip.png" />

### CLI / scripting
```bash
python3 GhostTR.py --ip 8.8.8.8                 # geolocate an IP
python3 GhostTR.py --your-ip                    # show + locate your own IP
python3 GhostTR.py --phone +919876543210        # analyse a phone number
python3 GhostTR.py --phone 9876543210 --region IN
python3 GhostTR.py --username octocat           # scan social platforms
python3 GhostTR.py --email someone@gmail.com    # email: MX, provider, breaches
python3 GhostTR.py --ip 1.1.1.1 --no-save       # don't write a report file
python3 GhostTR.py --help                       # all options
```

### History
```bash
python3 GhostTR.py --history                    # 10 most recent lookups
python3 GhostTR.py --history 50                 # last 50
python3 GhostTR.py --history-search 8.8.8.8     # search targets + payloads
python3 GhostTR.py --history-clear              # wipe the history DB
python3 GhostTR.py --no-history                 # don't record this run
```

### Optional API keys (`.env`)
```bash
cp .env.example .env      # then fill in what you need — .env is git-ignored
```
- `IPINFO_TOKEN` — promotes ipinfo.io to the first IP geolocation source
- `HIBP_API_KEY` — enables breach lookups in the email tracker

### Batch mode
```bash
# targets.txt: one target per line, '#' starts a comment
python3 GhostTR.py --batch-ip targets.txt --output results
python3 GhostTR.py --batch-username handles.txt
python3 GhostTR.py --batch-email emails.txt
```
Reports land in `results/` as timestamped `.json` (plus `.csv` for batches); the history DB lives next to them (`results/history.db`).

## Phone tracker menu

<img src="https://github.com/HunxByts/GhostTrack/blob/main/asset/phone.png" />

Default region is now **India (`IN`)** — change with `--region` (e.g. `--region US`).

## Username tracker menu

<img src="https://github.com/HunxByts/GhostTrack/blob/main/asset/User.png"/>

On the IP Track menu you can combo with the [Seeker](https://github.com/thewhiteh4t/seeker) tool to get a target IP (with the target's consent).

## Project layout

```
GhostTR.py               # launcher (keeps the classic entry point)
.env.example             # optional API keys template (copy to .env)
ghosttrack/
├── cli.py               # argparse entry point
├── menu.py              # interactive menu loop
├── runners.py           # lookup → print → save + history pipeline
├── batch.py             # batch file processing
├── history.py           # SQLite lookup history
├── output.py            # colours, presenters, JSON/CSV export
├── config.py            # timeouts, region, .env loader, API keys
├── errors.py            # TrackerError hierarchy
├── banner.py            # ASCII banners
└── trackers/
    ├── ip.py            # geolocation + reverse DNS
    ├── phone.py         # libphonenumber analysis
    ├── username.py      # parallel platform scan
    └── email.py         # MX + disposable + HIBP breach check
tests/                   # 87 pytest tests (all network mocked)
.github/workflows/ci.yml # ruff + pytest on 3.10/3.11/3.12
```

## Development

```bash
pip3 install -r requirements-dev.txt
ruff check .        # lint
pytest              # run the test suite
```

CI runs lint + tests on every push and pull request.

## Author / credits

- **Original tool:** [HunxByts](https://github.com/HunxByts) (code by HUNX04) —
  [HunxByts/GhostTrack](https://github.com/HunxByts/GhostTrack) v2.2
- **Rework edition:** modular structure, tests, CI and batch/CLI features

## Disclaimer

This tool only queries **public APIs** and public web pages for OSINT/research
purposes. Respect other people's privacy and applicable laws (including the IT Act
and data-protection rules in India). Do not use it to stalk, harass, or collect
personal data about someone without a lawful basis or their consent.
