# grid-data-monitor

Every hour, each US grid region reports how much electricity it used. Some of those readings are impossible: a region using less than nothing, or New York State using zero. This project checks 4.5 million hourly readings, groups the bad ones into incidents, and measures how good the checks are against the government's own corrections.

Built with AI pair-programming (Claude Code); I reviewed and ran it.

## What it found (2023 to December 2026)

- **It caught 583 of the 591 readings that the US Energy Information Administration (EIA) itself corrected.** The checks never see those corrections; they are only used for scoring.
- **It also flagged 226 readings that EIA left in.** In 128 of them a region is listed as using about zero electricity. On 15 January 2025 New York is down as 0 MWh when its forecast was 21,447.
- Of the 221 with a forecast to compare against, 212 were more than 50% away from it. The other nine sit close to the forecast, so they were probably real jumps in demand and the monitor was wrong to flag them.

EIA's own method mostly replaces negative values and enormous spikes. Zeros, and values two to four times too high, tend to pass.

## How it works

The pipeline is SQL, organised with [dbt](https://www.getdbt.com/) and run on DuckDB:

```
stg_operations        names and filters only
  int_demand_context  what was usual for this region at this hour, from past readings only
    fct_alerts        one row per failed check
      fct_incidents   alerts within three hours of each other, grouped
      fct_feed_health completeness per region and month
      fct_scored_hours  comparison with EIA's corrections
```

| Check | Fails when |
|---|---|
| Negative demand | below zero |
| Implausible demand | more than 15 usual-size wobbles from the median of the last 14 days at that hour |
| Frozen demand | six identical readings in a row |
| Unbalanced | generation minus exports differs from demand by more than half the usual demand |
| Missing demand | no reading from a region that normally reports |

Thresholds live in `seeds/check_settings.csv`, so they can be changed without editing SQL. The 15 was chosen on 2019 to 2022 (the highest value that still caught 95% of the non-negative readings EIA corrected) and scored on 2023 onwards.

dbt runs 17 data tests on every build, for example that no alert is lost when alerts are grouped. Seven more tests build the real models on a small feed with known faults and check that each one is found in the right hour.

## Run it

```
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # .venv/bin/pip on Mac or Linux
.venv/Scripts/python -m pytest -q
.venv/Scripts/python run.py --smoke                # four regions
.venv/Scripts/python run.py                        # everything; writes out/report.html
.venv/Scripts/dbt docs generate --profiles-dir .   # lineage and column notes
```

The data (93 MB, no key needed) is EIA form 930 as published by Catalyst Cooperative's [PUDL project](https://catalyst.coop/pudl/), CC BY 4.0. To enable CI, copy `ci/github-actions.yml` to `.github/workflows/`.

## Limits

- Only the two value checks (negative and implausible) are scored. There is no answer key for the frozen, unbalanced and missing checks, so their accuracy is unknown.
- EIA's corrections are a useful answer key but not a perfect one, which is the point of the second finding.
- It runs on a published snapshot, not a live feed.
