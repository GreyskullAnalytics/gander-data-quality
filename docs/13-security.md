# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Security and privacy

[Home](../README.md) > [Docs](00-index.md) > Security and privacy

Read this before pointing Gander at data you would not show a colleague.

## What Gander stores about your data

Profiling copies **sample values** into the Gander database: the most frequent values of each column (`core.profile_frequent_values`, and the `frequent_values` column of `core.profile_results`) and the minimum and maximum text. For a column of names or email addresses, that means real names and addresses are stored.

- Anyone who can read the Gander database can read those values. Treat the Gander database as holding a sample of your most sensitive data, and grant access accordingly.
- The anomaly engine sets `pii_flag` on columns that look like personal data. By default it then **removes the sample values** of every flagged column from the run: the rows in `core.profile_frequent_values`, `frequent_values`, `min_text` and `max_text`, and the anomaly detail text. Counts, patterns and scores are kept. Set `PII_SCRUB=false` on `gander-anomaly` to keep them.
- Values are removed after profiling, so they are in the database briefly while the anomaly screens read them. Detection is by column name and pattern, so it will miss some columns. Treat the Gander database as sensitive regardless.
- A column that is flagged is not used to generate value-based tests, because its values are gone.

## Who can read it

Nothing is shared unless you set `share_with` in `gander.yml`. Setting it shares the **whole** Gander database read-only, sample values included, not just what the Dive shows. Someone who cannot read a source table may see values from it there, so pick a role whose members are allowed to see the source data. `share_with: none` withdraws access.

## Alerts

If you turn [alerts](20-alerts.md) on, database, table, column and test names leave MotherDuck for Slack or Teams. Measures and data values do not. The webhook URL is kept in a MotherDuck secret.

## What Gander can run

- Tests are SQL built from rows in `core.test_definitions`. Whoever can write to that table can make a flight run SQL with the flight's token, which can read every database the token can read.
- The runner rejects `;`, `--` and `/*` in free-text fields and requires numeric parameters to be numbers. This catches mistakes. It is **not** a sandbox. Do not let untrusted users write to `core.test_definitions`, `core.table_groups` or `core.data_sources`.
- Use a service account's token for production flights, with the least access it needs. Source databases are attached read-only by discovery; the other flights read them with the flight's own access.

## Third-party code

- `gander-metadata-loader` clones a public GitHub repository at run time and loads its SQL into `meta`, and the engines then run that SQL. Pin the repository and the commit for anything you rely on. The load log records the commit.
- Flights install `duckdb`, `pyyaml` and `marimo` at pinned versions.

## Reporting a problem

Please report security issues by email to [support@greyskullanalytics.com](mailto:support@greyskullanalytics.com), not in a public issue.

---
Previous: [Customising](12-customising.md) | Next: [Your copy and updates](14-updating.md)
