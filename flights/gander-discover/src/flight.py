import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Gander: discovery

    Finds the databases you want scanned and creates one **table group** for each, so the other flights
    can profile, test and score them without any hand-written configuration.

    Gander is a MotherDuck-native data quality engine, a reimagining of DataKitchen TestGen (Apache 2.0). See NOTICE.

    **Config** (all optional):

    | Setting | Meaning | Default |
    | --- | --- | --- |
    | `DISCOVER_MODE` | `all`, `include` or `exclude` | `include` |
    | `DATABASES` | Comma separated patterns (`*` and `?` wildcards). Used by `include` and `exclude` | empty |
    | `SCHEMAS_EXCLUDE` | Schemas never scanned | `information_schema,pg_catalog` |
    | `TABLES_EXCLUDE` | Table name patterns never scanned (SQL `LIKE`) | `\_dlt\_%` |
    | `ENVIRONMENT` | Label stored on new table groups | `prod` |
    | `DRY_RUN` | `true` prints the plan and changes nothing | `false` |
    | `GANDER_DB` | The Gander database | `gander` |

    The Gander database itself, and MotherDuck's system and sample databases, are never scanned. A table group is
    created per database, with every non-excluded schema that has tables. Databases that already have a table group are
    left alone, unless Gander created the group (`discovered`), in which case the schema list is refreshed.
    Registered data sources (`core.data_sources`) supply the attach URL for shares.

    The result is a line `TABLE_GROUP_IDS=...` you can paste into the other flights' `TABLE_GROUP_ID` setting.
    """)
    return


@app.cell
def _():
    import marimo as mo
    import os, re, fnmatch
    import duckdb
    return duckdb, fnmatch, mo, os, re


@app.cell
def _(os):
    GANDER_DB = os.environ.get("GANDER_DB", "gander")
    MODE = os.environ.get("DISCOVER_MODE", "include").strip().lower()
    PATTERNS = [p.strip() for p in os.environ.get("DATABASES", "").split(",") if p.strip()]
    SCHEMAS_EXCLUDE = {s.strip().lower() for s in os.environ.get("SCHEMAS_EXCLUDE", "information_schema,pg_catalog").split(",") if s.strip()}
    TABLES_EXCLUDE = os.environ.get("TABLES_EXCLUDE", "\\_dlt\\_%").strip()
    ENVIRONMENT = os.environ.get("ENVIRONMENT", "prod").strip()
    DRY_RUN = os.environ.get("DRY_RUN", "false").strip().lower() in ("1", "true", "yes")
    NEVER_SCAN = {"system", "temp", "memory", "md_information_schema", "sample_data", "my_db"}
    return (DRY_RUN, ENVIRONMENT, GANDER_DB, MODE, NEVER_SCAN, PATTERNS,
            SCHEMAS_EXCLUDE, TABLES_EXCLUDE)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Choosing databases
    `all` takes everything visible to the token, `include` only what matches `DATABASES`, `exclude` everything except what matches.
    """)
    return


@app.cell
def _(GANDER_DB, MODE, NEVER_SCAN, PATTERNS, fnmatch):
    def selected(name):
        low = name.lower()
        if low == GANDER_DB.lower() or low in NEVER_SCAN:
            return False
        hit = any(fnmatch.fnmatchcase(low, p.lower()) for p in PATTERNS)
        if MODE == "all":
            return True
        if MODE == "include":
            return hit
        if MODE == "exclude":
            return not hit
        raise SystemExit(f"DISCOVER_MODE must be all, include or exclude, got {MODE!r}")
    return (selected,)


@app.cell
def _(re):
    def slug(name):
        s = re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_")
        return s or "db"

    def lit(s):
        return "'" + str(s).replace("'", "''") + "'"
    return lit, slug


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Run
    For each chosen database: attach it, list the schemas that hold tables, then create or refresh its table group.
    A database that cannot be attached or has no tables is reported and skipped, never fatal.
    """)
    return


@app.cell
def _(DRY_RUN, ENVIRONMENT, GANDER_DB, MODE, PATTERNS, SCHEMAS_EXCLUDE,
      TABLES_EXCLUDE, duckdb, lit, selected, slug):
    def main():
        if MODE == "include" and not PATTERNS:
            raise SystemExit("DISCOVER_MODE=include needs DATABASES, for example DATABASES=sales_*,finance")
        con = duckdb.connect(f"md:{GANDER_DB}?attach_mode=single")
        con.execute("ALTER TABLE core.table_groups ADD COLUMN IF NOT EXISTS discovered BOOLEAN DEFAULT false")
        sources = dict(con.execute("SELECT database_name, attach_url FROM core.data_sources").fetchall())
        existing = {r[0]: (r[1], r[2]) for r in con.execute(
            "SELECT database_name, table_group_id, coalesce(discovered, false) FROM core.table_groups").fetchall()}

        names = {r[0] for r in con.execute("SELECT alias FROM MD_ALL_DATABASES()").fetchall()}
        names |= set(sources)
        chosen = sorted(n for n in names if selected(n))
        print(f"mode={MODE} patterns={PATTERNS} -> {len(chosen)} database(s): {chosen}", flush=True)

        ids, skipped = [], []
        for db in chosen:
            try:
                url = sources.get(db) or f"md:{db}"
                con.execute(f"ATTACH IF NOT EXISTS {lit(url)} AS \"{db}\" (READ_ONLY)")
                schemas = sorted(
                    s for (s,) in con.execute(
                        "SELECT DISTINCT schema_name FROM duckdb_tables() WHERE database_name = ?", [db]).fetchall()
                    if s.lower() not in SCHEMAS_EXCLUDE)
            except Exception as e:
                skipped.append((db, str(e)[:160]))
                print(f"  {db}: skipped ({str(e)[:160]})", flush=True)
                continue
            if not schemas:
                skipped.append((db, "no tables"))
                print(f"  {db}: skipped (no tables outside excluded schemas)", flush=True)
                continue
            mine = existing.get(db)
            if mine and not mine[1]:
                print(f"  {db}: already has table group {mine[0]} (not managed by discovery), left alone", flush=True)
                ids.append(mine[0])
                continue
            tg = mine[0] if mine else slug(db)
            schema_csv = ",".join(schemas)
            verb = "refresh" if mine else "create"
            print(f"  {db}: {verb} table group {tg} with schemas {schema_csv}", flush=True)
            if not DRY_RUN:
                if mine:
                    con.execute("UPDATE core.table_groups SET schema_name = ? WHERE table_group_id = ?", [schema_csv, tg])
                else:
                    con.execute(
                        "INSERT INTO core.table_groups (table_group_id, name, database_name, schema_name, tables_exclude, environment, discovered) "
                        "VALUES (?, ?, ?, ?, ?, ?, true)",
                        [tg, db, db, schema_csv, TABLES_EXCLUDE or None, ENVIRONMENT])
            ids.append(tg)

        print(f"{'DRY RUN: ' if DRY_RUN else ''}{len(ids)} table group(s), {len(skipped)} skipped", flush=True)
        print("TABLE_GROUP_IDS=" + ",".join(ids), flush=True)
        if not ids:
            raise SystemExit("nothing to scan: no database matched, or none could be read")
    return (main,)


@app.cell
def _(main, mo):
    if mo.app_meta().mode == "script":
        main()
    return


if __name__ == "__main__":
    app.run()
