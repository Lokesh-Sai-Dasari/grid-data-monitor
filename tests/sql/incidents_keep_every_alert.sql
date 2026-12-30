-- no alert may be lost when alerts are grouped into incidents
select 1 where (select count(*) from {{ ref('fct_alerts') }}) <> (select coalesce(sum(hours), 0) from {{ ref('fct_incidents') }})
