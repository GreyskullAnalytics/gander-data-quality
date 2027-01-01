{{ config(alias='test_result', materialized='incremental', incremental_strategy='delete+insert', on_schema_change='append_new_columns', unique_key='TestResultKey') }}
{# One row per test per test run, passed or not. The quality and impact dimension come from the issue type. #}
select
    {{ next_key('"TestResultKey"') }}row_number() over (order by r."RunKey", c."ColumnKey", coalesce(t."TestKey", -1), res.test_definition_id)::bigint as "TestResultKey",
    c."ColumnKey",
    r."RunKey",
    coalesce(t."TestKey", -1) as "TestKey",
    coalesce(it."IssueTypeKey", -1) as "IssueTypeKey",
    coalesce(s."ResultStatusKey", -1) as "ResultStatusKey",
    cast(coalesce(res.tested_at, r."StartedAt") as date) as "TestedDate",
    date_trunc('minute', coalesce(res.tested_at, r."StartedAt"))::time as "TestedTime",
    try_cast(res.result_measure as double) as "ResultMeasure",
    res.result_message as "ResultMessage",
    res.measure_sql as "MeasureSql"
from {{ source('core', 'test_results') }} as res
join {{ ref('dim_run') }} as r on r."RunId" = res.run_id and r."RunType" = 'Testing'
join {{ ref('dim_column') }} as c
    on c."DatabaseName" = res.database_name and c."SchemaName" = res.schema_name
   and c."TableName" = coalesce(res.table_name, '(Schema)') and c."ColumnName" = coalesce(res.column_name, '(Table)')
left join {{ ref('dim_test') }} as t on t."TestDefinitionId" = res.test_definition_id
left join {{ ref('dim_issue_type') }} as it on it."IssueTypeId" = res.test_type
left join {{ ref('dim_result_status') }} as s on s."ResultStatusName" = res.result_status
where true {{ only_new_runs('r."RunKey"') }}
