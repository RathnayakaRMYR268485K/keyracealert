"""Export Technical_Decision_Note.md to a 1-page A4 PDF (pure Python: markdown + fpdf2).

    python deliverables/export_technical_note_pdf.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import markdown
from fpdf import FPDF
from fpdf.fonts import TextStyle

HERE = Path(__file__).resolve().parent
SRC = HERE / "Technical_Decision_Note.md"
OUT = HERE / "Technical_Decision_Note.pdf"

REPLACE = {"≥": ">=", "≤": "<=", "→": "->", "≈": "~", "±": "+/-", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"}


def latin1(text: str) -> str:
    for k, v in REPLACE.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


def build(font_size: float) -> FPDF:
    md = latin1(SRC.read_text(encoding="utf-8"))
    body = markdown.markdown(md)
    body = re.sub(r"<code>(.*?)</code>", r"<font face='courier'>\1</font>", body)
    pdf = FPDF(format="A4")
    pdf.set_margins(11, 9, 11)
    pdf.set_auto_page_break(True, margin=8)
    pdf.add_page()
    pdf.set_font("helvetica", size=font_size)
    pdf.write_html(body, font_family="helvetica", tag_styles={
        "h1": TextStyle(font_family="helvetica", font_style="B", font_size_pt=font_size + 5,
                        color=(178, 0, 0), t_margin=0, b_margin=1.5),
        "h2": TextStyle(font_family="helvetica", font_style="B", font_size_pt=font_size + 1.5,
                        color=(10, 26, 61), t_margin=1.6, b_margin=0.6),
        "p": TextStyle(font_family="helvetica", font_size_pt=font_size, t_margin=0.6, b_margin=0.6),
        "li": TextStyle(font_family="helvetica", font_size_pt=font_size, t_margin=0.25, b_margin=0.25),
    }, li_prefix_color=(178, 0, 0))
    return pdf


def main() -> int:
    for size in (9.8, 9.4, 9.0, 8.6, 8.2, 7.8, 7.4):
        pdf = build(size)
        if pdf.pages_count == 1:
            pdf.output(str(OUT))
            print(f"Wrote {OUT} (1 page, {size} pt)")
            return 0
    print("Note does not fit on one page even at 7.4 pt - shorten it.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
