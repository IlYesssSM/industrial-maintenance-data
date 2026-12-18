-- Typage des mesures capteurs. Aucune correction ici :
-- les défauts restent visibles pour que les tests (severity: warn) les détectent.
select
    safe_cast(machineID as int64)          as machine_id,
    {{ parse_pdm_datetime('`datetime`') }} as measured_at,
    safe_cast(volt as float64)             as voltage,
    safe_cast(rotate as float64)           as rotation,
    safe_cast(pressure as float64)         as pressure,
    safe_cast(vibration as float64)        as vibration,
    batch_date,
    ingested_at
from {{ source('raw', 'telemetry') }}
