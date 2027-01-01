# <img src="../images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Dimensional model: ERD

[Home](../../README.md) > [Docs](../00-index.md) > Dimensional model ERD

The reporting layer is a star schema in the `gander` database, in the schemas `dim` and `fact`. Three facts share seven conformed dimensions. Each fact has its own Sun Model.

![Gander dimensional model ERD](erd.png)

Source: [erd.excalidraw](erd.excalidraw). Open it at [excalidraw.com](https://excalidraw.com) to edit.

`dim.date` and `dim.time` hold only calendar facts that are the same everywhere. There are no week, weekend or fiscal-year columns, because those differ between organisations; add them in your own calendar dimension if you need them.

`dim.column` is denormalised: it carries the database, schema and table of each column, so a fact needs one key for where. A table-level result points at a `(Table)` member of the column dimension, and a schema-level result such as `Schema_Drift` points at the `(Schema)` table of its schema.

The quality dimension and the impact dimension are attributes of `dim.issue_type`, and nowhere else. `fact.issue` and `fact.test_result` both carry an `IssueTypeKey`, so either can be sliced by them.

Scores are not a fact. A column's good-data share in a dimension is `product(1 - Prevalence)` over its issues, which cannot be added up, so the [guide](../../guides/gander-model-guide/guide.md) derives scores from `fact.issue` and `fact.column_profile`.

No fact key is ever null. A profiling issue has no test, so `fact.issue` points at the `-2` Not applicable member of `dim.test`. `-1` stays Unknown.

`Detail` on `fact.issue`, `ResultMessage` and `MeasureSql` on `fact.test_result`, and `MinValue`, `MaxValue` and `FrequentValues` on `fact.column_profile` are documented degenerate-dimension exceptions: each is one text value per fact row, so a dimension would hold a single attribute and add nothing. The three profile values are masked (null) for PII columns when the model is built.

Rules that apply to every table: integer surrogate keys named `<Thing>Key`, a `-1` Unknown member in every dimension (plus `-2` Not applicable where a fact can have no member), dimensions are Type 1, and date and time are keyed on the value itself. Facts store base measures only; scores and percentages are derived.

## Sun Models

One per fact table.

- [fact.column_profile](sun-column-profile.md): the record count of each column, per profiling run, with the profile counts the Dive shows as evidence. The denominator of every score.
- [fact.issue](sun-issue.md): every profiling anomaly and test failure, with its prevalence.
- [fact.test_result](sun-test-result.md): every test result, per test run.

---
Previous: [Data model](../07-data-model.md) | Next: [Dimensional model guide](../../guides/gander-model-guide/guide.md)
