# Changelog

Gander is in preview and still being worked on, so things may change between versions. Anything that needs a manual step when you update is listed here.

## 0.1.0

The first release.

- Runs entirely in MotherDuck: Flights do the work, results live in a Gander database, and a Dive and a guide sit on top.
- Profiles your databases, raises hygiene issues and generates data tests: 82 of TestGen's 90 test types, plus your own.
- Monitors freshness, volume and schema changes for every table.
- Scores quality by table, column, dimension, business domain and owner, with critical data elements scored separately. Expected profiling issues can be dismissed.
- Dive: scores and where to fix first, issues, tests and their history, monitors and a data catalog, in light and dark.
- Alerts to Slack, Teams or both for newly failing tests and failed runs.
- Deploys from GitHub Actions as a service account, or from your machine, with optional sharing to a role or your organisation.
- [`AGENTS.md`](AGENTS.md): a setup runbook for coding agents.

Not supported: seven hash-based test types, `Schema_Conformance` and TestGen's `PREDICT` forecasting. See [Relationship to TestGen](docs/16-testgen.md).
