-- Alerts of one kind in one region, at most three hours apart, are one incident: one thing for a person to look at.
with gaps as (
    select *, case when hour_utc - lag(hour_utc) over w <= interval 3 hour then 0 else 1 end as starts_new
    from {{ ref('fct_alerts') }} window w as (partition by region, check_name order by hour_utc)
),
numbered as (select *, sum(starts_new) over (partition by region, check_name order by hour_utc) as n from gaps)
select region || '/' || check_name || '/' || n as incident_id, region, check_name,
       min(hour_utc) as started, max(hour_utc) as ended, count(*) as hours,
       min(reading) as lowest, max(reading) as highest, median(usual_demand) as usual_demand
from numbered group by region, check_name, n
