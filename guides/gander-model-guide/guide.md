# Gander: the dimensional model

## When to use

Read this before answering questions about data quality in a Gander database: scores by database, table, column or quality dimension, which issues were found, which tests failed, and how any of it changed over time. Query the `dim` and `fact` schemas. The `core` and `meta` schemas are Gander's working state; don't report from them. Also read this before running Gander or writing and locking its tests.

| Question about | Fact |
| --- | --- |
| Which issues exist, how many records they affect | `report.issue` (`fact.issue` without dismissed ones) |
| Which tests ran, passed or failed | `fact.test_result` |
| How many records a column has, its profile, and so a score | `fact.column_profile` |
| A ready-made score per column, run and dimension | `report.column_score` (a view) |

There is no score fact. A score is derived from `report.issue` and `fact.column_profile`.

Two more views answer questions about the current state:

- `report.schema_change`: columns added, dropped or retyped between profiles (`IsLatest` marks the newest comparison).
- `report.table_tag`: each tagged table's `BusinessDomain` and `Owner`; join on database, schema and table.
- `report.dismissed_issue`: profiling issues the owner marked as expected.
- `report.test_definition`: every test now, with `IsActive`, `IsLocked` and `IsHandWritten`.

## Health check

When asked how the data is doing, run these and summarise: what failed, what is new, what to fix first.

```sql
-- 1. tests that did not pass in the latest runs
select c.DatabaseName, c.SchemaName, c.TableName, c.ColumnName, t.IssueTypeName, s.ResultStatusName, r.ResultMessage
from gander.fact.test_result as r
join gander.dim.run as u on u.RunKey = r.RunKey and u.IsLatest
join gander.dim.column as c on c.ColumnKey = r.ColumnKey
join gander.dim.issue_type as t on t.IssueTypeKey = r.IssueTypeKey
join gander.dim.result_status as s on s.ResultStatusKey = r.ResultStatusKey
where s.ResultStatusName <> 'Passed'
order by s.ResultStatusName, c.TableName;

-- 2. the issues affecting the most records, with what to do about them
select c.DatabaseName, c.TableName, c.ColumnName, t.IssueTypeName, i.Prevalence, t.SuggestedAction
from gander.report.issue as i
join gander.dim.run as u on u.RunKey = i.RunKey and u.IsLatest
join gander.dim.column as c on c.ColumnKey = i.ColumnKey
join gander.dim.issue_type as t on t.IssueTypeKey = i.IssueTypeKey
order by i.Prevalence desc limit 20;

-- 3. tables that changed shape since the previous profile
select * from gander.report.schema_change where IsLatest;
```

Say when the latest run was (`select max(StartedAt) from gander.dim.run`), so old results are not taken for today's.

## Running Gander

Ask before starting a run: it costs compute. Runs are MotherDuck Flights owned by the account that deployed Gander, and only that account can run them.

```sql
select flight_id, flight_name, owner_name from MD_LIST_FLIGHTS() where flight_name like 'gander-%';
-- gander-run tests and scores; gander-reprofile also re-profiles and regenerates tests
select * from MD_RUN_FLIGHT(flight_id := '<id>', config := MAP {'TABLE_GROUP_ID': '<database>'});
```

## Writing and locking tests

Tests are rows in `core.test_definitions`. Writing them needs write access to the Gander database, which a share does not give.

- Change or switch off a generated test and set `lock_refresh = 'Y'`, or the next re-profile replaces it.
- Put hand-written tests in their own suite (`core.test_suites`, with `table_group_id` set to the database). Regeneration never touches them.
- `select test_type, test_scope, default_parm_columns, default_parm_prompts from gander.meta.test_types` lists what each type needs.
- `Condition_Flag` takes an expression in `custom_query` that is true for a bad row; `threshold_value` is the number of bad rows allowed.
- Show the SQL and get agreement before inserting or changing a test, then try it on its own suite first.

## Dismissing issues and tagging tables

Both need write access and agreement first. `core.dismissed_issues` (database_name, schema_name, table_name, column_name, issue_type_id, reason) hides a profiling issue and removes it from scores at once. `core.table_tags` (database_name, schema_name, table_name, business_domain, owner) has one row per table: use `insert or replace`.

## Scores

- A column's **good-data share** in a quality dimension is `product(1 - Prevalence)` over its issues in that dimension, or 1 if it has none. It is a product, not a sum: one record can be hit by several issues, so prevalences don't add up.
- The `All` dimension is the same product over every issue, ignoring the dimension.
- A group's score is the record-weighted average of its columns' good-data shares: `sum(RecordCount * GoodShare) / sum(RecordCount)`. **Pitfall:** never average percentages across columns without weighting by records.
- Profiling and testing are scored separately (`dim.run.RunType`: `Profiling` or `Testing`). Overall score = profiling score x testing score.
- Always filter to the latest run with `dim.run.IsLatest`, or to a date, or you will mix several runs.
- Affected records for a column are `RecordCount * (1 - GoodShare)`.

```sql
with dims as (
  select distinct QualityDimensionName from gander.dim.issue_type where IssueTypeKey > 0
), good as (
  select i.ColumnKey, t.QualityDimensionName, product(1 - i.Prevalence) as GoodShare
  from gander.report.issue as i
  join gander.dim.run as r on r.RunKey = i.RunKey and r.IsLatest and r.RunType = 'Profiling'
  join gander.dim.issue_type as t on t.IssueTypeKey = i.IssueTypeKey
  group by all
)
select c.DatabaseName, d.QualityDimensionName,
       sum(p.RecordCount * coalesce(g.GoodShare, 1)) / sum(p.RecordCount) as Score
from gander.fact.column_profile as p
join gander.dim.run as r on r.RunKey = p.RunKey and r.IsLatest
join gander.dim.column as c on c.ColumnKey = p.ColumnKey
cross join dims as d
left join good as g on g.ColumnKey = p.ColumnKey and g.QualityDimensionName = d.QualityDimensionName
group by all;
```

The cross join to `dims` gives every column a row in every dimension, so clean columns count as 1. For the testing score, use `RunType = 'Testing'` in `good` and take the denominator from the columns that have results in the latest test run.

## Dimensions

| Table | Grain and key | Notes |
| --- | --- | --- |
| `dim.column` | One column. `ColumnKey` | Denormalised: also carries `TableName`, `SchemaName`, `DatabaseName`, `Environment` and the table group (`TableGroupId`), so roll up to a table or database by grouping on those. Table-level results point at a `(Table)` column member. `IsPii` flags columns whose values should not be shown. `IsCriticalDataElement` flags the columns the owner listed as most important; filter on it to score only those. |
| `dim.issue_type` | One anomaly type or test type. `IssueTypeKey` | Plain-English `Description`, `IssueLikelihood`, and the only home of `QualityDimensionName` and `ImpactDimensionName`. |
| `dim.test` | One test definition, with its suite. `TestKey` | Suite, severity, threshold. `-2` Not applicable is the member for profiling issues. |
| `dim.run` | One run. `RunKey` | `RunType` is `Profiling` or `Testing`. `IsLatest` marks the newest run of each type for each database. |
| `dim.result_status` | Passed, Failed, Warning, Error, Skipped | |
| `dim.date`, `dim.time` | One day; one minute of the day. `Date`, `Time` are the keys | Joined once per role: `ProfiledDate`/`ProfiledTime`, `FlaggedDate`/`FlaggedTime`, `TestedDate`/`TestedTime`. Calendar facts only (year, quarter, month, day, day name, hour, am/pm and so on). There are no week, weekend or fiscal columns, because those differ between organisations. |

Join a fact to each dimension on its key column. Every dimension with a generated key has a `-1` Unknown row, so inner joins don't drop fact rows. No fact key is null.

## Evidence

- **Testing issue:** the measure and message are on the `fact.test_result` row with the same column, test and run.
- **Profiling issue:** `fact.issue.Detail` is the anomaly's detail text.
- **Column profile:** `fact.column_profile` has the counts, `AvgLength`, `MinValue`, `MaxValue` and `FrequentValues`. The three values are null for PII columns.
- `Detail`, `ResultMessage`, `MeasureSql`, `MinValue`, `MaxValue` and `FrequentValues` are text held on the fact on purpose: one value per row, so a dimension would have a single attribute.

## Pitfalls

- **Surrogate keys are meaningless integers** that can change after a full rebuild. Never store them outside the database; use the business keys.
- **No history on dimensions.** They are Type 1 and show current values. History lives in the facts, one set of rows per run.
- **PII:** the values of columns with `IsPii` are not to be shown.
- **Day-one scores are flattering.** Generated tests take their thresholds from current data.

## Sources and checks

Diagrams: [docs/08-modelling/erd.md](../../docs/08-modelling/erd.md) and one Sun Model per fact in the same folder.
