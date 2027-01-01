import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Gander: scoring

    Turns profile anomalies and test failures into data quality scores per table group, table and column,
    split by dimension (Accuracy, Completeness, Consistency, Timeliness, Uniqueness, Validity).

    Gander is a MotherDuck-native data quality engine. It is a reimagining of the open-source
    [DataKitchen TestGen](https://github.com/DataKitchen/dataops-testgen) project (Apache 2.0): test and
    anomaly definitions are read from the `meta` schema, SQL is translated from PostgreSQL to DuckDB once, when it is loaded,
    and all state lives in your MotherDuck database. Modified by Gander. See NOTICE.

    Prevalence is the issue formula multiplied by the risk factor, capped at 1. A column's good-data share is the
    product of (1 - prevalence). Scores are weighted by record count, and the overall score is profiling multiplied by testing.

    **Config:** `TABLE_GROUP_ID` (comma separated list), `GANDER_DB`.
    **Writes:** `core.dq_issue_prevalence`, `core.dq_column_scores`, `core.dq_scores` (each row carries a `score_run_id`) and the `*_latest` views.
    """)
    return


@app.cell
def _():
    import marimo as mo
    import os, re, sys, uuid
    import duckdb
    return (duckdb, mo, os, re, sys, uuid,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Configuration
    Environment settings and the list of scoring dimensions.
    """)
    return


@app.cell
def _(os):
    ENGINE_VERSION = "0.5.0"
    DB = os.environ.get("GANDER_DB", "gander")
    TG_LIST = os.environ.get("TABLE_GROUP_ID", "").strip()
    DIMS = ["Accuracy", "Completeness", "Consistency", "Timeliness", "Uniqueness", "Validity"]
    return (DB, DIMS, ENGINE_VERSION, TG_LIST,)


@app.cell
def _():
    def q(s):
        return "'" + str(s).replace("'", "''") + "'"
    return (q,)


@app.cell
def _():
    def log(m):
        print(m, flush=True)
    return (log,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Run
    Each table group gets a new `score_run_id`, so history is kept. Only the latest test run of each suite in the group counts. The `*_latest` views always show the most recent score run.
    """)
    return


@app.cell
def _(DB, DIMS, ENGINE_VERSION, duckdb, log, q, sys):
    def main(TG, SCORE_RUN):
        con = duckdb.connect(f"md:{DB}?attach_mode=single")
        con.execute(f"USE {DB}")
        con.execute("SET search_path = 'core,main'")
        # macros the formulas rely on (shared with the anomaly flight)
        for m in [
            "CREATE OR REPLACE MACRO main.fn_frequent_ct(f, r) AS f[r].ct",
            "CREATE OR REPLACE MACRO main.fn_frequent_value(f, r) AS f[r].value",
            "CREATE OR REPLACE MACRO main.fn_normal_tail(z) AS exp(-z * z / 2) / sqrt(2 * pi()) * (1 / (1 + 0.2316419 * abs(z))) * (0.319381530 + (1 / (1 + 0.2316419 * abs(z))) * (-0.356563782 + (1 / (1 + 0.2316419 * abs(z))) * (1.781477937 + (1 / (1 + 0.2316419 * abs(z))) * (-1.821255978 + (1 / (1 + 0.2316419 * abs(z))) * 1.330274429))))",
            "CREATE OR REPLACE MACRO main.fn_normal_cdf(z) AS CASE WHEN z >= 0 THEN 1 - main.fn_normal_tail(z) ELSE main.fn_normal_tail(z) END",
            "CREATE OR REPLACE MACRO main.datediff(t, a, b) AS CASE upper(t) WHEN 'DAY' THEN date_diff('day', a, b) WHEN 'DD' THEN date_diff('day', a, b) END",
        ]:
            con.execute(m)
        con.execute("""CREATE TABLE IF NOT EXISTS core.dq_issue_prevalence (
            scored_at TIMESTAMP, source VARCHAR, run_id VARCHAR, table_group_id VARCHAR, suite_id VARCHAR,
            schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, issue_key VARCHAR, issue_name VARCHAR,
            dq_dimension VARCHAR, impact_dimension VARCHAR, record_ct BIGINT, prevalence DOUBLE, engine_version VARCHAR)""")
        con.execute("""CREATE TABLE IF NOT EXISTS core.dq_column_scores (
            scored_at TIMESTAMP, table_group_id VARCHAR, source VARCHAR, schema_name VARCHAR, table_name VARCHAR,
            column_name VARCHAR, dq_dimension VARCHAR, record_ct BIGINT, issue_ct INTEGER, good_data_pct DOUBLE)""")
        con.execute("""CREATE TABLE IF NOT EXISTS core.dq_scores (
            scored_at TIMESTAMP, table_group_id VARCHAR, scope VARCHAR, scope_name VARCHAR, dq_dimension VARCHAR,
            profiling_score DOUBLE, testing_score DOUBLE, overall_score DOUBLE)""")

        # the owner's dismissals and tags, written by hand (see the Dive); the reporting model reads both
        con.execute("CREATE TABLE IF NOT EXISTS core.dismissed_issues(database_name VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, issue_type_id VARCHAR, reason VARCHAR, dismissed_at TIMESTAMP DEFAULT(CAST(current_timestamp AS TIMESTAMP)), PRIMARY KEY(database_name, schema_name, table_name, column_name, issue_type_id))")
        con.execute("CREATE TABLE IF NOT EXISTS core.table_tags(database_name VARCHAR, schema_name VARCHAR, table_name VARCHAR, business_domain VARCHAR, owner VARCHAR, PRIMARY KEY(database_name, schema_name, table_name))")

        # score history: every scoring run appends rows stamped with its own score_run_id; rows from before history
        # existed are tagged 'baseline'
        for t in ("dq_issue_prevalence", "dq_column_scores", "dq_scores"):
            con.execute(f"ALTER TABLE core.{t} ADD COLUMN IF NOT EXISTS score_run_id VARCHAR")
            con.execute(f"UPDATE core.{t} SET score_run_id = 'baseline' WHERE score_run_id IS NULL")
        prun = con.execute("SELECT profile_run_id FROM core.profile_runs WHERE table_group_id = ? ORDER BY started_at DESC LIMIT 1", [TG]).fetchone()[0]
        truns = con.execute("""SELECT run_id, suite_id FROM (SELECT run_id, suite_id, row_number() OVER (PARTITION BY suite_id ORDER BY started_at DESC) rn
                               FROM core.test_runs WHERE status IN ('Complete','Completed','Succeeded')
                                AND suite_id IN (SELECT suite_id FROM core.test_suites WHERE table_group_id = ?)) WHERE rn = 1""", [TG]).fetchall()
        log(f"@flight-run prevalence running\nprofile run {prun}; test runs {[(s, r[:8]) for r, s in truns]}")

        now = "now()"
        # --- profiling issues ---
        an = con.execute("SELECT id, anomaly_type, dq_dimension, impact_dimension, dq_score_prevalence_formula, dq_score_risk_factor FROM meta.anomaly_types "
                         "WHERE dq_score_prevalence_formula IS NOT NULL AND dq_score_prevalence_formula <> 'null'").fetchall()
        errs = 0
        for aid, name, dim, imp, formula, risk in an:
            risk = risk if risk and risk != "null" else "1.0"
            try:
                con.execute(f"""INSERT INTO core.dq_issue_prevalence
                  SELECT {now}, 'profiling', p.profile_run_id, p.table_group_id, NULL, p.schema_name, p.table_name, p.column_name,
                         {q(aid)}, {q(name)}, {q(dim)}, {q(imp)}, p.record_ct,
                         least(1.0, greatest(0.0, coalesce(({risk}) * ({formula}), 0.0))), {q(ENGINE_VERSION)}, NULL
                    FROM core.profile_anomaly_results r
                    JOIN core.profile_results p ON p.profile_run_id = r.profile_run_id AND p.schema_name = r.schema_name
                     AND p.table_name = r.table_name AND p.column_name = r.column_name
                   WHERE r.profile_run_id = {q(prun)} AND r.anomaly_id = {q(aid)}
                     AND NOT EXISTS (SELECT 1 FROM core.dismissed_issues d WHERE d.issue_type_id = r.anomaly_id AND d.database_name = p.database_name
                          AND d.schema_name = p.schema_name AND d.table_name = p.table_name AND d.column_name = p.column_name)""")
            except Exception as e:
                errs += 1
                log(f"  anomaly {aid} {name} failed: {str(e)[:200]}")
        n_prof = con.execute("SELECT count(*) FROM core.dq_issue_prevalence WHERE source = 'profiling' AND run_id = ? AND score_run_id IS NULL", [prun]).fetchone()[0]
        log(f"profiling issues scored: {n_prof}")

        # --- test issues (failed or warning results) ---
        toks = {
            "RESULT_MEASURE": "try_cast(r.result_measure AS DOUBLE)",
            "THRESHOLD_VALUE": "coalesce(try_cast(nullif(trim(r.threshold_value), '') AS DOUBLE), 0)",
            "PRO_RECORD_CT": "p.record_ct", "DATE_DAYS_PRESENT": "p.date_days_present", "DATE_MONTHS_PRESENT": "p.date_months_present",
            "DATE_WEEKS_PRESENT": "p.date_weeks_present", "MIN_DATE": "p.min_date", "MAX_DATE": "p.max_date",
            "DISTINCT_VALUE_CT": "p.distinct_value_ct", "VALUE_CT": "p.value_ct", "MAX_LENGTH": "p.max_length",
            "AVG_LENGTH": "p.avg_length", "RECORD_CT": "p.record_ct",
        }
        tt = {r[0]: r[1:] for r in con.execute("SELECT test_type, test_scope, dq_dimension, impact_dimension, dq_score_prevalence_formula, dq_score_risk_factor FROM meta.test_types").fetchall()}
        for run_id, suite in truns:
            types = con.execute("SELECT DISTINCT test_type FROM core.test_results WHERE run_id = ? AND result_code = 0 AND result_status <> 'Log'", [run_id]).fetchall()
            for (t,) in types:
                scope, dim, imp, formula, risk = tt.get(t, (None,) * 5)
                if not formula or formula == "null":
                    continue
                f = formula
                for k, v in toks.items():
                    f = f.replace("'{" + k + "}'", v).replace("{" + k + "}", f"({v})")
                risk = risk if risk and risk != "null" else "1.0"
                if scope == "column":
                    frm = ("FROM core.test_results r JOIN core.profile_results p ON p.profile_run_id = " + q(prun) +
                           " AND p.schema_name = r.schema_name AND p.table_name = r.table_name AND p.column_name = r.column_name")
                    col = "r.column_name"
                else:
                    frm = ("FROM core.test_results r JOIN (SELECT schema_name, table_name, max(record_ct) AS record_ct FROM core.profile_results "
                           "WHERE profile_run_id = " + q(prun) + " GROUP BY ALL) p ON p.schema_name = r.schema_name AND p.table_name = r.table_name")
                    col = "'(Table)'"
                try:
                    con.execute(f"""INSERT INTO core.dq_issue_prevalence
                      SELECT {now}, 'testing', r.run_id, {q(TG)}, {q(suite)}, r.schema_name, r.table_name, {col}, r.test_type, r.test_type,
                             {q(dim)}, {q(imp)}, p.record_ct,
                             least(1.0, greatest(0.0, coalesce(({risk}) * ({f}), 0.0))), {q(ENGINE_VERSION)}, NULL
                        {frm} WHERE r.run_id = {q(run_id)} AND r.test_type = {q(t)} AND r.result_code = 0 AND r.result_status <> 'Log'""")
                except Exception as e:
                    errs += 1
                    log(f"  test {t} (suite {suite}) failed: {str(e)[:220]}")
        n_test = con.execute("SELECT count(*) FROM core.dq_issue_prevalence WHERE source = 'testing' AND table_group_id = ? AND score_run_id IS NULL", [TG]).fetchone()[0]
        con.execute("UPDATE core.dq_issue_prevalence SET score_run_id = ? WHERE score_run_id IS NULL", [SCORE_RUN])
        log(f"test issues scored: {n_test}")
        log(f"@flight-run prevalence {'succeeded' if not errs else 'failed'}")

        # --- column scores ---
        log("@flight-run columns running")
        dimvals = ", ".join(f"({q(d)})" for d in DIMS)
        run_list = ", ".join(q(r) for r, _ in truns) or "''"
        base_prof = f"SELECT schema_name, table_name, column_name, record_ct FROM core.profile_results WHERE profile_run_id = {q(prun)}"
        base_test = f"""SELECT DISTINCT r.schema_name, r.table_name, coalesce(r.column_name, '(Table)') AS column_name, p.record_ct
                          FROM core.test_results r JOIN (SELECT schema_name, table_name, max(record_ct) AS record_ct FROM core.profile_results
                                WHERE profile_run_id = {q(prun)} GROUP BY ALL) p ON p.schema_name = r.schema_name AND p.table_name = r.table_name
                         WHERE r.run_id IN ({run_list}) AND r.result_status <> 'Log'"""
        for src, base, runs in [("profiling", base_prof, q(prun)), ("testing", base_test, run_list)]:
            con.execute(f"""INSERT INTO core.dq_column_scores
              WITH base AS ({base}),
                   iss AS (SELECT schema_name, table_name, column_name, dq_dimension, prevalence FROM core.dq_issue_prevalence
                            WHERE source = {q(src)} AND run_id IN ({runs}) AND table_group_id = {q(TG)} AND score_run_id = {q(SCORE_RUN)})
              SELECT now(), {q(TG)}, {q(src)}, b.schema_name, b.table_name, b.column_name, d.dq_dimension, b.record_ct,
                     count(i.prevalence)::INTEGER, coalesce(product(1.0 - i.prevalence), 1.0), NULL
                FROM base b CROSS JOIN (SELECT 'All' AS dq_dimension UNION ALL SELECT * FROM (VALUES {dimvals}) t(dq_dimension)) d
                LEFT JOIN iss i ON i.schema_name = b.schema_name AND i.table_name = b.table_name AND i.column_name = b.column_name
                               AND (d.dq_dimension = 'All' OR i.dq_dimension = d.dq_dimension)
               GROUP BY ALL""")
        con.execute("UPDATE core.dq_column_scores SET score_run_id = ? WHERE score_run_id IS NULL", [SCORE_RUN])
        log("@flight-run columns succeeded")

        # --- rollups: group and table, All + per dimension; overall = profiling x testing ---
        log("@flight-run rollup running")
        for scope, key in [("group", "NULL"), ("table", "table_name")]:
            con.execute(f"""INSERT INTO core.dq_scores
              WITH s AS (SELECT {key if key != 'NULL' else "'" + TG + "'"} AS scope_name, source, dq_dimension,
                                sum(good_data_pct * record_ct) / nullif(sum(record_ct), 0) AS score
                           FROM core.dq_column_scores WHERE table_group_id = {q(TG)} AND score_run_id = {q(SCORE_RUN)} GROUP BY ALL)
              SELECT now(), {q(TG)}, {q(scope)}, scope_name, dq_dimension,
                     max(score) FILTER (WHERE source = 'profiling'), max(score) FILTER (WHERE source = 'testing'),
                     coalesce(max(score) FILTER (WHERE source = 'profiling'), 1.0) * coalesce(max(score) FILTER (WHERE source = 'testing'), 1.0), NULL
                FROM s GROUP BY scope_name, dq_dimension""")
        con.execute("UPDATE core.dq_scores SET score_run_id = ? WHERE score_run_id IS NULL", [SCORE_RUN])
        # latest-score views for the Dive and reports
        for t in ("dq_issue_prevalence", "dq_column_scores", "dq_scores"):
            con.execute(f"CREATE OR REPLACE VIEW core.{t}_latest AS SELECT * FROM core.{t} WHERE score_run_id = "
                        f"(SELECT arg_max(score_run_id, scored_at) FROM core.{t} x WHERE x.table_group_id = {t}.table_group_id)")
        log(f"score run {SCORE_RUN}")
        rows = con.execute("SELECT scope_name, dq_dimension, round(profiling_score, 4), round(testing_score, 4), round(overall_score, 4) "
                           "FROM core.dq_scores WHERE table_group_id = ? AND scope = 'group' AND score_run_id = ? ORDER BY dq_dimension != 'All', dq_dimension", [TG, SCORE_RUN]).fetchall()
        for r in rows:
            log(f"  group {r[1]}: profiling={r[2]} testing={r[3]} overall={r[4]}")
        log("@flight-run rollup succeeded")
        if errs:
            sys.exit(1)
    return (main,)


@app.cell
def _(TG_LIST, log, main, mo, uuid):
    if mo.app_meta().mode == "script":
        _ids = [x.strip() for x in TG_LIST.split(",") if x.strip()]
        if not _ids:
            raise SystemExit("TABLE_GROUP_ID is required")
        for _id in _ids:
            log(f"== table group {_id}")
            main(_id, str(uuid.uuid4()))
    return



if __name__ == "__main__":
    app.run()
