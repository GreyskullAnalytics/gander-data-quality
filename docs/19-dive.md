# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> The Dive

[Home](../README.md) > [Docs](00-index.md) > The Dive

The Dive is Gander's interface: one page in MotherDuck that shows scores, trends, test results and issues. `python setup/gander.py deploy` creates it for you. It only reads the reporting model (`report`, `dim` and `fact`), never the working tables, and it has a light and a dark theme.

The screenshots below use made-up data, a month of daily runs in which a load goes wrong in the middle of the month and is then fixed.

## Overall

Four tiles (overall, profiling, testing, issues found), the score over time for each database, a heat map of database by quality dimension, where to fix first, and the largest issues. Tap any tile or row to drill in.

![The Overall view](images/dive/overall.png)

The same page in the dark theme. The toggle is at the top right and starts from your browser's preference.

![The Overall view in the dark theme](images/dive/overall-dark.png)

A **Critical columns only** toggle appears beside the database picker once you have listed columns in `core.critical_data_elements`. It limits every score, issue and test on the page to those columns.

![The Overall view with Critical columns only switched on](images/dive/overall-critical.png)

## Where to fix first

Tables are ranked by impact: the points the score would gain if their affected records were fixed. A large table with a few bad records can matter more than a small one with a low score. Tap a table to rank its columns and list its issues.

![One table's columns ranked by impact](images/dive/table.png)

## Profiling

How the data looks as measured by the profile: scores by database and dimension, and the anomalies found.

![The Profiling view](images/dive/profiling.png)

## Testing

How the data fares against the generated tests: the latest run per suite, results by test type, and every test that did not pass.

![The Testing view](images/dive/testing.png)

Filter the results by status, tap a run in the history to see what it found, or open the list of every test: which are on, locked or hand-written, with the SQL to change one or add your own.

![The Tests view](images/dive/tests.png)

## Issues

Every issue from the latest runs, with filters for source and quality dimension. Tap one to see what it means, a suggested action for profiling issues, the evidence and, for a test, its history.

![The Issues view](images/dive/issues.png)

## Dismissing issues

A profiling issue that is simply how the data should be can be dismissed. Open it and copy the SQL under **Expected?**, with your reason. It leaves the issue list and the score as soon as you run it, past runs included. Dismissed issues are listed at the foot of the Issues view, with the SQL to restore them.

For a failing test, the same section gives the SQL to change its threshold or switch it off, which applies from the next run.

## Business domains and owners

Give a table a business domain and an owner by copying the SQL from its page. The Dive then shows filters for both in the header and scores by domain and by owner on Overall. The filters narrow scores, issues, test results and the catalog; the Monitors view and the list of every test show everything.

To tag many tables at once, select them from the model, for example:

```sql
INSERT OR REPLACE INTO gander.core.table_tags (database_name, schema_name, table_name, business_domain, owner)
SELECT DISTINCT DatabaseName, SchemaName, TableName, 'Sales', 'Priya'
FROM gander.dim.column WHERE DatabaseName = 'sales_raw' AND ColumnKey > 0;
```

Running the SQL needs write access to the Gander database, which a share does not give.

![Overall narrowed to one business domain](images/dive/overall-tagged.png)

## Monitors

One row per table: freshness, volume and schema, with problems first. Tap a table for its row counts and time since last change over successive runs. Below the grid are the columns added, dropped or retyped between profiles.

![The Monitors view](images/dive/monitors.png)

![One table's monitors](images/dive/monitor.png)

## Remix it with your own brand

The Dive is yours to restyle. In MotherDuck, open its menu and choose **Remix this Dive…**, then describe what you want, for example:

> Restyle this Dive with our brand guidelines: primary colour #0B3D91, accent #F2A900, Inter for headings and body, rounded corners, and our name in the header and footer instead of Gander's. Keep every query, view and filter as it is.

Paste your actual brand guidelines in if you have them. An agent saves the result as a new Dive and leaves the original alone. The same dialog can hand the prompt to Claude or ChatGPT instead. See MotherDuck's [Dives guide](https://motherduck.com/docs/key-tasks/dives/).

- The remix starts private. Share it from its Share dialog. Viewers still need access to the Gander data (`share_with`).
- Give it its own title. `deploy` finds Gander's Dive by title, so a remix with the same title, owned by the deploying account, could be overwritten.
- A remix does not pick up Gander updates. After an upgrade, remix the new version with the same prompt.

## Catalog

Every profiled table with its rows, columns, PII and critical flags, score and issue count. The search box matches database, schema, table and column names. Tap a table for its columns, then a column for its profile, nulls over time, tests and issues.

![The Catalog view](images/dive/catalog.png)

![One table's columns](images/dive/catalog-table.png)

![One column's profile](images/dive/catalog-column.png)

## Running it

The Dive is read-only: it has no button to start a run. Runs start from the schedules (see [Scheduling](10-scheduling.md)), from the command line with `python setup/gander.py run`, or by starting the `gander-run` flight in MotherDuck.

---
Previous: [Glossary](18-glossary.md) | Next: [Alerts](20-alerts.md)
