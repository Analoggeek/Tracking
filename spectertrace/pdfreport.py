"""PDF report generation (fpdf2) — full lookup details on printable pages."""

from __future__ import annotations

import time
from pathlib import Path

from fpdf import FPDF

from spectertrace import output
from spectertrace.__init__ import APP_NAME, TAGLINE, __version__


class _ReportPDF(FPDF):
    def footer(self) -> None:  # fpdf2 hook
        self.set_y(-12)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(120, 120, 120)
        self.cell(
            0,
            6,
            _clean(f"{APP_NAME} v{__version__} | {TAGLINE} | For lawful OSINT / defensive use only"),
            align="C",
        )
        self.cell(0, 6, f"page {self.page_no()}/{{nb}}", align="R", new_x="LMARGIN", new_y="NEXT")


def _clean(text) -> str:
    """Latin-1-safe string (core PDF fonts); keeps printable output readable."""
    value = "N/A" if text is None else str(text)
    return value.encode("latin-1", "replace").decode("latin-1")


def _section(pdf: _ReportPDF, title: str) -> None:
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(30, 64, 120)
    pdf.cell(0, 8, _clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(180, 190, 205)
    pdf.set_line_width(0.3)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(2)
    pdf.set_text_color(20, 20, 20)


def _kv(pdf: _ReportPDF, label: str, value, mono: bool = False) -> None:
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(48, 5.4, _clean(label), new_x="RIGHT")
    pdf.set_font("Courier" if mono else "Helvetica", "", 9)
    pdf.multi_cell(0, 5.4, _clean(value), new_x="LMARGIN", new_y="NEXT")


def render_pdf(kind: str, target: str, data: dict) -> _ReportPDF:
    """Build (but do not save) a report PDF for one lookup result."""
    pdf = _ReportPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(True, margin=16)
    pdf.set_margins(14, 14, 14)
    pdf.add_page()

    # --- header ---
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(30, 64, 120)
    pdf.cell(0, 11, _clean(APP_NAME), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(90, 100, 115)
    pdf.cell(0, 6, _clean(TAGLINE), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)
    pdf.set_text_color(20, 20, 20)
    _kv(pdf, "Report type:", f"{kind} lookup")
    _kv(pdf, "Target:", target, mono=True)
    _kv(pdf, "Generated:", time.strftime("%Y-%m-%d %H:%M:%S (local)"))
    _kv(pdf, "Engine:", f"{APP_NAME} v{__version__}")

    # --- summary / details ---
    payload = dict(data)
    links = payload.pop("osint_links", []) or []
    results = payload.pop("results", None)

    _section(pdf, "DETAILS")
    flat = output.flatten(payload)
    for key, value in flat.items():
        label = str(key).replace(".", " › ").replace("_", " ")
        if str(value) in ("", "None", "N/A", "[]", "{}"):
            continue
        _kv(pdf, f"{label}:", value, mono=True)

    # --- username site results ---
    if isinstance(results, list):
        _section(pdf, f"PLATFORM SCAN ({sum(1 for r in results if r.get('status') == 'found')} found)")
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(58, 6, "Site", new_x="RIGHT")
        pdf.cell(30, 6, "Status", new_x="RIGHT")
        pdf.cell(0, 6, "URL", new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(210, 216, 224)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
        pdf.ln(1)
        for row in results:
            pdf.set_font("Helvetica", "", 9)
            pdf.cell(58, 5.4, _clean(row.get("site")), new_x="RIGHT")
            status = str(row.get("status", ""))
            pdf.set_text_color(20, 130, 70) if status == "found" else pdf.set_text_color(170, 120, 20)
            pdf.cell(30, 5.4, _clean(status), new_x="RIGHT")
            pdf.set_text_color(20, 20, 20)
            pdf.multi_cell(0, 5.4, _clean(row.get("url")), new_x="LMARGIN", new_y="NEXT")

    # --- OSINT links ---
    if links:
        _section(pdf, "OSINT SEARCH LINKS")
        for link in links:
            pdf.set_font("Helvetica", "B", 9)
            pdf.cell(52, 5.4, _clean(link.get("label")), new_x="RIGHT")
            url = _clean(link.get("url"))
            pdf.set_font("Helvetica", "", 8)
            pdf.multi_cell(0, 5.4, url, new_x="LMARGIN", new_y="NEXT", link=url)

    # --- notes ---
    notes = []
    for field, label in (("mx_note", "MX note"), ("breach_note", "Breach note")):
        if data.get(field):
            notes.append(f"{label}: {data[field]}")
    rdap = data.get("rdap")
    if isinstance(rdap, dict) and rdap.get("error"):
        notes.append(f"RDAP: {rdap['error']}")
    gravatar = data.get("gravatar")
    if isinstance(gravatar, dict) and gravatar.get("error"):
        notes.append(f"Gravatar: {gravatar['error']}")
    if notes:
        _section(pdf, "NOTES")
        for note in notes:
            pdf.set_font("Helvetica", "", 8)
            pdf.multi_cell(0, 5, f"- {_clean(note)}", new_x="LMARGIN", new_y="NEXT")

    return pdf


def pdf_bytes(kind: str, target: str, data: dict) -> bytes:
    """Render a report in memory (used by the web app)."""
    return bytes(render_pdf(kind, target, data).output())


def build_pdf(kind: str, target: str, data: dict, out_dir: Path | str) -> Path:
    """Render a report and save it under ``out_dir``; returns the path."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    safe = output._safe_target(target)  # reuse filename sanitisation
    path = out / f"{kind}_{safe}_{stamp}.pdf"
    render_pdf(kind, target, data).output(str(path))
    return path
