-- Every generated-key dimension has a -1 Unknown row, and dim.test also has -2 Not applicable. Returns what is missing.
select 'dim_column' as dim from (select 1) where not exists (select 1 from {{ ref('dim_column') }} where "ColumnKey" = -1)
union all select 'dim_run' where not exists (select 1 from {{ ref('dim_run') }} where "RunKey" = -1)
union all select 'dim_issue_type' where not exists (select 1 from {{ ref('dim_issue_type') }} where "IssueTypeKey" = -1)
union all select 'dim_test' where not exists (select 1 from {{ ref('dim_test') }} where "TestKey" = -1)
union all select 'dim_test not applicable' where not exists (select 1 from {{ ref('dim_test') }} where "TestKey" = -2)
union all select 'dim_result_status' where not exists (select 1 from {{ ref('dim_result_status') }} where "ResultStatusKey" = -1)
