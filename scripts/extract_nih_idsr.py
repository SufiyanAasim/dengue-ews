"""CLI script to extract NIH IDSR PDF dengue tables and write interim CSV + log."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from dengue_ews.data.nih_pdf_extractor import extract_all_nih_pdfs, records_to_dicts

RAW_NIH_DIR = Path("data/raw/nih_idsr")
OUT_CSV = Path("data/interim/nih_idsr_dengue.csv")
OUT_LOG = Path("data/interim/nih_idsr_extraction_log.json")


def main() -> None:
    records, logs = extract_all_nih_pdfs(RAW_NIH_DIR)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(records_to_dicts(records))
    df.to_csv(OUT_CSV, index=False)
    with OUT_LOG.open("w", encoding="utf-8") as fh:
        json.dump(logs, fh, indent=2)
        fh.write("\n")

    ok = sum(1 for lg in logs if lg["status"] == "ok")
    warn = sum(1 for lg in logs if lg["status"] == "warning")
    fail = sum(1 for lg in logs if lg["status"] == "failed")
    print(f"Processed {len(logs)} PDFs: ok={ok}, warning={warn}, failed={fail}")
    print(f"Extracted {len(df)} rows -> {OUT_CSV}")
    if len(df) > 0:
        sindh_dist = df[(df["admin_level"] == "district") & (df["province"] == "Sindh")]
        n_weeks = sindh_dist[["year", "epi_week"]].drop_duplicates().shape[0]
        print(f"Sindh district rows: {len(sindh_dist)}, unique weeks: {n_weeks}")
        karachi = sindh_dist[sindh_dist["district"].str.contains("Karachi", na=False)]
        print(
            f"Karachi district rows: {len(karachi)}, total cases: {karachi['dengue_cases'].sum()}"
        )


if __name__ == "__main__":
    main()
