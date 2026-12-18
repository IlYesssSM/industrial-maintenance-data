{#
    Convertit une date texte en DATETIME en acceptant les deux formats
    rencontrés dans ce dataset (ISO et format US de la version Azure d'origine).
    Renvoie NULL si la valeur est illisible : le test not_null le signalera.
#}
{% macro parse_pdm_datetime(column) %}
    coalesce(
        safe.parse_datetime('%Y-%m-%d %H:%M:%S', {{ column }}),
        safe.parse_datetime('%m/%d/%Y %I:%M:%S %p', {{ column }})
    )
{% endmacro %}
