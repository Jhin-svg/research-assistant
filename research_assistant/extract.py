"""Turn a downloaded paper into (section, paragraph) pairs."""
import re

from bs4 import BeautifulSoup
from pypdf import PdfReader

# arXiv's HTML marks each part of a paper with an "ltx_" class.
HEADING = re.compile(r"^h[1-6]$")
SKIP = ".ltx_bibliography, .ltx_authors, .ltx_note_mark, .ltx_tag_note, nav, script, style"


def clean(text):
    return re.sub(r"\s+", " ", text).strip()


def from_html(content):
    page = BeautifulSoup(content, "html.parser")
    paper = page.select_one(".ltx_document")
    if paper is None:
        raise ValueError("this is not an arXiv HTML paper")
    for tag in paper.select(SKIP):
        tag.decompose()
    for formula in paper.find_all("math"):
        formula.replace_with(formula.get("alttext", "").replace("\\%", "%"))

    section = "Front matter"
    parts = []
    for tag in paper.find_all(True):
        classes = tag.get("class", [])
        if HEADING.match(tag.name) and "ltx_title" in classes:
            section = clean(tag.get_text(" ")) or section
        elif "ltx_tr" in classes:
            if tag.find_parent(class_="ltx_tr"):
                continue  # a table inside a cell: the outer row already has its text
            cells = [clean(c.get_text(" ")) for c in tag.select(".ltx_td, .ltx_th")
                     if c.find_parent(class_="ltx_tr") is tag]
            parts.append((section, " | ".join(c for c in cells if c)))
        elif "ltx_caption" in classes or (
            "ltx_p" in classes and tag.find_parent(class_=["ltx_tr", "ltx_p"]) is None
        ):
            parts.append((section, clean(tag.get_text())))
    return [(name, text) for name, text in parts if text]


def from_pdf(path):
    """PDFs have no reliable headings, so the page number stands in for one."""
    parts = []
    for number, page in enumerate(PdfReader(path).pages, 1):
        text = re.sub(r"(\w)-\n(\w)", r"\1\2", page.extract_text() or "")
        lines = [line.strip() for line in text.splitlines()]
        if any(re.fullmatch(r"(\d+\.?\s+)?references", x, re.I) for x in lines):
            cut = next(
                i for i, x in enumerate(lines)
                if re.fullmatch(r"(\d+\.?\s+)?references", x, re.I)
            )
            parts.append((f"Page {number}", clean(" ".join(lines[:cut]))))
            break
        parts.append((f"Page {number}", clean(" ".join(lines))))
    return [(name, text) for name, text in parts if text]


def extract(path):
    if path.suffix == ".pdf":
        return from_pdf(path)
    return from_html(path.read_bytes())
