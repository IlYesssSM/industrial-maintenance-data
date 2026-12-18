-- Chaque machine doit envoyer 24 mesures par jour.
-- Renvoie les couples (machine, jour) incomplets -> détecte les trous de télémétrie.
-- Le 1er jour est exclu (la télémétrie démarre à 6h).
{{ config(severity='warn') }}

with hourly as (
    select
        machine_id,
        date(measured_at)           as measured_date,
        count(distinct measured_at) as nb_hours
    from {{ ref('stg_telemetry') }}
    where measured_at is not null
      and date(measured_at) > date('{{ var("date_start") }}')
    group by 1, 2
)

select *
from hourly
where nb_hours < 24
