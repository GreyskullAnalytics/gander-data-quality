{{ config(alias='dismissed_issue') }}
with names as (
    select id, anomaly_type
    from {{ source('meta', 'anomaly_types') }}
    qualify row_number() over (partition by id order by anomaly_type) = 1
)
select
    d.database_name as "DatabaseName",
    d.schema_name as "SchemaName",
    d.table_name as "TableName",
    d.column_name as "ColumnName",
    d.issue_type_id as "IssueTypeId",
    coalesce(n.anomaly_type, d.issue_type_id) as "IssueTypeName",
    d.reason as "Reason",
    d.dismissed_at as "DismissedAt"
from {{ source('core', 'dismissed_issues') }} as d
left join names as n on n.id = d.issue_type_id
