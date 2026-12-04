{% macro activation_timestamp(expression) %}
    {% if target.type == 'snowflake' %}
        cast({{ expression }} as timestamp_ntz)
    {% else %}
        cast({{ expression }} as timestamp)
    {% endif %}
{% endmacro %}

{% macro activation_window(column, days) %}
    {% if target.type == 'snowflake' %}
        dateadd(day, {{ days }}, {{ column }})
    {% else %}
        {{ column }} + interval {{ days }} day
    {% endif %}
{% endmacro %}
