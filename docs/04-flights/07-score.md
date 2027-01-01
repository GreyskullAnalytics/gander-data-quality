# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> gander-score

[Home](../../README.md) > [Docs](../00-index.md) > [Flights](00-index.md) > score

Turns anomalies and test failures into scores, and keeps every scoring run.

## Settings

| Setting | Meaning | Default |
| --- | --- | --- |
| `TABLE_GROUP_ID` | Table groups, comma separated. Required | none |
| `GANDER_DB` | The Gander database | `gander` |

## What it does

For each table group, with a fresh `score_run_id`:

1. Takes the latest profile run and the latest completed test run of each suite in the group.
2. Computes the prevalence of each anomaly and each failed test.
3. Computes a good-data share per column and dimension, for profiling and for testing.
4. Rolls up to table and group scores, and multiplies profiling by testing for the overall score.
5. Recreates the `*_latest` views.

The method is in [Scoring](../06-scoring.md).

## Writes

`core.dq_issue_prevalence`, `core.dq_column_scores`, `core.dq_scores`, and the views `dq_issue_prevalence_latest`, `dq_column_scores_latest`, `dq_scores_latest`. Rows from before scoring history existed are tagged `baseline`.

---
Previous: [runner](06-runner.md) | Next: [model](08-model.md)
