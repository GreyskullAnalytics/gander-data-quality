{{ config(alias='column_profile', materialized='incremental', incremental_strategy='delete+insert', on_schema_change='append_new_columns', unique_key='ColumnProfileKey') }}
{# Column x profiling run. The record count is the denominator of every score. Min, max and frequent values are masked for PII columns. #}
with cols as (
    select
        p.profile_run_id, p.database_name, p.schema_name, p.table_name, p.column_name, p.run_date,
        p.record_ct, p.value_ct, p.null_value_ct, p.distinct_value_ct, p.avg_length,
        coalesce(p.pii_flag, '') <> '' as is_pii,
        coalesce(p.min_value::varchar, p.min_text) as min_v,
        coalesce(p.max_value::varchar, p.max_text) as max_v,
        left(p.frequent_values::varchar, 300) as freq_v
    from {{ source('core', 'profile_results') }} as p
),
tables as (
    -- one table-level row per table and run, on the "(Table)" member
    select profile_run_id, database_name, schema_name, table_name, '(Table)' as column_name,
           max(run_date) as run_date, max(record_ct) as record_ct,
           null::bigint as value_ct, null::bigint as null_value_ct, null::bigint as distinct_value_ct,
           null::double as avg_length, false as is_pii,
           null::varchar as min_v, null::varchar as max_v, null::varchar as freq_v
    from cols
    group by all
),
unioned as (select * from cols union all select * from tables)
select
    {{ next_key('"ColumnProfileKey"') }}row_number() over (order by r."RunKey", c."ColumnKey")::bigint as "ColumnProfileKey",
    c."ColumnKey",
    r."RunKey",
    cast(coalesce(u.run_date, r."StartedAt") as date) as "ProfiledDate",
    date_trunc('minute', coalesce(u.run_date, r."StartedAt"))::time as "ProfiledTime",
    u.record_ct as "RecordCount",
    u.value_ct as "ValueCount",
    u.null_value_ct as "NullValueCount",
    u.distinct_value_ct as "DistinctValueCount",
    u.avg_length as "AvgLength",
    case when not u.is_pii then u.min_v end as "MinValue",
    case when not u.is_pii then u.max_v end as "MaxValue",
    case when not u.is_pii then u.freq_v end as "FrequentValues"
from unioned as u
join {{ ref('dim_run') }} as r on r."RunId" = u.profile_run_id and r."RunType" = 'Profiling'
join {{ ref('dim_column') }} as c
    on c."DatabaseName" = u.database_name and c."SchemaName" = u.schema_name
   and c."TableName" = u.table_name and c."ColumnName" = u.column_name
where true {{ only_new_runs('r."RunKey"') }}
