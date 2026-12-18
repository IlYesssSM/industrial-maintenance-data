select
    safe_cast(machineID as int64) as machine_id,
    model                         as machine_model,
    safe_cast(age as int64)       as machine_age_years
from {{ source('raw', 'machines') }}
