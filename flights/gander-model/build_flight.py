#!/usr/bin/env python3
"""Generates src/flight.py from the dbt project in dbt/.

A MotherDuck Flight is one Python file, so the dbt project is embedded in the notebook and written to a temp folder at run time.
Edit the project under dbt/, then run this script. `--check` fails if src/flight.py is out of date (used in CI).

    python build_flight.py
    python build_flight.py --check
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
DBT = HERE / "dbt"
OUT = HERE / "src" / "flight.py"
SUFFIXES = {".yml", ".sql"}

TEMPLATE = '''import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Gander: dimensional model

    Builds the reporting star schema from Gander's working state with dbt (dbt-duckdb). Dimensions go to the `dim`
    schema, facts to `fact`, and the derived score view to `report`, all in the same database as `core` and `meta`.

    Gander is a MotherDuck-native data quality engine. It is a reimagining of the open-source
    [DataKitchen TestGen](https://github.com/DataKitchen/dataops-testgen) project (Apache 2.0). Modified by Gander. See NOTICE.

    The model loads incrementally. A fact gets the runs it has not seen yet, and a stored run is never touched. A dimension keeps the surrogate key
    of every member it already has, updates its attributes in place (Type 1) and gives new members the next key. Members that leave `core` stay,
    because old facts still point at them. After a change to the model itself, or to rewrite old runs, set `FULL_REFRESH=true`: that rebuilds
    everything and re-assigns the keys, so do not store keys outside the database.

    **Config:** `GANDER_DB` (database holding `core` and `meta`; model schemas are created in it), `THREADS`, `FULL_REFRESH` (`true` rebuilds in full, default `false`).
    **Reads:** `core.*` and `meta.*`. **Writes:** `dim.*`, `fact.*`, `report.column_score`.

    The dbt project is generated into this file by `build_flight.py` from `flights/gander-model/dbt/`. Do not edit it here.
    """)
    return


@app.cell
def _():
    import marimo as mo
    import os, pathlib, shutil, subprocess, sys, tempfile
    return (mo, os, pathlib, shutil, subprocess, sys, tempfile,)


@app.cell
def _(os):
    DB = os.environ.get("GANDER_DB", "gander")
    THREADS = os.environ.get("THREADS", "1")
    TARGET = os.environ.get("DBT_TARGET", "md")  # "local" only in tests
    FULL_REFRESH = os.environ.get("FULL_REFRESH", "false").strip().lower() in ("1", "true", "yes")
    return (DB, FULL_REFRESH, TARGET, THREADS,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The dbt project
    Generated from `dbt/`. One entry per file.
    """)
    return


@app.cell
def _():
    PROJECT = __PROJECT__
    return (PROJECT,)


@app.cell
def _(DB, FULL_REFRESH, PROJECT, TARGET, THREADS, os, pathlib, shutil, subprocess, sys, tempfile):
    def main():
        root = pathlib.Path(tempfile.mkdtemp(prefix="gander_model_"))
        for rel, text in PROJECT.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        env = dict(os.environ, GANDER_DB=DB, DBT_SEND_ANONYMOUS_USAGE_STATS="false")
        print("@flight-run build running", flush=True)
        proc = subprocess.run(
            [shutil.which("dbt") or "dbt", "build", "--project-dir", str(root), "--profiles-dir", str(root), "--target", TARGET,
             "--threads", THREADS, "--target-path", str(root / "target"), "--log-path", str(root / "logs")]
            + (["--full-refresh"] if FULL_REFRESH else []),
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(proc.stdout, flush=True)
        if proc.returncode:
            print(f'@flight-run build failed error="dbt exited with {proc.returncode}"', flush=True)
            sys.exit(1)
        print("@flight-run build ok", flush=True)
    return (main,)


@app.cell
def _(main, mo):
    if mo.app_meta().mode == "script":
        main()
    return


if __name__ == "__main__":
    app.run()
'''


def project():
    files = {}
    for p in sorted(DBT.rglob("*")):
        rel = p.relative_to(DBT)
        if p.is_file() and p.suffix in SUFFIXES and p.name != ".user.yml" and not {"target", "logs", "dbt_packages"} & set(rel.parts):
            files[rel.as_posix()] = p.read_text(encoding="utf-8")
    return files


def render():
    body = json.dumps(project(), indent=8, ensure_ascii=False)
    return TEMPLATE.replace("__PROJECT__", body.replace("\n", "\n    ").replace("\\u", "\\\\u"))


if __name__ == "__main__":
    new = render()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != new:
            raise SystemExit("src/flight.py is out of date: run flights/gander-model/build_flight.py")
        print("src/flight.py is up to date")
    else:
        OUT.write_text(new, encoding="utf-8", newline="\n")
        print(f"wrote {OUT} ({len(new)} bytes)")
