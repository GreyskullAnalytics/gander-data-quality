# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Architecture

[Home](../README.md) > [Docs](00-index.md) > Architecture

## The idea

Gander is all MotherDuck. The engines are Flights, the state is tables in one database, and the optional dashboard is a Dive. Nothing runs anywhere else.


## Why not just run TestGen?

TestGen is a web application on Postgres, run in Docker. That is a fine product, but it adds a server and a database to look after, and it cannot live inside MotherDuck. Gander keeps TestGen's *knowledge* (what to test, what counts as an anomaly, how to score) and replaces its *machinery*:

| TestGen | Gander |
| --- | --- |
| Postgres tables | Tables in a MotherDuck database |
| Stored procedures | DuckDB macros and Python |
| Python app and scheduler | MotherDuck Flights |
| Web UI | A Dive, plus SQL |
| Docker deployment | Blueprints (GitHub) |

## Where state lives

One database, two schemas.

- `meta`: the templates, loaded from TestGen. Replaced on each load.
- `core`: your table groups, profiles, tests, results and scores.

See [Data model](07-data-model.md).

## How SQL gets to DuckDB

TestGen's SQL is written for PostgreSQL and parameterised with placeholders. It is converted once, by `gander-metadata-loader`, when the templates are loaded:

1. strip comments,
2. convert Postgres regex operators and other differences,
3. apply the few hand fixes kept in the loader (`SOURCE_FIXES`, `TYPE_OVERRIDES`),
4. store the result beside the original: `meta.source_files.duck_sql`, `meta.test_types.*_duck`, `meta.anomaly_types.*_duck`.

The conversion happens once per load, not once per run. `python setup/gander.py run` loads the templates only if the database has none or the pinned TestGen commit has changed (`--reload-templates` forces it), and the scheduled `gander-run` flight never touches them. At run time the engines only read the stored DuckDB text, split statements, substitute `:PARAM` and `{AS_OF_DATE}` values and run it. Nothing is translated twice, and the converted SQL can be read in `meta`.

TestGen's stored functions are recreated as 15 DuckDB macros in the database's `main` schema.

## Flow of one pipeline run


1. `gander-run` works out the table groups and starts each stage flight with `MD_RUN_FLIGHT`, passing the groups as that run's configuration, and waits for it.
2. The profiler attaches each source database (using `core.data_sources` when set), measures it and writes `core.profile_*`.
3. The anomaly engine reads the latest profile and writes anomalies and classifications.
4. Test generation reads the profile and writes `core.test_definitions` into the suite.
5. The runner reads the active tests, queries the source data, and writes `core.test_runs` and `core.test_results`.
6. Scoring reads anomalies and failures, applies the prevalence formulas, and appends to the `dq_*` tables.

## How tests run

Column tests are batched so each table is scanned once per run. Query tests (duplicates, custom SQL, comparisons between tables) and metadata tests are rendered from their template and run one at a time. Every test ends with a stored result, including the ones that could not run (`Error`, `Skipped`), so a run never loses a test silently.

## Design choices that matter

- **Everything is a flight, and every flight takes comma-separated lists.** One run covers many table groups.
- **History is kept.** Profiles, test runs and scores are appended, never overwritten.
- **Flights are marimo notebooks** that also run as plain scripts. See [Your copy and updates](14-updating.md).
- **No hidden infrastructure.** If it is not in the database or the repository, it does not exist.

---
Previous: [Data model](07-data-model.md) | Next: [Flights](04-flights/00-index.md)
