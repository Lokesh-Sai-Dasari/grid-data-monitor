-- One row per region and hour. Only names and filters here, no judgement about the values.
select
    balancing_authority_code_eia          as region,
    datetime_utc                          as hour_utc,
    demand_reported_mwh                   as demand,
    demand_forecast_mwh                   as forecast,
    net_generation_reported_mwh           as generation,
    interchange_reported_mwh              as net_exports,
    demand_imputed_eia_mwh                as eia_correction   -- used for scoring only, never by a check
from read_parquet('{{ var("source_file") }}')
where datetime_utc >= timestamp '{{ var("start") }}'
{% if var("regions") %} and balancing_authority_code_eia in ('{{ var("regions").split(",") | join("','") }}') {% endif %}
