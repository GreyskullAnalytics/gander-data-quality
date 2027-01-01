# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> gander-metadata-loader

[Home](../../README.md) > [Docs](../00-index.md) > [Flights](00-index.md) > metadata-loader

Loads TestGen's test and anomaly definitions into the `meta` schema.

## Settings

| Setting | Meaning | Default |
| --- | --- | --- |
| `GANDER_DB` | Database to load into | `gander` |
| `SOURCE_REPO` | Git repository holding the templates | TestGen on GitHub |
| `SOURCE_REF` | Branch, tag or full commit SHA. The blueprint pins a known-good commit | the default branch |

## What it does

1. Shallow-clones the repository.
2. Parses the YAML test types, anomaly types and lookups, and collects every `.sql`, `.yaml` and `.yml` file with its SHA-256.
3. Converts the PostgreSQL to DuckDB, once, and adds the result as `duck_sql` on `meta.source_files`, `default_parm_values_duck` and `selection_criteria_duck` on `meta.test_types`, and `anomaly_criteria_duck` and `detail_expression_duck` on `meta.anomaly_types`.
4. Replaces the `meta` tables and appends a row to `meta.load_log` with the commit it loaded.
5. Fails the run if no test types were loaded.

## Writes

`meta.test_types`, `meta.test_type_templates`, `meta.test_type_lookups`, `meta.test_type_cat_conditions`, `meta.anomaly_types`, `meta.anomaly_type_lookups`, `meta.source_files`, `meta.load_log`.

## Notes

- The hand fixes for statements DuckDB spells differently are `SOURCE_FIXES` and `TYPE_OVERRIDES` in the flight. Add new ones there, then reload.
- Run it once after setup, and again only to take newer templates. A load takes seconds.
- It needs the flight runner to reach GitHub, which MotherDuck flights can.
- The blueprint pins `SOURCE_REF` to a TestGen commit. Move it deliberately: change it, run the translation tests with `TESTGEN_DIR` pointing at that commit, then redeploy and reload.

---
Previous: [Flights](00-index.md) | Next: [discover](02-discover.md)
