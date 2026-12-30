select region, hour_utc, count(*) from {{ ref('stg_operations') }} group by 1, 2 having count(*) > 1
