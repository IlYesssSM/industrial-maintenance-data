-- Une ligne = un composant tombé en panne sur une machine à un instant donné
-- (plusieurs composants peuvent lâcher en même temps).
with failures as (
    select *
    from {{ ref('stg_failures') }}
    where machine_id is not null
      and failed_at is not null
    qualify row_number() over (
        partition by machine_id, failed_at, component
        order by ingested_at desc
    ) = 1
)

select
    {{ dbt_utils.generate_surrogate_key(['f.machine_id', 'f.failed_at', 'f.component']) }} as failure_id,
    f.machine_id,
    f.failed_at,
    cast(format_date('%Y%m%d', date(f.failed_at)) as int64) as date_key,
    f.component,
    f.batch_date
from failures as f
inner join {{ ref('dim_machine') }} as m using (machine_id)
