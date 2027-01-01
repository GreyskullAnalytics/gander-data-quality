#!/usr/bin/env python3
"""Gander setup: creates (or upgrades) the MotherDuck database Gander keeps its state in.

One idempotent script, no Terraform and no other tooling. Safe to run again at any time: tables are only
created when missing and views are replaced.

    export MOTHERDUCK_TOKEN=...            # a MotherDuck token with write access
    python gander_setup.py                 # creates database "gander"
    python gander_setup.py --db dq         # or any database name
    python gander_setup.py --source prod_raw=md:_share/prod_raw/<id> --source sales      # also register data sources

After this, run the `gander-metadata-loader` flight once to load the test and anomaly templates.

Gander is a reimagining of DataKitchen TestGen (Apache 2.0). Modified by Gander. See NOTICE.
"""
import argparse
import re
import sys

import duckdb

SCHEMA_VERSION = 1

CORE_TABLES = [
    "CREATE TABLE IF NOT EXISTS core.data_sources(database_name VARCHAR PRIMARY KEY, attach_url VARCHAR, description VARCHAR)",
    "CREATE TABLE IF NOT EXISTS core.dq_column_scores(scored_at TIMESTAMP, table_group_id VARCHAR, \"source\" VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, dq_dimension VARCHAR, record_ct BIGINT, issue_ct INTEGER, good_data_pct DOUBLE, score_run_id VARCHAR)",
    "CREATE TABLE IF NOT EXISTS core.dq_issue_prevalence(scored_at TIMESTAMP, \"source\" VARCHAR, run_id VARCHAR, table_group_id VARCHAR, suite_id VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, issue_key VARCHAR, issue_name VARCHAR, dq_dimension VARCHAR, impact_dimension VARCHAR, record_ct BIGINT, prevalence DOUBLE, engine_version VARCHAR, score_run_id VARCHAR)",
    "CREATE TABLE IF NOT EXISTS core.dq_scores(scored_at TIMESTAMP, table_group_id VARCHAR, \"scope\" VARCHAR, scope_name VARCHAR, dq_dimension VARCHAR, profiling_score DOUBLE, testing_score DOUBLE, overall_score DOUBLE, score_run_id VARCHAR)",
    "CREATE TABLE IF NOT EXISTS core.profile_anomaly_results(profile_run_id VARCHAR, table_group_id VARCHAR, anomaly_id VARCHAR, anomaly_type VARCHAR, issue_likelihood VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, column_type VARCHAR, db_data_type VARCHAR, detail VARCHAR, impact_dimension VARCHAR, engine_version VARCHAR, created_at TIMESTAMP)",
    "CREATE TABLE IF NOT EXISTS core.profile_frequent_values(profile_run_id VARCHAR, table_group_id VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, \"value\" VARCHAR, value_ct BIGINT, value_rank BIGINT, other_distinct_ct BIGINT, sample_value_ct BIGINT, distinct_value_hash VARCHAR)",
    "CREATE TABLE IF NOT EXISTS core.profile_results(profile_run_id VARCHAR, table_group_id VARCHAR, database_name VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, \"position\" INTEGER, column_type VARCHAR, db_data_type VARCHAR, general_type VARCHAR, logical_type VARCHAR, run_date TIMESTAMP, sample_percent DOUBLE, profiling_error VARCHAR, record_ct BIGINT, value_ct BIGINT, distinct_value_ct BIGINT, null_value_ct BIGINT, min_length BIGINT, max_length BIGINT, zero_value_ct BIGINT, distinct_std_value_ct BIGINT, sample_value_ct BIGINT, zero_length_ct BIGINT, lead_space_ct BIGINT, quoted_value_ct BIGINT, includes_digit_ct BIGINT, filled_value_ct BIGINT, upper_case_ct BIGINT, lower_case_ct BIGINT, non_alpha_ct BIGINT, non_printing_ct BIGINT, numeric_ct BIGINT, date_ct BIGINT, embedded_space_ct BIGINT, pattern_ct_0 BIGINT, pattern_ct_1 BIGINT, pattern_ct_2 BIGINT, pattern_ct_3 BIGINT, pattern_ct_4 BIGINT, distinct_pattern_ct BIGINT, sample_pattern_value_ct BIGINT, before_1yr_date_ct BIGINT, before_5yr_date_ct BIGINT, before_20yr_date_ct BIGINT, before_100yr_date_ct BIGINT, within_1yr_date_ct BIGINT, within_1mo_date_ct BIGINT, future_date_ct BIGINT, distant_future_date_ct BIGINT, date_days_present BIGINT, date_weeks_present BIGINT, date_months_present BIGINT, boolean_true_ct BIGINT, avg_length DOUBLE, avg_embedded_spaces DOUBLE, min_value DOUBLE, min_value_over_0 DOUBLE, max_value DOUBLE, avg_value DOUBLE, stdev_value DOUBLE, percentile_25 DOUBLE, percentile_50 DOUBLE, percentile_75 DOUBLE, fractional_sum DOUBLE, sum_value DOUBLE, min_text VARCHAR, max_text VARCHAR, std_pattern_match VARCHAR, pattern_0 VARCHAR, pattern_1 VARCHAR, pattern_2 VARCHAR, pattern_3 VARCHAR, pattern_4 VARCHAR, multiset_hash VARCHAR, epoch_sum VARCHAR, min_date TIMESTAMP, max_date TIMESTAMP, frequent_values STRUCT(\"value\" VARCHAR, ct BIGINT)[], frequent_patterns STRUCT(\"value\" VARCHAR, ct BIGINT)[], functional_data_type VARCHAR, functional_table_type VARCHAR, datatype_suggestion VARCHAR, pii_flag VARCHAR, id VARCHAR, mixed_case_ct BIGINT)",
    "CREATE TABLE IF NOT EXISTS core.profile_runs(profile_run_id VARCHAR, table_group_id VARCHAR, started_at TIMESTAMP, ended_at TIMESTAMP, status VARCHAR, table_ct INTEGER, column_ct INTEGER, error_ct INTEGER, sample_percent DOUBLE, engine_version VARCHAR)",
    "CREATE TABLE IF NOT EXISTS core.critical_data_elements(database_name VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, marked_at TIMESTAMP DEFAULT(CAST(current_timestamp AS TIMESTAMP)))",
    "CREATE TABLE IF NOT EXISTS core.dismissed_issues(database_name VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, issue_type_id VARCHAR, reason VARCHAR, dismissed_at TIMESTAMP DEFAULT(CAST(current_timestamp AS TIMESTAMP)), PRIMARY KEY(database_name, schema_name, table_name, column_name, issue_type_id))",
    "CREATE TABLE IF NOT EXISTS core.table_tags(database_name VARCHAR, schema_name VARCHAR, table_name VARCHAR, business_domain VARCHAR, owner VARCHAR, PRIMARY KEY(database_name, schema_name, table_name))",
    "CREATE TABLE IF NOT EXISTS core.table_groups(table_group_id VARCHAR PRIMARY KEY, \"name\" VARCHAR, database_name VARCHAR, schema_name VARCHAR, tables_filter VARCHAR, created_at TIMESTAMP DEFAULT(CAST(current_timestamp AS TIMESTAMP)), tables_exclude VARCHAR, environment VARCHAR, discovered BOOLEAN DEFAULT(false))",
    "CREATE TABLE IF NOT EXISTS core.test_definitions(id VARCHAR PRIMARY KEY, suite_id VARCHAR, test_type VARCHAR, database_name VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, threshold_value VARCHAR, subset_condition VARCHAR, baseline_value VARCHAR, baseline_ct VARCHAR, baseline_value_ct VARCHAR, baseline_unique_ct VARCHAR, baseline_sum VARCHAR, baseline_avg VARCHAR, baseline_sd VARCHAR, lower_tolerance VARCHAR, upper_tolerance VARCHAR, severity VARCHAR, test_active BOOLEAN DEFAULT(true), created_at TIMESTAMP DEFAULT(CAST(current_timestamp AS TIMESTAMP)), table_group_id VARCHAR, profile_run_id VARCHAR, last_auto_gen_date TIMESTAMP, profiling_as_of_date TIMESTAMP, lock_refresh VARCHAR DEFAULT('N'), skip_errors INTEGER DEFAULT(0), groupby_names VARCHAR, having_condition VARCHAR, match_schema_name VARCHAR, match_table_name VARCHAR, match_column_names VARCHAR, match_subset_condition VARCHAR, match_groupby_names VARCHAR, match_having_condition VARCHAR, custom_query VARCHAR, window_date_column VARCHAR, window_days VARCHAR, history_calculation VARCHAR, history_calculation_upper VARCHAR, history_lookback INTEGER)",
    "CREATE TABLE IF NOT EXISTS core.test_results(run_id VARCHAR, test_definition_id VARCHAR, test_type VARCHAR, database_name VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, result_status VARCHAR, result_code INTEGER, result_measure VARCHAR, threshold_value VARCHAR, severity VARCHAR, result_message VARCHAR, measure_sql VARCHAR, tested_at TIMESTAMP)",
    "CREATE TABLE IF NOT EXISTS core.test_runs(run_id VARCHAR PRIMARY KEY, suite_id VARCHAR, started_at TIMESTAMP, ended_at TIMESTAMP, status VARCHAR, test_ct INTEGER, passed_ct INTEGER, failed_ct INTEGER, warning_ct INTEGER, error_ct INTEGER, skipped_ct INTEGER, engine_version VARCHAR)",
    "CREATE TABLE IF NOT EXISTS core.test_suites(suite_id VARCHAR PRIMARY KEY, suite_name VARCHAR, description VARCHAR, created_at TIMESTAMP DEFAULT(CAST(current_timestamp AS TIMESTAMP)), table_group_id VARCHAR)",
    "CREATE TABLE IF NOT EXISTS core.variant_codings(value_type VARCHAR, check_values VARCHAR)"
]

VIEWS = [
    "CREATE OR REPLACE VIEW core.dq_column_scores_latest AS SELECT * FROM core.dq_column_scores WHERE (score_run_id = (SELECT arg_max(score_run_id, scored_at) FROM core.dq_column_scores AS x WHERE (x.table_group_id = dq_column_scores.table_group_id)))",
    "CREATE OR REPLACE VIEW core.dq_issue_prevalence_latest AS SELECT * FROM core.dq_issue_prevalence WHERE (score_run_id = (SELECT arg_max(score_run_id, scored_at) FROM core.dq_issue_prevalence AS x WHERE (x.table_group_id = dq_issue_prevalence.table_group_id)))",
    "CREATE OR REPLACE VIEW core.dq_scores_latest AS SELECT * FROM core.dq_scores WHERE (score_run_id = (SELECT arg_max(score_run_id, scored_at) FROM core.dq_scores AS x WHERE (x.table_group_id = dq_scores.table_group_id)))"
]


def ident(name):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        raise SystemExit(f"database name {name!r} must be letters, digits and underscores, starting with a letter or underscore")
    return name


def parse_source(text):
    name, _, url = text.partition("=")
    name = ident(name.strip())
    return name, (url.strip() or f"md:{name}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Create or upgrade the Gander database in MotherDuck.")
    ap.add_argument("--db", default="gander", help="database to create (default: gander)")
    ap.add_argument("--source", action="append", default=[], metavar="NAME[=ATTACH_URL]",
                    help="register a database Gander may scan; the URL defaults to md:NAME. Repeat for several")
    args = ap.parse_args(argv)
    db = ident(args.db)

    con = duckdb.connect("md:")
    con.execute(f'CREATE DATABASE IF NOT EXISTS "{db}"')
    con.execute(f'USE "{db}"')
    for schema in ("core", "meta"):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    for ddl in CORE_TABLES:
        con.execute(ddl)
    for ddl in VIEWS:
        con.execute(ddl)
    con.execute("CREATE TABLE IF NOT EXISTS core.schema_version (version INTEGER, applied_at TIMESTAMP DEFAULT now())")
    if not con.execute("SELECT 1 FROM core.schema_version WHERE version = ?", [SCHEMA_VERSION]).fetchone():
        con.execute("INSERT INTO core.schema_version (version) VALUES (?)", [SCHEMA_VERSION])

    for text in args.source:
        name, url = parse_source(text)
        con.execute("DELETE FROM core.data_sources WHERE database_name = ?", [name])
        con.execute("INSERT INTO core.data_sources VALUES (?, ?, NULL)", [name, url])
        print(f"registered data source {name} -> {url}")

    tables = con.execute("SELECT count(*) FROM duckdb_tables() WHERE database_name = ? AND schema_name = 'core'", [db]).fetchone()[0]
    print(f"Gander database '{db}' is ready: {tables} core tables, {len(VIEWS)} views, schema version {SCHEMA_VERSION}.")
    print("Next: run the gander-metadata-loader flight once, then add a table group.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
