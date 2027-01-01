{{ config(alias='schema_change') }}
{# Columns added, dropped or retyped between consecutive complete profiles of a table group. A view over core, so it covers every run already stored.
   dim.column keeps only a column's current type, which is why this cannot come from the facts. #}
with runs as (
    select profile_run_id, table_group_id, started_at,
           lag(profile_run_id) over (partition by table_group_id order by started_at) as previous_run_id,
           started_at = max(started_at) over (partition by table_group_id) as is_latest
    from {{ source('core', 'profile_runs') }}
    where status = 'Complete'
),
cols as (
    select profile_run_id, database_name, schema_name, table_name, column_name, db_data_type
    from {{ source('core', 'profile_results') }}
),
cur as (
    select r.*, c.database_name, c.schema_name, c.table_name, c.column_name, c.db_data_type
    from runs as r join cols as c on c.profile_run_id = r.profile_run_id
    where r.previous_run_id is not null
),
prev as (
    select r.*, c.database_name, c.schema_name, c.table_name, c.column_name, c.db_data_type
    from runs as r join cols as c on c.profile_run_id = r.previous_run_id
),
changes as (
    select table_group_id, started_at, is_latest, database_name, schema_name, table_name, column_name,
           case when p.column_name is null then 'Added' when n.column_name is null then 'Dropped' else 'Type changed' end as change,
           p.db_data_type as old_type, n.db_data_type as new_type
    from cur as n
    full outer join prev as p using (table_group_id, profile_run_id, started_at, previous_run_id, is_latest, database_name, schema_name, table_name, column_name)
    where p.column_name is null or n.column_name is null or p.db_data_type is distinct from n.db_data_type
)
select
    table_group_id as "TableGroupId",
    database_name as "DatabaseName",
    schema_name as "SchemaName",
    table_name as "TableName",
    column_name as "ColumnName",
    change as "Change",
    old_type as "OldType",
    new_type as "NewType",
    started_at as "ProfiledAt",
    is_latest as "IsLatest"
from changes
