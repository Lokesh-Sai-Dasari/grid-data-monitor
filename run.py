"""Download the readings, build the dbt models, score the monitor and write a one-page report."""
import argparse
import html
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import requests

URL = "https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/stable/core_eia930__hourly_operations.parquet"
TUNE = "hour_utc >= '2019-01-01' and hour_utc < '2023-01-01'"
TEST = "hour_utc >= '2023-01-01'"


def download(path=Path("data/hourly_operations.parquet")):
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        with requests.get(URL, stream=True, timeout=300) as r:
            r.raise_for_status()
            part = path.with_suffix(".part")
            with part.open("wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
            part.rename(path)


def dbt(*args, variables=None):
    exe = Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")
    subprocess.run([str(exe), *args, "--profiles-dir", ".", "--vars", json.dumps(variables or {})], check=True)


def tune(db):
    """The highest threshold that still catches 95% of the non-negative readings EIA corrected in 2019-2022."""
    rows = db.sql(f"""
        select k, count(*) filter (demand >= 0 and distance > k) flagged,
               count(*) filter (demand >= 0 and eia_correction is not null and distance > k) caught,
               count(*) filter (demand >= 0 and eia_correction is not null) corrected
        from int_demand_context, (select unnest([5, 8, 10, 15, 20, 30, 50]) k)
        where distance is not null and {TUNE} group by k order by k""").fetchall()
    good = [k for k, _, caught, corrected in rows if caught >= 0.95 * corrected]
    return {"tried": [dict(zip(("threshold", "flagged", "caught", "corrected_by_eia"), r)) for r in rows], "chosen": max(good)}


def score(db, period):
    one = lambda s: db.sql(s).fetchall()[0]
    hours, flagged, corrected, both = one(f"""
        select (select count(*) from int_demand_context where distance is not null and {period}),
               count(*) filter (we_flagged), count(*) filter (eia_corrected), count(*) filter (we_flagged and eia_corrected)
        from fct_scored_hours where {period}""")
    extra = db.sql(f"""
        select case when demand between 0 and 5 and usual_demand > 50 then 'reported as about zero'
                    when demand < usual_demand then 'far too low' else 'far too high' end kind, count(*)
        from fct_scored_hours where we_flagged and not eia_corrected and {period} group by 1 order by 2 desc""").fetchall()
    extra_regions = db.sql(f"""select region, count(*) from fct_scored_hours where we_flagged and not eia_corrected and {period}
                               group by 1 order by 2 desc, 1 limit 8""").fetchall()
    support = one(f"""select count(*) filter (forecast > 0), count(*) filter (forecast > 0 and abs(demand - forecast) > 0.5 * forecast)
                      from fct_scored_hours where we_flagged and not eia_corrected and {period}""")
    return {"hours_checked": hours, "flagged": flagged, "corrected_by_eia": corrected, "caught": both,
            "flagged_but_left_in_by_eia": flagged - both, "left_in_by_kind": dict(extra), "left_in_by_region": dict(extra_regions),
            "left_in_with_a_forecast": support[0], "of_those_over_50pct_from_forecast": support[1]}


def report(db, metrics, path):
    def table(sql):
        rel = db.sql(sql)
        head = "".join(f"<th>{html.escape(c.replace('_', ' '))}</th>" for c in rel.columns)
        body = "".join("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in r) + "</tr>" for r in rel.fetchall())
        return f"<table><tr>{head}</tr>{body}</table>"
    latest = db.sql("select max(hour_utc) from stg_operations where demand is not null").fetchall()[0][0]
    path.write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Grid data monitor</title>
<style>body{{font:16px/1.5 system-ui;max-width:900px;margin:2rem auto;padding:0 1rem;color:#1c2430}}table{{border-collapse:collapse;margin:1rem 0}}
td,th{{padding:.35rem .8rem;border-bottom:1px solid #d5dbe3;text-align:left}}th{{font-weight:600}}</style>
<h1>Grid data monitor</h1><p>Latest reading: {latest} UTC. Since 2023, {metrics['test']['flagged']:,} readings were impossible or implausible.
EIA corrected {metrics['test']['caught']:,} of them and left {metrics['test']['flagged_but_left_in_by_eia']:,} as they were.</p>
<h2>Most recent incidents</h2>{table("select region, check_name, started, hours, lowest, highest, round(usual_demand) usual from fct_incidents where check_name <> 'unbalanced' order by started desc limit 20")}
<h2>Feeds with the most alert hours, last three months</h2>{table("select region, sum(alert_hours)::int alert_hours, round(100 * sum(hours_reported) / sum(hours), 1) as percent_complete from fct_feed_health where month >= (select max(month) - interval 2 month from fct_feed_health) and hours_reported > 0 group by 1 order by 2 desc limit 15")}
</html>""", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true", help="four regions from late 2022 on")
    a = ap.parse_args()
    Path("out").mkdir(exist_ok=True)
    download()
    db_path = "data/smoke.duckdb" if a.smoke else "data/grid.duckdb"
    os.environ["GRID_DB"] = db_path
    t0 = time.perf_counter()
    dbt("build", variables={"regions": "SEC,TVA,IID,NYIS", "start": "2022-10-01"} if a.smoke else {})
    seconds = time.perf_counter() - t0
    with duckdb.connect(db_path, read_only=True) as db:
        results = json.loads(Path("target/run_results.json").read_text())["results"]
        kinds = [r["unique_id"].split(".")[0] for r in results]
        metrics = {"dbt_seconds": round(seconds, 1), "models": kinds.count("model"), "dbt_tests": kinds.count("test"),
                   "dbt_tests_passed": sum(r["status"] == "pass" for r in results),
                   "rows": db.sql("select count(*) from stg_operations").fetchall()[0][0],
                   "regions": db.sql("select count(distinct region) from int_demand_context").fetchall()[0][0],
                   "test": score(db, TEST),
                   "incidents_since_2023": dict(db.sql("select check_name, count(*) from fct_incidents where started >= '2023-01-01' group by 1 order by 1").fetchall())}
        if not a.smoke:
            metrics["tuning"] = tune(db)
            metrics["tuning_period"] = score(db, TUNE)
        report(db, metrics, Path("out/smoke_report.html" if a.smoke else "out/report.html"))
        db.sql(f"select * from fct_scored_hours where we_flagged and not eia_corrected and {TEST} order by hour_utc").write_csv("out/left_in_by_eia.csv")
    Path("out/smoke.json" if a.smoke else "out/metrics.json").write_text(json.dumps(metrics, indent=1))
    print(json.dumps(metrics, indent=1))


if __name__ == "__main__":
    main()
