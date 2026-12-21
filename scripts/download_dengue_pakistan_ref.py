"""Idempotent downloader for dengue_pakistan.csv from fdzul/denguedatasets-py."""

from __future__ import annotations

from dengue_ews.data.manifest import RAW_DIR, download_idempotent

URL = "https://raw.githubusercontent.com/fdzul/denguedatasets-py/main/denguedatasets/data/dengue_pakistan.csv"
LICENCE = "CC0 / Kaggle mirror via fdzul/denguedatasets-py (provenance unverified)"


def main() -> None:
    dest = RAW_DIR / "denguedatasets_py" / "dengue_pakistan.csv"
    entry = download_idempotent(
        URL,
        dest,
        source="denguedatasets_py",
        licence=LICENCE,
        timeout=60,
    )
    print(
        f"[denguedatasets_py] {dest.name} -> {entry['size_bytes']} bytes "
        f"(sha256={entry['sha256'][:12]}...)"
    )


if __name__ == "__main__":
    main()
