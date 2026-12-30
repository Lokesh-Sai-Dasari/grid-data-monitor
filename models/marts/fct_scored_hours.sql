-- Hours where the two value checks fired, or EIA replaced the reading. EIA's correction is the answer key.
with fired as (select distinct region, hour_utc from {{ ref('fct_alerts') }} where check_name in ('negative_demand', 'implausible_demand'))
select c.region, c.hour_utc, c.demand, c.forecast, c.usual_demand, c.distance, c.eia_correction,
       f.region is not null as we_flagged, c.eia_correction is not null as eia_corrected
from {{ ref('int_demand_context') }} c left join fired f using (region, hour_utc)
where c.distance is not null and (f.region is not null or c.eia_correction is not null)
