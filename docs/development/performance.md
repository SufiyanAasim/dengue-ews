# Performance & Load-Test Report

## Machine Description

- **OS:** Windows-11-10.0.26300-SP0
- **Processor:** Intel64 Family 6 Model 198 Stepping 2, GenuineIntel
- **Logical CPUs:** 24
- **RAM:** 31.4 GB
- **Python:** 3.13.14

## Single-Request cProfile Hotspots

| Endpoint | Elapsed (ms) | Slowest model or numerics function |
| :--- | ---: | :--- |
| `POST /api/v1/simulate` | 66.41 | `numerics/ode.py:rk4_solve` (10 ms cumulative) |
| `POST /api/v1/scenario` | 585.09 | `model/rhs.py:rhs` (492 ms cumulative) |
| `POST /api/v1/peak` | 450.45 | `numerics/ode.py:rk4_step_trace` (397 ms cumulative) |
| `POST /api/v1/burden` | 328.47 | `numerics/ode.py:rk4_solve` (307 ms cumulative) |

## Concurrent Load Test (40 requests, 8 concurrent workers)

| Endpoint | p50 (ms) | p95 (ms) | Throughput (req/s) |
| :--- | ---: | ---: | ---: |
| `GET /api/v1/health` | 8.59 | 17.05 | 752.0 |
| `POST /api/v1/simulate` | 82.10 | 119.37 | 89.9 |
| `POST /api/v1/scenario` | 2368.71 | 2931.10 | 3.4 |
| `POST /api/v1/peak` | 1817.71 | 2165.74 | 4.4 |
| `POST /api/v1/burden` | 1396.71 | 1562.16 | 5.9 |
