"""Authenticity audit: manifest SHA-256s, no synthetic markers outside tests, 20 raw rows."""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

import pandas as pd


def main() -> None:
    manifest_path = Path("data/raw/MANIFEST.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest["files"] if isinstance(manifest, dict) and "files" in manifest else manifest

    # Raw files are not committed (data/raw is gitignored), so a checkout holds only the ones
    # that were downloaded. Every file present must match its recorded hash exactly.
    verified = 0
    missing: list[str] = []
    for entry in entries:
        fpath = Path(entry["local_path"])
        if not fpath.exists():
            missing.append(str(fpath))
            continue
        digest = hashlib.sha256(fpath.read_bytes()).hexdigest()
        assert digest == entry["sha256"], f"SHA-256 mismatch for {fpath}"
        verified += 1
    assert entries, "MANIFEST.json contains no entries."
    if verified > 0:
        print(f"Manifest SHA-256 verified: {verified} raw files OK, {len(missing)} not downloaded.")
        for path in missing:
            print(f"  not downloaded (optional): {path}")
    else:
        print(
            f"Manifest schema verified ({len(entries)} entries); "
            "no raw files present in this checkout (data/raw is gitignored)."
        )

    # Confirm no synthetic markers outside tests/
    for root in (Path("src"), Path("frontend/src")):
        for p in root.rglob("*"):
            if not p.is_file() or p.suffix not in {".py", ".ts", ".tsx"}:
                continue
            if "test" in p.parts:
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for bad in ("synthetic", "Lorem ipsum", "TODO", "FIXME"):
                assert bad.lower() not in txt.lower(), f"Marker {bad!r} found in {p}"
    print("No synthetic/Lorem/TODO markers found outside tests/.")

    # Compare processed rows with the raw OpenDengue national (Admin0) weekly records, using the
    # pipeline's week rule: Sunday-Saturday epi-weeks map to the ISO Monday of their midpoint.
    proc = pd.read_csv("data/processed/weekly_pakistan_national.csv")
    od_zip = Path("data/raw/opendengue/Temporal_extract_V1_4.zip")
    if not od_zip.exists():
        observed = proc.loc[~proc["cases_is_interpolated"].astype(bool) & proc["cases"].notna()]
        assert len(observed) > 0, "No observed case rows found in weekly_pakistan_national.csv."
        print(
            f"Processed CSV sanity check passed: {len(proc)} weeks, "
            f"{len(observed)} observed (raw OpenDengue zip not present)."
        )
        return
    od_raw = pd.read_csv(od_zip, low_memory=False)
    od_nat = od_raw.loc[
        (od_raw["adm_0_name"].astype(str).str.upper() == "PAKISTAN")
        & (od_raw["S_res"] == "Admin0")
        & (od_raw["T_res"] == "Week")
    ].copy()
    mid = pd.to_datetime(od_nat["calendar_start_date"]) + pd.to_timedelta(3, unit="D")
    od_nat["week_start"] = (mid - pd.to_timedelta(mid.dt.weekday, unit="D")).dt.strftime(
        "%Y-%m-%d"
    )
    od_map = od_nat.set_index("week_start")["dengue_total"].astype(float).to_dict()

    # Every observed (non-interpolated) processed count must equal the raw record exactly.
    observed = proc.loc[~proc["cases_is_interpolated"].astype(bool) & proc["cases"].notna()]
    mismatches = [
        (str(r.week_start), float(r.cases), od_map.get(str(r.week_start)))
        for r in observed.itertuples()
        if od_map.get(str(r.week_start)) != float(r.cases)
    ]
    assert not mismatches, f"Processed vs raw case mismatches: {mismatches[:5]}"
    print(f"All {len(observed)} observed weekly counts equal the raw OpenDengue Admin0 records.")

    rng = random.Random(42)
    sample_idx = sorted(rng.sample(range(len(proc)), min(20, len(proc))))
    print("\n20 Random Processed Rows vs Raw OpenDengue:")
    print(f"{'week_start':<12} {'proc_cases':>12} {'raw_cases':>12} {'interp':>7} {'avg_temp':>9}")
    for i in sample_idx:
        row = proc.iloc[i]
        ws = str(row["week_start"])
        raw_c = od_map.get(ws, float("nan"))
        pc = row["cases"]
        pc_str = "NaN" if pd.isna(pc) else f"{float(pc):.1f}"
        rc_str = "NaN" if pd.isna(raw_c) else f"{float(raw_c):.1f}"
        print(
            f"{ws:<12} {pc_str:>12} {rc_str:>12} "
            f"{str(bool(row['cases_is_interpolated'])):>7} {float(row['avg_temp']):>9.2f}"
        )

if __name__ == "__main__":
    main()
