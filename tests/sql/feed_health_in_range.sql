select * from {{ ref('fct_feed_health') }} where completeness not between 0 and 1 or alert_hours > hours
