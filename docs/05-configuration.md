# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Configuration

[Home](../README.md) > [Docs](00-index.md) > Configuration

Every setting, in one place. Settings are environment variables, set in each flight's configuration (in its `blueprint.yml`, or in MotherDuck). Per-flight detail is in [Flights](04-flights/00-index.md).

## Shared

| Setting | Used by | Meaning | Default |
| --- | --- | --- | --- |
| `GANDER_DB` | all | Name of the Gander database | `gander` |
| `TABLE_GROUP_ID` | profiler, anomaly, testgen, score, run | Table groups, comma separated | none (run: all) |
| `SUITE_ID` | testgen, runner, run | Suites, comma separated | testgen: `<group>_auto`; runner: required; run: all suites of the groups |

## Discovery

| Setting | Meaning | Default |
| --- | --- | --- |
| `DISCOVER_MODE` | `all`, `include`, `exclude` | `include` |
| `DATABASES` | Patterns with `*` and `?` | empty |
| `SCHEMAS_EXCLUDE` | Schemas never scanned | `information_schema,pg_catalog` |
| `TABLES_EXCLUDE` | `LIKE` patterns for new groups | `\_dlt\_%` |
| `ENVIRONMENT` | Label on new groups | `prod` |
| `DRY_RUN` | Plan only | `false` |

## Orchestrator

| Setting | Meaning | Default |
| --- | --- | --- |
| `STAGES` | Subset of `discover,profile,anomaly,testgen,run,score,model` | `profile,anomaly,testgen,run,score,model` |
| `EXCLUDE_TABLE_GROUPS` | Leave these out when `TABLE_GROUP_ID` is empty | empty |
| `ENVIRONMENT` | Only groups with this label | any |
| `FLIGHT_PREFIX` | Stage flight name prefix | `gander-` |
| `CONTINUE_ON_ERROR` | Carry on after a failed stage | `false` |
| `ALERTS` | `slack`, `teams` or both. Set it through `alerts` in `gander.yml`, see [Alerts](20-alerts.md) | empty |
| `STAGE_TIMEOUT_SEC` | Stage time limit | `3600` |
| `SKIP_ON_CRON` | A five field cron (UTC). On any day it would fire, this run does nothing. `setup/gander.py deploy` sets it on the daily flight to the re-profiling schedule | empty |
| `DRY_RUN` | Plan only | `false` |

## Anomaly and test generation

| Setting | Meaning | Default |
| --- | --- | --- |
| `PROFILE_RUN_ID` | Use a specific profile run | latest |
| `PROFILE_ID_COLUMN_MASK` | Identifier column name pattern | `%_id` |
| `PROFILE_SK_COLUMN_MASK` | Surrogate key name pattern | `%_sk` |
| `PII_SCRUB` | Remove sample values of PII-flagged columns after screening | `true` |
| `GENERATION_SET` | Test generation set | `Standard` |
| `MONITORS` | Generate the schema, volume and freshness monitors with the tests | `true` |
| `FRESHNESS_MAX_AGE_HOURS` | Longest a table may go unchanged before the freshness monitor warns | `72` |

## Model

| Setting | Meaning | Default |
| --- | --- | --- |
| `THREADS` | dbt threads | `1` |
| `FULL_REFRESH` | `true` rebuilds the dimensions and facts from scratch instead of adding the new runs. Use it after changing the model, or to rewrite old runs. Set it on a one-off run of `gander-model`, not on the schedule | `false` |

## Metadata loader

| Setting | Meaning | Default |
| --- | --- | --- |
| `SOURCE_REPO` | Template repository | TestGen on GitHub |
| `SOURCE_REF` | Branch or tag | default branch |

## Flight limits

Each Blueprint package sets `maxRuntimeSec`: profiler, anomaly, testgen, score and run 3600; model 1800; runner 900; discover 900; loader 600. Raise them for large estates (your plan sets the cap). Per-run overrides from `gander-run` only work for keys the stage flight already defines in its configuration.

---
Previous: [Flights](04-flights/00-index.md) | Next: [Scoring](06-scoring.md)
