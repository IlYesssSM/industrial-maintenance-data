select
    safe_cast(machineID as int64)          as machine_id,
    {{ parse_pdm_datetime('`datetime`') }} as maintained_at,
    comp                                   as component,
    batch_date,
    ingested_at
from {{ source('raw', 'maintenance') }}
