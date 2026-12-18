-- Table calendrier construite dans l'entrepôt (plutôt que CALENDARAUTO() dans Power BI) :
-- une seule définition, réutilisable par tous les rapports.
with days as (
    select date_day
    from unnest(
        generate_date_array(date('{{ var("date_start") }}'), date('{{ var("date_end") }}'))
    ) as date_day
),

enriched as (
    select
        date_day,
        extract(year from date_day)                       as year,
        extract(month from date_day)                      as month_number,
        extract(isoweek from date_day)                    as iso_week,
        mod(extract(dayofweek from date_day) + 5, 7) + 1  as weekday_number  -- lundi = 1
    from days
)

select
    cast(format_date('%Y%m%d', date_day) as int64) as date_key,
    date_day,
    year,
    month_number,
    case month_number
        when 1 then 'Janvier'   when 2 then 'Février'   when 3 then 'Mars'
        when 4 then 'Avril'     when 5 then 'Mai'       when 6 then 'Juin'
        when 7 then 'Juillet'   when 8 then 'Août'      when 9 then 'Septembre'
        when 10 then 'Octobre'  when 11 then 'Novembre' when 12 then 'Décembre'
    end as month_name,
    format_date('%Y-%m', date_day) as year_month,
    iso_week,
    weekday_number,
    case weekday_number
        when 1 then 'Lundi'    when 2 then 'Mardi'  when 3 then 'Mercredi'
        when 4 then 'Jeudi'    when 5 then 'Vendredi'
        when 6 then 'Samedi'   when 7 then 'Dimanche'
    end as weekday_name,
    weekday_number >= 6 as is_weekend
from enriched
