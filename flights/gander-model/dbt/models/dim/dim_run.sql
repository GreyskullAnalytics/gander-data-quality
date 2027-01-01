{{ config(alias='run', materialized='incremental', incremental_strategy='delete+insert', on_schema_change='append_new_columns', unique_key='RunKey') }}
with runs as (
    select profile_run_id as run_id, 'Profiling' as run_type, table_group_id as scope_id, started_at, ended_at, status
    from {{ source('core', 'profile_runs') }}
    union all
    select run_id, 'Testing', suite_id, started_at, ended_at, status
    from {{ source('core', 'test_runs') }}
),
final as (
select
    run_id as "RunId",
    run_type as "RunType",
    started_at as "StartedAt",
    ended_at as "EndedAt",
    coalesce(status, 'Unknown') as "Status",
    -- newest run of each type per table group (profiling) or per suite (testing)
    row_number() over (partition by run_type, scope_id order by started_at desc, run_id desc) = 1 as "IsLatest"
from runs
)
select * from ({{ assign_key('"RunKey"', 'final', ['"RunType"', '"RunId"']) }})
union all
select -1, 'Unknown', 'Unknown', null, null, 'Unknown', false
