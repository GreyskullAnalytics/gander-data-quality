{{ config(alias='column', materialized='incremental', incremental_strategy='delete+insert', on_schema_change='append_new_columns', unique_key='ColumnKey') }}
{# One row per column, with its table, schema and database folded in. Table-level results point at the "(Table)" member of each table. #}
with latest as (
    select *
    from {{ source('core', 'profile_results') }}
    qualify row_number() over (
        partition by database_name, schema_name, table_name, column_name
        order by run_date desc, profile_run_id desc) = 1
),
profiled as (
    select
        database_name, schema_name, table_name, column_name, table_group_id,
        db_data_type as data_type, functional_data_type, functional_table_type,
        coalesce(pii_flag, '') <> '' as is_pii
    from latest
),
tables as (
    select database_name, schema_name, table_name,
           any_value(table_group_id) as table_group_id,
           any_value(functional_table_type) as functional_table_type
    from profiled
    group by all
),
tested as (
    -- a result with no table (Schema_Drift is per schema) points at the "(Schema)" table of its schema
    select distinct database_name, schema_name, coalesce(table_name, '(Schema)') as table_name, coalesce(column_name, '(Table)') as column_name
    from {{ source('core', 'test_results') }}
),
members as (
    select database_name, schema_name, table_name, column_name, table_group_id, data_type,
           functional_data_type, functional_table_type, is_pii
    from profiled
    union all
    select database_name, schema_name, table_name, '(Table)', table_group_id, 'Table',
           'Table', functional_table_type, false
    from tables
    union all
    -- tested but never profiled: keep the result, label the rest Unknown
    select t.database_name, t.schema_name, t.table_name, t.column_name, null, null, null, null, false
    from tested as t
    where not exists (
        select 1 from profiled as p
        where p.database_name = t.database_name and p.schema_name = t.schema_name
          and p.table_name = t.table_name and (p.column_name = t.column_name or t.column_name = '(Table)'))
),
final as (
select
    m.column_name as "ColumnName",
    coalesce(m.data_type, 'Unknown') as "DataType",
    coalesce(m.functional_data_type, 'Unknown') as "FunctionalDataType",
    coalesce(m.is_pii, false) as "IsPii",
    cde.column_name is not null as "IsCriticalDataElement",
    m.table_name as "TableName",
    coalesce(m.functional_table_type, 'Unknown') as "FunctionalTableType",
    m.schema_name as "SchemaName",
    m.database_name as "DatabaseName",
    coalesce(g.environment, 'Unknown') as "Environment",
    coalesce(m.table_group_id, 'Unknown') as "TableGroupId"
from (select distinct * from members) as m
left join {{ source('core', 'table_groups') }} as g on g.table_group_id = m.table_group_id
left join (select distinct database_name, schema_name, table_name, column_name from {{ source('core', 'critical_data_elements') }}) as cde
    on cde.database_name = m.database_name and cde.schema_name = m.schema_name and cde.table_name = m.table_name and cde.column_name = m.column_name
)
select * from ({{ assign_key('"ColumnKey"', 'final', ['"DatabaseName"', '"SchemaName"', '"TableName"', '"ColumnName"']) }})
union all
select -1, 'Unknown', 'Unknown', 'Unknown', false, false, 'Unknown', 'Unknown', 'Unknown', 'Unknown', 'Unknown', 'Unknown'
