"""Builds the fixture, runs the dbt project on it, then checks numbers worked out by hand.

    python run_tests.py            # needs dbt-duckdb installed (see src/requirements.txt)
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

import duckdb

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_fixture  # noqa: E402

DBT_DIR = HERE.parent / "dbt"


def fail(msg):
    raise SystemExit("FAIL: " + msg)


def check(cond, msg):
    if not cond:
        fail(msg)
    print("ok  ", msg)


def main():
    work = pathlib.Path(tempfile.mkdtemp(prefix="gander_model_test_"))
    db = work / "fixture.duckdb"
    make_fixture.build(db)
    env = dict(os.environ, GANDER_LOCAL_DB=str(db))
    dbt = shutil.which("dbt") or fail("dbt is not on PATH")
    cmd = [dbt, "build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR), "--target", "local",
           "--target-path", str(work / "target"), "--log-path", str(work / "logs")]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True)
    print(r.stdout[-3000:])
    if r.returncode:
        print(r.stderr[-2000:])
        fail("dbt build exited with %d" % r.returncode)

    con = duckdb.connect(str(db), read_only=True)
    q = lambda s: con.execute(s).fetchall()  # noqa: E731

    check(q('select count(*) from dim."column" where "ColumnKey" = -1')[0][0] == 1, "dim.column has an Unknown member")
    check(q('select count(*) from dim.test where "TestKey" in (-1, -2)')[0][0] == 2, "dim.test has Unknown and Not applicable members")
    lo, hi = q('select min("Date"), max("Date") from dim."date"')[0]
    check(lo.month == 1 and lo.day == 1 and hi.month == 12 and hi.day == 31, "dim.date runs from 1 Jan to 31 Dec")
    check(hi.year - lo.year < 5, "dim.date spans only the years in the data")
    check(q('select count(*) from fact.test_result f left join dim."date" d on d."Date" = f."TestedDate" where d."Date" is null')[0][0] == 0, "every tested date is in dim.date")
    check(q('select "Quarter" from dim."date" where "Date" = date \'2026-05-04\'')[0][0] == "Qtr 2", "quarters read Qtr N")
    check(q('select count(*) from dim."time"')[0][0] == 1440, "dim.time has one row per minute")
    check(q('select "IsLatest" from dim.run where "RunId" = \'P2\'')[0][0] is True, "newest profiling run is latest")
    check(q('select "IsLatest" from dim.run where "RunId" = \'P1\'')[0][0] is False, "older profiling run is not latest")
    check(q('select count(*) from dim."column" where "ColumnName" = \'(Table)\' and "TableName" = \'orders\'')[0][0] == 1, "each table has a (Table) member")
    check(q('select list("ColumnName" order by "ColumnName") from dim."column" where "IsCriticalDataElement"')[0][0] == ["email"], "only the columns listed as critical are flagged, once each")

    # five issues: two profiling and three testing, each scored twice but kept once
    check(q("select count(*) from fact.issue")[0][0] == 5, "fact.issue keeps one row per issue per run")
    tk = dict(q('select it."IssueTypeId", i."TestKey" from fact.issue i join dim.issue_type it using ("IssueTypeKey")'))
    check(tk["1001"] == -2 and tk["1002"] == -2, "profiling issues point at Not applicable")
    check(tk["Unique"] == -1, "an issue with no failed definition points at Unknown")
    d1 = q('select "TestKey" from dim.test where "TestDefinitionId" = \'d1\'')[0][0]
    check(tk["Required"] == d1, "a testing issue points at its test definition")
    check(q('select "Detail" from fact.issue i join dim.issue_type t using ("IssueTypeKey") where t."IssueTypeId" = \'1001\'')[0][0] == "Max 99.5, fits a smaller type", "profiling issue carries its detail")

    # profile
    check(q('select count(*) from fact.column_profile')[0][0] == 3 + 1 + 1 + 1, "column_profile: 4 column rows and a (Table) row per table per run")
    check(q('select "MinValue" is null and "FrequentValues" is null from fact.column_profile cp join dim."column" c using ("ColumnKey") where c."ColumnName" = \'email\'')[0][0], "PII values are masked")
    check(q('select "MinValue" from fact.column_profile cp join dim."column" c using ("ColumnKey") where c."ColumnName" = \'amount\'')[0][0] == "0.5", "non-PII values are kept")

    # test results
    check(q("select count(*) from fact.test_result")[0][0] == 3, "fact.test_result keeps every result")
    check("MeasureSql" in [r[0] for r in q("describe fact.test_result")], "fact.test_result carries the measuring query")
    check(q('select "ResultMeasure" from fact.test_result r join dim.test t using ("TestKey") where t."TestDefinitionId" = \'d1\'')[0][0] == 5.0, "result measure is numeric")

    got = q('select count(*), count(*) filter ("IsActive"), count(*) filter ("IsLocked"), count(*) filter ("IsHandWritten"), count(*) filter ("TableGroupId" = \'tg1\') from report.test_definition')[0]
    check(got[0] > 0 and got == (got[0], got[0], 0, got[0], got[0]), f"test definitions: active, unlocked, hand-written and in their suite's group: {got}")

    # scores: hand-worked in make_fixture
    s = {(r[0], r[1], r[2]): r[3] for r in q("""
        select r."RunId", c."ColumnName", s."QualityDimensionName", s."GoodShare"
        from report.column_score s join dim.run r using ("RunKey") join dim."column" c using ("ColumnKey")""")}
    check(q("""select count(*) from report.column_score s join dim.run r using ("RunKey") join dim."column" c using ("ColumnKey")
               where r."RunType" = 'Profiling' and c."ColumnName" = '(Table)'""")[0][0] == 0, "profiling scores cover real columns only")
    near = lambda a, b: abs(a - b) < 1e-9  # noqa: E731
    check(near(s[("P2", "amount", "Validity")], 0.8), "profiling Validity good share is 1 - 0.2")
    check(near(s[("P2", "amount", "Completeness")], 0.9), "profiling Completeness good share is 1 - 0.1")
    check(near(s[("P2", "amount", "All")], 0.72), "All is the product of every issue, not a sum")
    check(near(s[("P2", "amount", "Uniqueness")], 1.0), "a dimension with no issues scores 1")
    check(near(s[("T1", "email", "Completeness")], 0.5), "testing Completeness good share")
    check(near(s[("T1", "(Table)", "All")], 0.75), "table-level test scores on the (Table) member")
    check(near(s[("T1", "id", "Uniqueness")], 0.95), "an issue with an Unknown test still scores")
    aff = q("""select s."AffectedRecordCount", s."RecordCount" from report.column_score s join dim.run r using ("RunKey")
               join dim."column" c using ("ColumnKey") where r."RunId" = 'P2' and c."ColumnName" = 'amount' and s."QualityDimensionName" = 'All'""")[0]
    check(near(aff[0], 28.0) and aff[1] == 100, "affected records = RecordCount x (1 - good share)")
    # dismissing and tagging show without a rebuild, and undoing restores
    con.close()
    w = duckdb.connect(str(db))
    one = lambda s: w.execute(s).fetchone()  # noqa: E731
    score = """select s."GoodShare" from report.column_score s join dim.run r using ("RunKey") join dim."column" c using ("ColumnKey")
               where r."RunId" = 'P2' and c."ColumnName" = 'amount' and s."QualityDimensionName" = 'All'"""
    w.execute("""INSERT INTO core.dismissed_issues(database_name, schema_name, table_name, column_name, issue_type_id, reason)
                 VALUES ('srcdb', 'public', 'orders', 'amount', '1001', 'expected')""")
    check(one("select count(*) from report.issue")[0] < 5 and one("select count(*) from fact.issue")[0] == 5, "a dismissed issue leaves report.issue and stays in fact.issue")
    check(one(score)[0] > 0.72 + 1e-9, "a dismissed issue no longer counts against the score")
    check(one('select "IssueTypeName" is not null, "Reason" from report.dismissed_issue') == (True, "expected"), "dismissed issues are listed")
    w.execute("DELETE FROM core.dismissed_issues")
    check(one("select count(*) from report.issue")[0] == 5 and abs(one(score)[0] - 0.72) < 1e-9, "undoing a dismissal restores the issue and the score")
    w.execute("INSERT OR REPLACE INTO core.table_tags VALUES ('srcdb', 'public', 'orders', 'Sales', '')")
    check(one('select "BusinessDomain", "Owner" from report.table_tag') == ("Sales", None), "table tags are read, and a blank owner is no owner")
    w.close()
    con = duckdb.connect(str(db), read_only=True)

    # incremental: building again changes nothing, and a new run only adds rows and keeps every existing key
    snap = lambda c: {t: sorted(c.execute(f"select * from {t}").fetchall()) for t in (  # noqa: E731
        'dim."column"', "dim.run", "dim.test", "dim.issue_type", "fact.issue", "fact.test_result", "fact.column_profile")}
    before = snap(con)
    r0 = {'dim."column"': con.execute('select "ColumnKey", "DatabaseName", "SchemaName", "TableName", "ColumnName" from dim."column"').fetchall(),
          "dim.run": con.execute('select "RunKey", "RunType", "RunId" from dim.run').fetchall(),
          "dim.test": con.execute('select "TestKey", "TestDefinitionId" from dim.test').fetchall(),
          "dim.issue_type": con.execute('select "IssueTypeKey", "IssueTypeId" from dim.issue_type').fetchall()}
    con.close()

    def build(*extra):
        r2 = subprocess.run(cmd + list(extra), env=env, capture_output=True, text=True)
        if r2.returncode:
            print(r2.stdout[-3000:])
            fail("dbt build exited with %d" % r2.returncode)

    build()
    con = duckdb.connect(str(db), read_only=True)
    check(snap(con) == before, "a second build with nothing new changes no row and no key")
    con.close()

    w = duckdb.connect(str(db))
    w.execute("""
    INSERT INTO core.profile_runs(profile_run_id, table_group_id, started_at, ended_at, status) VALUES ('P3', 'tg1', '2026-01-05 10:00:00', '2026-01-05 10:05:00', 'Complete');
    INSERT INTO core.profile_results(profile_run_id, table_group_id, database_name, schema_name, table_name, column_name, db_data_type, functional_data_type, functional_table_type, run_date, record_ct, value_ct, null_value_ct, distinct_value_ct, avg_length, min_text, max_text) VALUES
      ('P3', 'tg1', 'srcdb', 'public', 'orders', 'id', 'integer', 'ID', 'transaction', '2026-01-05 10:01:00', 110, 110, 0, 110, 2.0, '1', '110'),
      ('P3', 'tg1', 'srcdb', 'public', 'orders', 'coupon', 'varchar', 'Code', 'transaction', '2026-01-05 10:01:00', 110, 50, 60, 20, 6.0, 'A', 'Z');
    INSERT INTO core.critical_data_elements(database_name, schema_name, table_name, column_name) VALUES ('srcdb', 'public', 'orders', 'id');
    INSERT INTO core.test_runs(run_id, suite_id, started_at, ended_at, status) VALUES ('T2', 's1', '2026-01-05 12:00:00', '2026-01-05 12:01:00', 'Complete');
    INSERT INTO core.test_results(run_id, test_definition_id, test_type, database_name, schema_name, table_name, column_name, result_status, result_code, result_measure, threshold_value, severity, result_message, tested_at) VALUES
      ('T2', 'd2', 'Unique', 'srcdb', 'public', 'orders', 'id', 'Failed', 0, '3', '0', 'Fail', '3 duplicates', '2026-01-05 12:00:31'),
      ('T2', 'd2', 'Schema_Drift', 'srcdb', 'public', NULL, NULL, 'Passed', 1, '0', NULL, 'Warning', 'No schema changes', '2026-01-05 12:00:32');
    INSERT INTO core.dq_issue_prevalence(scored_at, source, run_id, table_group_id, suite_id, schema_name, table_name, column_name, issue_key, issue_name, dq_dimension, impact_dimension, record_ct, prevalence, score_run_id) VALUES
      ('2026-01-05 13:00:00', 'testing', 'T2', 'tg1', 's1', 'public', 'orders', 'id', 'Unique', 'Unique', 'Uniqueness', 'Conformance', 110, 0.03, 'S3');
    """)
    w.close()
    build()
    con = duckdb.connect(str(db), read_only=True)
    after = snap(con)
    got = con.execute('select "ColumnName", "Change", "IsLatest" from report.schema_change where "TableName" = \'orders\' and "ProfiledAt" = \'2026-01-05 10:00:00\' order by 1').fetchall()
    check(got == [("amount", "Dropped", True), ("coupon", "Added", True), ("email", "Dropped", True)], f"schema changes between the last two profiles: {got}")
    old = {t: set(rows) for t, rows in before.items()}
    # facts are never touched; a dimension keeps each key on the same member (its attributes may change, such as IsLatest)
    check(all(old[t] <= set(after[t]) for t in ("fact.issue", "fact.test_result", "fact.column_profile")), "after a new run every earlier fact row is unchanged")
    bk = {'dim."column"': 'select "ColumnKey", "DatabaseName", "SchemaName", "TableName", "ColumnName" from dim."column"', "dim.run": 'select "RunKey", "RunType", "RunId" from dim.run',
          "dim.test": 'select "TestKey", "TestDefinitionId" from dim.test', "dim.issue_type": 'select "IssueTypeKey", "IssueTypeId" from dim.issue_type'}
    check(all(set(r0[t]) <= set(con.execute(bk[t]).fetchall()) for t in bk), "after a new run every dimension member keeps its key")
    check(con.execute('select list("ColumnName" order by "ColumnName") from dim."column" where "IsCriticalDataElement"').fetchone()[0] == ["email", "id"], "a column marked critical later is flagged on its existing member (Type 1)")
    check(len(after["fact.test_result"]) == 5 and len(after["fact.issue"]) == 6, "the new run adds its test results and its issue, once")
    check(len(after["fact.column_profile"]) == len(before["fact.column_profile"]) + 3, "the new profile adds a row per column and a (Table) row")
    check(len(after['dim."column"']) == len(before['dim."column"']) + 2, "a new column and a schema-level result each become a new member with the next key")
    check(q("select count(*) = count(distinct \"IssueKey\") from fact.issue")[0][0] and q("select count(*) = count(distinct \"TestResultKey\") from fact.test_result")[0][0], "fact keys stay unique")
    check(q('select "IsLatest" from dim.run where "RunId" = \'P3\'')[0][0] is True and q('select "IsLatest" from dim.run where "RunId" = \'P2\'')[0][0] is False, "the dimension moves IsLatest to the new run")
    con.close()
    build("--full-refresh")
    con = duckdb.connect(str(db), read_only=True)
    check(all(len(snap(con)[t]) == len(after[t]) for t in after), "a full refresh rebuilds the same rows")
    print("\nall checks passed")
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
