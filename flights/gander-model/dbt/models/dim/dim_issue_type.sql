{{ config(alias='issue_type', materialized='incremental', incremental_strategy='delete+insert', on_schema_change='append_new_columns', unique_key='IssueTypeKey') }}
{# Anomaly types (profiling) and test types (testing). The quality and impact dimension live here and nowhere else. #}
with types as (
    select id as type_id, anomaly_type as type_name, anomaly_description as description,
           issue_likelihood as likelihood, dq_dimension, impact_dimension, suggested_action
    from {{ source('meta', 'anomaly_types') }}
    union all
    select test_type, coalesce(test_name_short, test_type), test_description,
           'Not applicable', dq_dimension, impact_dimension, null
    from {{ source('meta', 'test_types') }}
    qualify row_number() over (partition by test_type order by id) = 1
),
final as (
select
    type_id as "IssueTypeId",
    coalesce(type_name, type_id) as "IssueTypeName",
    coalesce(description, 'Unknown') as "Description",
    coalesce(likelihood, 'Unknown') as "IssueLikelihood",
    coalesce(dq_dimension, 'Unknown') as "QualityDimensionName",
    coalesce(impact_dimension, 'Unknown') as "ImpactDimensionName",
    suggested_action as "SuggestedAction"
from types
)
select * from ({{ assign_key('"IssueTypeKey"', 'final', ['"IssueTypeId"']) }})
union all
select -1, 'Unknown', 'Unknown', 'Unknown', 'Unknown', 'Unknown', 'Unknown', null
