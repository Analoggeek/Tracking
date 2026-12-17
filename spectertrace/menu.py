"""Interactive menu — a plain loop (no recursion, no infinite retry bugs)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Callable

from spectertrace import batch, output, runners
from spectertrace.banner import MAIN_BANNER, MAIN_TAGLINE
from spectertrace.errors import TrackerError
from spectertrace.history import make_history

OPTIONS: tuple[tuple[int, str], ...] = (
    (1, "IP Tracker"),
    (2, "Show Your IP"),
    (3, "Phone Number Tracker"),
    (4, "Username Tracker"),
    (5, "Batch from file"),
    (6, "Email Tracker"),
    (7, "History (recent lookups)"),
    (0, "Exit"),
)


def _clear() -> None:
    """Clear the screen only when attached to a real terminal."""
    if sys.stdout.isatty():
        os.system("cls" if os.name == "nt" else "clear")


def _pause() -> None:
    try:
        input(f"\n {output.C.wh('[')} {output.C.gr('+')} {output.C.wh(']')} "
              f"{output.C.gr('Press enter to continue')}")
    except EOFError:
        pass


def _prompt(label: str, hint: str = "") -> str:
    suffix = f" {output.C.gr(hint)}" if hint else ""
    return input(f"\n {output.C.wh(label)}{suffix}{output.C.wh(' : ')}")


def _batch_action(opts: Any) -> None:
    kind_input = _prompt("Batch type", "[1=IP 2=Phone 3=Username 4=Email]").strip()
    mapping = {"1": "ip", "2": "phone", "3": "username", "4": "email"}
    if kind_input not in mapping:
        output.print_error("Please enter 1, 2 or 3")
        return
    path = _prompt("Path to target file").strip()
    batch.run(
        mapping[kind_input],
        path,
        out_dir=Path(opts.output),
        save=not opts.no_save,
        region=opts.region,
        history=make_history(opts),
    )


def _actions(opts: Any) -> dict[str, Callable[[], Any]]:
    out_dir = Path(opts.output)
    save = not opts.no_save
    pdf = bool(getattr(opts, "pdf", False))
    history = make_history(opts)

    def ip_action() -> None:
        runners.run_ip(
            _prompt("Enter IP target").strip(),
            out_dir=out_dir, save=save, pdf=pdf, history=history
        )

    def your_ip_action() -> None:
        runners.run_your_ip(out_dir=out_dir, save=save, pdf=pdf, history=history)

    def phone_action() -> None:
        raw = _prompt("Enter phone number target", "Ex [+919876543210]")
        runners.run_phone(
            raw, out_dir=out_dir, save=save, pdf=pdf, region=opts.region, history=history
        )

    def username_action() -> None:
        runners.run_username(
            _prompt("Enter username").strip(),
            out_dir=out_dir, save=save, pdf=pdf, history=history
        )

    def email_action() -> None:
        runners.run_email(
            _prompt("Enter email target").strip(),
            out_dir=out_dir, save=save, pdf=pdf, history=history
        )

    def history_action() -> None:
        rows = history.recent(limit=15)
        output.print_history(rows)

    return {
        "1": ip_action,
        "2": your_ip_action,
        "3": phone_action,
        "4": username_action,
        "5": lambda: _batch_action(opts),
        "6": email_action,
        "7": history_action,
    }


def _menu_text() -> str:
    lines = [f" {output.C.wh('[')}{num}{output.C.wh(']')} {output.C.gr(label)}"
             for num, label in OPTIONS]
    return "\n".join(lines)


def run_menu(opts: Any) -> int:
    """Drive the interactive menu until the user exits."""
    actions = _actions(opts)
    while True:
        _clear()
        print(output.C.wh(MAIN_BANNER))
        print(output.C.wh(MAIN_TAGLINE))
        print(f"\n{_menu_text()}")
        try:
            choice = input(f"\n {output.C.wh('[ + ]')} {output.C.gr('Select Option')} : ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 130

        if choice == "0":
            return 0
        handler = actions.get(choice)
        if handler is None:
            print(f"\n {output.C.re('[!]')} Please enter one of: "
                  f"{', '.join(str(num) for num, _ in OPTIONS)}")
            continue

        try:
            handler()
        except TrackerError as exc:
            output.print_error(str(exc))
        except KeyboardInterrupt:
            print()
            output.print_error("Interrupted")
            return 130
        _pause()
