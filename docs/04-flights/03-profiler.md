# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> gander-profiler

[Home](../../README.md) > [Docs](../00-index.md) > [Flights](00-index.md) > profiler

Measures every column of every table in the table groups.

## Settings

| Setting | Meaning | Default |
| --- | --- | --- |
| `TABLE_GROUP_ID` | Table groups to profile, comma separated. Required | none |
| `GANDER_DB` | The Gander database | `gander` |

## Table group fields it reads

| Field | Meaning |
| --- | --- |
| `database_name` | Database to attach |
| `schema_name` | One schema, or a comma separated list |
| `tables_filter` | Optional comma separated list of exact table names to include |
| `tables_exclude` | Optional comma separated list of `LIKE` patterns to leave out (`\` escapes `_` and `%`) |

## What it does

For each table group: attach the database (via `core.data_sources` when registered), list the columns of the chosen schemas, then run TestGen's column profiling and frequency analysis translated to DuckDB, one table at a time. It records the run and its counts.

The profile includes counts (rows, values, nulls, distinct), lengths, pattern counts, date spreads, numeric statistics and percentiles, the top frequent values and top patterns.

## Writes

`core.profile_runs`, `core.profile_results` (one row per column per run), `core.profile_frequent_values`.

## Notes

- A column that fails to profile gets a row with `profiling_error` set, and the run ends `Complete with errors`; other columns carry on.
- The profile stores real values (frequent values, minimum and maximum text). See [Security and privacy](../13-security.md).
- Inserts name their columns, so columns added later by other flights never break it.

---
Previous: [discover](02-discover.md) | Next: [anomaly](04-anomaly.md)
