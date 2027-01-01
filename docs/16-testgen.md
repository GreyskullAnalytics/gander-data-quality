# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Relationship to TestGen

[Home](../README.md) > [Docs](00-index.md) > TestGen

Gander is **not a fork** of [DataKitchen TestGen](https://github.com/DataKitchen/dataops-testgen). It is a reimagining for MotherDuck that reuses TestGen's definitions.

## What is reused

- The 90 test type definitions and their SQL templates.
- The 32 anomaly type definitions and their screens.
- The scoring formulas and risk factors.
- The profiling, classification and generation SQL, translated from PostgreSQL to DuckDB once, when the loader runs.

None of this is copied into the Gander repository. The loader reads it from TestGen into `meta`, converting the SQL to DuckDB as it goes.

## What is new

- The engines: the profiler, anomaly screens, generator, runner, scorer, discovery and orchestrator, written for MotherDuck.
- The storage model and score history.
- A dimensional reporting model (`dim`, `fact`, `report`) built by dbt, and a Dive on top of it.
- A terminal setup script (`setup/gander.py`) that deploys everything to MotherDuck from `gander.yml`.

## What is different

TestGen has a web UI, users, projects and its own scheduler. Gander has none of these. Its interface is the Dive and SQL; its scheduler is MotherDuck's.

## Where Gander stands against TestGen

Of the 90 test types, 82 run in Gander. The other 8 are skipped, with the reason in the result message:

- **Need value hashes from profiling** (7), see [the hash tests](#the-hash-tests-not-supported-on-purpose): `Match_Hash_Date`, `Match_Hash_Num`, `Match_Hash_Text`, `Match_Keyed_Hash_Date`, `Match_Keyed_Hash_Num`, `Match_Keyed_Hash_Text`, `Match_Epoch_Sum`.
- **Need an ODCS data contract** (1): `Schema_Conformance`, which Gander does not store.

## The hash tests: not supported, on purpose

The seven `Match_*_Hash` and `Match_Epoch_Sum` types compare a hash of a column's values with a hash recorded at profiling time, to show that a copied table still holds exactly the same values. TestGen generates them only in its "Table Comparison" generation set, which compares two table groups side by side. Gander generates the Standard set and has no table comparison, so nothing would ever create these tests, and computing a per-value hash for every column on every profile would add cost for no use. They are skipped with the reason in the result message. If you write one by hand you will see why it was skipped. To check that a copy matches its source, write a query test that compares counts and sums of the two tables.

## Schema_Conformance: not supported, on purpose

`Schema_Conformance` checks a table's columns against an ODCS (Open Data Contract Standard) data contract, an agreed description of what the table must contain. TestGen keeps those contracts in its application database. Gander has no application database and no contract store, so there is nothing for the test to compare with, and it is always skipped with the reason in its result message. To catch the same problem a different way, use `Schema_Drift` (columns that appeared, vanished or changed type between profiles) and the column tests that profiling generates, which check the columns that exist today. It may return if a contract format is ever added to Gander.

## The monitors

Four types that TestGen runs from its own application schema do run in Gander, in their own way. The testgen flight generates three of them for you (switch that off with `MONITORS=false`):

- `Schema_Drift`, one per schema. It compares the last two profiles of the table group in `core.profile_results` and fails when columns were added, dropped or changed type.
- `Volume_Trend`, one per table. It compares the row count with its recent history: it warns when the count leaves the average of the last 14 results by more than three standard deviations or 10%, whichever is wider. It is skipped as "Learning" until there is a first result.
- `Freshness_Trend`, one per table. It fingerprints the table (row count plus the latest value of its best date column) and warns when the fingerprint has not changed for `FRESHNESS_MAX_AGE_HOURS` (72 by default). It has no weekday or hour exclusions.
- `Metric_Trend` is not generated, because it needs a measure you choose. Add a definition with a `custom_query` (a single aggregate such as `SUM(amount)`) and a `history_calculation`.

You can set your own bounds on any trend test. A `history_calculation` is Value, Minimum, Maximum, Sum, Average or an `EXPR:[...]` expression using `{VALUE}`, `{MINIMUM}`, `{MAXIMUM}`, `{SUM}`, `{AVERAGE}` and `{STANDARD_DEVIATION}`, with an optional `history_calculation_upper` and a `history_lookback`. Static `lower_tolerance` and `upper_tolerance` work as well.

### What `PREDICT` does in TestGen, and why Gander does not have it

In TestGen a monitor can be set to `PREDICT`. Instead of fixed or historical bounds, it fits a time-series forecasting model (SARIMAX) to the monitor's past results, forecasts the next few points, and sets the lower and upper tolerance from the forecast at a chosen sensitivity. That lets a volume monitor expect a growing table to keep growing, or a freshness monitor learn a weekly rhythm and skip weekends and holidays. Gander's default bounds are simpler: a band around the recent average, which is steady on stable tables and less accurate on strongly trending or seasonal ones. Adding `PREDICT` would mean a forecasting library in the flight and enough history to fit it, so it is not planned for now.

| Area | TestGen | Gander |
|---|---|---|
| Profiling | Yes, with optional sampling | Yes, unsampled |
| Anomaly screens | 32 types | 32 types, all translated to DuckDB |
| Test generation | Yes | Yes, history-aware, as TestGen |
| Test execution (column, table, query, metadata) | Yes | Yes: 82 of 90 test types (8 unsupported, see above) |
| Scoring and history | Yes | Yes, derived in `report.column_score` |
| Dashboard | Web UI | One Dive |
| Multiple sources | Many database flavours | MotherDuck databases and shares only |
| Users and projects | Yes | No |
| Notifications | Yes | [Slack and Teams](20-alerts.md); no email |
| Test suite editing | In the UI | SQL against `core.test_definitions` |
| Critical data elements | A flag on a column, used to filter scorecards | A list in `core.critical_data_elements`, and a toggle in the Dive that scores only those columns |
| PII sample values | Not compared | Removed from flagged columns by default |

## Licence and attribution

TestGen is licensed under the Apache License 2.0. This repository includes its licence text as `LICENSE-TESTGEN` and a `NOTICE`. Files derived from TestGen say so, and say they were modified. Gander is not affiliated with or endorsed by DataKitchen, and the product does not use the TestGen or DataKitchen names. Gander itself is also licensed under the Apache License 2.0 (`LICENSE`), copyright Greyskull Analytics, so the whole repository is under one set of terms.

---
Previous: [Troubleshooting](15-troubleshooting.md) | Next: [The name](17-name.md)
