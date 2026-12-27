{#- Rolling-window helpers for the feature SQL. Every window is per instrument,
    ordered by session, and includes the current row and nothing after it: a
    feature at session t uses data up to the close of t only. A value is NULL
    until the window is full, so a feature never silently averages fewer days. -#}
{% macro win(n, part='instrument_id') -%}
    over (partition by {{ part }} order by trade_date rows between {{ n - 1 }} preceding and current row)
{%- endmacro %}

{% macro full(expr, n, part='instrument_id') -%}
    case when count(*) {{ win(n, part) }} = {{ n }} then {{ expr }} {{ win(n, part) }} end
{%- endmacro %}
