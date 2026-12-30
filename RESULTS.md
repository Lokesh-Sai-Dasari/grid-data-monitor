# Results

Run on 30 December 2026 on a Windows 11 laptop (Intel i7-11800H, 16 GB RAM) with Python 3.12, dbt 1.12.8, dbt-duckdb 1.12.0 and DuckDB 2.0.1. Data: PUDL stable release file dated 9 December 2026; readings run to 7 December 2026. Numbers are copied from `out/metrics.json`.

Tests: `pytest -q`, 7 passed. `python run.py`: 6 models built, 17 of 17 dbt tests passed, 12.3 s.

| | 2019 to 2022 (used to pick the threshold) | 2023 to Dec 2026 (scored) |
|---|---|---|
| Readings checked | 1,874,053 | 1,820,599 |
| Flagged | 7,834 | 809 |
| Corrected by EIA | 7,498 | 591 |
| Caught | 7,491 | 583 |
| Flagged but left in by EIA | 343 | 226 |

4,482,949 region-hours were loaded in total (October 2018 on); 58 regions reported demand.

The 226, by kind: 128 reported as about zero, 59 far too high, 39 far too low. By region: IID 109, SEC 33, TIDC 16, LDWP 12, WACM 12, NEVP 11, AZPS 8, PSCO 7, others 18. 221 have a forecast, and 212 of those are more than 50% away from it.

## Choosing the threshold (2019 to 2022, non-negative readings, 165 corrected by EIA)

| Threshold | Flagged | Corrected readings caught |
|---|---|---|
| 5 | 9,228 | 164 |
| 8 | 1,825 | 164 |
| 10 | 1,008 | 163 |
| **15** | **501** | **158** |
| 20 | 209 | 153 |
| 30 | 164 | 145 |
| 50 | 131 | 128 |

Rule: the highest value that still catches at least 95%.

## Incidents since 2023

Negative 244, implausible 204, missing 231, frozen 48, unbalanced 700.
