# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> gander-runner

[Home](../../README.md) > [Docs](../00-index.md) > [Flights](00-index.md) > runner

Runs the active tests of one or more suites and records a result for each.

## Settings

| Setting | Meaning | Default |
| --- | --- | --- |
| `SUITE_ID` | Suites to run, comma separated. Required | none |
| `GANDER_DB` | The Gander database | `gander` |

## What it does

For each suite:

1. Loads the active test definitions with their templates.
2. Validates each against the live catalog (the table and column must exist) and checks its free-text fields.
3. Runs **column tests** grouped by table, one scan per table.
4. Runs **query and metadata tests** one at a time from their rendered template.
5. Writes a result for every test and a summary row, and checks that the count of results equals the count of tests.

## Results

`result_code` is `1` for passed and `0` for failed. `result_status` is one of Passed, Failed, Warning, Error, Skipped. A test that cannot run (missing column, bad parameter) is recorded as Error or Skipped with a message; it is never dropped. Eight test types are always skipped because they need something Gander does not build (value hashes, an ODCS data contract). The trend monitors (`Volume_Trend`, `Metric_Trend`, `Freshness_Trend`) compare with earlier results of the same test, which the runner reads from `core.test_results` before each run, and are skipped as "Learning" until there is something to compare with.

## Writes

`core.test_runs`, `core.test_results`. It also adds the extra test-definition columns that query tests need, if they are missing.

## Safety

Free-text fields on a test (subset conditions, custom queries) are checked for `;`, `--` and `/*`, and numeric parameters must parse as numbers. This is a guard against mistakes, not a sandbox. See [Security and privacy](../13-security.md).

---
Previous: [testgen](05-testgen.md) | Next: [score](07-score.md)
