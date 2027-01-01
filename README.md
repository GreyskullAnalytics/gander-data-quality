<p align="center"><img src="docs/images/gander-wordmark.png" width="420" alt="Gander: giz a gander at your data"/></p>

> **A free, MotherDuck-native data quality tool by [Greyskull Analytics](https://www.greyskullanalytics.com)**  
> *Data Solutions that make businesses better*

> **gander** /ˈɡandə/ *noun, informal*
> 1. A look, usually a quick one. *"Giz a gander"* means *"give us a look"*; *"have a gander"* and *"take a gander"* mean *"have a look"*.
> 2. A male goose.
>
> **Origin.** The goose came first, from Old English *gandra*. The "look" sense is slang from the 1880s, from the picture of someone craning their neck, like a goose, to see something ([Etymonline](https://www.etymonline.com/word/gander), [Wiktionary](https://en.wiktionary.org/wiki/take_a_gander)). *Giz* is a dialect form of *give us*, listed as a Scouse feature ([Wikipedia: Scouse](https://en.wikipedia.org/wiki/Scouse)).
>
> Sources: [Merriam-Webster](https://www.merriam-webster.com/dictionary/gander), [Dictionary.com](https://www.dictionary.com/browse/gander), [World Wide Words](https://www.worldwidewords.org/qa-gan2.html), [Today I Found Out](https://www.todayifoundout.com/?p=13562). See [The name](docs/17-name.md) for what is and isn't sourced.

**Gander gives you a look at your data.** It profiles your MotherDuck tables, spots hygiene problems, writes and runs data quality tests, and turns the result into a score you can track. Everything runs as MotherDuck Flights and everything it learns is stored in one MotherDuck database. There is no server to run, no Postgres, no Terraform and nothing to install on a laptop.

Gander is a reimagining of DataKitchen's open source [TestGen](https://github.com/DataKitchen/dataops-testgen) (Apache 2.0). It reuses TestGen's test and anomaly definitions and re-implements the engine for MotherDuck. See [Relationship to TestGen](docs/16-testgen.md).

> **Preview.** Gander is still being worked on, so names, table layouts and settings may change between versions. Check the [CHANGELOG](CHANGELOG.md) before you update.

---

## Quick start

**Recommended: deploy from GitHub as a service account**, so the results belong to your team and not to one person.

1. Create a MotherDuck service account, and share the databases to scan with it.
2. Use this repository as a template (make yours private) and add the account's token as the secret `MOTHERDUCK_TOKEN`.
3. Write `gander.yml` from [`gander.example.yml`](gander.example.yml), including `share_with`, then `git add -f gander.yml`, commit and push to `main`.
4. Open **Actions > deploy > Run workflow** and tick the box to run the pipeline.

**Just trying it?** Run it locally with your own token:

```bash
pip install duckdb pyyaml tzdata
python setup/gander.py init && python setup/gander.py deploy && python setup/gander.py run
```

Both are covered in [Getting started](docs/01-getting-started.md). Using a coding agent? Point it at [AGENTS.md](AGENTS.md).

---

## At a glance

<p align="center"><img src="docs/images/at-a-glance.svg" width="1000" alt="Gander pipeline: discover, profile, anomaly, testgen, run, score, model. The daily run does run, score and model; the weekly reprofile does profile to model."/></p>

| Stage | Flight | What it does |
| --- | --- | --- |
| discover | `gander-discover` | Picks the databases to scan (all, an include list or an exclude list) and creates a table group for each |
| profile | `gander-profiler` | Measures every column: counts, nulls, patterns, ranges, frequent values |
| anomaly | `gander-anomaly` | Classifies columns (PII, suggested datatypes) and flags hygiene anomalies |
| testgen | `gander-testgen` | Writes tests from what the profile found |
| run | `gander-runner` | Runs the tests and records a result for each |
| score | `gander-score` | Turns issues and failures into scores by dimension, and keeps the history |
| model | `gander-model` | Builds the reporting star schema (`dim`, `fact`, `report`) from the results, with dbt. Runs as the last stage of every `gander-run` and `gander-reprofile` |
| all of it | `gander-run`, `gander-reprofile` | Run the stages above, in order, for every table group. `gander-run` is the daily test, score and model run, `gander-reprofile` also re-profiles and refreshes the generated tests. These are the two to schedule, and `init` asks you when |
| once | `gander-metadata-loader` | Loads TestGen's templates into the database |

## What it looks like

<p align="center"><a href="docs/19-dive.md"><img src="docs/images/dive/overall.png" width="760" alt="The Gander Dive showing scores, a trend line and where to fix first (sample data)"/></a></p>

*Sample data. More views in [The Dive](docs/19-dive.md).*

## Start here

1. [Getting started](docs/01-getting-started.md): from nothing to your first score.
2. [Concepts](docs/02-concepts.md): table groups, suites, runs, dimensions, in plain words.
3. [Architecture](docs/03-architecture.md): how the pieces fit, and why it is built this way.

## The wiki

| Section | Read it to |
| --- | --- |
| [Getting started](docs/01-getting-started.md) | Deploy with a service account, or run it locally |
| [Concepts](docs/02-concepts.md) | Learn the vocabulary |
| [Architecture](docs/03-architecture.md) | See how it works and where state lives |
| [Flights](docs/04-flights/00-index.md) | Reference for each flight: config, reads, writes, behaviour |
| [Configuration](docs/05-configuration.md) | Every setting in one table |
| [Scoring](docs/06-scoring.md) | Understand how a score is calculated |
| [Data model](docs/07-data-model.md) | Look up a table or column |
| [Dimensional model](docs/08-modelling/erd.md) | The star schema: ERD and one Sun Model per fact |
| [Deployment with Blueprints](docs/09-deployment.md) | Optional: deploy and update through GitHub |
| [Scheduling](docs/10-scheduling.md) | Run it daily, and re-profile weekly or monthly |
| [Multiple databases](docs/11-multi-database.md) | Scan everything, or an include or exclude list |
| [Writing tests and table groups](docs/12-customising.md) | Add your own table groups, suites and tests |
| [Security and privacy](docs/13-security.md) | Know what Gander stores and what it can run |
| [Your copy and updates](docs/14-updating.md) | Clone or fork, update, and read a flight |
| [Troubleshooting](docs/15-troubleshooting.md) | Fix common problems |
| [Relationship to TestGen](docs/16-testgen.md) | Licensing, attribution and what differs |
| [The name](docs/17-name.md) | Where "gander" comes from |
| [Glossary](docs/18-glossary.md) | Look up a term |
| [The Dive](docs/19-dive.md) | See what the interface looks like |
| [Alerts](docs/20-alerts.md) | Be told in Slack or Teams when something newly fails |

## The reporting model

Scores and issues are reported from a star schema (`dim`, `fact` and `report` schemas, built by `gander-model`) with three facts and seven conformed dimensions. One [Sun Model](docs/08-modelling/erd.md#sun-models) per fact.

![Gander dimensional model ERD](docs/08-modelling/erd.png)

## What is in this repository

| Path | What |
| --- | --- |
| `setup/gander.py` | `init`, `deploy`, `run` and `reset`: the whole setup, from your terminal |
| `setup/gander_setup.py` | Creates or upgrades the Gander database. Idempotent. `deploy` calls it |
| `gander.example.yml` | The settings `gander.py` reads |
| `flights/gander-*/` | One Blueprint package per flight, each a marimo notebook in `src/flight.py` |
| `docs/` | This wiki |
| `guides/gander-model-guide/` | MotherDuck Guide to the dimensional model |
| `LICENSE`, `NOTICE`, `LICENSE-TESTGEN` | Gander's Apache 2.0 licence, and attribution for TestGen |

## Status

In preview. The pipeline (discover, profile, screen, generate tests, run, score, model) and the Dive are in place, and `setup/gander.py` deploys them to a MotherDuck account. 82 of TestGen's 90 test types run; see [Relationship to TestGen](docs/16-testgen.md) for the rest and a full comparison.

---

## Support Gander

Gander is free and always will be. If it saves you time, Greyskull Analytics would really appreciate your support. It helps keep tools like this coming.

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-%23A89BF7?style=for-the-badge&logo=buy-me-a-coffee&logoColor=white)](https://buymeacoffee.com/greyskullanalytics)

---

## Get help

- **Email:** [support@greyskullanalytics.com](mailto:support@greyskullanalytics.com)
- **Website:** [greyskullanalytics.com](https://www.greyskullanalytics.com)

## Licence

Apache License 2.0. See [LICENSE](LICENSE), and [NOTICE](NOTICE) for the TestGen attribution.

## About Greyskull Analytics

<a href="https://www.greyskullanalytics.com"><img src="docs/images/greyskull-analytics-logo.svg" width="260" alt="Greyskull Analytics"/></a>

[Greyskull Analytics](https://www.greyskullanalytics.com) builds data solutions that make businesses better. Gander is a free tool shared with the data community.

*By the Power of Greyskull!*

---

<sub>Gander was built in collaboration with AI (Claude by Anthropic).</sub>
