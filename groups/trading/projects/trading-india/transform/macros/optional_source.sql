{#- A source that may not exist yet (no strategy has passed the hold-out, so there
    are no signals; no Kite or Live-NSE-BSE snapshot was saved), or that lacks some
    columns (dlt creates a column only once a row carries a value for it, so a field
    that is null in every saved result never reaches the table). Selects the
    declared columns that exist, a typed null for each one that does not, and a
    typed, empty relation when the table itself is missing, so `dbt build` never
    fails on a fresh warehouse and every downstream model keeps its columns. -#}
{% macro optional_source(source_name, table_name, columns) -%}
    {%- set src = source(source_name, table_name) -%}
    {%- set rel = adapter.get_relation(database=src.database, schema=src.schema, identifier=src.identifier) if execute else none -%}
    {%- if rel is not none -%}
        {%- set present = adapter.get_columns_in_relation(rel) | map(attribute='name') | map('lower') | list -%}
        select {% for name, type in columns.items() -%}
            {%- if name | lower in present %}cast({{ name }} as {{ type }}){% else %}cast(null as {{ type }}){% endif %} as {{ name }}{{ "," if not loop.last }}
        {% endfor -%}
        from {{ src }}
    {%- else -%}
        select {% for name, type in columns.items() %}cast(null as {{ type }}) as {{ name }}{{ "," if not loop.last }}{% endfor %}
        where false
    {%- endif -%}
{%- endmacro %}
