{{ config(alias='test', materialized='incremental', incremental_strategy='delete+insert', on_schema_change='append_new_columns', unique_key='TestKey') }}
with final as (
select
    d.id as "TestDefinitionId",
    d.test_type as "TestType",
    coalesce(s.suite_name, 'Unknown') as "SuiteName",
    coalesce(d.severity, 'Unknown') as "Severity",
    coalesce(d.threshold_value, 'Unknown') as "ThresholdValue"
from {{ source('core', 'test_definitions') }} as d
left join {{ source('core', 'test_suites') }} as s on s.suite_id = d.suite_id
)
select * from ({{ assign_key('"TestKey"', 'final', ['"TestDefinitionId"']) }})
union all
select -1, 'Unknown', 'Unknown', 'Unknown', 'Unknown', 'Unknown'
union all
-- profiling issues have no test
select -2, 'Not applicable', 'Not applicable', 'Not applicable', 'Not applicable', 'Not applicable'
