"""Tests for the NIH IDSR PDF table extractor on real downloaded bulletins."""

from __future__ import annotations

from pathlib import Path

import pytest

from dengue_ews.data.nih_pdf_extractor import extract_nih_pdf

RAW_NIH_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "nih_idsr"

pytestmark = pytest.mark.skipif(
    not RAW_NIH_DIR.exists(),
    reason="NIH IDSR PDFs not downloaded (run scripts/download_nih_idsr.py)",
)


def test_extract_nih_pdf_week11_2022() -> None:
    """Verify extraction of Week 11 2022 Sindh district table matches visual check."""
    pdf_path = RAW_NIH_DIR / "IDSR-Weekly-Report-11-2022.pdf"
    assert pdf_path.exists(), f"Missing real PDF: {pdf_path}"

    records, log = extract_nih_pdf(pdf_path)
    assert log["status"] == "ok"
    assert log["epi_week"] == 11
    assert log["year"] == 2022
    assert not log["errors"]

    p2_districts = {
        r.district: r.dengue_cases
        for r in records
        if r.admin_level == "district" and r.page_number == 2
    }
    assert p2_districts["Karachi East"] == 15
    assert p2_districts["Karachi Malir"] == 2
    assert p2_districts["Tharparkar"] == 29
    assert p2_districts["Hyderabad"] == 0


def test_extract_nih_pdf_week16_2022() -> None:
    """Verify extraction of Week 16 2022 (with spacer columns) matches visual check."""
    pdf_path = RAW_NIH_DIR / "IDSR-Weekly-Report-16-2022.pdf"
    assert pdf_path.exists(), f"Missing real PDF: {pdf_path}"

    records, log = extract_nih_pdf(pdf_path)
    assert log["status"] == "ok"
    assert log["epi_week"] == 16
    assert log["year"] == 2022

    p2_districts = {
        r.district: r.dengue_cases
        for r in records
        if r.admin_level == "district" and r.page_number == 2
    }
    assert p2_districts["Karachi East"] == 8
    assert p2_districts["Karachi Malir"] == 2
    assert p2_districts["Karachi West"] == 0
    assert p2_districts["Tharparkar"] == 38


def test_extract_nih_pdf_week13_2022_word_fallback() -> None:
    """Verify coordinate-based fallback extracts borderless Week 13 2022 Sindh table."""
    pdf_path = RAW_NIH_DIR / "IDSR-Weekly-Report-13-2022-1.pdf"
    assert pdf_path.exists(), f"Missing real PDF: {pdf_path}"

    records, log = extract_nih_pdf(pdf_path)
    assert log["epi_week"] == 13
    assert log["year"] == 2022

    p2_districts = {
        r.district: r.dengue_cases
        for r in records
        if r.admin_level == "district" and r.page_number == 2
    }
    assert p2_districts["Karachi East"] == 14
    assert p2_districts["Tharparkar"] == 4
