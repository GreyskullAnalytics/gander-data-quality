# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> gander-discover

[Home](../../README.md) > [Docs](../00-index.md) > [Flights](00-index.md) > discover

Chooses the databases to scan and creates a table group for each. Full guide: [Multiple databases](../11-multi-database.md).

## Settings

| Setting | Meaning | Default |
| --- | --- | --- |
| `DISCOVER_MODE` | `all`, `include` or `exclude` | `include` |
| `DATABASES` | Comma separated patterns with `*` and `?` | empty |
| `SCHEMAS_EXCLUDE` | Schemas never scanned | `information_schema,pg_catalog` |
| `TABLES_EXCLUDE` | Table-name patterns (SQL `LIKE`) left out of new groups | `\_dlt\_%` |
| `ENVIRONMENT` | Label stored on new groups | `prod` |
| `DRY_RUN` | Print the plan only | `false` |
| `GANDER_DB` | The Gander database | `gander` |

## Behaviour

- Never scans the Gander database or MotherDuck's `system`, `temp`, `md_information_schema`, `sample_data` and `my_db`.
- Attaches each chosen database read-only, using the URL in `core.data_sources` if registered, else `md:<name>`.
- One table group per database, id taken from the database name, schemas set to every non-excluded schema that has tables.
- A database that already has a table group you made is left alone. A group discovery made is refreshed (its schema list).
- A database it cannot attach, or one with no tables, is reported and skipped.
- Fails if nothing at all was selected.
- Prints `TABLE_GROUP_IDS=...` at the end.

## Writes

`core.table_groups` (and adds its `discovered` column if missing, even on a dry run).

---
Previous: [metadata-loader](01-metadata-loader.md) | Next: [profiler](03-profiler.md)
