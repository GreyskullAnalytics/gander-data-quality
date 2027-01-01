{{ config(alias='issue', materialized='incremental', incremental_strategy='delete+insert', on_schema_change='append_new_columns', unique_key='IssueKey') }}
{# One row per issue per run. Prevalence is the base measure: affected records are RecordCount x Prevalence.
   The prevalence table repeats an issue in every scoring pass that reads its run, so keep the newest copy. #}
with prevalence as (
    select p.*, g.database_name
    from {{ source('core', 'dq_issue_prevalence') }} as p
    left join {{ source('core', 'table_groups') }} as g on g.table_group_id = p.table_group_id
    qualify row_number() over (
        partition by p.source, p.run_id, p.suite_id, p.schema_name, p.table_name, p.column_name, p.issue_key
        order by p.scored_at desc, p.score_run_id desc) = 1
),
failed_tests as (
    -- shortcut: if two failed definitions share a suite, type and column in one run, any_value picks one; the ambiguity test warns
    select r.run_id, d.suite_id, r.test_type, r.schema_name, r.table_name,
           coalesce(r.column_name, '(Table)') as column_name, any_value(r.test_definition_id) as definition_id
    from {{ source('core', 'test_results') }} as r
    join {{ source('core', 'test_definitions') }} as d on d.id = r.test_definition_id
    where r.result_code = 0 and r.result_status <> 'Log'
    group by all
),
details as (
    select profile_run_id, anomaly_id, schema_name, table_name, column_name, min(detail) as detail
    from {{ source('core', 'profile_anomaly_results') }}
    group by all
)
select
    {{ next_key('"IssueKey"') }}row_number() over (order by "RunKey", "ColumnKey", "IssueTypeKey", "TestKey")::bigint as "IssueKey",
    "ColumnKey", "RunKey", "IssueTypeKey", "TestKey", "FlaggedDate", "FlaggedTime", "RecordCount", "Prevalence", "Detail"
from (
    select
        c."ColumnKey",
        r."RunKey",
        it."IssueTypeKey",
        case when p.source = 'profiling' then -2 else coalesce(td."TestKey", -1) end as "TestKey",
        cast(coalesce(r."StartedAt", p.scored_at) as date) as "FlaggedDate",
        date_trunc('minute', coalesce(r."StartedAt", p.scored_at))::time as "FlaggedTime",
        p.record_ct as "RecordCount",
        p.prevalence as "Prevalence",
        d.detail as "Detail"
    from prevalence as p
    join {{ ref('dim_run') }} as r
        on r."RunId" = p.run_id and r."RunType" = case p.source when 'profiling' then 'Profiling' else 'Testing' end
    join {{ ref('dim_column') }} as c
        on c."DatabaseName" = p.database_name and c."SchemaName" = p.schema_name
       and c."TableName" = p.table_name and c."ColumnName" = p.column_name
    join {{ ref('dim_issue_type') }} as it on it."IssueTypeId" = p.issue_key
    left join failed_tests as f
        on p.source = 'testing' and f.run_id = p.run_id and f.suite_id = p.suite_id and f.test_type = p.issue_key
       and f.schema_name = p.schema_name and f.table_name = p.table_name and f.column_name = p.column_name
    left join {{ ref('dim_test') }} as td on td."TestDefinitionId" = f.definition_id
    left join details as d
        on p.source = 'profiling' and d.profile_run_id = p.run_id and d.anomaly_id = p.issue_key
       and d.schema_name = p.schema_name and d.table_name = p.table_name and d.column_name = p.column_name
    where true {{ only_new_runs('r."RunKey"') }}
) as x
