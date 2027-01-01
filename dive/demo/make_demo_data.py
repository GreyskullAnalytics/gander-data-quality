"""Builds a local DuckDB file with a month of made-up Gander history, for screenshots and trying the Dive without a MotherDuck account.

    python make_demo_data.py demo.duckdb

It writes the same core and meta tables the pipeline writes. Build the model on it with dbt (see README.md) to get dim, fact and report.
Everything here is invented. The story: a data load goes wrong in the middle of the month, the scores dip, and the team fixes it.
"""
import datetime as dt
import pathlib
import random
import sys

import duckdb

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "setup"))
from gander_setup import CORE_TABLES  # noqa: E402

DAYS = 30
END = dt.date(2026, 12, 18)
START = END - dt.timedelta(days=DAYS - 1)
PROFILE_EVERY = 7  # a re-profile each week keeps the profiling history lively; a real install might do it monthly

META = [
    "CREATE TABLE meta.anomaly_types(id VARCHAR, anomaly_type VARCHAR, anomaly_description VARCHAR, issue_likelihood VARCHAR, dq_dimension VARCHAR, impact_dimension VARCHAR, suggested_action VARCHAR)",
    "CREATE TABLE meta.test_types(id VARCHAR, test_type VARCHAR, test_name_short VARCHAR, test_description VARCHAR, dq_dimension VARCHAR, impact_dimension VARCHAR)",
]
ANOMALIES = [
    ("1001", "Suggested_Type", "The column could use a narrower data type", "Likely", "Validity", "Usability", "Change the column to the suggested type."),
    ("1002", "Non_Standard_Blanks", "Placeholder text where a blank belongs", "Possible", "Completeness", "Usability", "Load blanks as NULL rather than placeholder text."),
    ("1003", "Inconsistent_Casing", "The same value is written in different cases", "Possible", "Consistency", "Usability", "Standardise the casing where the data is cleansed."),
    ("1004", "Mixed_Formats", "Values follow more than one pattern", "Likely", "Validity", "Usability", "Agree one format with whoever supplies the data."),
]
TESTS = [
    ("t1", "Required", "Required Entry", "Values must be present", "Completeness", "Conformance"),
    ("t2", "Unique_Pct", "Unique Values", "Values must not repeat", "Uniqueness", "Conformance"),
    ("t3", "Valid_Characters", "Valid Characters", "No control or odd characters", "Validity", "Conformance"),
    ("t4", "Volume_Trend", "Volume Trend", "Row count stays within its usual range", "Completeness", "Regularity"),
    ("t5", "Freshness_Trend", "Freshness Trend", "The table keeps receiving new data", "Timeliness", "Regularity"),
    ("t6", "Schema_Drift", "Schema Drift", "No columns added, dropped or retyped", "Consistency", "Regularity"),
]

# database -> table -> (rows at the start, daily growth, columns as (name, type, functional type))
SCHEMA = {
    "sales_raw": {
        "orders": (48000, 310, [("order_id", "integer", "ID"), ("customer_id", "integer", "ID"), ("order_date", "date", "Date"), ("status", "varchar", "Category"), ("amount", "double", "Measurement"), ("coupon", "varchar", "Text")]),
        "customers": (9200, 40, [("customer_id", "integer", "ID"), ("email", "varchar", "Email"), ("full_name", "varchar", "Name"), ("country", "varchar", "Category"), ("signup_date", "date", "Date")]),
        "payments": (51000, 330, [("payment_id", "integer", "ID"), ("order_id", "integer", "ID"), ("method", "varchar", "Category"), ("paid_at", "timestamp", "Date"), ("amount", "double", "Measurement")]),
    },
    "sales_clean": {
        "orders": (47500, 305, [("order_id", "integer", "ID"), ("customer_id", "integer", "ID"), ("order_date", "date", "Date"), ("status", "varchar", "Category"), ("amount", "double", "Measurement")]),
        "customers": (9100, 38, [("customer_id", "integer", "ID"), ("email", "varchar", "Email"), ("country", "varchar", "Category"), ("signup_date", "date", "Date")]),
        "products": (1800, 2, [("product_id", "integer", "ID"), ("sku", "varchar", "Code"), ("name", "varchar", "Text"), ("price", "double", "Measurement")]),
    },
    "sales_reporting": {
        "daily_sales": (420, 1, [("sale_date", "date", "Date"), ("orders", "integer", "Measurement"), ("revenue", "double", "Measurement"), ("country", "varchar", "Category")]),
        "customer_summary": (9100, 38, [("customer_id", "integer", "ID"), ("lifetime_value", "double", "Measurement"), ("first_order", "date", "Date"), ("segment", "varchar", "Category")]),
    },
}
INCIDENT = (13, 17)  # day numbers when the raw load misbehaves


def q(s):
    return "NULL" if s is None else "'" + str(s).replace("'", "''") + "'"


def build(path):
    rnd = random.Random(7)
    p = pathlib.Path(path)
    if p.exists():
        p.unlink()
    con = duckdb.connect(str(p))
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE SCHEMA meta")
    for stmt in CORE_TABLES + META:
        con.execute(stmt)
    for r in ANOMALIES:
        con.execute("INSERT INTO meta.anomaly_types VALUES (?,?,?,?,?,?,?)", r)
    for r in TESTS:
        con.execute("INSERT INTO meta.test_types VALUES (?,?,?,?,?,?)", r)

    at = lambda day, h, m=0: dt.datetime.combine(START + dt.timedelta(days=day), dt.time(h, m))  # noqa: E731
    rows = lambda day, t0, g: int(t0 + g * day)  # noqa: E731
    # the columns the business cares most about; a real install lists its own in core.critical_data_elements
    for db, t, c in [("sales_raw", "orders", "amount"), ("sales_raw", "payments", "amount"), ("sales_clean", "orders", "order_id"), ("sales_clean", "customers", "email"), ("sales_reporting", "daily_sales", "revenue")]:
        con.execute(f"INSERT INTO core.critical_data_elements(database_name, schema_name, table_name, column_name) VALUES ({q(db)}, 'main', {q(t)}, {q(c)})")
    for db, t, domain, owner in [("sales_raw", "orders", "Sales", "Priya"), ("sales_raw", "customers", "Marketing", "Sam"), ("sales_raw", "payments", "Finance", "Alex"),
                                 ("sales_clean", "orders", "Sales", "Priya"), ("sales_clean", "customers", "Marketing", "Sam"), ("sales_reporting", "daily_sales", "Finance", "Alex")]:
        con.execute(f"INSERT INTO core.table_tags VALUES ({q(db)}, 'main', {q(t)}, {q(domain)}, {q(owner)})")
    con.execute("INSERT INTO core.dismissed_issues(database_name, schema_name, table_name, column_name, issue_type_id, reason) VALUES ('sales_reporting', 'main', 'daily_sales', 'sale_date', '1003', 'Casing comes from the source export')")
    for gi, (db, tables) in enumerate(SCHEMA.items()):
        tg, suite = db, f"suite_{db}"
        con.execute(f"INSERT INTO core.table_groups(table_group_id, name, database_name, schema_name, environment) VALUES ({q(tg)}, {q(db)}, {q(db)}, 'main', 'Production')")
        con.execute(f"INSERT INTO core.test_suites(suite_id, suite_name, table_group_id) VALUES ({q(suite)}, {q(db + ' tests')}, {q(tg)})")
        defs = []  # (id, type, table, column)
        for t, (_, _, cols) in tables.items():
            for c, ty, ft in cols:
                if ft == "ID" or c in ("status", "country", "email", "amount", "price", "revenue"):
                    defs.append((f"{tg}.{t}.{c}.req", "Required", t, c))
                if ft == "ID" and c == cols[0][0]:
                    defs.append((f"{tg}.{t}.{c}.uniq", "Unique_Pct", t, c))
                if ft in ("Email", "Name", "Text", "Code"):
                    defs.append((f"{tg}.{t}.{c}.chars", "Valid_Characters", t, c))
            defs += [(f"{tg}.{t}.vol", "Volume_Trend", t, None), (f"{tg}.{t}.fresh", "Freshness_Trend", t, None)]
        defs.append((f"{tg}.drift", "Schema_Drift", None, None))
        for d, ty, t, c in defs:
            con.execute(f"INSERT INTO core.test_definitions(id, suite_id, test_type, database_name, schema_name, table_name, column_name, threshold_value, severity, last_auto_gen_date) VALUES ({q(d)}, {q(suite)}, {q(ty)}, {q(db)}, 'main', {q(t)}, {q(c)}, '0', 'Warning', '{at(0, 5, 0)}')")

        for day in range(DAYS):
            profiled = day % PROFILE_EVERY == 0
            prid = f"P-{db}-{day:02d}"
            if profiled:
                con.execute(f"INSERT INTO core.profile_runs(profile_run_id, table_group_id, started_at, ended_at, status) VALUES ({q(prid)}, {q(tg)}, '{at(day, 4, 30)}', '{at(day, 4, 34)}', 'Complete')")
                for t, (t0, g, cols) in tables.items():
                    n = rows(day, t0, g)
                    # a column arrives late in the month, so the Monitors tab has a schema change to show
                    late = [("currency", "varchar", "Code")] if (db, t) == ("sales_raw", "payments") and day >= 28 else []
                    for c, ty, ft in cols + late:
                        nulls = int(n * (0.01 + 0.04 * (c in ("coupon", "full_name")) * max(0.2, 1 - day / DAYS)))
                        con.execute(f"INSERT INTO core.profile_results(profile_run_id, table_group_id, database_name, schema_name, table_name, column_name, db_data_type, functional_data_type, functional_table_type, run_date, record_ct, value_ct, null_value_ct, distinct_value_ct, avg_length, min_text, max_text, pii_flag) VALUES ({q(prid)}, {q(tg)}, {q(db)}, 'main', {q(t)}, {q(c)}, {q(ty)}, {q(ft)}, 'transaction', '{at(day, 4, 31)}', {n}, {n - nulls}, {nulls}, {int(n * (0.99 if ft == 'ID' else 0.2))}, {rnd.randint(4, 14)}.0, 'a', 'z', {q('B/EMAIL/Individual' if ft == 'Email' else None)})")
                # hygiene issues fade as the team tidies up the clean layer, and are worst in the raw layer
                for t, (t0, g, cols) in tables.items():
                    n = rows(day, t0, g)
                    for ai, (aid, aty, *_rest) in enumerate(ANOMALIES):
                        c = cols[(ai + gi) % len(cols)][0]
                        prev = max(0.0, (0.16 - 0.05 * gi) * (1 - day / (DAYS * 1.4)) * (1 + 0.3 * ai) / (1 + ai))
                        if prev < 0.004:
                            continue
                        con.execute(f"INSERT INTO core.profile_anomaly_results(profile_run_id, table_group_id, anomaly_id, anomaly_type, schema_name, table_name, column_name, detail) VALUES ({q(prid)}, {q(tg)}, {q(aid)}, {q(aty)}, 'main', {q(t)}, {q(c)}, {q(f'{prev:.1%} of values affected')})")
                        con.execute(f"INSERT INTO core.dq_issue_prevalence(scored_at, source, run_id, table_group_id, suite_id, schema_name, table_name, column_name, issue_key, issue_name, dq_dimension, impact_dimension, record_ct, prevalence, score_run_id) VALUES ('{at(day, 4, 40)}', 'profiling', {q(prid)}, {q(tg)}, NULL, 'main', {q(t)}, {q(c)}, {q(aid)}, {q(aty)}, {q(ANOMALIES[ai][4])}, {q(ANOMALIES[ai][5])}, {n}, {prev:.4f}, {q(prid + '-score')})")

            trid = f"T-{db}-{day:02d}"
            con.execute(f"INSERT INTO core.test_runs(run_id, suite_id, started_at, ended_at, status) VALUES ({q(trid)}, {q(suite)}, '{at(day, 6, 15)}', '{at(day, 6, 16)}', 'Complete')")
            incident = INCIDENT[0] <= day <= INCIDENT[1] and db == "sales_raw"
            ripple = INCIDENT[0] + 1 <= day <= INCIDENT[1] + 1 and db == "sales_clean"
            for d, ty, t, c in defs:
                n = rows(day, tables[t][0], tables[t][1]) if t else 1
                tdef = {"Required": "Completeness", "Unique_Pct": "Uniqueness", "Valid_Characters": "Validity", "Volume_Trend": "Completeness", "Freshness_Trend": "Timeliness", "Schema_Drift": "Consistency"}[ty]
                prev, msg, status = 0.0, "OK", "Passed"
                if ty == "Required" and c in ("email", "amount", "status"):
                    prev = max(0.0, 0.06 * (1 - day / 50)) + (0.12 if incident and t in ("orders", "payments") else 0.04 if ripple else 0)
                elif ty == "Valid_Characters":
                    prev = 0.012 * (1 - day / 40) + (0.02 if incident else 0)
                elif ty == "Volume_Trend" and incident and t in ("orders", "payments"):
                    prev, msg = 0.18 + 0.01 * (day - INCIDENT[0]), "Row count is 18% below its usual range"
                elif ty == "Freshness_Trend" and incident and t == "payments" and day >= INCIDENT[0] + 1:
                    prev, msg = 1.0, f"No new data for {(day - INCIDENT[0]) * 24} hours"
                if prev > 0.0005:
                    status = "Failed" if prev > 0.08 else "Warning"
                    msg = msg if msg != "OK" else f"{prev:.1%} of records affected"
                tcol = f"{c}" if c else None
                measured = prev * n
                if ty == "Volume_Trend":
                    measured = n * (1 - prev)
                elif ty == "Freshness_Trend":
                    measured = (day - INCIDENT[0]) * 1440 if prev else 0
                con.execute(f"INSERT INTO core.test_results(run_id, test_definition_id, test_type, database_name, schema_name, table_name, column_name, result_status, result_code, result_measure, threshold_value, severity, result_message, tested_at) VALUES ({q(trid)}, {q(d)}, {q(ty)}, {q(db)}, 'main', {q(t)}, {q(tcol)}, {q(status)}, {1 if status == 'Passed' else 0}, {q(f'{measured:.0f}')}, '0', 'Warning', {q(msg)}, '{at(day, 6, 15)}')")
                if status != "Passed":
                    con.execute(f"INSERT INTO core.dq_issue_prevalence(scored_at, source, run_id, table_group_id, suite_id, schema_name, table_name, column_name, issue_key, issue_name, dq_dimension, impact_dimension, record_ct, prevalence, score_run_id) VALUES ('{at(day, 6, 20)}', 'testing', {q(trid)}, {q(tg)}, {q(suite)}, 'main', {q(t)}, {q(c or '(Table)')}, {q(ty)}, {q(ty)}, {q(tdef)}, 'Conformance', {n}, {min(prev, 1.0):.4f}, {q(trid + '-score')})")
    con.close()


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "demo.duckdb")
