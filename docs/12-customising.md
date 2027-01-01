# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Writing tests and table groups

[Home](../README.md) > [Docs](00-index.md) > Customising

## A table group by hand

```sql
INSERT INTO gander.core.table_groups
  (table_group_id, name, database_name, schema_name, tables_exclude, environment)
VALUES ('sales', 'Sales', 'sales_db', 'public,reporting', '\_dlt\_%', 'prod');
```

Register the database in `core.data_sources` if it is a share. Then run `gander-run` with `TABLE_GROUP_ID=sales`.

## Your own suite

```sql
INSERT INTO gander.core.test_suites (suite_id, suite_name, description, table_group_id)
VALUES ('sales_rules', 'Sales rules', 'Hand-written business rules', 'sales');
```

Hand-written suites are run by `gander-run` along with the generated one, since it runs every suite of the chosen groups.

## Your own tests

Insert rows into `core.test_definitions`. The columns each test type uses are listed in `meta.test_types.default_parm_columns`:

```sql
SELECT test_type, test_scope, default_parm_columns, default_parm_prompts
FROM gander.meta.test_types
ORDER BY test_scope, test_type;
```

Examples (column and parameter names as in the `meta` tables):

```sql
-- the table must have at least 1,000 rows (Row Count)
INSERT INTO gander.core.test_definitions
  (id, suite_id, test_type, database_name, schema_name, table_name, threshold_value, severity)
VALUES (uuid()::VARCHAR, 'sales_rules', 'Row_Ct', 'sales_db', 'public', 'orders', '1000', 'Fail');

-- no more than 5 orders may have a negative total (Custom Condition: an expression that is TRUE on failure)
INSERT INTO gander.core.test_definitions
  (id, suite_id, test_type, database_name, schema_name, table_name, threshold_value, custom_query, severity)
VALUES (uuid()::VARCHAR, 'sales_rules', 'Condition_Flag', 'sales_db', 'public', 'orders', '5', 'order_total < 0', 'Fail');
```

Tests you write are never touched by regeneration: only the auto-generated rows of the `_auto` suite are replaced.

## Which test types run

82 of the 90 test types run in Gander. The column tests generated from a profile are the most used on real data. Hand-written types such as `Condition_Flag`, `CUSTOM`, the aggregate comparisons and `Distribution_Shift` run, but check their results on a scratch suite before you rely on them. 8 types are skipped, listed in [Relationship to TestGen](16-testgen.md).

## Locking a test

Set `lock_refresh = 'Y'` on a generated test you have edited to stop regeneration replacing it.

---
Previous: [Multiple databases](11-multi-database.md) | Next: [Security and privacy](13-security.md)
