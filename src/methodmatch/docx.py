"""Build a MethodMatch study skeleton from the objectives, research questions and hypotheses
in a thesis or proposal (.docx), so they do not have to be typed in by hand.

Only the text is read. Links (variables, methods, analyses, findings) still have to be filled
in; the skeleton checks as BROKEN_ALIGNMENT until they are.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from .core import InputError

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
LIMIT = 50 * 1024 * 1024  # bytes of document.xml; a thesis is a few MB at most

SECTIONS = {
    "hypotheses": re.compile(r"\bhypothes[ie]s\b", re.IGNORECASE),
    "questions": re.compile(r"\bresearch questions?\b", re.IGNORECASE),
    "objectives": re.compile(r"\bobjectives?\b", re.IGNORECASE),
}
# "1.", "(2)", "iii.", "b)", "H01:", "Ho2." at the start of a list item.
ENUMERATOR = re.compile(
    r"^\s*(?:\(?(?:\d+|[ivxlc]+|[a-z])[.)]|H[0oO]?\d+[a-z]?\s*[:.)]?)\s+", re.IGNORECASE
)
NUMBERED_HEADING = re.compile(r"^\s*\d+(?:\.\d+)+\.?\s+\S")


def _paragraphs(path: Path, limit: int) -> list[tuple[str, str, bool]]:
    """(style, text, is_numbered) for each paragraph of the main document."""
    try:
        with zipfile.ZipFile(path) as archive:
            try:
                info = archive.getinfo("word/document.xml")
            except KeyError:
                raise InputError(
                    f"{path.name}: not a Word document (no word/document.xml)"
                ) from None
            if info.file_size > limit:
                raise InputError(f"{path.name}: document.xml is too large ({info.file_size} bytes)")
            raw = archive.read(info)
    except zipfile.BadZipFile:
        raise InputError(f"{path.name}: not a .docx file") from None
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise InputError(f"{path.name}: document.xml declares a DTD; refusing to read it")
    try:
        root = ElementTree.fromstring(raw)
    except ElementTree.ParseError as exc:
        raise InputError(f"{path.name}: unreadable document.xml ({exc})") from None
    out = []
    for p in root.iter(f"{W}p"):
        ppr = p.find(f"{W}pPr")
        style = ""
        numbered = False
        if ppr is not None:
            node = ppr.find(f"{W}pStyle")
            style = node.get(f"{W}val", "") if node is not None else ""
            numbered = ppr.find(f"{W}numPr") is not None
        parts = []
        for node in p.iter():
            if node.tag == f"{W}t":
                parts.append(node.text or "")
            elif node.tag in (f"{W}tab", f"{W}br"):
                parts.append(" ")
        text = " ".join("".join(parts).split())
        out.append((style, text, numbered))
    return out


def _section(style: str, text: str, is_item: bool) -> str | None:
    """The section a heading-like paragraph opens, or None."""
    if is_item or not text or len(text) > 80 or text.endswith("?"):
        return None
    for name, pattern in SECTIONS.items():
        if pattern.search(text):
            return name
    return None


def skeleton(path: str | Path, limit: int = LIMIT) -> dict[str, Any]:
    path = Path(path)
    runs: dict[str, list[list[str]]] = {name: [] for name in SECTIONS}
    current: list[str] | None = None
    for style, text, numbered in _paragraphs(path, limit):
        if style.upper().startswith("TOC") or not text:
            continue
        enumerated = ENUMERATOR.match(text)
        is_item = numbered or style.lower().startswith("list") or bool(enumerated)
        name = _section(style, text, is_item)
        heading = style.lower().startswith(("heading", "title")) or bool(
            NUMBERED_HEADING.match(text) and len(text) <= 80
        )
        if name:
            current = []
            runs[name].append(current)
        elif heading:
            current = None
        elif current is not None and is_item:
            current.append(text[enumerated.end() :] if enumerated else text)
    # A heading also appears in the table of contents or in later chapters; keep the run with
    # the most items (the first one on a tie).
    found = {name: max(rows, key=len, default=[]) for name, rows in runs.items()}
    objectives: list[dict[str, Any]] = [
        {"id": f"O{i}", "text": text, "question_ids": []}
        for i, text in enumerate(found["objectives"], 1)
    ]
    questions = [
        {"id": f"RQ{i}", "text": text, "variable_ids": [], "finding_ids": []}
        for i, text in enumerate(found["questions"], 1)
    ]
    hypotheses = [
        {"id": f"H{i:02d}", "text": text, "variable_ids": [], "finding_ids": []}
        for i, text in enumerate(found["hypotheses"], 1)
    ]
    if len(objectives) == len(questions):
        for objective, question in zip(objectives, questions, strict=True):
            objective["question_ids"] = [question["id"]]
    return {
        "tool": "MethodMatch skeleton",
        "source": path.name,
        "notes": [
            "fill in variable_ids, method_id, analysis_id and finding_ids, and the variables, "
            "methods, analyses and findings lists; then run: methodmatch check"
        ],
        "objectives": objectives,
        "questions": questions,
        "hypotheses": hypotheses,
        "variables": [],
        "methods": [],
        "analyses": [],
        "findings": [],
    }
