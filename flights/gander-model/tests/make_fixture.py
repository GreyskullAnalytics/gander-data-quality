"""Builds a small DuckDB file with Gander's core and meta tables and numbers that are easy to check by hand.

    python make_fixture.py fixture.duckdb
"""
import pathlib
import sys

import duckdb

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "setup"))
from gander_setup import CORE_TABLES  # noqa: E402

META = [
    "CREATE TABLE meta.anomaly_types(id VARCHAR, anomaly_type VARCHAR, anomaly_description VARCHAR, issue_likelihood VARCHAR, dq_dimension VARCHAR, impact_dimension VARCHAR, suggested_action VARCHAR)",
    "CREATE TABLE meta.test_types(id VARCHAR, test_type VARCHAR, test_name_short VARCHAR, test_description VARCHAR, dq_dimension VARCHAR, impact_dimension VARCHAR)",
]

ROWS = """
INSERT INTO core.table_groups(table_group_id, name, database_name, schema_name, environment) VALUES ('tg1', 'Group 1', 'srcdb', 'public', 'Dev');
INSERT INTO core.profile_runs(profile_run_id, table_group_id, started_at, ended_at, status) VALUES
  ('P1', 'tg1', '2026-01-01 10:00:00', '2026-01-01 10:05:00', 'Complete'),
  ('P2', 'tg1', '2026-01-02 11:30:00', '2026-01-02 11:35:00', 'Complete');
-- older run P1 has 90 records, the latest P2 has 100
INSERT INTO core.profile_results(profile_run_id, table_group_id, database_name, schema_name, table_name, column_name, db_data_type, functional_data_type, functional_table_type, run_date, record_ct, value_ct, null_value_ct, distinct_value_ct, avg_length, min_text, max_text, pii_flag) VALUES
  ('P1', 'tg1', 'srcdb', 'public', 'orders', 'id', 'integer', 'ID', 'transaction', '2026-01-01 10:01:00', 90, 90, 0, 90, 2.0, '1', '90', NULL),
  ('P2', 'tg1', 'srcdb', 'public', 'orders', 'id', 'integer', 'ID', 'transaction', '2026-01-02 11:31:00', 100, 100, 0, 100, 2.0, '1', '100', NULL),
  ('P2', 'tg1', 'srcdb', 'public', 'orders', 'email', 'varchar', 'Email', 'transaction', '2026-01-02 11:31:00', 100, 95, 5, 95, 12.0, 'a@x.com', 'z@x.com', 'B/EMAIL/Individual'),
  ('P2', 'tg1', 'srcdb', 'public', 'orders', 'amount', 'double', 'Measurement', 'transaction', '2026-01-02 11:31:00', 100, 100, 0, 80, 5.0, '0.5', '99.5', NULL);
INSERT INTO meta.anomaly_types VALUES
  ('1001', 'Suggested_Type', 'The column could use a narrower type', 'Likely', 'Validity', 'Usability', 'Use a narrower type'),
  ('1002', 'Non_Standard_Blanks', 'Placeholder text in place of blanks', 'Possible', 'Completeness', 'Usability', NULL);
INSERT INTO meta.test_types VALUES
  ('t1', 'Required', 'Required Entry', 'Values must be present', 'Completeness', 'Conformance'),
  ('t2', 'Unique', 'Unique Values', 'Values must not repeat', 'Uniqueness', 'Conformance'),
  ('t3', 'Row_Ct', 'Row Count', 'Table has the expected rows', 'Completeness', 'Regularity');
INSERT INTO core.profile_anomaly_results(profile_run_id, table_group_id, anomaly_id, anomaly_type, schema_name, table_name, column_name, detail) VALUES
  ('P2', 'tg1', '1001', 'Suggested_Type', 'public', 'orders', 'amount', 'Max 99.5, fits a smaller type');
INSERT INTO core.critical_data_elements(database_name, schema_name, table_name, column_name) VALUES ('srcdb', 'public', 'orders', 'email'), ('srcdb', 'public', 'orders', 'email');
INSERT INTO core.test_suites(suite_id, suite_name, table_group_id) VALUES ('s1', 'Suite A', 'tg1');
INSERT INTO core.test_definitions(id, suite_id, test_type, database_name, schema_name, table_name, column_name, threshold_value, severity) VALUES
  ('d1', 's1', 'Required', 'srcdb', 'public', 'orders', 'email', '0', 'Fail'),
  ('d2', 's1', 'Unique', 'srcdb', 'public', 'orders', 'id', '0', 'Fail'),
  ('d3', 's1', 'Row_Ct', 'srcdb', 'public', 'orders', NULL, '100', 'Warning');
INSERT INTO core.test_runs(run_id, suite_id, started_at, ended_at, status) VALUES ('T1', 's1', '2026-01-02 12:00:00', '2026-01-02 12:01:00', 'Complete');
INSERT INTO core.test_results(run_id, test_definition_id, test_type, database_name, schema_name, table_name, column_name, result_status, result_code, result_measure, threshold_value, severity, result_message, tested_at) VALUES
  ('T1', 'd1', 'Required', 'srcdb', 'public', 'orders', 'email', 'Failed', 0, '5', '0', 'Fail', '5 blank values', '2026-01-02 12:00:30'),
  ('T1', 'd2', 'Unique', 'srcdb', 'public', 'orders', 'id', 'Passed', 1, '0', '0', 'Fail', 'No duplicates', '2026-01-02 12:00:31'),
  ('T1', 'd3', 'Row_Ct', 'srcdb', 'public', 'orders', NULL, 'Failed', 0, '80', '100', 'Warning', 'Expected 100 rows', '2026-01-02 12:00:32');
-- Every issue is scored twice (S1, S2): the model keeps one copy. 'Unique' on id has no failed definition, so it gets the Unknown test.
INSERT INTO core.dq_issue_prevalence(scored_at, source, run_id, table_group_id, suite_id, schema_name, table_name, column_name, issue_key, issue_name, dq_dimension, impact_dimension, record_ct, prevalence, score_run_id) VALUES
  ('2026-01-02 13:00:00', 'profiling', 'P2', 'tg1', NULL, 'public', 'orders', 'amount', '1001', 'Suggested_Type', 'Validity', 'Usability', 100, 0.2, 'S1'),
  ('2026-01-03 09:00:00', 'profiling', 'P2', 'tg1', NULL, 'public', 'orders', 'amount', '1001', 'Suggested_Type', 'Validity', 'Usability', 100, 0.2, 'S2'),
  ('2026-01-02 13:00:00', 'profiling', 'P2', 'tg1', NULL, 'public', 'orders', 'amount', '1002', 'Non_Standard_Blanks', 'Completeness', 'Usability', 100, 0.1, 'S1'),
  ('2026-01-03 09:00:00', 'profiling', 'P2', 'tg1', NULL, 'public', 'orders', 'amount', '1002', 'Non_Standard_Blanks', 'Completeness', 'Usability', 100, 0.1, 'S2'),
  ('2026-01-02 13:00:00', 'testing', 'T1', 'tg1', 's1', 'public', 'orders', 'email', 'Required', 'Required', 'Completeness', 'Conformance', 100, 0.5, 'S1'),
  ('2026-01-03 09:00:00', 'testing', 'T1', 'tg1', 's1', 'public', 'orders', 'email', 'Required', 'Required', 'Completeness', 'Conformance', 100, 0.5, 'S2'),
  ('2026-01-03 09:00:00', 'testing', 'T1', 'tg1', 's1', 'public', 'orders', '(Table)', 'Row_Ct', 'Row_Ct', 'Completeness', 'Regularity', 100, 0.25, 'S2'),
  ('2026-01-03 09:00:00', 'testing', 'T1', 'tg1', 's1', 'public', 'orders', 'id', 'Unique', 'Unique', 'Uniqueness', 'Conformance', 100, 0.05, 'S2');
"""


def build(path):
    p = pathlib.Path(path)
    if p.exists():
        p.unlink()
    con = duckdb.connect(str(p))
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE SCHEMA meta")
    for stmt in CORE_TABLES + META:
        con.execute(stmt)
    for stmt in [s for s in ROWS.split(";\n") if s.strip()]:
        con.execute(stmt)
    con.close()


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "fixture.duckdb")
