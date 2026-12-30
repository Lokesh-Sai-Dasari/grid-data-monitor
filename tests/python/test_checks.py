"""Build the real dbt models on a small made-up feed where every fault is known."""
import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).parents[2]


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    d = tmp_path_factory.mktemp("grid")
    source = (d / "feed.parquet").as_posix()
    duckdb.sql(f"""
        copy (
            select 'AAA' balancing_authority_code_eia, ts datetime_utc, v demand_reported_mwh, 1000.0 demand_forecast_mwh,
                   case when n = 700 then v + 900 else v end net_generation_reported_mwh, 0.0 interchange_reported_mwh,
                   case when n = 500 then 1000.0 end demand_imputed_eia_mwh
            from (select n, timestamp '2023-01-01' + n * interval 1 hour ts,
                    case when n = 500 then 90000.0 when n = 600 then -5.0 when n = 650 then null
                         when n between 800 and 807 then 1003.0 else 1000.0 + (n * 7919) % 40 end v
                  from range(960) r(n))
        ) to '{source}' (format parquet)""")
    env = os.environ | {"GRID_DB": (d / "t.duckdb").as_posix()}
    exe = Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")
    r = subprocess.run([str(exe), "build", "--profiles-dir", ".", "--target-path", str(d / "target"), "--vars",
                        json.dumps({"source_file": source})], cwd=ROOT, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-3000:]
    with duckdb.connect((d / "t.duckdb").as_posix(), read_only=True) as c:
        yield c


def hours(db, check):
    return [r[0] for r in db.sql(f"""select date_diff('hour', timestamp '2023-01-01', hour_utc) from fct_alerts
                                     where check_name = '{check}' order by 1""").fetchall()]


def test_spike(db): assert hours(db, "implausible_demand") == [500]
def test_negative(db): assert hours(db, "negative_demand") == [600]
def test_missing(db): assert hours(db, "missing_demand") == [650]
def test_unbalanced(db): assert hours(db, "unbalanced") == [700]
def test_stuck_meter_alerts_from_the_sixth_repeat(db): assert hours(db, "frozen_demand") == [805, 806, 807]


def test_neighbouring_alerts_become_one_incident(db):
    assert db.sql("select hours from fct_incidents where check_name = 'frozen_demand'").fetchall() == [(3,)]


def test_score_separates_what_eia_corrected(db):
    rows = db.sql("select demand, we_flagged, eia_corrected from fct_scored_hours order by demand").fetchall()
    assert rows == [(-5.0, True, False), (90000.0, True, True)]
