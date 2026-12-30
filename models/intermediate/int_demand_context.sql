-- What was normal for this region at this hour of the day, using past readings only.
with usual as (
    select *,
        median(demand) over same_hour as usual_demand,
        count(demand) over same_hour  as days_known
    from {{ ref('stg_operations') }}
    where demand is not null
    window same_hour as (partition by region, hour(hour_utc) order by hour_utc rows between 14 preceding and 1 preceding)
),
wobble as (
    select *,
        median(abs(demand - usual_demand)) over (
            partition by region order by hour_utc rows between 336 preceding and 1 preceding) as usual_miss,
        row_number() over (partition by region order by hour_utc)
          - row_number() over (partition by region, demand order by hour_utc) as run_key
    from usual
)
select
    region, hour_utc, demand, forecast, generation, net_exports, eia_correction, usual_demand,
    -- 1.4826 turns a median miss into a standard deviation; the floors stop tiny or steady regions alarming all day
    case when days_known >= 7 and usual_miss is not null
         then abs(demand - usual_demand) / greatest(1.4826 * usual_miss, 0.05 * abs(usual_demand), 5) end as distance,
    row_number() over (partition by region, demand, run_key order by hour_utc) as same_reading_streak
from wobble
