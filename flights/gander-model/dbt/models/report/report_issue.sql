{{ config(alias='issue') }}
{# fact.issue without the profiling issues the owner has dismissed. A view, so a dismissal (or undoing one) shows at once,
   past runs included. Read issues from here; fact.issue keeps everything that was found. #}
with dismissed as (
    select c."ColumnKey", t."IssueTypeKey"
    from {{ source('core', 'dismissed_issues') }} as d
    join {{ ref('dim_column') }} as c
        on c."DatabaseName" = d.database_name and c."SchemaName" = d.schema_name
       and c."TableName" = d.table_name and c."ColumnName" = d.column_name
    join {{ ref('dim_issue_type') }} as t on t."IssueTypeId" = d.issue_type_id
)
select i.*
from {{ ref('fact_issue') }} as i
where not exists (
    select 1 from dismissed as d
    where i."TestKey" = -2 and d."ColumnKey" = i."ColumnKey" and d."IssueTypeKey" = i."IssueTypeKey")
