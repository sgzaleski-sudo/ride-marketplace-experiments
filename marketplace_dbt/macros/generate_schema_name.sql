{# By default dbt names schemas "<profile schema>_<folder schema>", e.g. "analystics_staging".
   This makes it use just "staging". -#}

{% macro generate_schema_name(custom_schema_name, node) -%}
   {%- if custom_schema_name is none -%}
       {{ target.schema }}
   {%- else -%}
       {{ custom_schema_name | trim }}
   {%- endif -%}
{%- endmacro -%}
