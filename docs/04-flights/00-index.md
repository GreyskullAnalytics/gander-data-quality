# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Flights

[Home](../../README.md) > [Docs](../00-index.md) > Flights

Each Gander flight is a marimo notebook in `flights/<name>/src/flight.py`, deployed through a Blueprint package (`blueprint.yml` alongside it).

| Flight | Stage | Reference |
| --- | --- | --- |
| `gander-metadata-loader` | once | [metadata-loader](01-metadata-loader.md) |
| `gander-discover` | discover | [discover](02-discover.md) |
| `gander-profiler` | profile | [profiler](03-profiler.md) |
| `gander-anomaly` | anomaly | [anomaly](04-anomaly.md) |
| `gander-testgen` | testgen | [testgen](05-testgen.md) |
| `gander-runner` | run | [runner](06-runner.md) |
| `gander-score` | score | [score](07-score.md) |
| `gander-model` | model | [model](08-model.md) |
| `gander-run` | orchestrator | [run](09-run.md) |

## What they share

- **Config is environment variables**, set in the flight's configuration. Every stage flight takes `GANDER_DB` (default `gander`).
- **Lists are comma separated.** `TABLE_GROUP_ID` and `SUITE_ID` accept several values; the flight loops over them.
- **Progress is printed** as `@flight-run <node> <status>` lines, which MotherDuck draws as the flight chart.
- **Failure is an exit code.** A flight that finds a problem it cannot continue past exits non-zero.
- **They only run as scripts.** Opening a notebook in the marimo editor never touches your data.

## Order

```
metadata-loader (once)
discover -> profiler -> anomaly -> testgen -> runner -> score
```

`gander-run` does the second line for you, and then runs `gander-model` as its last stage. The model is its own flight because it works on the whole database, not on one table group, but you do not need to schedule it: every `gander-run` rebuilds it.

---
Previous: [Architecture](../03-architecture.md) | Next: [Configuration](../05-configuration.md)
