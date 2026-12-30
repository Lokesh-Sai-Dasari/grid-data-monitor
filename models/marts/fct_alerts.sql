-- One row per region, hour and check that failed.
with setting as (select check_name, threshold from {{ ref('check_settings') }} where enabled),
active as (   -- a region counts as reporting in a month when it sent readings for most of it
    select region, date_trunc('month', hour_utc) as month
    from {{ ref('stg_operations') }} group by 1, 2 having count(demand) > 0.5 * count(*)
),
found as (
    select region, hour_utc, 'negative_demand' as check_name, demand as reading, usual_demand
    from {{ ref('int_demand_context') }}, setting where check_name = 'negative_demand' and demand < threshold
    union all
    select region, hour_utc, 'implausible_demand', demand, usual_demand
    from {{ ref('int_demand_context') }}, setting where check_name = 'implausible_demand' and demand >= 0 and distance > threshold
    union all
    select region, hour_utc, 'frozen_demand', demand, usual_demand
    from {{ ref('int_demand_context') }}, setting
    where check_name = 'frozen_demand' and demand > 100 and same_reading_streak >= threshold
    union all
    select region, hour_utc, 'unbalanced', demand, usual_demand
    from {{ ref('int_demand_context') }}, setting
    where check_name = 'unbalanced' and usual_demand > 0 and abs(generation - net_exports - demand) > greatest(threshold * usual_demand, 5)
    union all
    select s.region, s.hour_utc, 'missing_demand', null, null
    from {{ ref('stg_operations') }} s join active a on a.region = s.region and a.month = date_trunc('month', s.hour_utc), setting
    where check_name = 'missing_demand' and s.demand is null
)
select * from found
