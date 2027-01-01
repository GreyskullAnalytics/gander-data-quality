import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Gander: metadata loader

    Clones the TestGen template repository, parses its YAML and SQL definitions and loads them into
    `<db>.meta.*` so the other engines can read test types, anomaly types and SQL templates straight
    from MotherDuck.

    Gander is a MotherDuck-native data quality engine. It is a reimagining of the open-source
    [DataKitchen TestGen](https://github.com/DataKitchen/dataops-testgen) project (Apache 2.0): test and
    anomaly definitions are read from the `meta` schema, SQL is translated from PostgreSQL to DuckDB once, when it is loaded,
    and all state lives in your MotherDuck database. Modified by Gander. See NOTICE.

    **Reads:** the TestGen repo (`SOURCE_REPO`, optional `SOURCE_REF`).
    **Writes:** `meta.test_types`, `meta.test_type_templates`, `meta.anomaly_types`, `meta.source_files` and `meta.load_log`.
    Run this once after setup, and again whenever you want to move to a newer template version.
    """)
    return


@app.cell
def _():
    import marimo as mo
    import json
    import os
    import subprocess
    import hashlib
    import re
    from datetime import datetime, timezone
    from pathlib import Path
    import duckdb
    import yaml
    return (Path, datetime, duckdb, hashlib, json, mo, os, re, subprocess, timezone, yaml,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Configuration
    Environment variables: `GANDER_DB` (database name, default `gander`), `SOURCE_REPO`, `SOURCE_REF`.
    """)
    return


@app.cell
def _(Path, os):
    DB = os.environ.get("GANDER_DB") or os.environ.get("TARGET_DB", "gander")
    REPO = os.environ.get("SOURCE_REPO", "https://github.com/DataKitchen/dataops-testgen.git")
    REF = os.environ.get("SOURCE_REF", "").strip()
    WORK = Path("/tmp/dq_src")
    OUT = Path("/tmp/dq_out")
    return (DB, OUT, REF, REPO, WORK,)


@app.cell
def _():
    def step(node, status, **fields):
        extra = "".join(f' {k}="{v}"' if (" " in str(v) or "=" in str(v)) else f" {k}={v}" for k, v in fields.items())
        print(f"@flight-run {node} {status}{extra}", flush=True)
    return (step,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Fetch the templates
    A shallow clone keeps this fast. The commit SHA is recorded in `meta.load_log` for traceability.
    """)
    return


@app.cell
def _(REF, REPO, WORK, re, step, subprocess):
    def clone():
        step("clone", "running")
        if WORK.exists():
            subprocess.run(["rm", "-rf", str(WORK)], check=True)
        if re.fullmatch(r"[0-9a-f]{40}", REF):  # a commit SHA: fetch exactly that commit
            subprocess.run(["git", "init", "-q", str(WORK)], check=True)
            subprocess.run(["git", "-C", str(WORK), "fetch", "-q", "--depth", "1", REPO, REF], check=True)
            subprocess.run(["git", "-C", str(WORK), "checkout", "-q", "FETCH_HEAD"], check=True)
        else:
            cmd = ["git", "clone", "--depth", "1"]
            if REF:
                cmd += ["--branch", REF]
            cmd += [REPO, str(WORK)]
            subprocess.run(cmd, check=True)
        sha = subprocess.run(["git", "-C", str(WORK), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        step("clone", "ok")
        return sha
    return (clone,)


@app.cell
def _(json):
    def scalar(v):
        if v is None:
            return None
        if isinstance(v, str):
            return v
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (list, dict)):
            return json.dumps(v)
        return str(v)
    return (scalar,)


@app.cell
def _(OUT, json, scalar):
    def write_jsonl(name, rows):
        OUT.mkdir(parents=True, exist_ok=True)
        cols = []
        for r in rows:
            for k in r:
                if k not in cols:
                    cols.append(k)
        path = OUT / f"{name}.jsonl"
        with open(path, "w") as f:
            for r in rows:
                f.write(json.dumps({c: scalar(r.get(c)) for c in cols}) + "\n")
        return path, cols
    return (write_jsonl,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Parse
    One row per test type, per anomaly type and per template file. Everything is stored as VARCHAR so a template change never breaks the load.
    """)
    return


@app.cell
def _(hashlib, yaml):
    def parse(tpl):
        test_types, lookups, cats, templates = [], [], [], []
        for f in sorted((tpl / "dbsetup_test_types").glob("*.yaml")):
            d = yaml.safe_load(open(f))["test_types"]
            for key, sink in (("target_data_lookups", lookups), ("cat_test_conditions", cats), ("test_templates", templates)):
                for item in d.pop(key, None) or []:
                    sink.append(item)
            d["source_file"] = f.name
            test_types.append(d)
        anomaly_types, anomaly_lookups = [], []
        for f in sorted((tpl / "dbsetup_anomaly_types").glob("*.yaml")):
            d = yaml.safe_load(open(f))["profile_anomaly_types"]
            for item in d.pop("target_data_lookups", None) or []:
                anomaly_lookups.append(item)
            d["source_file"] = f.name
            anomaly_types.append(d)
        files = []
        for p in sorted(tpl.rglob("*")):
            if p.is_file() and p.suffix in (".sql", ".yaml", ".yml"):
                text = p.read_text(errors="replace")
                files.append({
                    "path": p.relative_to(tpl).as_posix(),
                    "kind": p.suffix.lstrip("."),
                    "sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "content": text,
                })
        return {
            "test_types": test_types,
            "test_type_lookups": lookups,
            "test_type_cat_conditions": cats,
            "test_type_templates": templates,
            "anomaly_types": anomaly_types,
            "anomaly_type_lookups": anomaly_lookups,
            "source_files": files,
        }
    return (parse,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Translate once
    TestGen's SQL targets PostgreSQL. It is converted to DuckDB here, once, and stored beside the original in `*_duck` columns
    (`meta.source_files.duck_sql`, `meta.test_types.*_duck`, `meta.anomaly_types.*_duck`). The engines read the converted text and only
    fill in run-time values (`:PARAMETERS`, `{AS_OF_DATE}`). Hand fixes for the few statements DuckDB spells differently live in
    `SOURCE_FIXES` and `TYPE_OVERRIDES`, so they are reviewed and versioned in one place.
    """)
    return


@app.cell
def _():
    def strip_comments(sql):
        out, i, n, inq = [], 0, len(sql), False
        while i < n:
            c = sql[i]
            if inq:
                out.append(c)
                if c == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        out.append("'"); i += 1
                    else:
                        inq = False
            elif c == "'":
                inq = True; out.append(c)
            elif sql.startswith("--", i):
                while i < n and sql[i] != "\n":
                    i += 1
                continue
            elif sql.startswith("/*", i):
                j = sql.find("*/", i + 2)
                i = n if j < 0 else j + 1
            else:
                out.append(c)
            i += 1
        return "".join(out)
    return (strip_comments,)


@app.cell
def _(re):
    def convert_regex_ops(sql):
        """Rewrite `<operand> ~ '<pattern>'` as regexp_matches(<operand>, '<pattern>')."""
        pat = re.compile(r"\s+~\s+'")
        while True:
            m = pat.search(sql)
            if not m:
                return sql
            end_op = m.start()
            j = end_op
            if sql[j - 1] == ")":
                depth = 0
                while j > 0:
                    j -= 1
                    if sql[j] == ")":
                        depth += 1
                    elif sql[j] == "(":
                        depth -= 1
                        if depth == 0:
                            break
                while j > 0 and (sql[j - 1].isalnum() or sql[j - 1] in "_."):
                    j -= 1
            else:
                while j > 0 and (sql[j - 1].isalnum() or sql[j - 1] in "_."):
                    j -= 1
            operand = sql[j:end_op]
            k = m.end()
            while True:
                if sql[k] == "'":
                    if sql[k + 1:k + 2] == "'":
                        k += 2; continue
                    break
                k += 1
            sql = sql[:j] + f"regexp_matches({operand}, {sql[m.end() - 1:k + 1]})" + sql[k + 1:]
    return (convert_regex_ops,)


@app.cell
def _(convert_regex_ops, re, strip_comments):
    def to_duck(sql, collapse=False):
        """PostgreSQL text to DuckDB text. Run-time placeholders (:NAME, {AS_OF_DATE}) are left alone."""
        sql = strip_comments(sql)
        # Gander profiles unsampled, so every sampled measure is exact
        sql = re.sub(r"\{EXACT:[^}]*\}", "true", sql)
        sql = convert_regex_ops(sql)
        sql = sql.replace("table_groups_id", "table_group_id")
        sql = re.sub(r"\bp\.project_code,\s*", "", sql)
        sql = re.sub(r"FROM\s+fn_frequent_values\((.+?)\)\s+AS\s+v\b",
                     r"FROM (SELECT unnest(list_transform(\1, x -> x.value)) AS v) AS vt", sql)
        sql = re.sub(r"\(ARRAY_AGG\(", "(array_agg(", sql, flags=re.I)
        return re.sub(r"\s+", " ", sql).strip() if collapse else sql
    return (to_duck,)


@app.cell
def _():
    # Statements DuckDB spells differently, keyed by template path. Applied after the generic conversion.
    SOURCE_FIXES = {
        "profiling/pii_flag.sql": [
            ("ILIKE '%\\_dna'", "ILIKE '%\\_dna' ESCAPE '\\'"),
            ("ILIKE 'dna\\_%'", "ILIKE 'dna\\_%' ESCAPE '\\'"),
        ],
        "profiling/datatype_suggestions.sql": [
            ("CAST(substring(column_type FROM '\\((\\d+)\\)') AS int)",
             "TRY_CAST(NULLIF(regexp_extract(column_type, '\\((\\d+)\\)', 1), '') AS int)"),
            (", 0)", ")"),
        ],
    }
    # Test types whose generator value list is written for DuckDB by hand.
    LOV_EXPR = ("array_to_string(list_transform(frequent_values, x -> CASE WHEN x.value = '' OR regexp_matches(x.value, '[,\"\\r\\n]') "
                "OR regexp_matches(x.value, '^\\s|\\s$') THEN '\"' || replace(x.value, '\"', '\"\"') || '\"' ELSE x.value END), ',')")
    TYPE_OVERRIDES = {"LOV_Match": {"default_parm_values_duck": LOV_EXPR + ",0,NULL"}}
    return (LOV_EXPR, SOURCE_FIXES, TYPE_OVERRIDES,)


@app.cell
def _(SOURCE_FIXES, TYPE_OVERRIDES, to_duck):
    def translate(tables):
        """Add the converted columns to the parsed tables, in place."""
        for f in tables["source_files"]:
            if f["kind"] == "sql":
                sql = to_duck(f["content"])
                for a, b in SOURCE_FIXES.get(f["path"], []):
                    sql = sql.replace(a, b)
                f["duck_sql"] = sql
        for t in tables["test_types"]:
            for col in ("default_parm_values", "selection_criteria"):
                v = t.get(col)
                t[col + "_duck"] = to_duck(v, collapse=True) if isinstance(v, str) and v and v != "null" else None
            t.update(TYPE_OVERRIDES.get(t.get("test_type"), {}))
        for a in tables["anomaly_types"]:
            crit = (a.get("anomaly_criteria") or "true").replace("ch\nar", "char")
            a["anomaly_criteria_duck"] = to_duck(crit)
            a["detail_expression_duck"] = to_duck(a.get("detail_expression") or "''")
        return tables
    return (translate,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Load and verify
    Tables are replaced wholesale on every run, then a row count check fails the run if nothing was loaded.
    """)
    return


@app.cell
def _(DB, REPO, WORK, clone, datetime, duckdb, json, parse, step, timezone, translate, write_jsonl):
    def main():
        step("start", "running")
        sha = clone()

        step("parse", "running")
        tables = translate(parse(WORK / "testgen" / "template"))
        step("parse", "ok", rows=sum(len(v) for v in tables.values()))

        step("load", "running")
        con = duckdb.connect("md:")
        con.execute(f'CREATE DATABASE IF NOT EXISTS "{DB}"')
        con.execute(f'CREATE SCHEMA IF NOT EXISTS "{DB}".meta')
        counts = {}
        for name, rows in tables.items():
            path, cols = write_jsonl(name, rows)
            colspec = ", ".join(f"'{c}': 'VARCHAR'" for c in cols)
            con.execute(
                f'CREATE OR REPLACE TABLE "{DB}".meta."{name}" AS '
                f"SELECT * FROM read_json('{path}', format='newline_delimited', columns={{{colspec}}})"
            )
            counts[name] = len(rows)
        con.execute(
            f'CREATE TABLE IF NOT EXISTS "{DB}".meta.load_log '
            "(loaded_at TIMESTAMP, source_repo VARCHAR, source_commit VARCHAR, counts VARCHAR)"
        )
        con.execute(
            f'INSERT INTO "{DB}".meta.load_log VALUES (?, ?, ?, ?)',
            [datetime.now(timezone.utc).replace(tzinfo=None), REPO, sha, json.dumps(counts)],
        )
        step("load", "ok", rows=sum(counts.values()), effect=f"table:{DB}.meta.test_types")

        step("verify", "running")
        n = con.execute(f'SELECT count(*) FROM "{DB}".meta.test_types').fetchone()[0]
        if n == 0:
            step("verify", "failed", error="no test types loaded")
            raise SystemExit("no test types loaded")
        step("verify", "ok", rows=n)
        print(json.dumps({"commit": sha, "counts": counts}))
        step("@flight", "ok")
    return (main,)


@app.cell
def _(main, mo):
    if mo.app_meta().mode == "script":
        main()
    return



if __name__ == "__main__":
    app.run()
