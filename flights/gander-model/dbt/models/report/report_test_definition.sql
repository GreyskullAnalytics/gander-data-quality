{{ config(alias='test_definition') }}
{# The tests as they stand now: which are on, locked against regeneration or written by hand. A view, so a test deleted
   from core disappears here, which dim.test (kept for old results) cannot do. Baseline values are left out: they can hold source data. #}
with names as (
    select test_type, coalesce(test_name_short, test_type) as test_name
    from {{ source('meta', 'test_types') }}
    qualify row_number() over (partition by test_type order by id) = 1
)
select
    d.id as "TestDefinitionId",
    coalesce(d.table_group_id, s.table_group_id) as "TableGroupId",
    d.database_name as "DatabaseName",
    d.schema_name as "SchemaName",
    coalesce(d.table_name, '(Schema)') as "TableName",
    coalesce(d.column_name, '(Table)') as "ColumnName",
    d.test_type as "TestType",
    coalesce(n.test_name, d.test_type) as "TestName",
    coalesce(s.suite_name, d.suite_id) as "SuiteName",
    d.severity as "Severity",
    d.threshold_value as "ThresholdValue",
    coalesce(d.test_active, true) as "IsActive",
    coalesce(d.lock_refresh, 'N') = 'Y' as "IsLocked",
    d.last_auto_gen_date is null as "IsHandWritten"
from {{ source('core', 'test_definitions') }} as d
left join {{ source('core', 'test_suites') }} as s on s.suite_id = d.suite_id
left join names as n on n.test_type = d.test_type
