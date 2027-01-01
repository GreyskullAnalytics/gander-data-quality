# <img src="images/gander-logo.png" width="40" height="40" align="absmiddle" alt="Gander logo"/> Data model

[Home](../README.md) > [Docs](00-index.md) > Data model

Everything Gander knows lives in one MotherDuck database (default name `gander`), in five schemas: `meta` and `core` below, then `dim`, `fact` and `report`, which are built from `core` for reporting.

- `meta` holds the test and anomaly *templates* loaded from TestGen by [gander-metadata-loader](04-flights/01-metadata-loader.md). It is replaced on every load. Do not edit it.
- `core` holds *your* state: what to scan, what was found, what was tested, and the scores. [`gander_setup.py`](../setup/gander_setup.py) creates it.

- `dim`, `fact` and `report` are the reporting star schema, rebuilt by [gander-model](04-flights/08-model.md) after each run. See [the model diagrams](08-modelling/erd.md). The Dive reads only these.

The `*_latest` views (`dq_scores_latest`, `dq_column_scores_latest`, `dq_issue_prevalence_latest`) show only the newest scoring run of each table group. Point dashboards at those.

## core tables

### core.critical_data_elements

The columns you say matter most. You fill it in with SQL; nothing else writes to it. The model flags those columns (`dim.column.IsCriticalDataElement`) and the Dive offers a "Critical columns only" toggle that scores just them.

| Column | Type |
|---|---|
| `database_name` | `VARCHAR` |
| `schema_name` | `VARCHAR` |
| `table_name` | `VARCHAR` |
| `column_name` | `VARCHAR` |
| `marked_at` | `TIMESTAMP DEFAULT(CAST(current_timestamp AS TIMESTAMP))` |

```sql
INSERT INTO gander.core.critical_data_elements (database_name, schema_name, table_name, column_name)
VALUES ('sales_clean', 'main', 'customers', 'email');
```

The change shows up after the next model run. Remove a row to unmark a column.

### core.data_sources

Databases Gander may scan, and how to attach them (shares use a URL).

| Column | Type |
|---|---|
| `database_name` | `VARCHAR PRIMARY KEY` |
| `attach_url` | `VARCHAR` |
| `description` | `VARCHAR` |

### core.dq_column_scores

Good-data share per column and dimension, per scoring run.

| Column | Type |
|---|---|
| `scored_at` | `TIMESTAMP` |
| `table_group_id` | `VARCHAR` |
| `source` | `VARCHAR` |
| `schema_name` | `VARCHAR` |
| `table_name` | `VARCHAR` |
| `column_name` | `VARCHAR` |
| `dq_dimension` | `VARCHAR` |
| `record_ct` | `BIGINT` |
| `issue_ct` | `INTEGER` |
| `good_data_pct` | `DOUBLE` |
| `score_run_id` | `VARCHAR` |

### core.dq_issue_prevalence

Every issue (anomaly or test failure) with its prevalence, per scoring run.

| Column | Type |
|---|---|
| `scored_at` | `TIMESTAMP` |
| `source` | `VARCHAR` |
| `run_id` | `VARCHAR` |
| `table_group_id` | `VARCHAR` |
| `suite_id` | `VARCHAR` |
| `schema_name` | `VARCHAR` |
| `table_name` | `VARCHAR` |
| `column_name` | `VARCHAR` |
| `issue_key` | `VARCHAR` |
| `issue_name` | `VARCHAR` |
| `dq_dimension` | `VARCHAR` |
| `impact_dimension` | `VARCHAR` |
| `record_ct` | `BIGINT` |
| `prevalence` | `DOUBLE` |
| `engine_version` | `VARCHAR` |
| `score_run_id` | `VARCHAR` |

### core.dq_scores

Group and table scores per dimension, per scoring run.

| Column | Type |
|---|---|
| `scored_at` | `TIMESTAMP` |
| `table_group_id` | `VARCHAR` |
| `scope` | `VARCHAR` |
| `scope_name` | `VARCHAR` |
| `dq_dimension` | `VARCHAR` |
| `profiling_score` | `DOUBLE` |
| `testing_score` | `DOUBLE` |
| `overall_score` | `DOUBLE` |
| `score_run_id` | `VARCHAR` |

### core.profile_anomaly_results

Hygiene anomalies the anomaly engine found in a profile run.

| Column | Type |
|---|---|
| `profile_run_id` | `VARCHAR` |
| `table_group_id` | `VARCHAR` |
| `anomaly_id` | `VARCHAR` |
| `anomaly_type` | `VARCHAR` |
| `issue_likelihood` | `VARCHAR` |
| `schema_name` | `VARCHAR` |
| `table_name` | `VARCHAR` |
| `column_name` | `VARCHAR` |
| `column_type` | `VARCHAR` |
| `db_data_type` | `VARCHAR` |
| `detail` | `VARCHAR` |
| `impact_dimension` | `VARCHAR` |
| `engine_version` | `VARCHAR` |
| `created_at` | `TIMESTAMP` |

### core.profile_frequent_values

The most frequent values of each column, one row per value.

| Column | Type |
|---|---|
| `profile_run_id` | `VARCHAR` |
| `table_group_id` | `VARCHAR` |
| `schema_name` | `VARCHAR` |
| `table_name` | `VARCHAR` |
| `column_name` | `VARCHAR` |
| `value` | `VARCHAR` |
| `value_ct` | `BIGINT` |
| `value_rank` | `BIGINT` |
| `other_distinct_ct` | `BIGINT` |
| `sample_value_ct` | `BIGINT` |
| `distinct_value_hash` | `VARCHAR` |

### core.profile_results

One row per column per profiling run: statistics, patterns, frequent values, classification.

| Column | Type |
|---|---|
| `profile_run_id` | `VARCHAR` |
| `table_group_id` | `VARCHAR` |
| `database_name` | `VARCHAR` |
| `schema_name` | `VARCHAR` |
| `table_name` | `VARCHAR` |
| `column_name` | `VARCHAR` |
| `position` | `INTEGER` |
| `column_type` | `VARCHAR` |
| `db_data_type` | `VARCHAR` |
| `general_type` | `VARCHAR` |
| `logical_type` | `VARCHAR` |
| `run_date` | `TIMESTAMP` |
| `sample_percent` | `DOUBLE` |
| `profiling_error` | `VARCHAR` |
| `record_ct` | `BIGINT` |
| `value_ct` | `BIGINT` |
| `distinct_value_ct` | `BIGINT` |
| `null_value_ct` | `BIGINT` |
| `min_length` | `BIGINT` |
| `max_length` | `BIGINT` |
| `zero_value_ct` | `BIGINT` |
| `distinct_std_value_ct` | `BIGINT` |
| `sample_value_ct` | `BIGINT` |
| `zero_length_ct` | `BIGINT` |
| `lead_space_ct` | `BIGINT` |
| `quoted_value_ct` | `BIGINT` |
| `includes_digit_ct` | `BIGINT` |
| `filled_value_ct` | `BIGINT` |
| `upper_case_ct` | `BIGINT` |
| `lower_case_ct` | `BIGINT` |
| `non_alpha_ct` | `BIGINT` |
| `non_printing_ct` | `BIGINT` |
| `numeric_ct` | `BIGINT` |
| `date_ct` | `BIGINT` |
| `embedded_space_ct` | `BIGINT` |
| `pattern_ct_0` | `BIGINT` |
| `pattern_ct_1` | `BIGINT` |
| `pattern_ct_2` | `BIGINT` |
| `pattern_ct_3` | `BIGINT` |
| `pattern_ct_4` | `BIGINT` |
| `distinct_pattern_ct` | `BIGINT` |
| `sample_pattern_value_ct` | `BIGINT` |
| `before_1yr_date_ct` | `BIGINT` |
| `before_5yr_date_ct` | `BIGINT` |
| `before_20yr_date_ct` | `BIGINT` |
| `before_100yr_date_ct` | `BIGINT` |
| `within_1yr_date_ct` | `BIGINT` |
| `within_1mo_date_ct` | `BIGINT` |
| `future_date_ct` | `BIGINT` |
| `distant_future_date_ct` | `BIGINT` |
| `date_days_present` | `BIGINT` |
| `date_weeks_present` | `BIGINT` |
| `date_months_present` | `BIGINT` |
| `boolean_true_ct` | `BIGINT` |
| `avg_length` | `DOUBLE` |
| `avg_embedded_spaces` | `DOUBLE` |
| `min_value` | `DOUBLE` |
| `min_value_over_0` | `DOUBLE` |
| `max_value` | `DOUBLE` |
| `avg_value` | `DOUBLE` |
| `stdev_value` | `DOUBLE` |
| `percentile_25` | `DOUBLE` |
| `percentile_50` | `DOUBLE` |
| `percentile_75` | `DOUBLE` |
| `fractional_sum` | `DOUBLE` |
| `sum_value` | `DOUBLE` |
| `min_text` | `VARCHAR` |
| `max_text` | `VARCHAR` |
| `std_pattern_match` | `VARCHAR` |
| `pattern_0` | `VARCHAR` |
| `pattern_1` | `VARCHAR` |
| `pattern_2` | `VARCHAR` |
| `pattern_3` | `VARCHAR` |
| `pattern_4` | `VARCHAR` |
| `multiset_hash` | `VARCHAR` |
| `epoch_sum` | `VARCHAR` |
| `min_date` | `TIMESTAMP` |
| `max_date` | `TIMESTAMP` |
| `frequent_values` | `STRUCT("value" VARCHAR, ct BIGINT)[]` |
| `frequent_patterns` | `STRUCT("value" VARCHAR, ct BIGINT)[]` |
| `functional_data_type` | `VARCHAR` |
| `functional_table_type` | `VARCHAR` |
| `datatype_suggestion` | `VARCHAR` |
| `pii_flag` | `VARCHAR` |
| `id` | `VARCHAR` |
| `mixed_case_ct` | `BIGINT` |

### core.profile_runs

One row per profiling run of a table group.

| Column | Type |
|---|---|
| `profile_run_id` | `VARCHAR` |
| `table_group_id` | `VARCHAR` |
| `started_at` | `TIMESTAMP` |
| `ended_at` | `TIMESTAMP` |
| `status` | `VARCHAR` |
| `table_ct` | `INTEGER` |
| `column_ct` | `INTEGER` |
| `error_ct` | `INTEGER` |
| `sample_percent` | `DOUBLE` |
| `engine_version` | `VARCHAR` |

### core.table_groups

What to scan: one database, its schemas, and which tables to leave out.

| Column | Type |
|---|---|
| `table_group_id` | `VARCHAR PRIMARY KEY` |
| `name` | `VARCHAR` |
| `database_name` | `VARCHAR` |
| `schema_name` | `VARCHAR` |
| `tables_filter` | `VARCHAR` |
| `created_at` | `TIMESTAMP DEFAULT(CAST(current_timestamp AS TIMESTAMP))` |
| `tables_exclude` | `VARCHAR` |
| `environment` | `VARCHAR` |

### core.test_definitions

One row per test: what to check, where, and the thresholds.

| Column | Type |
|---|---|
| `id` | `VARCHAR PRIMARY KEY` |
| `suite_id` | `VARCHAR` |
| `test_type` | `VARCHAR` |
| `database_name` | `VARCHAR` |
| `schema_name` | `VARCHAR` |
| `table_name` | `VARCHAR` |
| `column_name` | `VARCHAR` |
| `threshold_value` | `VARCHAR` |
| `subset_condition` | `VARCHAR` |
| `baseline_value` | `VARCHAR` |
| `baseline_ct` | `VARCHAR` |
| `baseline_value_ct` | `VARCHAR` |
| `baseline_unique_ct` | `VARCHAR` |
| `baseline_sum` | `VARCHAR` |
| `baseline_avg` | `VARCHAR` |
| `baseline_sd` | `VARCHAR` |
| `lower_tolerance` | `VARCHAR` |
| `upper_tolerance` | `VARCHAR` |
| `severity` | `VARCHAR` |
| `test_active` | `BOOLEAN DEFAULT(true)` |
| `created_at` | `TIMESTAMP DEFAULT(CAST(current_timestamp AS TIMESTAMP))` |
| `table_group_id` | `VARCHAR` |
| `profile_run_id` | `VARCHAR` |
| `last_auto_gen_date` | `TIMESTAMP` |
| `profiling_as_of_date` | `TIMESTAMP` |
| `lock_refresh` | `VARCHAR DEFAULT('N')` |
| `skip_errors` | `INTEGER DEFAULT(0)` |
| `groupby_names` | `VARCHAR` |
| `having_condition` | `VARCHAR` |
| `match_schema_name` | `VARCHAR` |
| `match_table_name` | `VARCHAR` |
| `match_column_names` | `VARCHAR` |
| `match_subset_condition` | `VARCHAR` |
| `match_groupby_names` | `VARCHAR` |
| `match_having_condition` | `VARCHAR` |
| `custom_query` | `VARCHAR` |
| `window_date_column` | `VARCHAR` |
| `window_days` | `VARCHAR` |

### core.test_results

One row per test per run.

| Column | Type |
|---|---|
| `run_id` | `VARCHAR` |
| `test_definition_id` | `VARCHAR` |
| `test_type` | `VARCHAR` |
| `database_name` | `VARCHAR` |
| `schema_name` | `VARCHAR` |
| `table_name` | `VARCHAR` |
| `column_name` | `VARCHAR` |
| `result_status` | `VARCHAR` |
| `result_code` | `INTEGER` |
| `result_measure` | `VARCHAR` |
| `threshold_value` | `VARCHAR` |
| `severity` | `VARCHAR` |
| `result_message` | `VARCHAR` |
| `measure_sql` | `VARCHAR` |
| `tested_at` | `TIMESTAMP` |

### core.test_runs

One row per run of a suite, with counts by outcome.

| Column | Type |
|---|---|
| `run_id` | `VARCHAR PRIMARY KEY` |
| `suite_id` | `VARCHAR` |
| `started_at` | `TIMESTAMP` |
| `ended_at` | `TIMESTAMP` |
| `status` | `VARCHAR` |
| `test_ct` | `INTEGER` |
| `passed_ct` | `INTEGER` |
| `failed_ct` | `INTEGER` |
| `warning_ct` | `INTEGER` |
| `error_ct` | `INTEGER` |
| `skipped_ct` | `INTEGER` |
| `engine_version` | `VARCHAR` |

### core.test_suites

A named set of tests, linked to a table group.

| Column | Type |
|---|---|
| `suite_id` | `VARCHAR PRIMARY KEY` |
| `suite_name` | `VARCHAR` |
| `description` | `VARCHAR` |
| `created_at` | `TIMESTAMP DEFAULT(CAST(current_timestamp AS TIMESTAMP))` |
| `table_group_id` | `VARCHAR` |

### core.variant_codings

Lookup used by the anomaly screens.

| Column | Type |
|---|---|
| `value_type` | `VARCHAR` |
| `check_values` | `VARCHAR` |

`core.table_groups` also gets a `discovered` column (added by setup, and by the discover flight if missing). `core.schema_version` records the setup version.

## meta tables

- `meta.anomaly_type_lookups`: `id`, `test_id`, `test_type`, `sql_flavor`, `lookup_type`, `lookup_query`, `error_type`
- `meta.anomaly_types`: 16 columns
- `meta.load_log`: `loaded_at`, `source_repo`, `source_commit`, `counts`
- `meta.source_files`: `path`, `kind`, `sha256`, `content`
- `meta.test_type_cat_conditions`: `id`, `test_type`, `sql_flavor`, `measure`, `test_operator`, `test_condition`
- `meta.test_type_lookups`: `id`, `test_id`, `test_type`, `sql_flavor`, `lookup_type`, `lookup_query`, `error_type`, `lookup_redactable_columns`
- `meta.test_type_templates`: `id`, `test_type`, `sql_flavor`, `template`
- `meta.test_types`: 38 columns

The loader converts TestGen's PostgreSQL once and stores the DuckDB text in extra columns, so the engines never translate at run time:

- `meta.source_files.duck_sql`
- `meta.test_types.default_parm_values_duck` and `selection_criteria_duck`
- `meta.anomaly_types.anomaly_criteria_duck` and `detail_expression_duck`

All `meta` columns are stored as text, so a template change in TestGen never breaks a load.

## dim, fact and report

| Table | What it is |
|---|---|
| `dim.column` | One row per column profiled, with its table, schema and database |
| `dim.run` | One row per profiling or testing run, with `IsLatest` |
| `dim.issue_type` | Anomaly and test types, with their quality dimension |
| `dim.test` | Test definitions and their suites |
| `dim.result_status` | Passed, Failed, Warning, Error, Skipped |
| `dim.date`, `dim.time` | Calendar and time of day. `dim.date` spans the first to the last year found in the data |
| `fact.column_profile` | One row per column per profiling run |
| `fact.issue` | One row per anomaly found |
| `fact.test_result` | One row per test result |
| `report.column_score` | Good-data share per column, quality dimension and run, derived from the facts |

Keys are integer surrogates named `<Thing>Key`. `-1` is the Unknown member and `-2` is Not applicable.

---
Previous: [Concepts](02-concepts.md) | Next: [Scoring](06-scoring.md)
