select
    safe_cast(machineID as int64)          as machine_id,
    {{ parse_pdm_datetime('`datetime`') }} as errored_at,
    errorID                                as error_type,
    batch_date,
    ingested_at
from {{ source('raw', 'errors') }}
