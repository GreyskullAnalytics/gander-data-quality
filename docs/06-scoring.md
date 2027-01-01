# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Scoring

[Home](../README.md) > [Docs](00-index.md) > Scoring

How an anomaly or a failed test becomes a number. The method is TestGen's; Gander implements it in DuckDB and keeps history.

## Steps

1. **Issue prevalence.** Each anomaly found, and each failed test type on a column, gets a prevalence from its type's formula (for example, the share of a column's values affected), multiplied by that type's risk factor and capped between 0 and 1.
2. **Good-data share per column.** For a column and a dimension, the share of good data is the product of `(1 - prevalence)` over every issue in that dimension. A column with no issues scores 1. The `All` row uses every issue.
3. **Roll-up.** Table and group scores are the average of column shares weighted by record count.
4. **Two sources.** *Profiling* comes from anomalies, *testing* from failed tests. The **overall** score is profiling multiplied by testing (a missing side counts as 1).

Dimensions: Accuracy, Completeness, Consistency, Timeliness, Uniqueness, Validity, plus `All`.

## Reading a score

- 1.0 is clean. Scores are close to 1 on healthy data, so look at the fourth decimal and at trends, not just the headline.
- A change in score between runs is the signal. One number on its own says little.
- Early testing scores are not informative. Generated tests take their thresholds from current data, so they pass on day one. The testing score starts to mean something once data changes, or once you add tests that state what *should* be true.

## History

Every run appends rows with a new `score_run_id`. Rows from before history existed carry `baseline`. The `*_latest` views show only the newest run of each table group:

```sql
SELECT scored_at, dq_dimension, round(overall_score, 4) AS overall
FROM gander.core.dq_scores
WHERE table_group_id = 'your_table_group' AND scope = 'group' AND dq_dimension = 'All'
ORDER BY scored_at;
```

## Which test runs count

For each suite in the table group, only the latest completed run. Run a suite again and its old run stops counting; its results are kept.

---
Previous: [Configuration](05-configuration.md) | Next: [Deployment](09-deployment.md)
