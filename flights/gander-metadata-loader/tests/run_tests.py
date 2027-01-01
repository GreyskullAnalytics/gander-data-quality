"""Tests for the loader's PostgreSQL to DuckDB translation.

    python run_tests.py                         # golden cases only
    TESTGEN_DIR=<clone>/testgen/template python run_tests.py   # also run every real template through DuckDB

Needs only duckdb and pyyaml.
"""
import os
import pathlib
import sys

import duckdb
import yaml

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from flightdefs import load  # noqa: E402

N = load(ROOT / "flights/gander-metadata-loader/src/flight.py", ["to_duck", "translate", "SOURCE_FIXES", "TYPE_OVERRIDES"])
to_duck, translate = N["to_duck"], N["translate"]
n_ok = 0


def check(cond, msg):
    global n_ok
    if not cond:
        raise SystemExit("FAIL: " + msg)
    n_ok += 1
    print("ok  ", msg)


# golden cases -------------------------------------------------------------------------------------------------
check(to_duck("select 1 -- note\nfrom t /* c */") == "select 1 \nfrom t ", "comments are stripped")
check(to_duck("select '-- not a comment'") == "select '-- not a comment'", "comment markers inside strings are kept")
check(to_duck("where col ~ '^a+$'") == "where regexp_matches(col, '^a+$')", "regex operator becomes regexp_matches")
check(to_duck("where lower(col) ~ 'it''s'") == "where regexp_matches(lower(col), 'it''s')", "regex operand can be a call, pattern can hold quotes")
check(to_duck("select ts::date from t where x = :PROFILE_RUN_ID and y = '{AS_OF_DATE}'") ==
      "select ts::date from t where x = :PROFILE_RUN_ID and y = '{AS_OF_DATE}'", "run-time placeholders and casts survive")
check(to_duck("sum({EXACT:sample_ct}) > 1") == "sum(true) > 1", "EXACT markers become true")
check(to_duck("ARRAY_AGG(x)").lower() == "array_agg(x)", "ARRAY_AGG is lower-cased")
check(to_duck("a   b\n\tc", collapse=True) == "a b c", "collapse squeezes whitespace")

rows = {
    "source_files": [{"path": "profiling/pii_flag.sql", "kind": "sql", "content": "select 1 where c ILIKE '%\\_dna'"},
                     {"path": "x.yaml", "kind": "yaml", "content": "a: b"}],
    "test_types": [{"test_type": "T1", "default_parm_values": "x ~ 'a' -- c", "selection_criteria": "null"},
                   {"test_type": "LOV_Match", "default_parm_values": "ignored", "selection_criteria": None}],
    "anomaly_types": [{"id": "1", "anomaly_criteria": None, "detail_expression": None},
                      {"id": "2", "anomaly_criteria": "a = 'ch\nar'", "detail_expression": "x"}],
}
out = translate(rows)
check("duck_sql" in out["source_files"][0] and "duck_sql" not in out["source_files"][1], "only .sql files get duck_sql")
check("ESCAPE" in out["source_files"][0]["duck_sql"], "hand fixes are applied to the named file")
check(out["test_types"][0]["default_parm_values_duck"] == "regexp_matches(x, 'a')", "test type values are translated and collapsed")
check(out["test_types"][0]["selection_criteria_duck"] is None, "'null' selection criteria stays null")
check(out["test_types"][1]["default_parm_values_duck"].endswith(",0,NULL"), "LOV_Match uses the DuckDB override")
check(out["anomaly_types"][0]["anomaly_criteria_duck"] == "true" and out["anomaly_types"][0]["detail_expression_duck"] == "''", "missing anomaly SQL defaults")
check("'char'" in out["anomaly_types"][1]["anomaly_criteria_duck"], "the YAML line-break artefact ch\\nar is repaired")

# real templates -----------------------------------------------------------------------------------------------
tpl = os.environ.get("TESTGEN_DIR")
if tpl:
    tpl = pathlib.Path(tpl)
    sys.path.insert(0, str(ROOT / "setup"))
    import gander_setup
    MACROS = load(ROOT / "flights/gander-anomaly/src/flight.py", ["MACROS"])["MACROS"]
    tt = [yaml.safe_load(open(f, encoding="utf-8"))["test_types"] for f in sorted((tpl / "dbsetup_test_types").glob("*.yaml"))]
    an = [yaml.safe_load(open(f, encoding="utf-8"))["profile_anomaly_types"] for f in sorted((tpl / "dbsetup_anomaly_types").glob("*.yaml"))]
    files = [{"path": p.relative_to(tpl).as_posix(), "kind": "sql", "content": p.read_text(errors="replace")} for p in sorted(tpl.rglob("*.sql"))]
    real = translate({"source_files": files, "test_types": tt, "anomaly_types": an})
    check(len(tt) > 50 and len(an) > 20 and len(files) > 100, f"read {len(tt)} test types, {len(an)} anomaly types, {len(files)} SQL files")
    check(not any(" ~ '" in f["duck_sql"] for f in files), "no PostgreSQL regex operator is left in any file")

    con = duckdb.connect()
    # duckdb 2.x rejects the `x -> ...` lambda by default; MotherDuck still accepts it, and so do TestGen's templates
    con.execute("SET lambda_syntax = 'ENABLE_SINGLE_ARROW'")
    con.execute("CREATE SCHEMA core")
    for ddl in gander_setup.CORE_TABLES:
        con.execute(ddl)
    for m in MACROS:
        con.execute(m)
    con.execute("SET search_path = 'core,main'")
    bad = []
    for a in an:
        if a.get("data_object") != "Column":
            continue
        try:
            con.execute(f"EXPLAIN SELECT {a['detail_expression_duck']} FROM core.profile_results p WHERE ({a['anomaly_criteria_duck']})")
        except Exception as e:
            bad.append((a["id"], str(e)[:120]))
    check(not bad, f"every column anomaly rule is valid DuckDB ({bad[:3]})")
    bad = []
    for t in tt:
        # the generator only uses active column-scope CAT tests in the Standard set that have default values
        if (t.get("run_type") != "CAT" or t.get("test_scope") != "column" or t.get("active") != "Y"
                or "Standard" not in str(t.get("generation_sets")) or not t.get("default_parm_values_duck")):
            continue
        try:
            con.execute(f"EXPLAIN SELECT {t['default_parm_values_duck'].replace('{AS_OF_DATE}', '2026-01-01')} FROM core.profile_results WHERE "
                        f"{(t.get('selection_criteria_duck') or 'true').replace('{AS_OF_DATE}', '2026-01-01')}")
        except Exception as e:
            bad.append((t["test_type"], str(e)[:100]))
    check(not bad, f"column test generators parse in DuckDB ({bad[:3]})")
print(f"\nall {n_ok} checks passed")
