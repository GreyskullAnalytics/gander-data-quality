# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Your copy and updates

[Home](../README.md) > [Docs](00-index.md) > Your copy and updates

Gander runs from your own copy of this repository, deployed to your own MotherDuck account. This page covers getting that copy, keeping it up to date, and looking at a flight's code.

## Clone or fork

- **Use it as a template** (the **Use this template** button on GitHub) when you just want your own copy to deploy. It starts with a clean history and no link back to this repository, so updating means copying changes across; if you want easy updates, fork instead.
- **Clone** it when you just want to try it out. Your `gander.yml` is git-ignored, so your settings never mix with the code unless you add it with `git add -f` to deploy from CI.
- **Fork** it when you plan to change things, such as the Dive, the model or the flights, and still want to pull in new versions. Keep a fork private if your changes are private.

For a stable install, check out a release tag. `main` is the latest work.

```bash
git clone --branch <tag> https://github.com/GreyskullAnalytics/gander-data-quality.git
```

## Updating

1. Pull the version you want (`git pull`, or fetch and merge the new tag into your fork).
2. Read the [CHANGELOG](../CHANGELOG.md) for anything that needs a manual step.
3. Push to `main` (the deploy workflow runs it), or run `python setup/gander.py deploy` yourself. It is safe to repeat: it updates the flights, the Dive and the guide, and adds any table that is missing. Your data, your table groups and your hand-written tests are in your database, so they are not touched.
4. If the CHANGELOG says the reporting model changed, run the `gander-model` flight once with `FULL_REFRESH` set to `true`. See [Configuration](05-configuration.md).

`deploy` replaces the Dive's content with the repository's copy. To keep your own changes to the Dive, save a copy of it under another title in MotherDuck, or turn the Dive off in `gander.yml` (`dive: false`).

## Looking at a flight

Each flight is a [marimo](https://marimo.io) notebook: code in cells, with documentation next to it. The same file is also a plain Python script, which is what MotherDuck runs.

```bash
pip install marimo duckdb pyyaml tzdata
marimo edit flights/gander-score/src/flight.py
```

Opening a notebook in the editor does **not** run the flight: the entry cell only runs when the file is launched as a script. So you can read and edit safely without a token.

To run one from your machine:

```bash
export MOTHERDUCK_TOKEN=...
TABLE_GROUP_ID=my_group python flights/gander-score/src/flight.py
```

Output streams as it happens. A failed run exits non-zero, which is what makes a MotherDuck run show as failed. After editing a flight, `python setup/gander.py deploy` publishes it to your account.

---
Previous: [Security and privacy](13-security.md) | Next: [Troubleshooting](15-troubleshooting.md)
