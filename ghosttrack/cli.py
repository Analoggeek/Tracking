"""Command-line interface: argparse entry point for GhostTrack."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from ghosttrack import __version__, batch, menu, output, runners
from ghosttrack.config import DEFAULT_PHONE_REGION, RESULTS_DIR
from ghosttrack.errors import TrackerError

_EPILOG = """\
examples:
  python3 GhostTR.py                            interactive menu
  python3 GhostTR.py --ip 8.8.8.8               geolocate an IP address
  python3 GhostTR.py --phone +919876543210      analyse a phone number
  python3 GhostTR.py --username octocat         scan social platforms
  python3 GhostTR.py --your-ip                  show and locate your IP
  python3 GhostTR.py --batch-ip targets.txt     batch mode from a file
  python3 GhostTR.py --ip 1.1.1.1 --no-save     skip writing a report
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="GhostTR.py",
        description="GhostTrack — OSINT tracker for IPs, phone numbers and usernames.",
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"GhostTrack {__version__}")

    target = parser.add_mutually_exclusive_group()
    target.add_argument("--ip", metavar="ADDR", help="geolocate an IP address")
    target.add_argument("--phone", metavar="NUMBER", help="analyse a phone number")
    target.add_argument("--username", metavar="NAME", help="check a username on social sites")
    target.add_argument("--your-ip", action="store_true", help="show and locate your own IP")
    target.add_argument("--batch-ip", metavar="FILE", help="IPs to geolocate, one per line")
    target.add_argument("--batch-phone", metavar="FILE", help="phone numbers, one per line")
    target.add_argument(
        "--batch-username", metavar="FILE", help="usernames to scan, one per line"
    )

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
        help=f"directory for saved reports (default: {RESULTS_DIR})",
    )
    parser.add_argument("--no-save", action="store_true", help="do not write report files")
    parser.add_argument("--no-color", action="store_true", help="disable ANSI colours")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.no_color:
        output.C.disable()
    else:
        output.C.init_platform()

    out_dir = Path(args.output)
    save = not args.no_save
    try:
        if args.ip is not None:
            runners.run_ip(args.ip, out_dir=out_dir, save=save)
        elif args.phone is not None:
            runners.run_phone(args.phone, out_dir=out_dir, save=save, region=args.region)
        elif args.username is not None:
            runners.run_username(args.username, out_dir=out_dir, save=save)
        elif args.your_ip:
            runners.run_your_ip(out_dir=out_dir, save=save)
        elif args.batch_ip:
            return batch.run("ip", args.batch_ip, out_dir=out_dir, save=save, region=args.region)
        elif args.batch_phone:
            return batch.run("phone", args.batch_phone, out_dir=out_dir, save=save, region=args.region)
        elif args.batch_username:
            return batch.run(
                "username", args.batch_username, out_dir=out_dir, save=save, region=args.region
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
