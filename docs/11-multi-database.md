# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Multiple databases

[Home](../README.md) > [Docs](00-index.md) > Multiple databases

Gander can scan many databases in one run. A **table group** is one database (with its schemas); the pipeline loops over as many as you give it.

## Choose the databases

`gander-discover` has three modes.

| Mode | Scans |
| --- | --- |
| `all` | Every database the token can see |
| `include` | Only databases matching `DATABASES` |
| `exclude` | Everything except databases matching `DATABASES` |

`DATABASES` is a comma separated list of patterns with `*` and `?`, matched case-insensitively. Examples: `sales_*`, `sales,finance_*`.

Always off limits: the Gander database itself, and `system`, `temp`, `md_information_schema`, `sample_data` and `my_db`.

## Preview first

Leave `DRY_RUN=true`, run the flight, and read the log. It lists each database and says whether it would create a group, refresh one, or leave an existing one alone. Then set `DRY_RUN=false`.

## Shares

A database shared with you is attached by URL. Register it in `core.data_sources`, either at setup (`--source name=md:_share/...`) or with SQL:

```sql
INSERT INTO gander.core.data_sources VALUES ('sales_raw', 'md:_share/sales_raw/<share-id>', NULL);
```

## Narrowing inside a database

Edit the table group row:

- `schema_name`: a single schema or a comma separated list.
- `tables_filter`: only these tables (comma separated, exact names).
- `tables_exclude`: leave out tables matching these `LIKE` patterns (`\` escapes `_` and `%`).

```sql
UPDATE gander.core.table_groups
SET tables_exclude = '\_dlt\_%,tmp\_%'
WHERE table_group_id = 'sales_raw';
```

Discovery only refreshes the schema list of groups it created, so your edits to groups you made yourself are safe. Edits to `tables_exclude` on a discovered group are also kept, since discovery refreshes only its schema list.

## Run them all

`gander-run` with `TABLE_GROUP_ID` empty processes every table group. Use `EXCLUDE_TABLE_GROUPS` to leave some out (a sandbox, say) or `ENVIRONMENT` to take only groups with one label.

---
Previous: [Scheduling](10-scheduling.md) | Next: [Customising](12-customising.md)
