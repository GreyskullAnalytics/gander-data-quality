# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> gander-model

[Home](../../README.md) > [Docs](../00-index.md) > [Flights](00-index.md) > model

Builds the reporting star schema (`dim`, `fact` and `report`) from Gander's working state, with dbt.

## Settings

| Setting | Meaning | Default |
| --- | --- | --- |
| `GANDER_DB` | The Gander database. The model schemas are created in it | `gander` |
| `THREADS` | dbt threads. Keep it low on a small runner | `1` |
| `FULL_REFRESH` | `true` rebuilds every table in full and re-assigns the keys | `false` |

## What it does

1. Writes the embedded dbt project to a temporary folder.
2. Runs `dbt build` against `GANDER_DB`: seven dimensions, three facts, the `report.column_score` view, and the dbt tests (unique and not-null keys, every fact key resolves to a dimension row).
3. Fails the run if any test fails.

The model loads incrementally:

- **Facts** get only the runs they have not seen. A stored run is never rewritten, so a run that was scored again later keeps its first numbers until a full refresh.
- **Dimensions** keep the surrogate key of every member they have, update its attributes in place (Type 1, so `IsLatest` moves on to a newer run) and give new members the next key. A member that disappears from `core`, such as a regenerated test definition, stays, because old facts point at it.
- **Dates and times** are small and rebuilt every time, as is the `report.column_score` view.

Set `FULL_REFRESH=true` after changing the model itself, or to rewrite old runs. That rebuilds everything and re-assigns the keys, so do not store keys outside the database.

Every table, view and column carries a description in the database (dbt `persist_docs`), so a SQL client or catalogue shows what each one means.

It reads `core.*` and `meta.*` and writes `dim.*`, `fact.*` and `report.column_score`. The model is described in [the dimensional model](../08-modelling/erd.md) and in the [guide](../../guides/gander-model-guide/guide.md).

## Changing the model

The dbt project lives in `flights/gander-model/dbt/`. A flight is one file, so `flights/gander-model/src/flight.py` is generated from it. After editing the project:

```
python flights/gander-model/build_flight.py
```

---
Previous: [score](07-score.md) | Next: [run](09-run.md)
