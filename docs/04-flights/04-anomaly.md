# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> gander-anomaly

[Home](../../README.md) > [Docs](../00-index.md) > [Flights](00-index.md) > anomaly

Classifies columns and screens the latest profile for hygiene anomalies.

## Settings

| Setting | Meaning | Default |
| --- | --- | --- |
| `TABLE_GROUP_ID` | Table groups, comma separated. Required | none |
| `GANDER_DB` | The Gander database | `gander` |
| `PROFILE_RUN_ID` | A specific profile run instead of the latest | latest |
| `PROFILE_ID_COLUMN_MASK` | Name pattern of identifier columns | `%_id` |
| `PROFILE_SK_COLUMN_MASK` | Name pattern of surrogate keys | `%_sk` |
| `PII_SCRUB` | Remove sample values of PII-flagged columns after screening (`false` keeps them) | `true` |

## What it does

1. Defines the DuckDB macros that stand in for TestGen's stored functions.
2. **Classifies** each column: functional data type and table type, a PII flag, and a suggested datatype and size.
3. **Screens** the profile with the 32 anomaly types, each a SQL query, and stores a row per finding.

A screen that errors is logged and counted, and the others carry on. The flight exits non-zero if any screen errored.

## Writes

`core.profile_anomaly_results`, and the classification columns on `core.profile_results` (`functional_data_type`, `functional_table_type`, `datatype_suggestion`, `pii_flag`).

## Notes

- The PII flag marks columns that look like they hold personal data (for example names) so you can decide what to do about them. It does not remove any data. See [Security and privacy](../13-security.md).
- Table-type screens and cross-table screens identify tables by name within the table group, so two schemas with a table of the same name can be conflated in those findings.

---
Previous: [profiler](03-profiler.md) | Next: [testgen](05-testgen.md)
