# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Deployment with Blueprints

[Home](../README.md) > [Docs](00-index.md) > Deployment

> **Optional.** The recommended route is the [deploy workflow](01-getting-started.md), which also handles the database, sharing and the Dive. Use Blueprints if you want pull-request previews of the flights.

[MotherDuck Blueprints](https://github.com/motherduckdb/motherduck-blueprints) deploy flights from a GitHub repository with GitHub Actions. Gander ships one Blueprint package per flight.

## Layout

```
flights/
  gander-profiler/
    blueprint.yml
    src/flight.py
    src/requirements.txt
  ...
```

The package folder name must equal `name` in its `blueprint.yml`. A package's `blueprint.yml` has a `resources.flights` map; Gander's has one flight per package, with its configuration, `maxRuntimeSec`, and a `preview` target that clears the schedule and renames the flight to include the branch.

## Steps

1. Create a **private** repository from this one (or from `motherduckdb/blueprints-template`, then copy `flights/gander-*` and `guides/` across). This repository already has a `motherduck.yml`, so it is a Blueprints root.
2. Run `make validate`. It installs the pinned `md-blueprints` CLI and checks every manifest without contacting MotherDuck.
3. Set the configuration in each `blueprint.yml` (see below).
4. Open a pull request. Blueprints deploy a **preview** of each flight under a branch-scoped name, with schedules off.
5. Merge. The flights deploy to production.

Database creation is not part of Blueprints. Run [`setup/gander_setup.py`](../setup/gander_setup.py) once, outside it.

## Things to know

- Deploy adopts flights by name. If you already created flights by hand with the same names, check how your Blueprints version handles an existing flight before merging; the manifest also accepts an `id`.
- Set each flight's configuration in `blueprint.yml` (the packages ship with placeholders such as `my_table_group`), not in the MotherDuck UI, or the next deploy overwrites it.
- `gander-run` finds the stage flights by name. Previews are renamed, so a preview of `gander-run` will not find the previews of the others; set `FLIGHT_PREFIX` if you test that way.
- This route is optional, and deploys the flights only. Do not use it alongside the deploy workflow: both would update the same flights.

---
Previous: [Scoring](06-scoring.md) | Next: [Scheduling](10-scheduling.md)
