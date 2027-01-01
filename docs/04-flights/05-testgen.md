# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> gander-testgen

[Home](../../README.md) > [Docs](../00-index.md) > [Flights](00-index.md) > testgen

Writes test definitions from the latest profile.

## Settings

| Setting | Meaning | Default |
| --- | --- | --- |
| `TABLE_GROUP_ID` | Table groups, comma separated. Required | none |
| `SUITE_ID` | Suites, comma separated, matched to the groups by position | `<table group>_auto` for each |
| `GENERATION_SET` | Which generation set to use | `Standard` |
| `MONITORS` | Also generate the `Schema_Drift`, `Volume_Trend` and `Freshness_Trend` monitors (`Standard` set only) | `true` |
| `FRESHNESS_MAX_AGE_HOURS` | How long a table may go unchanged before `Freshness_Trend` warns | `72` |
| `PROFILE_RUN_ID` | A specific profile run | latest |
| `GANDER_DB` | The Gander database | `gander` |

## What it does

For each table group:

1. Creates the suite if it does not exist.
2. Removes the previous auto-generated tests that are not locked, so they can be regenerated.
3. Generates tests from TestGen's generation templates, translated to DuckDB, using the profile to set thresholds.
4. Adds three that Gander generates itself: **Constant**, **Distinct_Value_Ct** and **Dupe_Rows** (one per table, over all its columns).

A test row set to `lock_refresh = 'Y'` is never replaced. Use that to keep a test you edited.

## Writes

`core.test_suites`, `core.test_definitions`.

## Notes

- Thresholds come from today's data, so a fresh generated test passes. See [Concepts](../02-concepts.md).
- Only some test types are generated from a profile. The rest (comparisons between tables, aggregates, freshness, custom queries) are written by hand. See [Customising](../12-customising.md).

---
Previous: [anomaly](04-anomaly.md) | Next: [runner](06-runner.md)
