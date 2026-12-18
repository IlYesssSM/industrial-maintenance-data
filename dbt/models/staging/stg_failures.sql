select
    safe_cast(machineID as int64)          as machine_id,
    {{ parse_pdm_datetime('`datetime`') }} as failed_at,
    failure                                as component,
    batch_date,
    ingested_at
from {{ source('raw', 'failures') }}
