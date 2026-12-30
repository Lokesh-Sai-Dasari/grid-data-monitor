select region, hour_utc, check_name, count(*) from {{ ref('fct_alerts') }} group by 1, 2, 3 having count(*) > 1
