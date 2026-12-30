-- One row per region and month: how complete the feed is and how many hours need attention.
with bad as (select region, date_trunc('month', hour_utc) as month, count(distinct hour_utc) as alert_hours
             from {{ ref('fct_alerts') }} group by 1, 2)
select s.region, date_trunc('month', s.hour_utc) as month, count(*) as hours, count(s.demand) as hours_reported,
       count(s.demand) / count(*) as completeness, coalesce(any_value(b.alert_hours), 0) as alert_hours, max(s.hour_utc) as latest_hour
from {{ ref('stg_operations') }} s left join bad b on b.region = s.region and b.month = date_trunc('month', s.hour_utc)
group by 1, 2
