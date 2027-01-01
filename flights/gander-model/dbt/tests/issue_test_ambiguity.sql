{{ config(severity='warn') }}
-- Two failed definitions in one suite, with the same type and column, in one run: fact.issue can name only one of them.
select r.run_id, d.suite_id, r.test_type, r.schema_name, r.table_name, coalesce(r.column_name, '(Table)') as column_name, count(*) as n
from {{ source('core', 'test_results') }} as r
join {{ source('core', 'test_definitions') }} as d on d.id = r.test_definition_id
where r.result_code = 0 and r.result_status <> 'Log'
group by all
having count(*) > 1
