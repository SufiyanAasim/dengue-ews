"""Profile simulate/scenario/peak/burden and run HTTP load test to write the performance report."""

from __future__ import annotations

import cProfile
import inspect
import os
import platform
import pstats
import time
import typing
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import psutil
from fastapi.routing import APIRoute

from dengue_ews.api.app import create_app
from dengue_ews.db.session import session_scope


def _profile_endpoint(app, session, url: str, payload: dict) -> tuple[float, str]:
    """Profile one route handler in this thread (TestClient would run it in a worker thread,
    which cProfile does not see). Returns elapsed ms and the slowest model/numerics function."""
    route = next(r for r in app.routes if isinstance(r, APIRoute) and r.path == url)
    params = list(inspect.signature(route.endpoint).parameters.values())
    body_model = typing.get_type_hints(route.endpoint)[params[0].name]
    request_obj = body_model(**payload)

    pr = cProfile.Profile()
    t0 = time.perf_counter()
    pr.enable()
    route.endpoint(request_obj, session)
    pr.disable()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    stats = pstats.Stats(pr).stats  # type: ignore[attr-defined]
    candidates = [
        (cum, f"{Path(fname).parent.name}/{Path(fname).name}:{func}")
        for (fname, _line, func), (_cc, _nc, _tt, cum, _callers) in stats.items()
        if "dengue_ews" in fname.replace("\\", "/")
        and ("/model/" in fname.replace("\\", "/") or "/numerics/" in fname.replace("\\", "/")
             or "/forecast/" in fname.replace("\\", "/"))
    ]
    if not candidates:
        return elapsed_ms, "N/A"
    cum, name = max(candidates)
    return elapsed_ms, f"`{name}` ({cum * 1000.0:.0f} ms cumulative)"


def main() -> None:
    base_url = os.environ.get("LOADTEST_BASE_URL", "http://127.0.0.1:8000")

    # 1. Profile via TestClient or live HTTP
    app = create_app()
    profiles: list[tuple[str, float, str]] = []
    base_payload = {"origin": "2013-06-03", "horizon_weeks": 12}
    with session_scope() as session:
        for name, url, payload in [
            ("POST /api/v1/simulate", "/api/v1/simulate", base_payload),
            ("POST /api/v1/scenario", "/api/v1/scenario", base_payload),
            ("POST /api/v1/peak", "/api/v1/peak", base_payload),
            ("POST /api/v1/burden", "/api/v1/burden", base_payload),
        ]:
            ms, top = _profile_endpoint(app, session, url, payload)
            profiles.append((name, ms, top))

    # 2. Concurrent HTTP load test against live server (40 requests, 8 workers per endpoint)
    load_results: list[tuple[str, float, float, float]] = []
    with httpx.Client(base_url=base_url, timeout=30.0) as hclient:
        for name, method, url, payload in [
            ("GET /api/v1/health", "GET", "/api/v1/health", None),
            ("POST /api/v1/simulate", "POST", "/api/v1/simulate", base_payload),
            ("POST /api/v1/scenario", "POST", "/api/v1/scenario", base_payload),
            ("POST /api/v1/peak", "POST", "/api/v1/peak", base_payload),
            ("POST /api/v1/burden", "POST", "/api/v1/burden", base_payload),
        ]:
            def _one(_: int, m: str = method, u: str = url, p: dict | None = payload) -> float:
                t0 = time.perf_counter()
                r = hclient.request(m, u, json=p)
                assert r.status_code == 200
                return (time.perf_counter() - t0) * 1000.0

            t_all0 = time.perf_counter()
            with ThreadPoolExecutor(max_workers=8) as pool:
                latencies = list(pool.map(_one, range(40)))
            total_s = time.perf_counter() - t_all0
            arr = np.asarray(latencies, dtype=np.float64)
            load_results.append((
                name,
                float(np.percentile(arr, 50)),
                float(np.percentile(arr, 95)),
                40.0 / total_s,
            ))

    ram_gb = psutil.virtual_memory().total / (1024**3)
    lines = [
        "# Performance & Load-Test Report",
        "",
        "## Machine Description",
        "",
        f"- **OS:** {platform.platform()}",
        f"- **Processor:** {platform.processor()}",
        f"- **Logical CPUs:** {os.cpu_count()}",
        f"- **RAM:** {ram_gb:.1f} GB",
        f"- **Python:** {platform.python_version()}",
        "",
        "## Single-Request cProfile Hotspots",
        "",
        "| Endpoint | Elapsed (ms) | Slowest model or numerics function |",
        "| :--- | ---: | :--- |",
    ]
    for name, ms, top in profiles:
        lines.append(f"| `{name}` | {ms:.2f} | {top} |")

    lines.extend([
        "",
        "## Concurrent Load Test (40 requests, 8 concurrent workers)",
        "",
        "| Endpoint | p50 (ms) | p95 (ms) | Throughput (req/s) |",
        "| :--- | ---: | ---: | ---: |",
    ])
    for name, p50, p95, rps in load_results:
        lines.append(f"| `{name}` | {p50:.2f} | {p95:.2f} | {rps:.1f} |")

    Path("docs/development/performance.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )
    print("Wrote docs/development/performance.md")


if __name__ == "__main__":
    main()
