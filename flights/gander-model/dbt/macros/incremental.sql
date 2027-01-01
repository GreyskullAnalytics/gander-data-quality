{# Dimensions keep their surrogate keys between runs, so the facts that point at them stay valid. #}
{# A member found in `cte` by its business columns keeps the key it has in this table; a new member gets the next key. The columns of `cte` follow the key. #}
{% macro assign_key(key, cte, business) -%}
select
    coalesce({% if is_incremental() %}e.{{ key }}, {% endif %}(
        {%- if is_incremental() %}(select greatest(coalesce(max({{ key }}), 0), 0) from {{ this }}){% else %}0{% endif %}
        + row_number() over ({% if is_incremental() %}partition by e.{{ key }} is null {% endif %}order by {% for b in business %}s.{{ b }}{{ ', ' if not loop.last }}{% endfor %}))::int) as {{ key }},
    s.*
from {{ cte }} as s
{% if is_incremental() -%}
left join {{ this }} as e on {% for b in business %}e.{{ b }} = s.{{ b }}{{ ' and ' if not loop.last }}{% endfor %}
{%- endif %}
{%- endmacro %}

{# A fact's key continues from the highest key already stored. #}
{% macro next_key(key) -%}
{% if is_incremental() %}(select coalesce(max({{ key }}), 0) from {{ this }}) + {% endif %}
{%- endmacro %}

{# Facts are added one run at a time and a stored run is never touched, so only runs not yet in the fact are read. #}
{% macro only_new_runs(run_key) -%}
{% if is_incremental() %}and {{ run_key }} not in (select "RunKey" from {{ this }}){% endif %}
{%- endmacro %}
