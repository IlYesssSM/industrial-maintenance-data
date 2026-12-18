-- Couche marts = CORRECTION.
-- 1. doublons supprimés (on garde la dernière ingestion)
-- 2. machines inconnues écartées
-- 3. valeurs hors plage mises à NULL, avec des indicateurs pour les compter dans Power BI
{% set r = var('sensor_ranges') %}

with telemetry as (
    select *
    from {{ ref('stg_telemetry') }}
    where machine_id is not null
      and measured_at is not null
    qualify row_number() over (
        partition by machine_id, measured_at
        order by ingested_at desc
    ) = 1
),

known_machines as (
    select t.*
    from telemetry as t
    inner join {{ ref('dim_machine') }} as m using (machine_id)
)

select
    {{ dbt_utils.generate_surrogate_key(['machine_id', 'measured_at']) }} as telemetry_id,
    machine_id,
    measured_at,
    cast(format_date('%Y%m%d', date(measured_at)) as int64) as date_key,

    {% for sensor in ['voltage', 'rotation', 'pressure', 'vibration'] %}
    case when {{ sensor }} between {{ r[sensor][0] }} and {{ r[sensor][1] }}
         then {{ sensor }} end as {{ sensor }},
    {% endfor %}

    (voltage is null or rotation is null or pressure is null or vibration is null)
        as has_missing_sensor,
    (
        {% for sensor in ['voltage', 'rotation', 'pressure', 'vibration'] %}
        coalesce({{ sensor }} not between {{ r[sensor][0] }} and {{ r[sensor][1] }}, false)
        {% if not loop.last %} or {% endif %}
        {% endfor %}
    ) as has_outlier,

    batch_date,
    ingested_at
from known_machines
