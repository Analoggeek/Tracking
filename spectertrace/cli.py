"""Command-line interface: argparse entry point for SpecterTrace."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from spectertrace import __version__, batch, menu, output, runners
from spectertrace.config import DEFAULT_PHONE_REGION, ENV_FILE, RESULTS_DIR, load_env
from spectertrace.errors import TrackerError
from spectertrace.history import make_history

_EPILOG = """\
examples:
  python3 SpecterTrace.py                            interactive menu
  python3 SpecterTrace.py --gui                      desktop GUI (needs python3-tk)
  python3 SpecterTrace.py --serve --port 8088        modern web app at http://localhost:8088
  python3 SpecterTrace.py --ip 8.8.8.8               deep IP dive (geo + rDNS + RDAP)
  python3 SpecterTrace.py --phone +919876543210 --pdf  phone intel + PDF report
  python3 SpecterTrace.py --username octocat         scan 30+ social platforms
  python3 SpecterTrace.py --email name@gmail.com     MX + provider + breaches + gravatar
  python3 SpecterTrace.py --batch-ip targets.txt     batch mode from a file
  python3 SpecterTrace.py --history                  show recent lookup history
  python3 SpecterTrace.py --ip 1.1.1.1 --no-save     skip writing a report

SpecterTrace — Deep OSINT Toolkit. by Analoggeek.
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="SpecterTrace.py",
        description=(
            "SpecterTrace — deep OSINT toolkit for IPs, phone numbers, usernames "
            "and emails (by Analoggeek)."
        ),
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"SpecterTrace {__version__}")

    target = parser.add_mutually_exclusive_group()
    target.add_argument("--ip", metavar="ADDR", help="geolocate an IP address")
    target.add_argument("--phone", metavar="NUMBER", help="analyse a phone number")
    target.add_argument("--username", metavar="NAME", help="check a username on social sites")
    target.add_argument("--email", metavar="ADDRESS", help="analyse an email address")
    target.add_argument("--your-ip", action="store_true", help="show and locate your own IP")
    target.add_argument("--batch-ip", metavar="FILE", help="IPs to geolocate, one per line")
    target.add_argument("--batch-phone", metavar="FILE", help="phone numbers, one per line")
    target.add_argument(
        "--batch-username", metavar="FILE", help="usernames to scan, one per line"
    )
    target.add_argument("--batch-email", metavar="FILE", help="emails to analyse, one per line")
    target.add_argument("--gui", action="store_true", help="launch the desktop GUI (tkinter)")

    history = parser.add_mutually_exclusive_group()
    history.add_argument(
        "--history",
        nargs="?",
        const=10,
        type=int,
        default=None,
        metavar="N",
        help="show the N most recent lookups (default 10)",
    )
    history.add_argument("--history-search", metavar="TERM", help="search lookup history")
    history.add_argument("--history-clear", action="store_true", help="delete all history rows")

    parser.add_argument(
        "--region",
        default=DEFAULT_PHONE_REGION,
        metavar="CC",
        help=f"default phone country region (default: {DEFAULT_PHONE_REGION})",
    )
    parser.add_argument(
        "--output",
        default=str(RESULTS_DIR),
        metavar="DIR",
        help=f"directory for saved reports + history.db (default: {RESULTS_DIR})",
    )
    parser.add_argument(
        "--pdf", action="store_true", help="also export each single-target result as a PDF report"
    )
    parser.add_argument(
        "--serve", action="store_true", help="launch the modern web app (search from your browser)"
    )
    parser.add_argument(
        "--port", type=int, default=8088, metavar="N", help="web app port for --serve (default: 8088)"
    )
    parser.add_argument("--no-save", action="store_true", help="do not write report files")
    parser.add_argument("--no-history", action="store_true", help="do not record lookup history")
    parser.add_argument("--no-color", action="store_true", help="disable ANSI colours")
    parser.add_argument(
        "--env-file",
        default=ENV_FILE,
        metavar="FILE",
        help=f"API key file to load (default: {ENV_FILE})",
    )
    return parser


def _dispatch_history(args) -> int:
    history = make_history(args)
    if args.history_clear:
        removed = history.clear()
        output.print_ok(f"Cleared {removed} history row(s) from {history.db_path}")
        return 0
    if args.history_search is not None:
        rows = history.search(args.history_search)
        output.print_history(rows, f" HISTORY SEARCH '{args.history_search}' ")
        return 0
    rows = history.recent(limit=args.history or 10)
    output.print_history(rows)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    load_env(args.env_file)
    if args.no_color:
        output.C.disable()
    else:
        output.C.init_platform()

    out_dir = Path(args.output)
    save = not args.no_save
    pdf = bool(args.pdf)
    history = make_history(args)
    try:
        if args.serve:
            from spectertrace import server

            return server.run_server(port=args.port)
        if args.gui:
            from spectertrace import gui

            return gui.run_gui()
        if args.history is not None or args.history_search is not None or args.history_clear:
            return _dispatch_history(args)
        if args.ip is not None:
            runners.run_ip(args.ip, out_dir=out_dir, save=save, pdf=pdf, history=history)
        elif args.phone is not None:
            runners.run_phone(
                args.phone, out_dir=out_dir, save=save, pdf=pdf, region=args.region,
                history=history,
            )
        elif args.username is not None:
            runners.run_username(args.username, out_dir=out_dir, save=save, pdf=pdf, history=history)
        elif args.email is not None:
            runners.run_email(args.email, out_dir=out_dir, save=save, pdf=pdf, history=history)
        elif args.your_ip:
            runners.run_your_ip(out_dir=out_dir, save=save, pdf=pdf, history=history)
        elif args.batch_ip:
            return batch.run(
                "ip", args.batch_ip, out_dir=out_dir, save=save, region=args.region,
                history=history,
            )
        elif args.batch_phone:
            return batch.run(
                "phone", args.batch_phone, out_dir=out_dir, save=save, region=args.region,
                history=history,
            )
        elif args.batch_username:
            return batch.run(
                "username", args.batch_username, out_dir=out_dir, save=save, region=args.region,
                history=history,
            )
        elif args.batch_email:
            return batch.run(
                "email", args.batch_email, out_dir=out_dir, save=save, region=args.region,
                history=history,
            )
        else:
            return menu.run_menu(args)
        return 0
    except TrackerError as exc:
        output.print_error(str(exc))
        return 1
    except KeyboardInterrupt:
        print()
        output.print_error("Interrupted")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
