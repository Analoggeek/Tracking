"""SpecterTrace desktop GUI (Tkinter) — user-friendly graphical interface.

Tkinter ships with most Python installs (Debian/Ubuntu: ``sudo apt install
python3-tk``). The module imports safely even when Tk is unavailable so the
CLI, tests and headless servers are unaffected.
"""

from __future__ import annotations

import queue
import threading
from pathlib import Path

from spectertrace import __version__, engine, history, output, pdfreport
from spectertrace.errors import TrackerError

try:  # pragma: no cover - depends on host system packages
    import tkinter as tk
    from tkinter import messagebox, scrolledtext, ttk

    TK_AVAILABLE = True
    TK_IMPORT_ERROR = ""
except ImportError as exc:  # pragma: no cover
    tk = None
    TK_AVAILABLE = False
    TK_IMPORT_ERROR = str(exc)

_KINDS = ("auto", "ip", "phone", "username", "email")

_COLORS = {
    "bg": "#0d1117",
    "panel": "#161b22",
    "fg": "#e6edf3",
    "muted": "#9aa7b5",
    "accent": "#22d3ee",
    "accent2": "#a78bfa",
    "entry_bg": "#0b0f14",
}


def detect_and_render_lines(kind: str, data: dict) -> list[str]:
    """Turn a lookup record into display lines for the results pane."""
    lines: list[str] = []
    results = data.get("results")
    links = data.get("osint_links") or []

    payload = {k: v for k, v in data.items() if k not in ("results", "osint_links")}
    for key, value in output.flatten(payload).items():
        label = str(key).replace(".", " › ").replace("_", " ")
        if str(value) in ("", "None", "N/A", "[]", "{}"):
            continue
        lines.append(f"{label:<20}: {value}")

    if isinstance(results, list):
        found = sum(1 for row in results if row.get("status") == "found")
        lines.append("")
        lines.append(f"--- Platform scan: {found}/{len(results)} found ---")
        for row in results:
            mark = "+" if row.get("status") == "found" else ("!" if row.get("status") == "error" else "-")
            lines.append(f"[{mark}] {row.get('site'):<16} {row.get('url')}")
            if row.get("status") == "error":
                lines.append(f"        {row.get('detail', '')}")

    if links:
        lines.append("")
        lines.append("--- OSINT search links (open in browser) ---")
        for link in links:
            lines.append(f" • {link.get('label')}: {link.get('url')}")
    return lines


def run_gui() -> int:
    """Launch the desktop app; returns a process exit code."""
    if not TK_AVAILABLE:
        print(
            f" [!] Tkinter is not available ({TK_IMPORT_ERROR or 'not installed'}).\n"
            "     Install it first, e.g.  sudo apt install python3-tk"
        )
        return 1

    root = tk.Tk()
    root.title("SpecterTrace — Deep OSINT Toolkit (by Analoggeek)")
    root.geometry("980x700")
    root.minsize(760, 520)
    root.configure(bg=_COLORS["bg"])

    results_queue: queue.Queue = queue.Queue()
    state = {"kind": None, "target": None, "data": None, "busy": False}

    # --- top bar ---
    top = tk.Frame(root, bg=_COLORS["bg"])
    top.pack(fill="x", padx=14, pady=(14, 6))
    tk.Label(
        top, text="SPECTERTRACE", font=("Helvetica", 16, "bold"),
        fg=_COLORS["accent"], bg=_COLORS["bg"],
    ).pack(side="left")
    tk.Label(
        top, text="deep OSINT  •  by Analoggeek", font=("Helvetica", 10),
        fg=_COLORS["muted"], bg=_COLORS["bg"],
    ).pack(side="left", padx=10)

    controls = tk.Frame(root, bg=_COLORS["panel"], highlightbackground="#2b3340", highlightthickness=1)
    controls.pack(fill="x", padx=14, pady=6)

    kind_var = tk.StringVar(value="auto")
    ttk.Style().theme_use("clam")
    style = ttk.Style()
    style.configure("TCombobox", fieldbackground=_COLORS["entry_bg"], background=_COLORS["panel"])
    kind_box = ttk.Combobox(
        controls, textvariable=kind_var, values=list(_KINDS), width=9, state="readonly"
    )
    kind_box.pack(side="left", padx=(10, 6), pady=10)

    target_var = tk.StringVar()
    target_entry = tk.Entry(
        controls, textvariable=target_var, font=("Consolas", 12),
        bg=_COLORS["entry_bg"], fg=_COLORS["fg"], insertbackground=_COLORS["fg"],
        highlightbackground="#2b3340", highlightthickness=1,
    )
    target_entry.pack(side="left", fill="x", expand=True, padx=6, pady=10)
    target_entry.focus_set()

    run_btn = tk.Button(
        controls, text="Deep Scan", font=("Helvetica", 11, "bold"),
        bg=_COLORS["accent"], fg="#06222b", activebackground="#67e8f9",
        relief="flat", padx=16, pady=4, cursor="hand2",
    )
    run_btn.pack(side="left", padx=(6, 10), pady=10)

    # --- results pane ---
    body = tk.Frame(root, bg=_COLORS["bg"])
    body.pack(fill="both", expand=True, padx=14, pady=6)
    results_box = scrolledtext.ScrolledText(
        body, wrap="word", font=("Consolas", 10),
        bg=_COLORS["entry_bg"], fg=_COLORS["fg"], insertbackground=_COLORS["fg"],
        relief="flat", highlightbackground="#2b3340", highlightthickness=1,
    )
    results_box.pack(fill="both", expand=True)
    results_box.configure(state="disabled")

    # --- actions ---
    actions = tk.Frame(root, bg=_COLORS["bg"])
    actions.pack(fill="x", padx=14, pady=(4, 4))

    def set_results(lines: list[str], heading: str = "") -> None:
        results_box.configure(state="normal")
        results_box.delete("1.0", "end")
        if heading:
            results_box.insert("end", heading + "\n" + "=" * 72 + "\n")
        results_box.insert("end", "\n".join(lines) + "\n")
        results_box.configure(state="disabled")

    def set_status(text: str, error: bool = False) -> None:
        status_var.set(text)
        status_lbl.configure(fg="#f87171" if error else _COLORS["muted"])

    def worker(kind: str, target: str, region: str | None) -> None:
        try:
            data = engine.lookup(kind, target, region=region, deep=True)
            results_queue.put(("ok", kind, target, data))
        except TrackerError as exc:
            results_queue.put(("err", kind, target, str(exc)))
        except Exception as exc:  # pragma: no cover - defensive
            results_queue.put(("err", kind, target, f"unexpected: {exc}"))

    def poll() -> None:
        try:
            while True:
                status, kind, target, payload = results_queue.get_nowait()
                state["busy"] = False
                run_btn.configure(state="normal", text="Deep Scan")
                if status == "err":
                    set_status(f"error: {payload}", error=True)
                    set_results([str(payload)], f"FAILED  {kind}  {target}")
                else:
                    state.update({"kind": kind, "target": target, "data": payload})
                    set_results(
                        detect_and_render_lines(kind, payload),
                        f"{kind.upper()} LOOKUP  {target}",
                    )
                    set_status(f"done: {target}")
        except queue.Empty:
            pass
        root.after(120, poll)

    def start_scan() -> None:
        if state["busy"]:
            return
        target = target_var.get().strip()
        if not target:
            set_status("enter a target first", error=True)
            return
        kind = kind_var.get() or "auto"
        state["busy"] = True
        run_btn.configure(state="disabled", text="Scanning…")
        set_status(f"scanning {target} …")
        threading.Thread(target=worker, args=(kind, target, None), daemon=True).start()

    def save_pdf() -> None:
        data = state.get("data")
        if not data:
            messagebox.showinfo("SpecterTrace", "Run a scan first.")
            return
        path = pdfreport.build_pdf(state["kind"], state["target"], data, Path("results"))
        set_status(f"PDF saved: {path}")
        messagebox.showinfo("SpecterTrace", f"PDF report saved:\n{path}")

    def show_history() -> None:
        store = history.History()
        rows = store.recent(limit=15)
        if not rows:
            set_results(["No history yet — run some scans."], "HISTORY")
            return
        lines = []
        for row in rows:
            lines.append(
                f"{row['ts']}  {row['kind']:<9} {row['status']:<5} "
                f"{row['target']} — {row['summary']}"
            )
        set_results(lines, "HISTORY (last 15)")

    def clear() -> None:
        results_box.configure(state="normal")
        results_box.delete("1.0", "end")
        results_box.configure(state="disabled")
        state.update({"kind": None, "target": None, "data": None})
        set_status("ready")

    def about() -> None:
        messagebox.showinfo(
            "About SpecterTrace",
            f"SpecterTrace v{__version__}\n"
            "Deep OSINT Toolkit — by Analoggeek\n\n"
            "IP • Phone • Username • Email investigations\n"
            "PDF reports • SQLite history • Web app\n\n"
            "For lawful security research and defensive use only.",
        )

    tk.Button(
        actions, text="Save PDF", command=save_pdf, relief="flat",
        bg="#2b3340", fg=_COLORS["fg"], padx=12, pady=4, cursor="hand2",
    ).pack(side="left", padx=(0, 6))
    tk.Button(
        actions, text="History", command=show_history, relief="flat",
        bg="#2b3340", fg=_COLORS["fg"], padx=12, pady=4, cursor="hand2",
    ).pack(side="left", padx=6)
    tk.Button(
        actions, text="Clear", command=clear, relief="flat",
        bg="#2b3340", fg=_COLORS["fg"], padx=12, pady=4, cursor="hand2",
    ).pack(side="left", padx=6)
    tk.Button(
        actions, text="About", command=about, relief="flat",
        bg="#2b3340", fg=_COLORS["fg"], padx=12, pady=4, cursor="hand2",
    ).pack(side="right")

    status_var = tk.StringVar(value="ready — enter a target and hit Deep Scan")
    status_lbl = tk.Label(
        root, textvariable=status_var, anchor="w",
        bg=_COLORS["bg"], fg=_COLORS["muted"], font=("Helvetica", 9),
    )
    status_lbl.pack(fill="x", padx=16, pady=(2, 8))

    target_entry.bind("<Return>", lambda _event: start_scan())
    run_btn.configure(command=start_scan)
    root.after(150, poll)
    root.mainloop()
    return 0
