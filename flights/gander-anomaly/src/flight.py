import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Gander: anomaly engine

    Classifies columns (functional data type, PII flag, datatype suggestions) and screens the profile
    results for hygiene anomalies.

    Gander is a MotherDuck-native data quality engine. It is a reimagining of the open-source
    [DataKitchen TestGen](https://github.com/DataKitchen/dataops-testgen) project (Apache 2.0): test and
    anomaly definitions are read from the `meta` schema, SQL is translated from PostgreSQL to DuckDB once, when it is loaded,
    and all state lives in your MotherDuck database. Modified by Gander. See NOTICE.

    **Config:** `TABLE_GROUP_ID` (comma separated list), `GANDER_DB`, optional `PROFILE_RUN_ID`.
    **Reads:** the latest profile run for each table group, plus `meta.*`.
    **Writes:** `core.profile_anomaly_results` and the classification columns on `core.profile_results`.
    """)
    return


@app.cell
def _():
    import marimo as mo
    import os, re, sys, uuid, datetime
    import duckdb
    return (datetime, duckdb, mo, os, re, sys, uuid,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Configuration
    Environment settings for the table groups to process and the column-name masks for id and surrogate-key columns.
    """)
    return


@app.cell
def _(os):
    ENGINE_VERSION = "0.5.0"
    DB = os.environ.get("GANDER_DB", "gander")
    TG_LIST = os.environ.get("TABLE_GROUP_ID", "").strip()
    RUN_ID = os.environ.get("PROFILE_RUN_ID", "")
    ID_MASK = os.environ.get("PROFILE_ID_COLUMN_MASK", "%_id")
    SK_MASK = os.environ.get("PROFILE_SK_COLUMN_MASK", "%_sk")
    PII_SCRUB = os.environ.get("PII_SCRUB", "true").strip().lower() not in ("false", "0", "no")
    return (DB, ENGINE_VERSION, ID_MASK, PII_SCRUB, RUN_ID, SK_MASK, TG_LIST,)


@app.cell
def _():
    def q(s):
        return "'" + str(s).replace("'", "''") + "'"
    return (q,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Reading the translated SQL
    `gander-metadata-loader` converts TestGen's PostgreSQL to DuckDB once and stores it in `meta` (`duck_sql`, `*_duck`).
    This engine only splits statements and fills in the run-time `:PARAMETERS`.
    """)
    return


@app.cell
def _():
    def split_statements(sql):
        stmts, cur, inq = [], [], False
        i, n = 0, len(sql)
        while i < n:
            c = sql[i]
            cur.append(c)
            if c == "'":
                if inq and i + 1 < n and sql[i + 1] == "'":
                    cur.append("'"); i += 1
                else:
                    inq = not inq
            elif c == ";" and not inq:
                s = "".join(cur).strip()
                if s.rstrip(";").strip():
                    stmts.append(s.rstrip(";"))
                cur = []
            i += 1
        s = "".join(cur).strip()
        if s:
            stmts.append(s)
        return stmts
    return (split_statements,)


@app.cell
def _(re):
    def fill(sql, params=None):
        """Substitute :NAME parameters (not the :: cast)."""
        for k, v in (params or {}).items():
            sql = re.sub(r"(?<!:):" + k + r"\b", lambda _m, v=v: v, sql)
        return sql
    return (fill,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Macros
    TestGen's stored functions are defined as DuckDB macros in `main` before any screen runs.
    """)
    return


@app.cell
def _():
    MACROS = [
        "CREATE OR REPLACE MACRO main.fn_frequent_value(f, r) AS f[r].value",
        "CREATE OR REPLACE MACRO main.fn_frequent_ct(f, r) AS f[r].ct",
        "CREATE OR REPLACE MACRO main.fn_frequent_size(f) AS len(coalesce(f, []))",
        "CREATE OR REPLACE MACRO main.fn_frequent_has(f, v) AS len(list_filter(coalesce(f, []), x -> x.value ILIKE v)) > 0",
        "CREATE OR REPLACE MACRO main.fn_frequent_like(f, p) AS len(list_filter(coalesce(f, []), x -> x.value LIKE p)) > 0",
        "CREATE OR REPLACE MACRO main.fn_frequent_display(f) AS "
        "array_to_string(list_transform(coalesce(f, []), x -> x.value || ' (' || x.ct::VARCHAR || ')'), ', ')",
        "CREATE OR REPLACE MACRO main.fn_frequent_value_list(f) AS "
        "array_to_string(list_transform(list_filter(coalesce(f, []), x -> position('|' IN x.value) = 0), x -> x.value), '|')",
        "CREATE OR REPLACE MACRO main.fn_frequent_ct_value_list(f) AS "
        "left(array_to_string(list_transform(coalesce(f, []), x -> x.ct::VARCHAR || ' | ' || x.value), ' | '), 1000)",
        "CREATE OR REPLACE MACRO main.fn_charcount(s, t) AS (length(s) - length(replace(s, t, ''))) // length(t)",
        "CREATE OR REPLACE MACRO main.fn_count_intersecting_items(a, b, sep) AS "
        "len(list_distinct(list_intersect(string_split(a, sep), string_split(b, sep))))",
        "CREATE OR REPLACE MACRO main.fn_extract_intersecting_items(a, b, sep) AS "
        "array_to_string(list_sort(list_distinct(list_intersect(string_split(a, sep), string_split(b, sep)))), sep)",
        "CREATE OR REPLACE MACRO main.fn_extract_distinct_items(a, sep) AS "
        "array_to_string(list_sort(list_distinct(string_split(a, sep))), sep)",
        "CREATE OR REPLACE MACRO main.fn_normal_tail(z) AS exp(-z * z / 2) / sqrt(2 * pi()) * (1 / (1 + 0.2316419 * abs(z))) * (0.319381530 + (1 / (1 + 0.2316419 * abs(z))) * (-0.356563782 + (1 / (1 + 0.2316419 * abs(z))) * (1.781477937 + (1 / (1 + 0.2316419 * abs(z))) * (-1.821255978 + (1 / (1 + 0.2316419 * abs(z))) * 1.330274429))))",
        "CREATE OR REPLACE MACRO main.fn_normal_cdf(z) AS CASE WHEN z >= 0 THEN 1 - main.fn_normal_tail(z) ELSE main.fn_normal_tail(z) END",
        "CREATE OR REPLACE MACRO main.datediff(t, a, b) AS CASE upper(t) "
        "WHEN 'DAY' THEN date_diff('day', a, b) WHEN 'DD' THEN date_diff('day', a, b) "
        "WHEN 'WEEK' THEN date_diff('week', a, b) WHEN 'WK' THEN date_diff('week', a, b) "
        "WHEN 'MON' THEN date_diff('month', a, b) WHEN 'MM' THEN date_diff('month', a, b) "
        "WHEN 'QUARTER' THEN date_diff('quarter', a, b) WHEN 'QTR' THEN date_diff('quarter', a, b) "
        "WHEN 'YEAR' THEN date_diff('year', a, b) WHEN 'YY' THEN date_diff('year', a, b) END",
    ]
    FV_T = "STRUCT(value VARCHAR, ct BIGINT)[]"
    return (FV_T, MACROS,)


@app.cell
def _():
    def log(msg):
        print(msg, flush=True)
    return (log,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Running a template file
    Reads the translated SQL from `meta.source_files.duck_sql`, substitutes the parameters and runs each statement.
    """)
    return


@app.cell
def _(fill, log, split_statements):
    def run_file(con, path, params):
        """Run one translated TestGen profiling SQL file (PII flagging, datatype suggestions)."""
        sql = fill(con.execute("SELECT duck_sql FROM meta.source_files WHERE path = ?", [path]).fetchone()[0], params)
        ok = bad = 0
        for s in split_statements(sql):
            try:
                con.execute(s); ok += 1
            except Exception as e:
                bad += 1
                log(f"  {path} stmt failed: {str(e)[:260]} || {' '.join(s.split())[:140]}")
        log(f"{path}: {ok} ok, {bad} failed")
        return bad
    return (run_file,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Run
    Per table group: define the macros, classify columns, run the PII and datatype screens, then run every anomaly screen and store the findings. One failing screen is logged and counted but never stops the others.
    """)
    return


@app.cell
def _(DB, ENGINE_VERSION, FV_T, ID_MASK, MACROS, PII_SCRUB, RUN_ID, SK_MASK, datetime, duckdb, fill, log, q, re, run_file, split_statements, sys):
    def main(TG):
        con = duckdb.connect(f"md:{DB}?attach_mode=single")
        con.execute(f"USE {DB}")
        t0 = datetime.datetime.utcnow()

        run_id = RUN_ID or con.execute(
            "SELECT profile_run_id FROM core.profile_runs WHERE table_group_id = ? AND status IN ('Complete','Completed','Succeeded') "
            "ORDER BY started_at DESC LIMIT 1", [TG]).fetchone()
        if isinstance(run_id, tuple):
            run_id = run_id[0]
        if not run_id:
            run_id = con.execute("SELECT profile_run_id FROM core.profile_runs WHERE table_group_id = ? "
                                 "ORDER BY started_at DESC LIMIT 1", [TG]).fetchone()[0]
        log(f"@flight-run setup running\nprofile run: {run_id}")

        for col, typ in [("frequent_values", FV_T), ("frequent_patterns", FV_T), ("functional_data_type", "VARCHAR"),
                         ("functional_table_type", "VARCHAR"), ("datatype_suggestion", "VARCHAR"), ("pii_flag", "VARCHAR"),
                         ("id", "VARCHAR"), ("mixed_case_ct", "BIGINT")]:
            con.execute(f"ALTER TABLE core.profile_results ADD COLUMN IF NOT EXISTS {col} {typ}")
        con.execute("""CREATE TABLE IF NOT EXISTS core.profile_anomaly_results (
            profile_run_id VARCHAR, table_group_id VARCHAR, anomaly_id VARCHAR, anomaly_type VARCHAR,
            issue_likelihood VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR,
            column_type VARCHAR, db_data_type VARCHAR, detail VARCHAR, impact_dimension VARCHAR,
            engine_version VARCHAR, created_at TIMESTAMP)""")
        con.execute("CREATE OR REPLACE TABLE core.variant_codings (value_type VARCHAR, check_values VARCHAR)")
        src = con.execute("SELECT content FROM meta.source_files WHERE path = 'dbsetup/050_populate_new_schema_metadata.sql'").fetchone()[0]
        vc = re.findall(r"\('(\w+)',\s*'((?:[^']|'')*)'\)", src.split("INSERT INTO variant_codings", 1)[1].split(";", 1)[0])
        for vt, cv in vc:
            con.execute("INSERT INTO core.variant_codings VALUES (?, ?)", [vt, cv.replace("''", "'")])
        log(f"variant_codings: {len(vc)} rows")

        for m in MACROS:
            con.execute(m)
        con.execute("SET search_path = 'core,main'")
        log(f"macros: {len(MACROS)}")

        con.execute(f"""UPDATE core.profile_results p SET frequent_values = f.fv
            FROM (SELECT profile_run_id, schema_name, table_name, column_name,
                         list(struct_pack(value := value, ct := value_ct) ORDER BY value_rank) AS fv
                    FROM core.profile_frequent_values WHERE value IS NOT NULL AND profile_run_id = {q(run_id)}
                   GROUP BY ALL) f
            WHERE p.profile_run_id = f.profile_run_id AND p.schema_name = f.schema_name
              AND p.table_name = f.table_name AND p.column_name = f.column_name""")
        pats = ", ".join(f"{{'value': pattern_{i}, 'ct': pattern_ct_{i}}}::STRUCT(value VARCHAR, ct BIGINT)" for i in range(5))
        con.execute(f"""UPDATE core.profile_results SET frequent_patterns =
            list_filter([{pats}], x -> x.value IS NOT NULL AND x.ct IS NOT NULL)
            WHERE profile_run_id = {q(run_id)}""")
        con.execute(f"UPDATE core.profile_results SET frequent_patterns = NULL WHERE profile_run_id = {q(run_id)} AND len(frequent_patterns) = 0")
        con.execute("UPDATE core.profile_results SET id = uuid()::VARCHAR WHERE id IS NULL")
        con.execute(f"UPDATE core.profile_results SET mixed_case_ct = value_ct - upper_case_ct - lower_case_ct - non_alpha_ct WHERE profile_run_id = {q(run_id)}")
        log("@flight-run setup succeeded")

        log("@flight-run functional running")
        fsql = con.execute("SELECT duck_sql FROM meta.source_files WHERE path = 'profiling/functional_datatype.sql'").fetchone()[0]
        params = {"PROFILE_RUN_ID": q(run_id), "TABLE_GROUPS_ID": q(TG),
                  "PROFILE_ID_COLUMN_MASK": q(ID_MASK), "PROFILE_SK_COLUMN_MASK": q(SK_MASK)}
        stmts = [s for s in split_statements(fill(fsql, params)) if "pg_advisory" not in s and "data_column_chars" not in s]
        ok = bad = 0
        for i, s in enumerate(stmts):
            try:
                con.execute(s); ok += 1
            except Exception as e:
                bad += 1
                log(f"  functional stmt {i} failed: {str(e)[:220]} || {' '.join(s.split())[:140]}")
        log(f"functional datatype statements: {ok} ok, {bad} failed of {len(stmts)}")
        # table type: cumulative/window period from profile history, plus table shape (port of functional_tabletype_stage)
        try:
            con.execute(f"""UPDATE core.profile_results SET functional_table_type = concat_ws('-', s.table_period, s.table_type)
            FROM (
              WITH cur AS (SELECT DISTINCT schema_name, table_name FROM core.profile_results WHERE profile_run_id = {q(run_id)}),
              hist AS (SELECT DISTINCT cur.schema_name, p.table_name, p.run_date, p.record_ct, p.functional_data_type
                         FROM core.profile_results p JOIN cur ON p.table_name = cur.table_name AND p.schema_name = cur.schema_name
                        WHERE p.table_group_id = {q(TG)}),
              lagged AS (SELECT *, lag(record_ct) OVER (PARTITION BY schema_name, table_name ORDER BY run_date) AS prev_record_ct,
                                  lag(run_date) OVER (PARTITION BY schema_name, table_name ORDER BY run_date) AS prev_run_date FROM hist)
              SELECT schema_name, table_name,
                CASE WHEN count(CASE WHEN prev_run_date < run_date AND prev_record_ct IS NOT NULL THEN 1 END) = 0 THEN NULL
                     WHEN sum(CASE WHEN record_ct - prev_record_ct < 0 THEN 1 ELSE 0 END) = 0 THEN 'cumulative' ELSE 'window' END AS table_period,
                CASE WHEN count(CASE WHEN functional_data_type ILIKE 'ID%' OR functional_data_type = 'Category' THEN 1 END) > 0
                      AND ((count(CASE WHEN functional_data_type ILIKE 'Period%' THEN 1 END) > 0 AND count(CASE WHEN functional_data_type ILIKE 'Measure%' THEN 1 END) > 0)
                           OR count(CASE WHEN functional_data_type ILIKE 'Measure%' THEN 1 END)::FLOAT / nullif(count(CASE WHEN functional_data_type <> 'Constant' THEN 1 END), 0)::FLOAT > 0.4) THEN 'summary'
                     WHEN count(CASE WHEN functional_data_type ILIKE 'Measure%' THEN 1 END) > 0 AND count(CASE WHEN functional_data_type ILIKE '%Transactional Date%' THEN 1 END) > 0 THEN 'transaction'
                     WHEN count(CASE WHEN functional_data_type IN ('Entity Name', 'Person Last Name', 'Person Given Name', 'Person Full Name') THEN 1 END) > 0
                      AND count(CASE WHEN functional_data_type IN ('Address', 'City', 'State') THEN 1 END) > 1 THEN 'entity'
                     WHEN count(CASE WHEN functional_data_type IN ('ID-Unique', 'ID-Unique-SK', 'ID-Secondary') THEN 1 END) > 1
                      AND count(CASE WHEN functional_data_type IN ('Attribute', 'Description') THEN 1 END) <= 1
                      AND count(CASE WHEN functional_data_type ILIKE 'Measure%' THEN 1 END) <= 1 THEN 'bridge'
                     ELSE 'domain' END AS table_type
              FROM lagged GROUP BY schema_name, table_name) s
            WHERE core.profile_results.profile_run_id = {q(run_id)} AND core.profile_results.schema_name = s.schema_name
              AND core.profile_results.table_name = s.table_name""")
            log("table types: " + str(con.execute(f"SELECT table_name || '=' || coalesce(functional_table_type, '?') FROM (SELECT DISTINCT table_name, functional_table_type FROM core.profile_results WHERE profile_run_id = {q(run_id)})").fetchall()))
        except Exception as e:
            bad += 1
            log(f"  table type step failed: {str(e)[:240]}")
        log(f"@flight-run functional {'succeeded' if bad == 0 else 'failed'}")

        log("@flight-run classify running")
        cbad = run_file(con, "profiling/pii_flag.sql", {"PROFILE_RUN_ID": q(run_id)})
        cbad += run_file(con, "profiling/datatype_suggestions.sql", {"PROFILE_RUN_ID": q(run_id), "SQL_FLAVOR": "duckdb"})
        log("pii flags: " + str(con.execute(f"SELECT pii_flag, count(*) FROM core.profile_results WHERE profile_run_id = {q(run_id)} AND pii_flag IS NOT NULL GROUP BY 1").fetchall()))
        log("type suggestions that differ: " + str(con.execute(f"SELECT count(*) FROM core.profile_results WHERE profile_run_id = {q(run_id)} AND datatype_suggestion IS NOT NULL AND lower(datatype_suggestion) <> lower(column_type)").fetchone()[0]))
        log(f"@flight-run classify {'succeeded' if cbad == 0 else 'failed'}")

        log("@flight-run screens running")
        con.execute("DELETE FROM core.profile_anomaly_results WHERE profile_run_id = ?", [run_id])
        types = con.execute("SELECT id, anomaly_type, data_object, issue_likelihood, anomaly_criteria_duck, detail_expression_duck, impact_dimension "
                            "FROM meta.anomaly_types ORDER BY id").fetchall()
        now = "now()"
        cols = ("profile_run_id, table_group_id, anomaly_id, anomaly_type, issue_likelihood, schema_name, table_name, "
                "column_name, column_type, db_data_type, detail, impact_dimension, engine_version, created_at")
        summary = []
        for aid, aname, obj, lik, crit, det, imp in types:
            meta = f"{q(aid)}, {q(aname)}, {q(lik)}"
            tail = f"{q(imp)}, {q(ENGINE_VERSION)}, {now}"
            rid = q(run_id)
            if obj == "Column":
                sql = f"""INSERT INTO core.profile_anomaly_results ({cols})
                  SELECT p.profile_run_id, p.table_group_id, {meta}, p.schema_name, p.table_name, p.column_name,
                         p.column_type, p.db_data_type, {det}, {tail}
                    FROM core.profile_results p WHERE p.profile_run_id = {rid} AND ({crit})"""
            elif obj == "Dates":
                sql = f"""INSERT INTO core.profile_anomaly_results ({cols})
                  SELECT p.profile_run_id, p.table_group_id, {meta}, p.schema_name, p.table_name,
                         CASE WHEN count(p.column_name) > 2 THEN '(multi-column)' ELSE string_agg(p.column_name, ', ' ORDER BY p.position) END,
                         NULL, NULL,
                         {det} || CASE WHEN count(p.column_name) > 2 THEN ', Columns: ' || string_agg(p.column_name, ', ' ORDER BY p.position) ELSE '' END,
                         {tail}
                    FROM core.profile_results p WHERE p.profile_run_id = {rid} AND p.general_type = 'D'
                   GROUP BY p.profile_run_id, p.table_group_id, p.schema_name, p.table_name
                  HAVING {crit}"""
            elif obj == "Multi-Col":
                sql = f"""INSERT INTO core.profile_anomaly_results ({cols})
                  WITH mults AS (
                    SELECT p.table_group_id, p.schema_name, p.column_name, count(*) AS column_ct,
                           count(DISTINCT p.column_type) AS type_ct, count(DISTINCT p.general_type) AS general_type_ct,
                           min(p.column_type) AS min_type, max(p.column_type) AS max_type,
                           min(p.distinct_pattern_ct) AS min_pattern_ct, max(p.distinct_pattern_ct) AS max_pattern_ct,
                           sum(p.distinct_pattern_ct) AS sum_pattern_ct,
                           string_agg(p.table_name, ', ' ORDER BY p.table_name) AS table_list,
                           (array_agg(fn_frequent_value(p.frequent_patterns, 1)
                              ORDER BY fn_frequent_ct(p.frequent_patterns, 1) DESC NULLS LAST,
                                       fn_frequent_value(p.frequent_patterns, 1) DESC))[1] AS very_top_pattern,
                           max(fn_frequent_ct(p.frequent_patterns, 1)) AS very_top_pattern_ct
                      FROM core.profile_results p WHERE p.profile_run_id = {rid}
                     GROUP BY p.table_group_id, p.schema_name, p.column_name HAVING count(*) > 1),
                  subset AS (
                    SELECT p.profile_run_id, p.table_group_id, p.schema_name, p.column_name, m.table_list, {det} AS detail
                      FROM core.profile_results p
                      JOIN mults m ON p.table_group_id = m.table_group_id AND p.schema_name = m.schema_name AND p.column_name = m.column_name
                     WHERE p.profile_run_id = {rid} AND ({crit}))
                  SELECT DISTINCT profile_run_id, table_group_id, {meta}, schema_name, '(multi-table)', column_name,
                         '(multiple)', '(multiple)', detail || ' , Tables: ' || table_list, {tail}
                    FROM subset"""
            elif obj == "Variant":
                sql = f"""INSERT INTO core.profile_anomaly_results ({cols})
                  WITH all_matches AS (
                    SELECT p.profile_run_id, p.table_group_id, p.schema_name, p.table_name, p.column_name, p.column_type, p.db_data_type,
                           fn_extract_distinct_items(string_agg(fn_extract_intersecting_items(
                               lower(fn_frequent_value_list(p.frequent_values)), v.check_values, '|'), '|'), '|') AS intersect_list
                      FROM core.profile_results p CROSS JOIN core.variant_codings v
                     WHERE p.profile_run_id = {rid} AND ({crit}) AND p.frequent_values IS NOT NULL
                       AND fn_count_intersecting_items(lower(fn_frequent_value_list(p.frequent_values)), v.check_values, '|') > 1
                     GROUP BY ALL)
                  SELECT profile_run_id, table_group_id, {meta}, schema_name, table_name, column_name, column_type, db_data_type,
                         {det.replace('p.', '')}, {tail}
                    FROM all_matches"""
            else:
                summary.append((aid, aname, obj, "skipped"))
                continue
            try:
                before = con.execute("SELECT count(*) FROM core.profile_anomaly_results WHERE profile_run_id = ?", [run_id]).fetchone()[0]
                con.execute(sql)
                after = con.execute("SELECT count(*) FROM core.profile_anomaly_results WHERE profile_run_id = ?", [run_id]).fetchone()[0]
                summary.append((aid, aname, obj, after - before))
            except Exception as e:
                summary.append((aid, aname, obj, "ERROR"))
                log(f"  screen {aid} {aname} failed: {str(e)[:260]}")
        for aid, aname, obj, n in summary:
            if n not in (0,):
                log(f"  {aid} {aname} [{obj}]: {n}")
        total = con.execute("SELECT count(*) FROM core.profile_anomaly_results WHERE profile_run_id = ?", [run_id]).fetchone()[0]
        errs = sum(1 for s in summary if s[3] == "ERROR")
        log(f"anomalies: {total} rows, {errs} screens errored, {len(types)} types, {(datetime.datetime.utcnow()-t0).seconds}s")
        log(f"@flight-run screens {'succeeded' if errs == 0 else 'failed'}")
        if PII_SCRUB:
            # Done last, because the screens above read these values. Flagged columns keep their counts and patterns but not their values.
            pii = f"p.profile_run_id = {q(run_id)} AND p.pii_flag IS NOT NULL"
            same = "p.schema_name = {t}.schema_name AND p.table_name = {t}.table_name AND p.column_name = {t}.column_name"
            con.execute(f"DELETE FROM core.profile_frequent_values f WHERE f.profile_run_id = {q(run_id)} AND EXISTS "
                        f"(SELECT 1 FROM core.profile_results p WHERE {pii} AND {same.format(t='f')})")
            con.execute(f"UPDATE core.profile_results SET frequent_values = NULL, min_text = NULL, max_text = NULL "
                        f"WHERE profile_run_id = {q(run_id)} AND pii_flag IS NOT NULL")
            con.execute(f"UPDATE core.profile_anomaly_results AS a SET detail = 'Detail hidden: the column is flagged as PII' WHERE profile_run_id = {q(run_id)} "
                        f"AND EXISTS (SELECT 1 FROM core.profile_results p WHERE {pii} AND {same.format(t='a')})")
            log("pii values removed from flagged columns")
        if errs:
            sys.exit(1)
    return (main,)


@app.cell
def _(TG_LIST, log, main, mo):
    if mo.app_meta().mode == "script":
        _ids = [x.strip() for x in TG_LIST.split(",") if x.strip()]
        if not _ids:
            raise SystemExit("TABLE_GROUP_ID is required")
        for _id in _ids:
            log(f"== table group {_id}")
            main(_id)
    return



if __name__ == "__main__":
    app.run()
