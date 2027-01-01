import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Gander: test runner

    Runs the active tests of one or more suites against the source data and records a result for every test.

    Gander is a MotherDuck-native data quality engine. It is a reimagining of the open-source
    [DataKitchen TestGen](https://github.com/DataKitchen/dataops-testgen) project (Apache 2.0): test and
    anomaly definitions are read from the `meta` schema, SQL is translated from PostgreSQL to DuckDB once, when it is loaded,
    and all state lives in your MotherDuck database. Modified by Gander. See NOTICE.

    **Config:** `SUITE_ID` (comma separated list), `GANDER_DB`.
    **Reads:** `core.test_definitions`, `core.profile_results`, `meta.*`.
    **Writes:** `core.test_runs`, `core.test_results`.
    Result codes: 1 passed, 0 failed.

    Column tests are grouped so each table is scanned once. Query and metadata tests render their
    template and run on their own.
    """)
    return


@app.cell
def _():
    import marimo as mo
    import json
    import os
    import re
    import uuid
    from collections import defaultdict
    from datetime import datetime, timezone
    from pathlib import Path
    import duckdb
    return (Path, datetime, defaultdict, duckdb, json, mo, os, re, timezone, uuid,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Configuration
    Environment settings, plus the validators that keep user-supplied values (thresholds, subset conditions) out of the SQL text.
    """)
    return


@app.cell
def _(os, re):
    ENGINE_VERSION = "0.2.1"
    GANDER_DB = os.environ.get("GANDER_DB", "gander")
    SUITE_IDS = os.environ.get("SUITE_ID", "").strip()
    NUM = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
    PLACEHOLDER = re.compile(r"\{([A-Za-z_]+)\}")
    BAD_SQL = re.compile(r"(;|--|/\*)")
    NUMERIC_PARAMS = [
        "threshold_value", "baseline_value", "baseline_ct", "baseline_value_ct", "baseline_unique_ct",
        "baseline_sum", "baseline_avg", "baseline_sd", "lower_tolerance", "upper_tolerance",
    ]
    return (BAD_SQL, ENGINE_VERSION, GANDER_DB, NUM, NUMERIC_PARAMS, PLACEHOLDER, SUITE_IDS,)


@app.cell
def _():
    def step(node, status, **fields):
        extra = "".join(f' {k}="{v}"' if (" " in str(v) or "=" in str(v)) else f" {k}={v}" for k, v in fields.items())
        print(f"@flight-run {node} {status}{extra}", flush=True)
    return (step,)


@app.cell
def _():
    def q(name):
        return '"' + str(name).replace('"', '""') + '"'
    return (q,)


@app.cell
def _(datetime, timezone):
    def now():
        return datetime.now(timezone.utc).replace(tzinfo=None)
    return (now,)


@app.cell
def _(PLACEHOLDER):
    def render(template, params):
        return PLACEHOLDER.sub(lambda m: str(params[m.group(1).upper()]) if m.group(1).upper() in params and m.group(1).isupper() else m.group(0), template)
    return (render,)


@app.cell
def _(re):
    FUNCS = {}
    FUNC_RE = re.compile(r"<%(\w+)(?:;(.+?))?%>")
    return (FUNCS, FUNC_RE,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Stored functions
    TestGen templates call stored functions. They are loaded from `meta.source_files` and expanded inline.
    """)
    return


@app.cell
def _(re):
    def load_funcs(con):
        row = con.execute("SELECT content FROM meta.source_files WHERE path = 'flavors/duckdb/profiling/templated_functions.yaml'").fetchone()
        out = {}
        for line in (row[0] if row else "").splitlines():
            m = re.match(r"^(\w+):\s*(.+?)\s*$", line)
            if m and not line.lstrip().startswith("#"):
                out[m.group(1)] = m.group(2)
        return out
    return (load_funcs,)


@app.cell
def _(FUNCS, FUNC_RE):
    def expand_funcs(sql):
        def sub(m):
            body = FUNCS.get(m.group(1))
            if body is None:
                return m.group(0)
            args = (m.group(2) or "").split(";")
            for i, a in enumerate(args, 1):
                body = body.replace("{$%d}" % i, a)
            return body
        return FUNC_RE.sub(sub, sql)
    return (expand_funcs,)


@app.cell
def _():
    def value_list(v):
        import csv
        try:
            return [x for x in next(csv.reader([v or ""], skipinitialspace=False))]
        except Exception:
            return [v or ""]
    return (value_list,)


@app.cell
def _():
    def concat_columns(columns):
        """A comma separated column list as one expression, as TestGen does: NULLs become a marker so they compare equal."""
        if not columns:
            return ""
        if "," not in columns:
            return columns
        return "CONCAT(" + ", ".join(f"COALESCE({c.strip()}, '<NULL>')" for c in columns.split(",")) + ")"
    return (concat_columns,)


@app.cell
def _():
    def lit(s):
        return "'" + str(s).replace("'", "''") + "'"
    return (lit,)


@app.cell
def _(CURRENT):
    def load_definitions(con):
        cur = con.execute(
            """
            SELECT d.id, d.test_type, d.database_name, d.schema_name, d.table_name, d.column_name,
                   d.threshold_value, d.subset_condition, d.baseline_value, d.baseline_ct, d.baseline_value_ct,
                   d.baseline_unique_ct, d.baseline_sum, d.baseline_avg, d.baseline_sd, d.lower_tolerance,
                   d.upper_tolerance, d.severity, d.groupby_names, d.having_condition, d.match_schema_name, d.match_table_name,
                   d.match_column_names, d.match_subset_condition, d.match_groupby_names, d.match_having_condition, d.custom_query,
                   d.window_date_column, d.window_days, d.skip_errors, d.history_calculation, d.history_calculation_upper, d.history_lookback,
                   t.run_type, t.default_severity, t.test_name_short, t.except_message, t.measure_uom,
                   c.measure, c.test_operator, c.test_condition, tp.template AS query_template
            FROM core.test_definitions d
            LEFT JOIN meta.test_types t ON t.test_type = d.test_type
            LEFT JOIN meta.test_type_templates tp ON tp.test_type = d.test_type AND tp.sql_flavor = 'duckdb'
            LEFT JOIN meta.test_type_cat_conditions c ON c.test_type = d.test_type AND c.sql_flavor = 'duckdb'
            WHERE d.suite_id = ? AND d.test_active
            ORDER BY d.id
            """,
            [CURRENT["suite_id"]],
        )
        cols = [x[0] for x in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    return (load_definitions,)


@app.cell
def _():
    CURRENT = {}
    # Test types that need something Gander does not build. They are skipped, with the reason shown as the result message.
    NEEDS_HASH = "Needs value hashes from profiling, which the Gander profiler does not compute"
    NEEDS_CONTRACT = "Needs an ODCS data contract, which Gander does not store"
    UNSUPPORTED = {
        **{t: NEEDS_HASH for t in ("Match_Hash_Date", "Match_Hash_Num", "Match_Hash_Text", "Match_Keyed_Hash_Date", "Match_Keyed_Hash_Num", "Match_Keyed_Hash_Text", "Match_Epoch_Sum")},
        "Schema_Conformance": NEEDS_CONTRACT,
    }
    # Types Gander runs from its own tables, not from TestGen's application schema: it compares the last two profiles of the table group.
    SCHEMA_DRIFT = """
WITH runs AS (SELECT profile_run_id, row_number() OVER (ORDER BY started_at DESC) AS rn FROM core.profile_runs WHERE table_group_id = '{TABLE_GROUPS_ID}'),
cur AS (SELECT table_name, column_name, db_data_type FROM core.profile_results WHERE profile_run_id = (SELECT profile_run_id FROM runs WHERE rn = 1)
        AND schema_name = '{SCHEMA_NAME}' AND ('{TABLE_NAME}' = '' OR table_name = '{TABLE_NAME}')),
prev AS (SELECT table_name, column_name, db_data_type FROM core.profile_results WHERE profile_run_id = (SELECT profile_run_id FROM runs WHERE rn = 2)
        AND schema_name = '{SCHEMA_NAME}' AND ('{TABLE_NAME}' = '' OR table_name = '{TABLE_NAME}')),
d AS (SELECT
  (SELECT count(*) FROM cur WHERE NOT EXISTS (SELECT 1 FROM prev p WHERE p.table_name = cur.table_name AND p.column_name = cur.column_name)) AS adds,
  (SELECT count(*) FROM prev WHERE NOT EXISTS (SELECT 1 FROM cur c WHERE c.table_name = prev.table_name AND c.column_name = prev.column_name)) AS drops,
  (SELECT count(*) FROM cur JOIN prev USING (table_name, column_name) WHERE cur.db_data_type IS DISTINCT FROM prev.db_data_type) AS mods,
  (SELECT count(*) FROM runs) AS run_ct)
SELECT '{TEST_TYPE}' AS test_type, adds || '|' || drops || '|' || mods AS result_signal,
  CASE WHEN run_ct < 2 OR adds + drops + mods = 0 THEN 1 ELSE 0 END AS result_code,
  CASE WHEN run_ct < 2 THEN 'No earlier profile to compare with yet.'
       WHEN adds + drops + mods = 0 THEN 'No schema changes since the previous profile.'
       ELSE adds || ' columns added, ' || drops || ' dropped, ' || mods || ' changed type since the previous profile.' END AS result_message,
  adds + drops + mods AS result_measure
FROM d
"""
    GANDER_TEMPLATES = {"Schema_Drift": SCHEMA_DRIFT}
    # Monitors that compare today's measure with earlier results of the same test
    TREND = ("Metric_Trend", "Volume_Trend", "Freshness_Trend")
    QUERY_TEXT = {"GROUPBY_NAMES": "groupby_names", "HAVING_CONDITION": "having_condition", "MATCH_SCHEMA_NAME": "match_schema_name",
                  "MATCH_TABLE_NAME": "match_table_name", "MATCH_COLUMN_NAMES": "match_column_names", "MATCH_GROUPBY_NAMES": "match_groupby_names",
                  "MATCH_HAVING_CONDITION": "match_having_condition", "CUSTOM_QUERY": "custom_query",
                  "WINDOW_DATE_COLUMN": "window_date_column", "WINDOW_DAYS": "window_days"}
    return (CURRENT, GANDER_TEMPLATES, QUERY_TEXT, TREND, UNSUPPORTED,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Query and metadata tests
    Renders a test's SQL template, qualifies the table names with the source database and fills in the observed columns from the profile.
    """)
    return


@app.cell
def _(BAD_SQL, TREND):
    def history_value(con, calc, measures, lookback):
        """A tolerance from earlier measures (newest first), the way TestGen's history calculation does it. None when there is nothing to go on."""
        calc = (calc or "").strip()
        if not calc or calc == "PREDICT":
            return None
        nums = []
        for m in measures[: 1 if calc == "Value" else max(1, int(lookback or 1))]:
            try:
                nums.append(float(m))
            except (TypeError, ValueError):
                pass
        if not nums:
            return None
        stats = {"Value": nums[0], "Minimum": min(nums), "Maximum": max(nums), "Sum": sum(nums), "Average": sum(nums) / len(nums)}
        if calc in stats:
            return repr(stats[calc])
        if calc.startswith("EXPR:[") and calc.endswith("]"):
            expr = calc[6:-1]
            if BAD_SQL.search(expr):
                raise ValueError("history expression contains a disallowed token")
            sd = None
            if len(nums) > 1:
                mean = sum(nums) / len(nums)
                sd = (sum((x - mean) ** 2 for x in nums) / (len(nums) - 1)) ** 0.5
            for k, v in (("VALUE", nums[0]), ("MINIMUM", min(nums)), ("MAXIMUM", max(nums)), ("SUM", sum(nums)), ("AVERAGE", sum(nums) / len(nums)), ("STANDARD_DEVIATION", sd)):
                expr = expr.replace("{" + k + "}", "NULL" if v is None else repr(v))
            out = con.execute(f"SELECT {expr}").fetchone()[0]
            return None if out is None else str(out)
        return None

    def apply_history(con, tds):
        """Fill lower_tolerance and upper_tolerance of the trend tests from their earlier results, and the freshness baseline."""
        ids = [t["id"] for t in tds if t["test_type"] in TREND]
        if not ids:
            return
        hist = {}
        for tid, measure, at in con.execute(
            f"SELECT test_definition_id, result_measure, tested_at FROM core.test_results WHERE test_definition_id IN ({','.join('?' * len(ids))}) "
            "AND result_status <> 'Error' ORDER BY tested_at DESC", ids).fetchall():
            hist.setdefault(tid, []).append((measure, at))
        for td in tds:
            if td["test_type"] not in TREND:
                continue
            rows = hist.get(td["id"], [])
            if td["test_type"] == "Freshness_Trend":
                # the fingerprint of the latest change, and when it first showed
                if rows:
                    i = 0
                    while i + 1 < len(rows) and rows[i + 1][0] == rows[0][0]:
                        i += 1
                    td["baseline_value"], td["baseline_sum"] = rows[0][0], str(rows[i][1])
                continue
            for key, calc in (("lower_tolerance", td.get("history_calculation")), ("upper_tolerance", td.get("history_calculation_upper"))):
                if calc:
                    td[key] = history_value(con, calc, [m for m, _ in rows], td.get("history_lookback"))
    return (apply_history, history_value)


@app.cell
def _(BAD_SQL, CURRENT, GANDER_TEMPLATES, NUM, PLACEHOLDER, QUERY_TEXT, concat_columns, expand_funcs, lit, now, q, render, value_list):
    def prepare_query(td, catalog):
        """QUERY and METADATA tests: render TestGen's self-contained DuckDB template. Fills td['query_sql']."""
        tpl = GANDER_TEMPLATES.get(td["test_type"]) or td.get("query_template")
        if not tpl:
            return "Skipped", "No DuckDB template defined for this test type"
        key = (td["database_name"], td["schema_name"], td["table_name"])
        if td["table_name"] and key not in catalog:
            return "Error", f"Table not found: {'.'.join(str(k) for k in key)}"
        p = {}
        for k, f in QUERY_TEXT.items():
            v = td.get(f)
            if v is None or str(v).strip() == "":
                continue
            v = str(v).strip()
            if f == "custom_query":
                v = v.rstrip(";").strip()
            if BAD_SQL.search(v):
                return "Error", f"{f} contains a disallowed token"
            p[k] = v
        for k in ("HAVING_CONDITION", "MATCH_HAVING_CONDITION"):
            p.setdefault(k, "")
        for k, f, d in (("SUBSET_CONDITION", "subset_condition", "1=1"), ("MATCH_SUBSET_CONDITION", "match_subset_condition", "1=1")):
            v = td.get(f)
            v = str(v).strip() if v is not None and str(v).strip() else d
            if BAD_SQL.search(v):
                return "Error", f"{f} contains a disallowed token"
            p[k] = v
        for name in ("threshold_value", "lower_tolerance", "upper_tolerance"):
            v = td.get(name)
            if v is not None and str(v).strip() != "":
                if not NUM.match(str(v).strip()):
                    return "Error", f"Parameter {name} must be numeric, got {v!r}"
                p[name.upper()] = str(v).strip()
        if td["test_type"] == "Freshness_Trend":
            # no calendar exclusions, and no tolerances yet means the test is still learning
            p.setdefault("LOWER_TOLERANCE", "NULL")
            p.setdefault("UPPER_TOLERANCE", "NULL")
            p.setdefault("THRESHOLD_VALUE", "NULL")
            p.update(EXCLUDED_MINUTES="0", IS_EXCLUDED_DAY="0", BASELINE_SUM=str(td.get("baseline_sum") or ""))
            p.setdefault("CUSTOM_QUERY", "CAST(COUNT(*) AS VARCHAR)")
        try:
            p["SKIP_ERRORS"] = str(int(td.get("skip_errors") or 0))
        except Exception:
            return "Error", "skip_errors must be an integer"
        bv = td.get("baseline_value")
        if bv is not None and BAD_SQL.search(str(bv)):
            return "Error", "baseline_value contains a disallowed token"
        p["BASELINE_VALUE"] = str(bv) if bv is not None else ""
        p["BASELINE_VALUE_LITERAL"] = lit(bv) if bv is not None else "NULL"
        p["BASELINE_VALUE_LIST"] = ", ".join(lit(x) for x in value_list(bv)) if bv is not None else "NULL"
        sch, tbl = td["schema_name"] or "", td["table_name"] or ""
        p.update({
            "TEST_TYPE": td["test_type"], "TEST_DEFINITION_ID": td["id"], "TEST_SUITE_ID": CURRENT["suite_id"],
            "TEST_RUN_ID": CURRENT.get("run_id", ""), "TABLE_GROUPS_ID": CURRENT.get("table_group_id", ""), "RUN_DATE": now().strftime("%Y-%m-%d %H:%M:%S"),
            "SCHEMA_NAME": sch, "TABLE_NAME": tbl, "CATALOG_TABLE_NAME": tbl, "COLUMN_NAME_NO_QUOTES": td["column_name"] or "",
            "INPUT_PARAMETERS": "", "VARCHAR_TYPE": "VARCHAR", "QUOTE": '"',
            "TABLE_FILTER_OPEN": "", "TABLE_FILTER_CLOSE": "", "MATCH_TABLE_FILTER_OPEN": "", "MATCH_TABLE_FILTER_CLOSE": "",
            "TABLE_FILTER_CLOSE_UNALIASED": "", "MATCH_TABLE_FILTER_CLOSE_UNALIASED": "",
            "COLUMN_NAME": q(td["column_name"]) if td["column_name"] else "",
            "CONCAT_COLUMNS": concat_columns(td["column_name"]), "CONCAT_MATCH_GROUPBY": concat_columns(td.get("match_groupby_names")),
        })
        if "{OBSERVED_COLUMNS}" in tpl:
            p["OBSERVED_COLUMNS"] = (
                "(SELECT column_name, general_type, db_data_type, logical_type FROM core.profile_results "
                f"WHERE profile_run_id = (SELECT profile_run_id FROM core.profile_results WHERE schema_name = {lit(sch)} "
                f"AND table_name = {lit(tbl)} ORDER BY run_date DESC LIMIT 1) AND schema_name = {lit(sch)} AND table_name = {lit(tbl)}) oc")
        db = td["database_name"]
        tpl = tpl.replace('{QUOTE}{SCHEMA_NAME}{QUOTE}.{QUOTE}{TABLE_NAME}{QUOTE}', f'{q(db)}.{{QUOTE}}{{SCHEMA_NAME}}{{QUOTE}}.{{QUOTE}}{{TABLE_NAME}}{{QUOTE}}')
        tpl = tpl.replace('"{SCHEMA_NAME}"."{TABLE_NAME}"', f'{q(db)}."{{SCHEMA_NAME}}"."{{TABLE_NAME}}"')
        tpl = tpl.replace('{QUOTE}{MATCH_SCHEMA_NAME}{QUOTE}.{QUOTE}{MATCH_TABLE_NAME}{QUOTE}', f'{q(db)}.{{QUOTE}}{{MATCH_SCHEMA_NAME}}{{QUOTE}}.{{QUOTE}}{{MATCH_TABLE_NAME}}{{QUOTE}}')
        sql = expand_funcs(render(tpl, p))
        leftovers = set(PLACEHOLDER.findall(sql))
        if leftovers:
            return "Skipped", "Unresolved placeholders: " + ", ".join(sorted(leftovers))
        td["query_sql"] = sql
        return None, None
    return (prepare_query,)


@app.cell
def _(BAD_SQL, NUM, NUMERIC_PARAMS, PLACEHOLDER, TREND, UNSUPPORTED, expand_funcs, lit, now, prepare_query, q, render, value_list):
    def prepare(td, catalog):
        """Return (None, reason) on skip/error, or fills td['expr_measure'] and td['expr_cond']."""
        if td["run_type"] is None:
            return "Error", f"Unknown test type {td['test_type']}"
        if td["test_type"] in UNSUPPORTED:
            return "Skipped", UNSUPPORTED[td["test_type"]]
        if td["run_type"] in ("QUERY", "METADATA"):
            return prepare_query(td, catalog)
        if td["run_type"] != "CAT":
            return "Skipped", f"{td['run_type']} tests are not supported yet"
        if not td["measure"]:
            return "Skipped", "No DuckDB measure defined for this test type"
        key = (td["database_name"], td["schema_name"], td["table_name"])
        if key not in catalog:
            return "Error", f"Table not found: {'.'.join(key)}"
        cols = catalog[key]
        col = td["column_name"]
        if col and col not in cols:
            return "Error", f"Column not found: {col}"
        if td["test_type"] in TREND and (td.get("lower_tolerance") in (None, "") or td.get("upper_tolerance") in (None, "")):
            # nothing to compare with yet: measure anyway so the next run has history, and report the result as Skipped
            td["lower_tolerance"], td["upper_tolerance"], td["learning"] = "-999999999999999", "999999999999999", True
        params = {}
        for name in NUMERIC_PARAMS:
            v = td.get(name)
            if v is None or str(v).strip() == "":
                continue
            if name == "baseline_value":
                # baseline_value can be a date, a quoted literal or a value list, so it is checked like subset_condition
                if BAD_SQL.search(str(v)):
                    return "Error", "baseline_value contains a disallowed token"
            elif not NUM.match(str(v).strip()):
                return "Error", f"Parameter {name} must be numeric, got {v!r}"
            params[name.upper()] = str(v) if name == "baseline_value" else str(v).strip()
        params["RUN_DATE"] = now().strftime("%Y-%m-%d %H:%M:%S")
        subset = td.get("subset_condition")
        if subset:
            if BAD_SQL.search(subset):
                return "Error", "subset_condition contains a disallowed token"
            flag = f"CASE WHEN ({subset}) THEN 1 END"
            params["SUBSET_CONDITION"] = subset
            params["SUBSET_ROW"] = f"({flag})"
            if col:
                params["COLUMN_NAME"] = f"(CASE WHEN ({subset}) THEN {q(col)} END)"
        else:
            params["SUBSET_CONDITION"] = "1=1"
            params["SUBSET_ROW"] = "*"
            if col:
                params["COLUMN_NAME"] = q(col)
        if col:
            params["COLUMN_NAME_NO_QUOTES"] = col
        bv = td.get("baseline_value")
        params["BASELINE_VALUE_LIST"] = ", ".join(lit(x) for x in value_list(bv)) if bv is not None else "NULL"
        params["BASELINE_VALUE_LITERAL"] = lit(bv) if bv is not None else "NULL"
        params["VARCHAR_TYPE"] = "VARCHAR"
        if col:
            params["VALUE_LIST_COLUMN"] = f"CAST({params['COLUMN_NAME']} AS VARCHAR)"
        params["VALUE_LIST_LITERALS"] = (", ".join(lit(x) for x in value_list(bv) if x != "") if bv is not None else "") or "NULL"
        if col:
            params["VALUE_LIST_DISTINCT"] = params["VALUE_LIST_COLUMN"]
        params["VALUE_LIST_CT"] = str(len({x for x in value_list(bv) if x != ""})) if bv is not None else "0"
        cq = td.get("custom_query")
        if td["test_type"] == "Volume_Trend" and not (cq and str(cq).strip()):
            cq = "COUNT(*)"
        if cq and str(cq).strip():
            if BAD_SQL.search(str(cq).rstrip().rstrip(";")):
                return "Error", "custom_query contains a disallowed token"
            params["CUSTOM_QUERY"] = str(cq).strip().rstrip(";").strip()
        measure = expand_funcs(render(td["measure"], params))
        cond = expand_funcs(render(td["test_condition"] or "", params))
        leftovers = set(PLACEHOLDER.findall(measure + " " + cond))
        if leftovers:
            return "Skipped", "Unresolved placeholders: " + ", ".join(sorted(leftovers))
        td["expr_measure"] = measure
        td["expr_cond"] = f"{td['test_operator']} {cond}"
        return None, None
    return (prepare,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Column tests
    All column tests for a table run in a single scan, so a large table is read once per run.
    """)
    return


@app.cell
def _(q):
    def run_group(con, key, tds):
        """Run all tests of one table in a single scan. Returns {id: (measure, code)} or raises."""
        selects = []
        for i, td in enumerate(tds):
            selects.append(f"({td['expr_measure']}) AS m{i}")
            selects.append(f"CASE WHEN ({td['expr_measure']}) {td['expr_cond']} THEN 0 ELSE 1 END AS c{i}")
        sql = f"SELECT {', '.join(selects)} FROM {q(key[0])}.{q(key[1])}.{q(key[2])}"
        row = con.execute(sql).fetchone()
        return {td["id"]: (row[2 * i], row[2 * i + 1]) for i, td in enumerate(tds)}
    return (run_group,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Run
    For each suite: load the definitions, validate them against the live catalog, run the column and query tests, write the results, and fail the run if a result is missing.
    """)
    return


@app.cell
def _(CURRENT, ENGINE_VERSION, FUNCS, GANDER_DB, Path, apply_history, defaultdict, duckdb, json, load_definitions, load_funcs, now, prepare, run_group, step, uuid):
    def main(SUITE_ID):
        if not SUITE_ID:
            raise SystemExit("SUITE_ID is required")
        started = now()
        run_id = str(uuid.uuid4())
        CURRENT["run_id"] = run_id
        CURRENT["suite_id"] = SUITE_ID
        step("start", "running")
        con = duckdb.connect(f"md:{GANDER_DB}?attach_mode=single")
        FUNCS.clear()
        FUNCS.update(load_funcs(con))
        for c in ("groupby_names", "having_condition", "match_schema_name", "match_table_name", "match_column_names", "match_subset_condition",
                  "match_groupby_names", "match_having_condition", "custom_query", "window_date_column", "window_days"):
            con.execute(f"ALTER TABLE core.test_definitions ADD COLUMN IF NOT EXISTS {c} VARCHAR")
        con.execute("ALTER TABLE core.test_definitions ADD COLUMN IF NOT EXISTS skip_errors INTEGER DEFAULT 0")
        for c in ("history_calculation", "history_calculation_upper"):
            con.execute(f"ALTER TABLE core.test_definitions ADD COLUMN IF NOT EXISTS {c} VARCHAR")
        con.execute("ALTER TABLE core.test_definitions ADD COLUMN IF NOT EXISTS history_lookback INTEGER")
        row = con.execute("SELECT table_group_id FROM core.test_suites WHERE suite_id = ?", [SUITE_ID]).fetchone()
        CURRENT["table_group_id"] = row[0] if row and row[0] else ""

        step("defs", "running")
        tds = load_definitions(con)
        step("defs", "ok", rows=len(tds))
        if not tds:
            step("defs", "failed", error="no active tests for suite")
            raise SystemExit(f"no active tests for suite {SUITE_ID}")

        step("validate", "running")
        for db in sorted({t["database_name"] for t in tds if t["database_name"]}):
            con.execute(f"ATTACH IF NOT EXISTS 'md:{db}'")
        catalog = defaultdict(set)
        for db, sch, tbl, col in con.execute(
            "SELECT database_name, schema_name, table_name, column_name FROM duckdb_columns() "
            "WHERE database_name IN (SELECT DISTINCT database_name FROM core.test_definitions WHERE suite_id = ?)",
            [SUITE_ID],
        ).fetchall():
            catalog[(db, sch, tbl)].add(col)
        apply_history(con, tds)
        results = {}
        runnable = []
        for td in tds:
            status, msg = prepare(td, catalog)
            if status:
                results[td["id"]] = (status, None, None, msg)
            else:
                runnable.append(td)
        step("validate", "ok", rows=len(runnable))

        step("execute", "running")
        groups = defaultdict(list)
        for td in [t for t in runnable if not t.get("query_sql")]:
            groups[(td["database_name"], td["schema_name"], td["table_name"])].append(td)
        for key, members in groups.items():
            try:
                out = run_group(con, key, members)
                for td in members:
                    results[td["id"]] = ("done",) + out[td["id"]] + (None,)
            except Exception as exc:  # isolate the failing test by running each alone
                for td in members:
                    try:
                        out = run_group(con, key, [td])
                        results[td["id"]] = ("done",) + out[td["id"]] + (None,)
                    except Exception as inner:
                        results[td["id"]] = ("Error", None, None, str(inner)[:500])
        qn = 0
        for td in [t for t in runnable if t.get("query_sql")]:
            qn += 1
            try:
                cur = con.execute(td["query_sql"])
                r = cur.fetchone()
                row = dict(zip([d[0].lower() for d in cur.description], r)) if r else {}
                code = row.get("result_code")
                if code is None:
                    results[td["id"]] = ("Error", row.get("result_measure"), None, row.get("result_message") or "Query returned no result code")
                else:
                    results[td["id"]] = ("query", row.get("result_measure"), int(code), row.get("result_message"))
            except Exception as exc:
                results[td["id"]] = ("Error", None, None, str(exc)[:500])
        step("execute", "ok", rows=len(groups) + qn)

        step("write", "running")
        tested_at = now()
        rows = []
        counts = defaultdict(int)
        for td in tds:
            status, measure, code, msg = results[td["id"]]
            severity = td["severity"] or td["default_severity"] or "Fail"
            if status == "query" and code == -1:
                status = "Skipped"
            elif status == "query":
                if code == 1:
                    status = "Passed"
                else:
                    status = "Warning" if severity == "Warning" else "Failed"
            elif status == "done":
                if code == 1:
                    status = "Passed"
                    msg = f"{td['measure_uom'] or 'Measure'}: {measure}, Test: {td['expr_cond']}"
                else:
                    status = "Warning" if severity == "Warning" else "Failed"
                    msg = f"{td['except_message'] or td['test_name_short']} ({td['measure_uom'] or 'measure'}: {measure}, Test: {td['expr_cond']})"
            if td.get("learning"):
                status, msg = "Skipped", f"Learning: measure {measure} recorded, no earlier results to set the tolerances from yet"
            counts[status] += 1
            rows.append({
                "run_id": run_id, "test_definition_id": td["id"], "test_type": td["test_type"],
                "database_name": td["database_name"], "schema_name": td["schema_name"], "table_name": td["table_name"],
                "column_name": td["column_name"], "result_status": status,
                "result_code": None if code is None else str(code),
                "result_measure": None if measure is None else str(measure),
                "threshold_value": td["threshold_value"], "severity": severity, "result_message": msg,
                "measure_sql": (td.get("query_sql") or (f"{td.get('expr_measure')} {td.get('expr_cond')}" if td.get("expr_measure") else None)),
                "tested_at": tested_at.isoformat(sep=" "),
            })
        path = Path("/tmp/gander_results.jsonl")
        with open(path, "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        colspec = ", ".join(f"'{k}': 'VARCHAR'" for k in rows[0])
        con.execute(
            "INSERT INTO core.test_results SELECT run_id, test_definition_id, test_type, database_name, schema_name, "
            "table_name, column_name, result_status, TRY_CAST(result_code AS INTEGER), result_measure, threshold_value, "
            "severity, result_message, measure_sql, CAST(tested_at AS TIMESTAMP) "
            f"FROM read_json('{path}', format='newline_delimited', columns={{{colspec}}})"
        )
        con.execute(
            "INSERT INTO core.test_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [run_id, SUITE_ID, started, now(), "Complete", len(tds), counts["Passed"], counts["Failed"],
             counts["Warning"], counts["Error"], counts["Skipped"], ENGINE_VERSION],
        )
        step("write", "ok", rows=len(rows), effect=f"table:{GANDER_DB}.core.test_results")

        step("verify", "running")
        n = con.execute("SELECT count(*) FROM core.test_results WHERE run_id = ?", [run_id]).fetchone()[0]
        if n != len(tds):
            step("verify", "failed", error=f"expected {len(tds)} results, found {n}")
            raise SystemExit("result count mismatch")
        step("verify", "ok", rows=n)
        print(json.dumps({"run_id": run_id, "suite": SUITE_ID, "counts": dict(counts)}))
        step("@flight", "ok")
    return (main,)


@app.cell
def _(SUITE_IDS, main, mo):
    if mo.app_meta().mode == "script":
        _ids = [x.strip() for x in SUITE_IDS.split(",") if x.strip()]
        if not _ids:
            raise SystemExit("SUITE_ID is required")
        for _id in _ids:
            print(f"== suite {_id}", flush=True)
            main(_id)
    return



if __name__ == "__main__":
    app.run()
