# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> gander-run

[Home](../../README.md) > [Docs](../00-index.md) > [Flights](00-index.md) > run

The orchestrator, and the flight you schedule (deployed twice: as `gander-run` for the daily tests and as `gander-reprofile` for the full run). It starts the stage flights in order with `MD_RUN_FLIGHT`, passes each the table groups (and suites) to work on, and waits for it to finish.

## Settings

| Setting | Meaning | Default |
| --- | --- | --- |
| `SKIP_ON_CRON` | A five field cron (UTC). On any day it would fire, this run does nothing. `deploy` sets it on the daily flight to the re-profile schedule | empty |
| `STAGES` | Any subset of `discover,profile,anomaly,testgen,run,score,model` | `profile,anomaly,testgen,run,score,model` |
| `TABLE_GROUP_ID` | Table groups to process. Empty means all | empty |
| `EXCLUDE_TABLE_GROUPS` | Groups to leave out when the list above is empty | empty |
| `ENVIRONMENT` | Only groups with this label | any |
| `SUITE_ID` | Suites for the `run` stage. Empty means every suite of the chosen groups | empty |
| `FLIGHT_PREFIX` | Prefix of the stage flights' names | `gander-` |
| `CONTINUE_ON_ERROR` | Keep going after a failed stage | `false` |
| `STAGE_TIMEOUT_SEC` | Longest a stage may take | `3600` |
| `DRY_RUN` | Print the plan only | `false` |
| `ALERT_TEST` | `true` posts a test message and does nothing else | `false` |
| `GANDER_DB` | The Gander database | `gander` |
| `ALERTS` | `slack`, `teams` or both: where to post newly failing tests and failed runs. `deploy` sets it from `gander.yml`. See [Alerts](../20-alerts.md) | empty |

## Behaviour

- Stages always run in pipeline order, whatever order you list them.
- The stage flights are found by name (`<prefix>profiler`, and so on). Exactly one flight must have each name.
- Settings are passed as per-run configuration, which MotherDuck only lets override keys the stage flight already defines. The Blueprint packages define them.
- The first failed stage stops the run, unless `CONTINUE_ON_ERROR` is `true`. The flight then exits non-zero. A failed stage's last log lines are printed.
- The `discover` stage runs with its own configuration, since *what to scan* belongs to that flight.
- A stage with nothing to do (no table groups, no suites) is skipped, not failed.

## Typical use

Two schedules: daily `STAGES=run,score,model`, and the full list on the re-profiling schedule you chose (weekly, monthly or custom). The `model` stage rebuilds the reporting model, so the Dive follows every run. See [Scheduling](../10-scheduling.md).

---
Previous: [model](08-model.md) | Next: [Configuration](../05-configuration.md)
