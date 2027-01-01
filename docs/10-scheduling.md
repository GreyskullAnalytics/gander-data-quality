# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Scheduling

[Home](../README.md) > [Docs](00-index.md) > Scheduling

Schedule the orchestrator, not the stage flights. It runs them in order and stops if one fails. Gander deploys it as two flights, because a flight has one configuration:

| Flight | `STAGES` | Default schedule | Why |
| --- | --- | --- | --- |
| `gander-run` | `run,score,model` | Daily at 06:15 UTC | Re-run the tests on fresh data, record a score and rebuild the reporting model |
| `gander-reprofile` | `profile,anomaly,testgen,run,score,model` | Weekly, monthly or custom (you choose; the example is Mondays 04:30 UTC) | Re-profile, refresh the generated tests, score and rebuild the model |

## With the setup script

`python setup/gander.py init` asks for both, so you never need to write cron:

- **Daily tests:** a time of day in UTC (`06:15`), or `none` to run on demand.
- **Re-profiling:** `weekly` (then a weekday and a time), `monthly` (a day from 1 to 28 and a time), `custom` (a five field cron) or `never`.

For a script, pass `--daily 06:15 --reprofile weekly` (or `monthly`, `never`, or a cron in quotes). The answers land in `gander.yml`:

```yaml
schedule:
  daily: "15 6 * * *"
  reprofile: "30 4 * * 1"
```

`deploy` applies them (with the CI setup, commit the change and push), and clears a schedule you have removed. `python setup/gander.py run` runs `gander-reprofile` once, so the first run always profiles. On the days `gander-reprofile` is scheduled to fire, the daily flight does nothing, because the full run already tests, scores and rebuilds the model. `deploy` sets this up by giving `gander-run` the re-profile cron as `SKIP_ON_CRON`; the flight checks the date, so it works for weekly, monthly and custom schedules. A `gander-run` you start by hand uses the same settings, so on a re-profiling day it skips too, unless you start it with `SKIP_ON_CRON` set to empty. `python setup/gander.py run` starts `gander-reprofile`, which never skips. Both flights end with the `model` stage, so the Dive follows every run. `gander-model` needs no schedule of its own.

## Notes

- Regenerating tests every week re-baselines them to the current data, which can hide a slow drift. If that matters, lock the tests you care about (`lock_refresh = 'Y'`) or refresh less often.
- Profiling a large estate is the slow part. Raise `maxRuntimeSec` and `STAGE_TIMEOUT_SEC` together.
- Scheduled runs have no one watching. Check the flight's status, or add `CONTINUE_ON_ERROR=true` only if you would rather get partial scores than none.

---
Previous: [Deployment](09-deployment.md) | Next: [Multiple databases](11-multi-database.md)
