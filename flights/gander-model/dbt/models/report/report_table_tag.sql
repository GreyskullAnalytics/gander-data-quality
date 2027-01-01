{{ config(alias='table_tag') }}
select
    database_name as "DatabaseName",
    schema_name as "SchemaName",
    table_name as "TableName",
    nullif(trim(business_domain), '') as "BusinessDomain",
    nullif(trim(owner), '') as "Owner"
from {{ source('core', 'table_tags') }}
