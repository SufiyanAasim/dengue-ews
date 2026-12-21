"""Consistency test: the final report docs match docs/results.json and their links resolve."""

from __future__ import annotations

import json
import re
from pathlib import Path

FINAL_DOCS = (
    Path("docs/architecture/system-and-data.md"),
    Path("docs/architecture/model-and-methods.md"),
    Path("docs/guides/results-and-limits.md"),
)


def test_docs_final_numbers_match_results_json() -> None:
    """Key metrics in docs/results.json must appear verbatim in the final report docs."""
    results = json.loads(Path("docs/results.json").read_text(encoding="utf-8"))
    final_texts = {p.name: p.read_text(encoding="utf-8") for p in FINAL_DOCS}
    assert len(final_texts) >= 3
    combined = "\n".join(final_texts.values())

    # Flatten scalar metrics from docs/results.json and check presence + key=value consistency
    flat: dict[str, str] = {}
    for _section, mapping in results.items():
        if not isinstance(mapping, dict):
            continue
        for key, val in mapping.items():
            if isinstance(val, int | float | str):
                flat[key] = str(val)

    # Check key=value assignments in the final report docs never contradict docs/results.json
    for m in re.finditer(r"`([a-z0-9_]+)\s*=\s*([-+0-9.eE]+)`", combined):
        k, v = m.group(1), m.group(2)
        if k in flat:
            assert v == flat[k], f"Mismatch for {k} in the final report docs: {v} != {flat[k]}"

    # Ensure every major result from results.json is actually reported in the final report docs
    required_keys = [
        "beta0",
        "kappa_hat",
        "super_euler_order",
        "super_rk4_order",
        "t_opt_c",
        "t_low_c",
        "t_high_c",
        "lower_newton_iters",
        "lower_bisection_iters",
        "primary_peak_week",
        "primary_peak_cases",
        "total_cases_simpson",
        "total_cases_ode_cumulative",
        "mean_skill_vs_persistence",
        "mean_skill_vs_seasonal_naive",
        "verdict_label",
    ]
    for rk in required_keys:
        assert flat[rk] in combined, f"Missing {rk}={flat[rk]} in the final report docs"


def test_method_mapping_links_and_viva_count() -> None:
    """Every linked file in the final report docs exists; the viva list has >= 40 Qs."""
    mapping_doc = Path("docs/guides/results-and-limits.md").read_text(encoding="utf-8")
    # Every relative markdown link in the final report docs must point to an existing file.
    links = 0
    for doc in FINAL_DOCS:
        text = doc.read_text(encoding="utf-8")
        for m in re.finditer(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text):
            target = m.group(1)
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            links += 1
            resolved = (doc.parent / target.replace("%20", " ")).resolve()
            assert resolved.exists(), f"Broken link in {doc}: {target}"
    assert links > 0
    assert "file:///" not in mapping_doc

    viva_text = Path("docs/guides/viva-questions.md").read_text(encoding="utf-8")
    questions = re.findall(r"^\d+\.\s+\*\*", viva_text, flags=re.MULTILINE)
    assert len(questions) >= 40, f"Expected >= 40 viva questions, found {len(questions)}"
