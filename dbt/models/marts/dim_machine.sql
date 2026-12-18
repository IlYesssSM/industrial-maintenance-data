select
    machine_id,
    machine_model,
    machine_age_years,
    case
        when machine_age_years < 5  then '0-4 ans'
        when machine_age_years < 10 then '5-9 ans'
        when machine_age_years < 15 then '10-14 ans'
        else '15 ans et +'
    end as age_band
from {{ ref('stg_machines') }}
where machine_id is not null
