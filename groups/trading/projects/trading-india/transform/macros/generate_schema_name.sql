{#- Custom schemas are used as-is (`marts`, not `main_marts`), so Python and the
    semantic layer read stable names: marts.fct_feature_store_daily. -#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}{{ target.schema }}{%- else -%}{{ custom_schema_name | trim }}{%- endif -%}
{%- endmacro %}
