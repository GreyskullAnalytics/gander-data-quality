{{ config(alias='column_score') }}
{# Scores are derived, never stored. A column's good-data share in a quality dimension is the product of (1 - Prevalence)
   over its issues, or 1 with none. "All" is the same product over every issue. Sum counts, never average percentages.
   A profiling run scores the columns it profiled. A test run scores the columns it tested, using each column's latest profile record count. #}
with latest_profile as (
    select cp."ColumnKey", cp."RecordCount"
    from {{ ref('fact_column_profile') }} as cp
    join {{ ref('dim_run') }} as r on r."RunKey" = cp."RunKey"
    qualify row_number() over (partition by cp."ColumnKey" order by r."StartedAt" desc, r."RunKey" desc) = 1
),
base as (
    -- profiling scores real columns only; the "(Table)" rows exist as denominators for table-level tests
    select cp."RunKey", cp."ColumnKey", cp."RecordCount"
    from {{ ref('fact_column_profile') }} as cp
    join {{ ref('dim_column') }} as dc on dc."ColumnKey" = cp."ColumnKey" and dc."ColumnName" <> '(Table)'
    union all
    select tr."RunKey", tr."ColumnKey", lp."RecordCount"
    from (select distinct "RunKey", "ColumnKey" from {{ ref('fact_test_result') }} where "ResultStatusKey" <> 6) as tr
    join latest_profile as lp on lp."ColumnKey" = tr."ColumnKey"
),
dims as (
    select distinct "QualityDimensionName" from {{ ref('dim_issue_type') }} where "IssueTypeKey" > 0
    union all select 'All'
),
issues as (
    select i."RunKey", i."ColumnKey", it."QualityDimensionName", i."Prevalence"
    from {{ ref('report_issue') }} as i
    join {{ ref('dim_issue_type') }} as it on it."IssueTypeKey" = i."IssueTypeKey"
),
good as (
    select "RunKey", "ColumnKey", "QualityDimensionName", product(1 - "Prevalence") as "GoodShare", count(*) as "IssueCount"
    from issues group by all
    union all
    select "RunKey", "ColumnKey", 'All', product(1 - "Prevalence"), count(*)
    from issues group by all
)
select
    r."RunType",
    b."RunKey",
    b."ColumnKey",
    d."QualityDimensionName",
    b."RecordCount",
    coalesce(g."GoodShare", 1.0) as "GoodShare",
    b."RecordCount" * (1 - coalesce(g."GoodShare", 1.0)) as "AffectedRecordCount",
    coalesce(g."IssueCount", 0)::int as "IssueCount"
from base as b
join {{ ref('dim_run') }} as r on r."RunKey" = b."RunKey"
cross join dims as d
left join good as g
    on g."RunKey" = b."RunKey" and g."ColumnKey" = b."ColumnKey" and g."QualityDimensionName" = d."QualityDimensionName"
