"""Read dengue counts from the NIH Pakistan IDSR weekly bulletins (2021 onwards).

Three tables are used. Each number is checked against the total NIH prints in the same table:

* the province table: suspected dengue cases per province, with a printed total;
* the district tables of Sindh and Khyber Pakhtunkhwa: suspected cases per district. They list
  only the ten or so most reported diseases, so dengue is present only in some weeks;
* the laboratory table: dengue tests done and positive in Sindh.

"NR" means that a province did not report. It is kept as missing, never read as zero.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROVINCES = {
    "ajk": "AJK",
    "balochistan": "Balochistan",
    "baloch": "Balochistan",
    "gb": "Gilgit-Baltistan",
    "ict": "Islamabad",
    "kp": "Khyber Pakhtunkhwa",
    "kpk": "Khyber Pakhtunkhwa",
    "punjab": "Punjab",
    "sindh": "Sindh",
}
VALUE_RE = re.compile(r"^(?:\d{1,3}(?:,\d{3})+|\d+|NR|-)$", re.I)
KARACHI_DISTRICTS = ("Central", "East", "Keamari", "Kemari", "Korangi", "Malir", "South", "West")
# Column titles of the district tables, after joining wrapped lines
DISEASES: tuple[tuple[str, str], ...] = (
    (r"AD\s*\(\s*non-?\s*cholera\s*\)", "AD"),
    (r"ALRI\s*<\s*5\s*years", "ALRI"),
    (r"VH\s*\(\s*B\s*,\s*C\s*&\s*D\s*\)", "VH"),
    (r"AVH\s*\(\s*A\s*&\s*E\s*\)", "AVH"),
    (r"AWD\s*\(\s*S\.?\s*Cholera\s*\)", "AWD"),
    (r"(?:Animal\s*/\s*)?Dog\s*Bite", "BITE"),
    (r"B\.\s*Diarrhea", "BD"),
    (r"\bMalaria\b", "Malaria"),
    (r"\bILI\b", "ILI"),
    (r"\bTB\b", "TB"),
    (r"\bTyphoid\b", "Typhoid"),
    (r"\bSARI\b", "SARI"),
    (r"\bDengue\b", "Dengue"),
    (r"\bMeasles\b", "Measles"),
    (r"\bMumps\b", "Mumps"),
    (r"\bCL\b", "CL"),
    (r"\bAFP\b", "AFP"),
    (r"\bChickenpox(?:\s*/\s*Varicella)?\b", "Chickenpox"),
)

HEADER_WORDS_RE = re.compile(r"^(?:(?:Dengue|Typhoid|TB|SARI|CL|ILI|Malaria|years)\s+)+")


@dataclass
class Bulletin:
    """Dengue figures read from one weekly bulletin."""

    file: str
    year: int
    epi_week: int
    provinces: dict[str, int | None] = field(default_factory=dict)
    province_total: int | None = None
    districts: dict[str, dict[str, int]] = field(default_factory=dict)
    lab_sindh: tuple[int, int] | None = None
    problems: list[str] = field(default_factory=list)


def _lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.replace("\u00a0", " ").splitlines() if ln.strip()]


def _value(token: str) -> int | None:
    """Integer value, or None for NR (not reported) and '-'."""
    return None if token.upper() == "NR" or token == "-" else int(token.replace(",", ""))


STANDARD_ORDER = ("ajk", "balochistan", "gb", "ict", "kp", "punjab", "sindh", "total")


def _province_header(lines: list[str]) -> list[str]:
    """Column order of the province table, or [] if this page has no such header."""
    for i, ln in enumerate(lines):
        if not ln.lower().startswith("disease"):
            continue
        header: list[str] = []
        for word in " ".join(lines[i : i + 12]).split()[1:]:  # headers can share one line
            key = re.sub(r"[^a-z]", "", word.lower())
            if key not in PROVINCES and key != "total":
                break
            header.append(key)
            if key == "total":
                break
        if header and header[0] == "ajk" and header[-1] == "total" and "sindh" in header:
            return header
    return []


def read_province_row(lines: list[str]) -> tuple[dict[str, int | None], int | None] | None:
    """Return province counts and the printed total from the text of one page.

    If the header cannot be read, the usual column order is assumed only when the row then
    adds up to its printed total.
    """
    header = _province_header(lines)
    for i, ln in enumerate(lines):
        if ln.lower() != "dengue":
            continue
        order = header or list(STANDARD_ORDER)
        values = lines[i + 1 : i + 1 + len(order)]
        if len(values) < len(order) or not all(VALUE_RE.match(v) for v in values):
            continue
        row = dict(zip(order, (_value(v) for v in values), strict=True))
        total = row.pop("total")
        if not header and (not total or sum(v or 0 for v in row.values()) != total):
            continue
        return {PROVINCES[k]: v for k, v in row.items()}, total
    return None


def _table_columns(header_lines: list[str]) -> list[str]:
    """Ordered disease codes from the (wrapped) header lines of a district table."""
    text = re.sub(r"Diar\s+rhea", "Diarrhea", " ".join(header_lines))
    text = re.sub(r"Typhoi\s+d\b", "Typhoid", text)
    found: list[tuple[int, int, str]] = []
    for pattern, code in DISEASES:
        for m in re.finditer(pattern, text, re.I):
            if not any(a < m.end() and m.start() < b for a, b, _ in found):
                found.append((m.start(), m.end(), code))
    return [code for _, _, code in sorted(found)]


def read_district_table(lines: list[str]) -> tuple[dict[str, int], int | None] | None:
    """Return dengue cases per district and the printed total, or None if not listed."""
    try:
        start = next(i for i, ln in enumerate(lines) if ln == "Districts")
    except StopIteration:
        return None
    first_row = next(
        (i for i in range(start + 1, len(lines)) if VALUE_RE.match(lines[i])), len(lines)
    )
    columns = _table_columns(lines[start + 1 : first_row])
    if "Dengue" not in columns:
        return None
    col, width = columns.index("Dengue"), len(columns)
    rows: dict[str, int] = {}
    total: int | None = None
    name: list[str] = []
    i = first_row - 1
    while i > start and not re.search(r"[<(&/]|years|Cholera|Bite|Diarrhea|E\)|D\)", lines[i]):
        if lines[i] in {c for _, c in DISEASES} or lines[i] == "Dengue":
            break
        i -= 1
    i += 1
    while i < len(lines):
        if VALUE_RE.match(lines[i]):
            values = lines[i : i + width]
            if len(values) < width or not all(VALUE_RE.match(v) for v in values):
                break
            label = re.sub(r"\s+", " ", " ".join(name).replace("- ", "")).strip()
            label = HEADER_WORDS_RE.sub("", label)  # header text on the first row's line
            value = _value(values[col])
            if label.lower() == "total":
                total = value
                break
            if label and value is not None:
                rows[label] = value
            name = []
            i += width
        else:
            name.append(lines[i])
            i += 1
            if len(name) > 4:
                break
    return (rows, total) if rows else None


def read_lab_sindh(lines: list[str]) -> tuple[int, int] | None:
    """Return (tests, positives) for dengue in Sindh from the laboratory table."""
    for i, ln in enumerate(lines):
        if ln.lower() != "dengue":
            continue
        tokens = lines[i + 1 : i + 9]
        joined: list[str] = []
        for tok in tokens:
            if joined and re.fullmatch(r"\d{1,3},\d{1,2}", joined[-1]) and tok.isdigit():
                joined[-1] += tok  # a number wrapped inside its cell, e.g. "12,56" + "9"
            else:
                joined.append(tok)
        if len(joined) >= 2 and all(VALUE_RE.match(t) for t in joined[:2]):
            tests, positive = _value(joined[0]), _value(joined[1])
            if tests is not None and positive is not None and positive <= tests:
                return tests, positive
        return None
    return None


def read_bulletin(path: Path, *, year: int, epi_week: int) -> Bulletin:
    """Extract and check the dengue figures of one bulletin."""
    out = Bulletin(file=path.name, year=year, epi_week=epi_week)
    import pymupdf  # only needed to rebuild the data, not to run the application

    doc: Any = pymupdf.open(path)  # type: ignore[no-untyped-call]
    lab_seen = False
    for page in doc:
        text = page.get_text()
        if "engue" not in text:
            continue
        lines = _lines(text)
        if out.province_total is None:
            row = read_province_row(lines)
            if row is not None:
                out.provinces, out.province_total = row
                reported = sum(v for v in out.provinces.values() if v is not None)
                if reported != out.province_total:
                    out.problems.append(
                        f"province sum {reported} differs from printed total {out.province_total}"
                    )
                continue
        if "Districts" in lines and "Compliance" not in text:
            table = read_district_table(lines)
            if table is not None:
                rows, total = table
                province = "Sindh" if any(k.startswith("Karachi") for k in rows) else (
                    "Khyber Pakhtunkhwa" if any(k.startswith("Peshawar") for k in rows) else ""
                )
                if province and province not in out.districts:
                    if total is not None and sum(rows.values()) != total:
                        out.problems.append(
                            f"{province} districts sum {sum(rows.values())} "
                            f"differs from printed total {total}"
                        )
                    out.districts[province] = rows
                continue
        if not lab_seen and re.search(r"Total\s+Test|Positive|Pos\b", text):
            lab = read_lab_sindh(lines)
            if lab is not None:
                out.lab_sindh, lab_seen = lab, True
    doc.close()
    if not out.provinces:
        out.problems.append("no dengue row in the province table")
    return out


def karachi_total(districts: dict[str, int]) -> tuple[int, int]:
    """Sum of the Karachi districts and how many of the seven are listed."""
    rows = {k: v for k, v in districts.items() if k.startswith("Karachi")}
    return sum(rows.values()), len(rows)
