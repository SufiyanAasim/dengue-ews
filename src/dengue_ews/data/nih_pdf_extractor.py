"""Validated table extractor for Pakistan NIH IDSR Weekly Public Health Bulletins."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pymupdf

KNOWN_PROVINCES = {
    "ajk": "AJK",
    "baloch": "Balochistan",
    "balochistan": "Balochistan",
    "gb": "GB",
    "ict": "ICT",
    "kp": "KP",
    "kpk": "KP",
    "punjab": "Punjab",
    "sindh": "Sindh",
    "tdskp": "TDS-KP",
    "fata": "TDS-KP",
}

KNOWN_SINDH_DISTRICTS = {
    "ghotki": "Ghotki",
    "hyderabad": "Hyderabad",
    "hyderbad": "Hyderabad",
    "kamber": "Kamber",
    "qamber": "Kamber",
    "kareast": "Karachi East",
    "karachieast": "Karachi East",
    "karmalir": "Karachi Malir",
    "karachimalir": "Karachi Malir",
    "karwest": "Karachi West",
    "karachiwest": "Karachi West",
    "karsouth": "Karachi South",
    "karachisouth": "Karachi South",
    "karcentral": "Karachi Central",
    "karachicentral": "Karachi Central",
    "karkorangi": "Karachi Korangi",
    "karachikorangi": "Karachi Korangi",
    "larkana": "Larkana",
    "nferoze": "Naushahro Feroze",
    "nausheroferoze": "Naushahro Feroze",
    "naushahroferoze": "Naushahro Feroze",
    "shikarpur": "Shikarpur",
    "tharparkar": "Tharparkar",
    "thatta": "Thatta",
    "umerkot": "Umerkot",
    "total": "Total",
}

WRAPPED_DISEASE_PREFIXES = (
    "rabies / dog",
    "ad (non-",
    "ad (non",
    "alri < 5",
    "alri <5",
    "awd (s.",
    "vh (b,",
    "cut.",
    "measles",
)


@dataclass
class ExtractedRecord:
    """Single extracted dengue count row from an NIH IDSR PDF."""

    source_file: str
    page_number: int
    epi_week: int
    year: int
    week_label: str
    admin_level: str  # "province" or "district"
    province: str
    district: str | None
    dengue_cases: int
    case_definition: str


def _clean_token(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text.replace("-\n", "").replace("\n", " ")).strip()


def _clean_header_cell(text: str | None) -> str:
    """Extract header name from a cell, stripping any merged data rows below it."""
    if not text:
        return ""
    lines = [ln.strip() for ln in str(text).splitlines() if ln.strip()]
    if not lines:
        return ""
    # Keep lines before the first purely numeric/disease-merged line
    kept: list[str] = []
    for ln in lines:
        if re.fullmatch(r"[\d,]+", ln) or ln.upper() in ("ILI", "NR"):
            break
        if ln.lower().startswith(("ad (", "alri", "malaria", "dengue")):
            break
        kept.append(ln)
    joined = " ".join(kept) if kept else lines[0]
    joined = re.sub(r"-\s+", "", joined)
    return re.sub(r"\s+", " ", joined).strip()


def _normalize_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def parse_epi_week_and_year(page1_text: str, filename: str) -> tuple[int, int, str]:
    """Extract epidemiological week number and year from Page 1 text or filename."""
    m = re.search(
        r"epi[-\s]*week[-\s]*(\d{1,2})\s*\(([^)]*(20\d{2})[^)]*)\)",
        page1_text,
        re.IGNORECASE,
    )
    if m:
        return int(m.group(1)), int(m.group(3)), m.group(0).strip()

    m_wk = re.search(r"(?:epi[-\s]*)?week[-\s]*(\d{1,2})", page1_text, re.IGNORECASE)
    m_yr = re.search(r"\b(202[0-9])\b", page1_text)
    if m_wk and m_yr:
        return int(m_wk.group(1)), int(m_yr.group(1)), f"Week-{m_wk.group(1)} {m_yr.group(1)}"

    f_yr = re.search(r"(202[0-9])", filename)
    f_wk = re.search(r"Report[-_](\d{1,2})", filename, re.IGNORECASE)
    if f_wk and f_yr:
        return int(f_wk.group(1)), int(f_yr.group(1)), f"Week-{f_wk.group(1)} {f_yr.group(1)}"

    raise ValueError(f"Could not parse epi_week and year from {filename}")


def _collapse_header_groups(header_row: list[str | None]) -> list[tuple[str, list[int]]]:
    """Group column indices under each non-empty header cell."""
    groups: list[tuple[str, list[int]]] = []
    for idx, cell in enumerate(header_row):
        cleaned = _clean_header_cell(cell)
        if cleaned:
            groups.append((cleaned, [idx]))
        elif groups:
            groups[-1][1].append(idx)
    return groups


def _split_disease_lines(disease_cell: str) -> list[str]:
    """Split a possibly multi-line disease cell into logical disease names."""
    raw_lines = [ln.strip() for ln in disease_cell.splitlines() if ln.strip()]
    merged: list[str] = []
    i = 0
    while i < len(raw_lines):
        cur = raw_lines[i]
        cur_low = cur.lower()
        if i + 1 < len(raw_lines) and (
            cur_low.endswith("-")
            or cur_low.endswith("(")
            or any(
                cur_low.startswith(pref) and len(cur_low) < 16
                for pref in WRAPPED_DISEASE_PREFIXES
            )
        ):
            nxt = raw_lines[i + 1]
            if "dengue" not in nxt.lower():
                cur = f"{cur} {nxt}".strip()
                i += 2
                merged.append(cur)
                continue
        merged.append(cur)
        i += 1
    return merged


def _parse_int(val_str: str) -> int:
    cleaned = val_str.replace(",", "").strip()
    if not re.fullmatch(r"\d+", cleaned):
        raise ValueError(f"Expected non-negative integer, got {val_str!r}")
    return int(cleaned)


def _extract_dengue_row_values(
    row: list[str | None],
    groups: list[tuple[str, list[int]]],
    disease_col_idx: int = 0,
) -> dict[str, int] | None:
    """If row contains Dengue, return mapping of header_name -> dengue_cases."""
    first_indices = groups[disease_col_idx][1]
    disease_raw = "\n".join(str(row[i]) for i in first_indices if i < len(row) and row[i])
    if "dengue" not in disease_raw.lower():
        return None
    # Ignore figure captions or narrative bullets that mention Dengue
    if "figure " in disease_raw.lower() or len(disease_raw) > 120:
        return None

    diseases = _split_disease_lines(disease_raw)
    dengue_idx = next((idx for idx, d in enumerate(diseases) if "dengue" in d.lower()), None)
    if dengue_idx is None:
        return None

    result: dict[str, int] = {}
    for g_idx, (header_name, col_indices) in enumerate(groups):
        if g_idx <= disease_col_idx:
            continue
        cell_texts = [
            str(row[i]).strip()
            for i in col_indices
            if i < len(row) and row[i] is not None and str(row[i]).strip() != ""
        ]
        if not cell_texts:
            continue
        combined = "\n".join(cell_texts)
        val_lines = [ln.strip() for ln in combined.splitlines() if ln.strip()]
        if len(val_lines) == 1 and len(diseases) == 1:
            result[header_name] = _parse_int(val_lines[0])
        elif len(val_lines) == len(diseases):
            result[header_name] = _parse_int(val_lines[dengue_idx])
        elif len(val_lines) > dengue_idx and len(diseases) > 1:
            offset = len(diseases) - len(val_lines)
            target_idx = dengue_idx - offset
            if 0 <= target_idx < len(val_lines):
                result[header_name] = _parse_int(val_lines[target_idx])
            else:
                raise ValueError(
                    f"Row line mismatch for {header_name}: "
                    f"{len(diseases)} diseases vs {len(val_lines)} values"
                )
        else:
            raise ValueError(
                f"Row line mismatch for {header_name}: "
                f"{len(diseases)} diseases vs {len(val_lines)} values"
            )
    return result


def _fallback_extract_sindh_from_words(
    page: pymupdf.Page,
    *,
    source_file: str,
    page_number: int,
    epi_week: int,
    year: int,
    week_label: str,
) -> list[ExtractedRecord]:
    """Coordinate-based fallback for borderless Sindh district tables on Page 2."""
    words: list[Any] = page.get_text("words")  # type: ignore[no-untyped-call]
    if not words:
        return []

    # Locate the table header ("Districts" or "Diseases") in the right-hand table region (x0 > 150)
    header_anchor = [
        w
        for w in words
        if w[0] > 150 and w[4].lower() in ("districts", "diseases")
    ]
    if not header_anchor:
        return []
    hy = header_anchor[0][1]

    # Collect non-numeric header words within y-band [hy - 6, hy + 16] and x0 > 150
    hdr_words = [
        w
        for w in words
        if w[0] > 150 and (hy - 6) <= w[1] <= (hy + 16) and not re.fullmatch(r"[\d,]+", w[4])
    ]
    # Group header words into columns by x-center clustering (gap > 11 px starts new column)
    hdr_words.sort(key=lambda w: w[0])
    cols: list[list[tuple[float, float, str]]] = []
    for w in hdr_words:
        xc = 0.5 * (w[0] + w[2])
        if not cols or (xc - max(item[0] for item in cols[-1])) > 11:
            cols.append([(xc, w[1], w[4])])
        else:
            cols[-1].append((xc, w[1], w[4]))

    col_headers: list[tuple[float, str]] = []
    for c in cols:
        c_sorted = sorted(c, key=lambda t: (round(t[1], 1), t[0]))
        name = _clean_header_cell("\n".join(t[2] for t in c_sorted))
        x_center = sum(t[0] for t in c_sorted) / len(c_sorted)
        col_headers.append((x_center, name))

    if len(col_headers) < 4:
        return []

    # Locate "Dengue" word in the first column (x0 within +-35 of first header) below hy
    first_x = col_headers[0][0]
    dengue_words = [
        w
        for w in words
        if w[4].lower() == "dengue" and abs(0.5 * (w[0] + w[2]) - first_x) < 40 and w[1] > hy + 15
    ]
    if not dengue_words:
        return []

    dy = dengue_words[0][1]
    row_words = [
        w
        for w in words
        if abs(w[1] - dy) <= 5 and w[0] > first_x + 25 and re.fullmatch(r"[\d,]+", w[4])
    ]
    if not row_words:
        return []

    records: list[ExtractedRecord] = []
    for rw in row_words:
        rx = 0.5 * (rw[0] + rw[2])
        # Match to nearest district column header (excluding col 0)
        best_col = min(col_headers[1:], key=lambda ch: abs(ch[0] - rx))
        if abs(best_col[0] - rx) > 35:
            continue
        key = _normalize_key(best_col[1])
        dist = KNOWN_SINDH_DISTRICTS.get(key, best_col[1])
        if dist == "Total":
            continue
        records.append(
            ExtractedRecord(
                source_file=source_file,
                page_number=page_number,
                epi_week=epi_week,
                year=year,
                week_label=week_label,
                admin_level="district",
                province="Sindh",
                district=dist,
                dengue_cases=_parse_int(rw[4]),
                case_definition="Suspected/Reported (IDSR)",
            )
        )
    return records


def extract_nih_pdf(pdf_path: Path) -> tuple[list[ExtractedRecord], dict[str, Any]]:
    """Extract and validate Sindh/province and district dengue counts from one NIH IDSR PDF."""
    doc: Any = pymupdf.open(pdf_path)  # type: ignore[no-untyped-call]
    log: dict[str, Any] = {
        "file": pdf_path.name,
        "pages": len(doc),
        "status": "ok",
        "warnings": [],
        "errors": [],
    }
    records: list[ExtractedRecord] = []

    if len(doc) == 0:
        log["status"] = "failed"
        log["errors"].append("Empty PDF")
        return records, log

    try:
        epi_week, year, week_label = parse_epi_week_and_year(doc[0].get_text("text"), pdf_path.name)
    except ValueError as exc:
        log["status"] = "failed"
        log["errors"].append(str(exc))
        return records, log

    log["epi_week"] = epi_week
    log["year"] = year

    found_province_table = False
    found_sindh_district_table = False

    for page_idx in range(len(doc)):
        page: Any = doc[page_idx]
        page_num = page_idx + 1
        tabs = page.find_tables()
        for tab in tabs.tables:
            rows = tab.extract()
            if not rows or len(rows) < 2:
                continue

            # Find the actual header row (may not be rows[0] if outer layout box was captured)
            hdr_row_idx: int | None = None
            groups: list[tuple[str, list[int]]] = []
            disease_col_idx = 0
            is_province_table = False
            is_sindh_district_table = False

            for r_idx, r in enumerate(rows[:6]):
                cand_groups = _collapse_header_groups(r)
                if len(cand_groups) < 3:
                    continue
                keys = [_normalize_key(g[0]) for g in cand_groups]
                prov_match = any(k in KNOWN_PROVINCES for k in keys) and "sindh" in keys
                dist_match = any(
                    k in ("kareast", "karachieast", "hyderabad", "tharparkar") for k in keys
                )
                if prov_match or dist_match:
                    hdr_row_idx = r_idx
                    groups = cand_groups
                    is_province_table = prov_match
                    is_sindh_district_table = dist_match
                    # Find which group is the Diseases/Districts label column
                    for g_i, g in enumerate(groups):
                        if _normalize_key(g[0]) in ("diseases", "districts", "disease"):
                            disease_col_idx = g_i
                            break
                    break

            if hdr_row_idx is None:
                continue

            dengue_found_in_table = False
            for row in rows[hdr_row_idx + 1 :]:
                try:
                    vals = _extract_dengue_row_values(row, groups, disease_col_idx=disease_col_idx)
                except ValueError as exc:
                    log["warnings"].append(f"Page {page_num}: {exc}")
                    continue
                if vals is None:
                    continue
                dengue_found_in_table = True

                if is_province_table:
                    found_province_table = True
                    for raw_hdr, count in vals.items():
                        key = _normalize_key(raw_hdr)
                        if key == "total":
                            continue
                        prov = KNOWN_PROVINCES.get(key)
                        if prov is None:
                            continue
                        records.append(
                            ExtractedRecord(
                                source_file=pdf_path.name,
                                page_number=page_num,
                                epi_week=epi_week,
                                year=year,
                                week_label=week_label,
                                admin_level="province",
                                province=prov,
                                district=None,
                                dengue_cases=count,
                                case_definition="Suspected/Reported (IDSR)",
                            )
                        )
                elif is_sindh_district_table:
                    found_sindh_district_table = True
                    district_sum = 0
                    reported_total: int | None = None
                    for raw_hdr, count in vals.items():
                        key = _normalize_key(raw_hdr)
                        dist = KNOWN_SINDH_DISTRICTS.get(key, raw_hdr)
                        if dist == "Total":
                            reported_total = count
                            continue
                        district_sum += count
                        records.append(
                            ExtractedRecord(
                                source_file=pdf_path.name,
                                page_number=page_num,
                                epi_week=epi_week,
                                year=year,
                                week_label=week_label,
                                admin_level="district",
                                province="Sindh",
                                district=dist,
                                dengue_cases=count,
                                case_definition="Suspected/Reported (IDSR)",
                            )
                        )
                    if reported_total is not None and district_sum != reported_total:
                        log["warnings"].append(
                            f"Page {page_num}: Sindh district sum {district_sum} "
                            f"!= Total {reported_total}"
                        )

            if not dengue_found_in_table and is_sindh_district_table:
                log["warnings"].append(
                    f"Page {page_num}: Sindh district table present but no Dengue row "
                    "(below reporting threshold)"
                )

        # Fallback for Page 2 Sindh district table if find_tables() missed it
        if page_num == 2 and not found_sindh_district_table:
            fb_records = _fallback_extract_sindh_from_words(
                page,
                source_file=pdf_path.name,
                page_number=page_num,
                epi_week=epi_week,
                year=year,
                week_label=week_label,
            )
            if fb_records:
                found_sindh_district_table = True
                records.extend(fb_records)

    if not found_province_table and not found_sindh_district_table:
        log["status"] = "warning"
        log["warnings"].append("No Dengue row extracted from province or Sindh district tables")

    return records, log


def extract_all_nih_pdfs(pdf_dir: Path) -> tuple[list[ExtractedRecord], list[dict[str, Any]]]:
    """Run extractor across all NIH IDSR PDFs in a directory."""
    all_records: list[ExtractedRecord] = []
    all_logs: list[dict[str, Any]] = []
    for pdf_path in sorted(pdf_dir.glob("*.pdf")):
        recs, log = extract_nih_pdf(pdf_path)
        all_records.extend(recs)
        all_logs.append(log)
    return all_records, all_logs


def records_to_dicts(records: list[ExtractedRecord]) -> list[dict[str, Any]]:
    """Convert ExtractedRecord dataclass instances to plain dicts."""
    return [asdict(r) for r in records]
