import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Gander: profiler

    Profiles every table in one or more table groups and writes column statistics, frequent values and
    patterns to `core.profile_results`.

    Gander is a MotherDuck-native data quality engine. It is a reimagining of the open-source
    [DataKitchen TestGen](https://github.com/DataKitchen/dataops-testgen) project (Apache 2.0): test and
    anomaly definitions are read from the `meta` schema, SQL is translated from PostgreSQL to DuckDB once, when it is loaded,
    and all state lives in your MotherDuck database. Modified by Gander. See NOTICE.

    **Config:** `TABLE_GROUP_ID` (comma separated list), `GANDER_DB`.
    **Reads:** `core.table_groups`, `core.data_sources`, `meta.*`.
    **Writes:** `core.profile_runs`, `core.profile_results`, `core.profile_frequent_values`.
    """)
    return


@app.cell
def _():
    import marimo as mo
    import json
    import os
    import re
    import uuid
    from datetime import datetime, timezone
    from decimal import Decimal
    from pathlib import Path
    import duckdb
    import yaml
    return (Decimal, Path, datetime, duckdb, json, mo, os, re, timezone, uuid, yaml,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Configuration and column groups
    Environment settings, plus the lists of statistics columns that decide how each result is typed on the way into MotherDuck.
    """)
    return


@app.cell
def _(os, re):
    ENGINE_VERSION = "0.3.0"
    GANDER_DB = os.environ.get("GANDER_DB", "gander")
    TABLE_GROUP_IDS = os.environ.get("TABLE_GROUP_ID", "").strip()
    SAMPLE_PERCENT = float(os.environ.get("PROFILE_SAMPLE_PERCENT", "0") or 0)
    SAMPLE_MIN_ROWS = int(os.environ.get("PROFILE_SAMPLE_MIN_ROWS", "15000") or 15000)
    MAX_PATTERN_LENGTH = 25
    EXACT_SUM_EXCLUDED = {"hugeint", "uhugeint", "ubigint", "bignum"}
    FUNC_PATTERN = re.compile(r"<%(\w+)(?:;(.+?))?%>")
    FUNC_ARG_PATTERN = re.compile(r"\{\$(\d+)\}")
    PARAM_PATTERN = re.compile(r"\{([A-Z_]+)\}")
    BIGINT_COLS = (
        "record_ct value_ct distinct_value_ct null_value_ct min_length max_length zero_value_ct distinct_std_value_ct "
        "sample_value_ct zero_length_ct lead_space_ct quoted_value_ct includes_digit_ct filled_value_ct upper_case_ct "
        "lower_case_ct non_alpha_ct non_printing_ct numeric_ct date_ct embedded_space_ct pattern_ct_0 pattern_ct_1 "
        "pattern_ct_2 pattern_ct_3 pattern_ct_4 distinct_pattern_ct sample_pattern_value_ct before_1yr_date_ct "
        "before_5yr_date_ct before_20yr_date_ct before_100yr_date_ct within_1yr_date_ct within_1mo_date_ct "
        "future_date_ct distant_future_date_ct date_days_present date_weeks_present date_months_present boolean_true_ct"
    ).split()
    DOUBLE_COLS = (
        "avg_length avg_embedded_spaces min_value min_value_over_0 max_value avg_value stdev_value percentile_25 "
        "percentile_50 percentile_75 fractional_sum sum_value"
    ).split()
    VARCHAR_COLS = (
        "min_text max_text std_pattern_match pattern_0 pattern_1 pattern_2 pattern_3 pattern_4 multiset_hash epoch_sum"
    ).split()
    TIMESTAMP_COLS = ["min_date", "max_date"]
    MEASURE_TYPES = (
        {c: "BIGINT" for c in BIGINT_COLS} | {c: "DOUBLE" for c in DOUBLE_COLS}
        | {c: "VARCHAR" for c in VARCHAR_COLS} | {c: "TIMESTAMP" for c in TIMESTAMP_COLS}
    )
    BASE_COLS = {
        "profile_run_id": "VARCHAR", "table_group_id": "VARCHAR", "database_name": "VARCHAR", "schema_name": "VARCHAR",
        "table_name": "VARCHAR", "column_name": "VARCHAR", "position": "INTEGER", "column_type": "VARCHAR",
        "db_data_type": "VARCHAR", "general_type": "VARCHAR", "logical_type": "VARCHAR", "run_date": "TIMESTAMP",
        "sample_percent": "DOUBLE", "profiling_error": "VARCHAR",
    }
    FREQ_COLS = {
        "profile_run_id": "VARCHAR", "table_group_id": "VARCHAR", "schema_name": "VARCHAR", "table_name": "VARCHAR",
        "column_name": "VARCHAR", "value": "VARCHAR", "value_ct": "BIGINT", "value_rank": "BIGINT",
        "other_distinct_ct": "BIGINT", "sample_value_ct": "BIGINT", "distinct_value_hash": "VARCHAR",
    }
    return (BASE_COLS, BIGINT_COLS, DOUBLE_COLS, ENGINE_VERSION, EXACT_SUM_EXCLUDED, FREQ_COLS, FUNC_ARG_PATTERN, FUNC_PATTERN, GANDER_DB, MAX_PATTERN_LENGTH, MEASURE_TYPES, PARAM_PATTERN, SAMPLE_MIN_ROWS, SAMPLE_PERCENT, TABLE_GROUP_IDS, TIMESTAMP_COLS, VARCHAR_COLS,)


@app.cell
def _():
    def step(node, status, **fields):
        extra = "".join(f' {k}="{v}"' if (" " in str(v) or "=" in str(v)) else f" {k}={v}" for k, v in fields.items())
        print(f"@flight-run {node} {status}{extra}", flush=True)
    return (step,)


@app.cell
def _(datetime, timezone):
    def now():
        return datetime.now(timezone.utc).replace(tzinfo=None)
    return (now,)


@app.cell
def _():
    def sql_lit(v):
        return "'" + str(v).replace("'", "''") + "'"
    return (sql_lit,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## SQL templating
    The profiling queries are TestGen templates. These helpers resolve `{PARAMS}`, conditional blocks and the stored functions inside them.
    """)
    return


@app.cell
def _(re):
    def apply_blocks(sql, flags):
        out, stack = [], []
        for line in sql.split("\n"):
            s = line.strip()
            m = re.match(r"--\s*TG-IF\s+(\w+)", s)
            if m:
                stack.append(bool(flags.get(m.group(1), False)))
                continue
            if re.match(r"--\s*TG-ELSE", s):
                stack[-1] = not stack[-1]
                continue
            if re.match(r"--\s*TG-ENDIF", s):
                stack.pop()
                continue
            if all(stack):
                out.append(line)
        return "\n".join(out)
    return (apply_blocks,)


@app.cell
def _(PARAM_PATTERN):
    def replace_params(sql, params):
        return PARAM_PATTERN.sub(lambda m: str(params[m.group(1)]) if m.group(1) in params else m.group(0), sql)
    return (replace_params,)


@app.cell
def _(FUNC_ARG_PATTERN, FUNC_PATTERN):
    def expand_functions(sql, funcs):
        def repl(m):
            name, args_str = m.group(1), m.group(2) or ""
            tpl = funcs[name]
            args = args_str.split(";")
            return FUNC_ARG_PATTERN.sub(lambda a: args[int(a.group(1)) - 1], tpl)

        return FUNC_PATTERN.sub(repl, sql)
    return (expand_functions,)


@app.cell
def _(apply_blocks, expand_functions, replace_params):
    def render(sql, flags, params, funcs):
        return expand_functions(replace_params(apply_blocks(sql, flags), params), funcs)
    return (render,)


@app.cell
def _(Decimal, datetime):
    def jsonable(v):
        if v is None:
            return None
        if isinstance(v, (datetime,)):
            return v.isoformat(sep=" ")
        if isinstance(v, (Decimal, int, float, bool)):
            return str(v)
        return v if isinstance(v, str) else str(v)
    return (jsonable,)


@app.cell
def _():
    def run_query(con, sql):
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description]
        return cols, cur.fetchall()
    return (run_query,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## State tables and bulk inserts
    Tables are created when missing. Inserts use an explicit column list, so columns added by other engines never break this one.
    """)
    return


@app.cell
def _(BASE_COLS, FREQ_COLS, GANDER_DB, MEASURE_TYPES):
    def ensure_tables(con):
        con.execute(f'CREATE SCHEMA IF NOT EXISTS "{GANDER_DB}".core')
        defs = ", ".join(f"{k} {v}" for k, v in (BASE_COLS | MEASURE_TYPES).items())
        con.execute(f'CREATE TABLE IF NOT EXISTS "{GANDER_DB}".core.profile_results ({defs})')
        fdefs = ", ".join(f"{k} {v}" for k, v in FREQ_COLS.items())
        con.execute(f'CREATE TABLE IF NOT EXISTS "{GANDER_DB}".core.profile_frequent_values ({fdefs})')
        con.execute(
            f'CREATE TABLE IF NOT EXISTS "{GANDER_DB}".core.profile_runs (profile_run_id VARCHAR, table_group_id VARCHAR, '
            "started_at TIMESTAMP, ended_at TIMESTAMP, status VARCHAR, table_ct INTEGER, column_ct INTEGER, "
            "error_ct INTEGER, sample_percent DOUBLE, engine_version VARCHAR)"
        )
    return (ensure_tables,)


@app.cell
def _(GANDER_DB, Path, json, jsonable):
    def bulk_insert(con, table, spec, rows, tag):
        if not rows:
            return
        path = Path(f"/tmp/gander_{tag}.jsonl")
        with open(path, "w") as f:
            for r in rows:
                f.write(json.dumps({k: jsonable(r.get(k)) for k in spec}) + "\n")
        colspec = ", ".join(f"'{k}': 'VARCHAR'" for k in spec)
        selects = ", ".join(f"TRY_CAST({k} AS {t}) AS {k}" if t != "VARCHAR" else k for k, t in spec.items())
        con.execute(
            f'INSERT INTO "{GANDER_DB}".core.{table} ({", ".join(spec)}) SELECT {selects} '
            f"FROM read_json('{path}', format='newline_delimited', columns={{{colspec}}})"
        )
    return (bulk_insert,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Run
    One profile run per table group: attach the source database, list the tables (honouring the schema list and the exclude patterns), profile each table, then record the run. `TABLE_GROUP_ID` may hold several ids and each is profiled in turn.
    """)
    return


@app.cell
def _(BASE_COLS, ENGINE_VERSION, EXACT_SUM_EXCLUDED, FREQ_COLS, GANDER_DB, MAX_PATTERN_LENGTH, MEASURE_TYPES, SAMPLE_MIN_ROWS, SAMPLE_PERCENT, bulk_insert, duckdb, ensure_tables, json, now, render, run_query, sql_lit, step, uuid, yaml):
    def main(TABLE_GROUP_ID):
        if not TABLE_GROUP_ID:
            raise SystemExit("TABLE_GROUP_ID is required")
        started = now()
        run_id = str(uuid.uuid4())
        step("start", "running")
        con = duckdb.connect(f"md:{GANDER_DB}?attach_mode=single")
        ensure_tables(con)

        tg = con.execute(
            "SELECT database_name, schema_name, tables_filter, tables_exclude FROM core.table_groups WHERE table_group_id = ?",
            [TABLE_GROUP_ID],
        ).fetchone()
        if not tg:
            raise SystemExit(f"unknown table group {TABLE_GROUP_ID}")
        db, schemas_csv, tables_filter, tables_exclude = tg
        schemas = [s.strip() for s in schemas_csv.split(",") if s.strip()]
        templates = dict(con.execute(
            "SELECT path, content FROM meta.source_files WHERE path LIKE 'flavors/duckdb/%'"
        ).fetchall())
        funcs = yaml.safe_load(templates["flavors/duckdb/profiling/templated_functions.yaml"])
        column_sql = templates["flavors/duckdb/profiling/column_profiling.sql"]
        freq_sql = templates["flavors/duckdb/profiling/frequency_analysis.sql"]
        schema_sql = templates["flavors/duckdb/data_chars/get_schema_ddf.sql"]

        step("discover", "running")
        src = con.execute("SELECT attach_url FROM core.data_sources WHERE database_name = ?", [db]).fetchone()
        con.execute(f"ATTACH IF NOT EXISTS {sql_lit(src[0] if src and src[0] else 'md:' + db)} AS \"{db}\"")
        con.execute(f'USE "{db}"')
        criteria = ""
        if tables_filter:
            names = [t.strip() for t in tables_filter.split(",") if t.strip()]
            criteria = "AND c.table_name IN (" + ", ".join(sql_lit(n) for n in names) + ")"
        for pat in [p.strip() for p in (tables_exclude or "").split(",") if p.strip()]:
            criteria += " AND c.table_name NOT LIKE " + sql_lit(pat) + " ESCAPE '\\'"
        columns = []
        for schema in schemas:
            chars_sql = schema_sql.replace("{DATA_SCHEMA}", schema.replace("'", "''")).replace("{TABLE_CRITERIA}", criteria)
            cols, rows = run_query(con, chars_sql)
            for r in rows:
                d = dict(zip(cols, r))
                d["_schema"] = schema
                columns.append(d)
        table_names = sorted({(c["_schema"], c["table_name"]) for c in columns})
        step("discover", "ok", rows=len(columns))

        run_date = now()
        run_date_str = run_date.strftime("%Y-%m-%d %H:%M:%S")
        result_rows, freq_rows = [], []
        error_ct = 0
        table_rowcounts = {}
        for s, t in table_names:
            n = con.execute(f'SELECT count(*) FROM "{s}"."{t}"').fetchone()[0]
            table_rowcounts[(s, t)] = n

        step("profile", "running")
        for i, c in enumerate(columns):
            t, name, gt = c["table_name"], c["column_name"], c["general_type"]
            schema = c["_schema"]
            do_sample = SAMPLE_PERCENT > 0 and table_rowcounts[(schema, t)] > SAMPLE_MIN_ROWS
            column_type = (c["column_type"] or "").lower()
            exact_sum = gt == "N" and (c["logical_type"] == "integer" or bool(c["is_decimal"])) and column_type not in EXACT_SUM_EXCLUDED
            flags = {
                "do_sample": do_sample, "do_sample_bool": do_sample,
                "is_type_A": gt == "A", "is_type_N": gt == "N", "is_type_D": gt == "D", "is_type_B": gt == "B",
                "is_type_ADN": gt in ("A", "D", "N"), "is_type_DN": gt in ("D", "N"), "is_type_X": gt == "X",
                "is_not_A": gt != "A", "is_not_A_or_X": gt not in ("A", "X"),
                "is_distinct_countable": gt not in ("A", "X"), "is_X_text_counted": False,
                "is_A_sampling": gt == "A" and do_sample, "is_A_no_sampling": gt == "A" and not do_sample,
                "is_N_decimal": gt == "N" and bool(c["is_decimal"]), "is_N_exact_sum": exact_sum,
                "is_N_approx_pctile": gt == "N", "is_N_exact_pctile": False,
                "is_A_hashed": False, "is_DN_hashed": False, "is_epoch_summed": False,
            }
            params = {
                "COL_NAME": name.replace('"', '""'), "DATA_SCHEMA": schema.replace('"', '""'),
                "DATA_TABLE": t.replace('"', '""'), "TABLE_FILTER_OPEN": "", "TABLE_FILTER_CLOSE": "",
                "RUN_DATE": run_date_str, "SAMPLE_PERCENT_CALC": SAMPLE_PERCENT, "MAX_PATTERN_LENGTH": MAX_PATTERN_LENGTH,
            }
            row = {
                "profile_run_id": run_id, "table_group_id": TABLE_GROUP_ID, "database_name": db, "schema_name": schema,
                "table_name": t, "column_name": name, "position": c["ordinal_position"], "column_type": c["column_type"],
                "db_data_type": c["db_data_type"], "general_type": gt, "logical_type": c["logical_type"],
                "run_date": run_date, "sample_percent": SAMPLE_PERCENT if do_sample else None,
            }
            try:
                mcols, mrows = run_query(con, render(column_sql, flags, params, funcs))
                for k, v in zip(mcols, mrows[0]):
                    if k in MEASURE_TYPES:
                        row[k] = v
            except Exception as exc:
                row["profiling_error"] = str(exc)[:500]
                error_ct += 1
            result_rows.append(row)

            if gt == "A" and not row.get("profiling_error") and (row.get("value_ct") or 0) > 0:
                try:
                    fcols, frows = run_query(con, render(freq_sql, flags, params, funcs))
                    for fr in frows:
                        d = dict(zip(fcols, fr))
                        freq_rows.append({
                            "profile_run_id": run_id, "table_group_id": TABLE_GROUP_ID, "schema_name": schema,
                            "table_name": t, "column_name": name, "value": d.get("value"), "value_ct": d.get("value_ct"),
                            "value_rank": d.get("value_rank"), "other_distinct_ct": d.get("other_distinct_ct"),
                            "sample_value_ct": d.get("sample_value_ct"), "distinct_value_hash": d.get("distinct_value_hash"),
                        })
                except Exception as exc:
                    row["profiling_error"] = ("frequency: " + str(exc))[:500]
                    error_ct += 1
            if (i + 1) % 10 == 0:
                step("profile", "running", rows=i + 1)
        step("profile", "ok", rows=len(result_rows))

        step("write", "running")
        bulk_insert(con, "profile_results", BASE_COLS | MEASURE_TYPES, result_rows, "profile")
        bulk_insert(con, "profile_frequent_values", FREQ_COLS, freq_rows, "freq")
        con.execute(
            f'INSERT INTO "{GANDER_DB}".core.profile_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            [run_id, TABLE_GROUP_ID, started, now(), "Complete" if not error_ct else "Complete with errors",
             len(table_names), len(columns), error_ct, SAMPLE_PERCENT or None, ENGINE_VERSION],
        )
        step("write", "ok", rows=len(result_rows), effect=f"table:{GANDER_DB}.core.profile_results")

        step("verify", "running")
        n = con.execute(f'SELECT count(*) FROM "{GANDER_DB}".core.profile_results WHERE profile_run_id = ?', [run_id]).fetchone()[0]
        if n != len(columns):
            step("verify", "failed", error=f"expected {len(columns)} rows, found {n}")
            raise SystemExit("profile row count mismatch")
        step("verify", "ok", rows=n)
        print(json.dumps({"profile_run_id": run_id, "tables": len(table_names), "columns": len(columns), "errors": error_ct, "frequent_values": len(freq_rows)}))
        step("@flight", "ok")
    return (main,)


@app.cell
def _(TABLE_GROUP_IDS, main, mo):
    if mo.app_meta().mode == "script":
        _ids = [x.strip() for x in TABLE_GROUP_IDS.split(",") if x.strip()]
        if not _ids:
            raise SystemExit("TABLE_GROUP_ID is required")
        for _id in _ids:
            print(f"== table group {_id}", flush=True)
            main(_id)
    return



if __name__ == "__main__":
    app.run()
