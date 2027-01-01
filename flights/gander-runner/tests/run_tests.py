"""Runs every TestGen test type through the Gander runner's own code against a small DuckDB fixture.

    TESTGEN_DIR=<clone>/testgen/template python run_tests.py

Each of the 90 test types gets a definition on a fixture table, is rendered by the runner's `prepare` and executed in DuckDB.
A type must run without error, or be listed in the runner's UNSUPPORTED with a reason. A few types also have an expected outcome.
Needs only duckdb and pyyaml. Without TESTGEN_DIR it does nothing.
"""
import datetime
import json
import os
import pathlib
import re
import sys
import tempfile
import uuid

import duckdb

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if not os.environ.get("TESTGEN_DIR"):
    print("TESTGEN_DIR is not set: nothing to do")
    raise SystemExit(0)
sys.path.insert(0, str(ROOT / "flights/gander-metadata-loader/tests"))
sys.path.insert(0, str(ROOT / "setup"))
from flightdefs import load  # noqa: E402
import gander_setup  # noqa: E402

os.environ.setdefault("GANDER_DB", "fx")
R = load(ROOT / "flights/gander-runner/src/flight.py", ["prepare", "run_group", "load_definitions", "load_funcs", "FUNCS", "CURRENT", "UNSUPPORTED", "history_value", "apply_history"],
         {"os": os, "uuid": uuid, "duckdb": duckdb, "datetime": datetime.datetime, "timezone": datetime.timezone})
L = load(ROOT / "flights/gander-metadata-loader/src/flight.py", ["parse"], {"hashlib": __import__("hashlib"), "yaml": __import__("yaml")})
tables = L["parse"](pathlib.Path(os.environ["TESTGEN_DIR"]))

con = duckdb.connect()
con.execute("SET lambda_syntax = 'ENABLE_SINGLE_ARROW'")
con.execute("CREATE SCHEMA meta")
with tempfile.TemporaryDirectory() as tmp:
    for name in ("test_types", "test_type_templates", "test_type_cat_conditions", "source_files"):
        rows = [r for r in tables[name] if name == "test_types" or name == "source_files" or r.get("sql_flavor") == "duckdb"]
        cols = sorted({k for r in rows for k in r})
        path = pathlib.Path(tmp) / f"{name}.json"
        path.write_text("\n".join(json.dumps({k: (None if r.get(k) is None else str(r[k])) for k in cols}) for r in rows), encoding="utf-8")
        spec = ", ".join(f"'{c}': 'VARCHAR'" for c in cols)
        con.execute(f"CREATE TABLE meta.{name} AS SELECT * FROM read_json('{path.as_posix()}', format='newline_delimited', columns={{{spec}}})")

con.execute("ATTACH ':memory:' AS src")
con.execute("""CREATE TABLE src.main.customers AS SELECT i AS id, 'name' || i AS name FROM range(1, 11) t(i);
CREATE TABLE src.main.orders AS SELECT i AS id, (i % 10) + 1 AS customer_id, i * 1.5 AS amount,
  CASE WHEN i % 3 = 0 THEN 'Open' WHEN i % 3 = 1 THEN 'Shipped' ELSE 'Closed' END AS status,
  'user' || i || '@example.com' AS email, lpad((10000 + i)::VARCHAR, 5, '0') AS zip, CASE WHEN i % 2 = 0 THEN 'CA' ELSE 'NY' END AS state,
  DATE '2025-01-01' + i::INTEGER AS created_at, (i % 2 = 0) AS flag, 'January' AS month FROM range(1, 201) t(i);""")
con.execute("CREATE SCHEMA core")
for ddl in gander_setup.CORE_TABLES:
    con.execute(ddl)
for c, g in [("id", "N"), ("amount", "N"), ("status", "A"), ("email", "A"), ("zip", "A"), ("state", "A"), ("created_at", "D"), ("flag", "B")]:
    con.execute("INSERT INTO core.profile_results (profile_run_id, schema_name, table_name, column_name, general_type, db_data_type, run_date) VALUES ('r1','main','orders',?,?,?,now())", [c, g, g])
for c in ("groupby_names", "having_condition", "match_schema_name", "match_table_name", "match_column_names", "match_subset_condition",
          "match_groupby_names", "match_having_condition", "custom_query", "window_date_column", "window_days"):
    con.execute(f"ALTER TABLE core.test_definitions ADD COLUMN IF NOT EXISTS {c} VARCHAR")
con.execute("ALTER TABLE core.test_definitions ADD COLUMN IF NOT EXISTS skip_errors INTEGER DEFAULT 0")


def column_for(t):
    if re.search(r"Date|Recency|Weekly|Monthly|Daily", t):
        return "created_at"
    if re.search(r"Num|Val$|Avg|Sum|Stdev|Outlier|Dec_|Variab|Zero_Ct|Shift|Unique_Pct", t) and "Text" not in t:
        return "amount"
    return {"Email": "email", "Zip": "zip", "State": "state", "Month": "month"}.get(next((k for k in ("Email", "Zip", "State", "Month") if k in t), ""), "status")


# what each type needs beyond the defaults below
OVERRIDE = {
    "Constant": dict(baseline_value="'Open'"), "Match_True_Ct": dict(column_name="flag"), "Max_Date": dict(baseline_value="2030-01-01"),
    "Min_Date": dict(baseline_value="2000-01-01"), "Valid_Month": dict(baseline_value="'January','February'"),
    "LOV_All": dict(baseline_value="Open,Shipped,Closed"), "Match_Distinct_Hash": dict(column_name="status"),
    "Match_Frequent_Patterns": dict(column_name="status"), "Match_Frequent_Values": dict(column_name="status"),
    "Aggregate_Balance": dict(column_name="SUM(amount)", match_column_names="SUM(id)"),
    "Aggregate_Balance_Percent": dict(column_name="SUM(amount)", match_column_names="SUM(id)"),
    "Aggregate_Balance_Range": dict(column_name="SUM(amount)", match_column_names="SUM(id)"),
    "Aggregate_Minimum": dict(column_name="SUM(id)", match_column_names="SUM(id)"),
    "Combo_Match": dict(column_name="customer_id", match_column_names="id"),
    "Timeframe_Combo_Gain": dict(column_name="customer_id"), "Timeframe_Combo_Match": dict(column_name="customer_id"),
    "Distribution_Shift": dict(column_name="status", match_groupby_names="name"),
    "Condition_Flag": dict(custom_query="amount > 0"), "Table_Freshness": dict(custom_query="COUNT(*) || MAX(created_at)"),
    "CUSTOM": dict(custom_query="SELECT id FROM src.main.orders WHERE amount < 0", match_column_names="id"),
    "SQL_Metric": dict(custom_query="SELECT count(*) FROM src.main.orders"), "Dupe_Rows": dict(groupby_names="id,status"),
    "Metric_Trend": dict(custom_query="COUNT(*)"), "Freshness_Trend": dict(baseline_sum="2025-01-01 00:00:00"), "Row_Ct": dict(threshold_value="100"), "Row_Ct_Pct": dict(baseline_ct="200", threshold_value="0.1"), "Match_Row_Ct": dict(threshold_value="200"),
}
for i, (t, scope) in enumerate(con.execute("SELECT test_type, test_scope FROM meta.test_types ORDER BY 1").fetchall(), 1):
    d = dict(id=f"d{i}", suite_id="smoke", test_type=t, database_name="src", schema_name="main", table_name="orders",
             column_name=None if scope in ("table", "tablegroup", "custom") else column_for(t),
             threshold_value="0", baseline_value="1", baseline_ct="10", baseline_value_ct="10", baseline_unique_ct="5", baseline_sum="100",
             baseline_avg="5", baseline_sd="2", lower_tolerance="0", upper_tolerance="1000000", severity="Fail", groupby_names="customer_id",
             match_schema_name="main", match_table_name="customers", match_column_names="id", match_groupby_names="id",
             window_date_column="created_at", window_days="30", skip_errors=0, test_active=True)
    d.update(OVERRIDE.get(t, {}))
    con.execute(f"INSERT INTO core.test_definitions({','.join(d)}) VALUES ({','.join('?' * len(d))})", list(d.values()))

# two profiles of table group g: the earlier one lacks most columns and has another type for id, so Schema_Drift sees changes
con.execute("INSERT INTO core.profile_runs(profile_run_id, table_group_id, started_at) VALUES ('r0', 'g', TIMESTAMP '2025-01-01'), ('r1', 'g', TIMESTAMP '2025-02-01')")
con.execute("INSERT INTO core.profile_results (profile_run_id, schema_name, table_name, column_name, general_type, db_data_type, run_date) VALUES "
            "('r0','main','orders','id','N','VARCHAR',now()), ('r0','main','orders','amount','N','N',now()), ('r0','main','orders','gone','A','A',now())")
R["FUNCS"].update(R["load_funcs"](con))
R["CURRENT"].update(suite_id="smoke", run_id="r", table_group_id="g")
catalog = {("src", "main", "orders"): {r[0] for r in con.execute("SELECT column_name FROM duckdb_columns() WHERE database_name='src' AND table_name='orders'").fetchall()},
           ("src", "main", "customers"): {"id", "name"}}
res = {}
for td in R["load_definitions"](con):
    t = td["test_type"]
    status, msg = R["prepare"](td, catalog)
    if status:
        res[t] = (status, msg)
        continue
    try:
        if td.get("query_sql"):
            cur = con.execute(td["query_sql"])
            r = cur.fetchone()
            res[t] = ("ran", dict(zip([x[0].lower() for x in cur.description], r)).get("result_code") if r else None)
        else:
            res[t] = ("ran", R["run_group"](con, ("src", "main", "orders"), [td])[td["id"]][1])
    except Exception as e:
        res[t] = ("Error", str(e).replace("\n", " ")[:160])

n = 0


def check(cond, msg):
    global n
    if not cond:
        raise SystemExit("FAIL: " + msg)
    n += 1
    print("ok  ", msg)


check(len(res) == 90, f"all {len(res)} test types were exercised")
bad = {t: v for t, v in res.items() if v[0] == "Error" or (v[0] == "Skipped" and t not in R["UNSUPPORTED"])}
check(not bad, f"every type runs, or is declared unsupported ({dict(list(bad.items())[:4])})")
check(all(t in res and res[t][0] == "Skipped" for t in R["UNSUPPORTED"]), "every unsupported type is skipped, with a reason")
ran = sum(1 for v in res.values() if v[0] == "ran")
print(f"     {ran} ran, {len(res) - ran} unsupported")
# a pass is result_code 1. Table has 200 rows with 3 distinct statuses, unique ids, no nulls, positive amounts.
check(res["Unique"][1] == 0, "Unique fails on a column with repeated values")
check(res["Required"][1] == 1, "Required passes on a column without blanks")
check(res["Condition_Flag"][1] == 0, "Condition_Flag fails when rows match the condition")
check(res["Row_Ct"][1] == 1, "Row_Ct passes when the table has enough rows")
for t, want in (("Constant", 0), ("Email_Format", 1), ("US_State", 1), ("Valid_US_Zip", 1), ("Dupe_Rows", 1), ("Future_Date", 1), ("Aggregate_Balance", 0)):
    check(res[t][1] == want, f"{t} gives result_code {want} on the fixture (got {res[t][1]})")
check(res["Schema_Drift"][1] == 0, "Schema_Drift fails when columns were added, dropped or changed type between profiles")
check(res["Volume_Trend"][1] == 1 and res["Metric_Trend"][1] == 1, "Volume_Trend and Metric_Trend pass inside their tolerances")
check(res["Freshness_Trend"][0] == "ran", "Freshness_Trend runs")

hv, con2 = R["history_value"], duckdb.connect()
check(hv(con2, "Average", ["10", "20", "30"], 2) == "15.0" and hv(con2, "Maximum", ["10", "20", "30"], 3) == "30.0", "history tolerances use the lookback window")
check(hv(con2, "Value", ["7", "9"], 5) == "7.0" and hv(con2, "Minimum", [None, "x"], 3) is None, "Value takes the latest, and no numbers means no tolerance")
check(hv(con2, "EXPR:[{AVERAGE} + 2 * {STANDARD_DEVIATION}]", ["10", "20", "30"], 3) == "40.0", "an expression can use the average and standard deviation")
for i, m in enumerate(("100", "110", "120")):
    con.execute("INSERT INTO core.test_results(test_definition_id, test_type, result_status, result_measure, tested_at) VALUES ('t1', 'Volume_Trend', 'Passed', ?, CAST(? AS TIMESTAMP))", [m, f"2025-03-0{i + 1}"])
td = dict(id="t1", test_type="Volume_Trend", history_calculation="Minimum", history_calculation_upper="Maximum", history_lookback=2)
R["apply_history"](con, [td])
check((td["lower_tolerance"], td["upper_tolerance"]) == ("110.0", "120.0"), "apply_history sets the tolerances from the last results")

# the generated monitors run: Schema_Drift on its own, Volume_Trend once it has history, Freshness_Trend straight away
T = load(ROOT / "flights/gander-testgen/src/flight.py", ["generate_monitors"], {"os": os, "duckdb": duckdb, "hashlib": __import__("hashlib"), "FRESH_HOURS": 72})
con.execute("INSERT INTO core.profile_runs(profile_run_id, table_group_id, started_at) VALUES ('rm', 'g', TIMESTAMP '2025-03-01')")
for c, g, f in (("id", "N", "ID-Unique"), ("created_at", "D", "Transactional Date"), ("email", "A", "Email")):
    con.execute("INSERT INTO core.profile_results (profile_run_id, table_group_id, database_name, schema_name, table_name, column_name, general_type, functional_data_type, "
                "db_data_type, position) VALUES ('rm','g','src','main','orders',?,?,?,?,1)", [c, g, f, g])
made = dict(T["generate_monitors"](con, "mon", "g", "rm", "2025-03-01"))
check(made == {"Schema_Drift": 1, "Volume_Trend": 1, "Freshness_Trend": 1}, f"monitors are generated: one drift per schema, a volume and a freshness test per table ({made})")
ids = {r[0] for r in con.execute("SELECT id FROM core.test_definitions WHERE suite_id = 'mon'").fetchall()}
con.execute("DELETE FROM core.test_definitions WHERE suite_id = 'mon'")
T["generate_monitors"](con, "mon", "g", "rm", "2025-03-01")
check(ids == {r[0] for r in con.execute("SELECT id FROM core.test_definitions WHERE suite_id = 'mon'").fetchall()}, "regenerating the monitors keeps their ids, so their history survives")
R["CURRENT"].update(suite_id="mon", run_id="m1", table_group_id="g")
def run_monitors():
    out = {}
    tds = R["load_definitions"](con)
    R["apply_history"](con, tds)
    for td in tds:
        st, msg = R["prepare"](td, catalog)
        if st:
            out[td["test_type"]] = (st, msg)
        elif td.get("query_sql"):
            out[td["test_type"]] = ("ran", dict(zip([x[0].lower() for x in con.execute(td["query_sql"]).description], con.execute(td["query_sql"]).fetchone()))["result_code"])
        else:
            out[td["test_type"]] = ("ran", R["run_group"](con, ("src", "main", "orders"), [td])[td["id"]], td.get("learning"))
    return out
first = run_monitors()
check(first["Volume_Trend"][0] == "ran" and first["Volume_Trend"][2] and str(first["Volume_Trend"][1][0]).strip(",") == "200", "a generated Volume_Trend measures while it learns, so there is history for next time")
check(first["Freshness_Trend"][0] == "ran" and first["Schema_Drift"][0] == "ran", "generated Freshness_Trend and Schema_Drift run on the first go")
for i, m in enumerate(("200", "200", "201")):
    con.execute("INSERT INTO core.test_results(test_definition_id, test_type, result_status, result_measure, tested_at) "
                "SELECT id, 'Volume_Trend', 'Passed', ?, CAST(? AS TIMESTAMP) FROM core.test_definitions WHERE suite_id = 'mon' AND test_type = 'Volume_Trend'", [m, f"2025-03-0{i + 2}"])
check(run_monitors()["Volume_Trend"][1][1] == 1, "a generated Volume_Trend passes when the row count stays near its average")
print(f"\nall {n} checks passed")
