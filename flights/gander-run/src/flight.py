import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Gander: run

    The one flight to schedule. It runs the Gander stages in order, for every table group you ask for, by starting the
    stage flights with `MD_RUN_FLIGHT` and waiting for each to finish.

    Gander is a MotherDuck-native data quality engine, a reimagining of DataKitchen TestGen (Apache 2.0). See NOTICE.

    ```
    discover -> profile -> anomaly -> testgen -> run -> score -> model
    ```

    **Config** (all optional):

    | Setting | Meaning | Default |
    | --- | --- | --- |
    | `STAGES` | Comma separated, in any subset: `discover`, `profile`, `anomaly`, `testgen`, `run`, `score`, `model` | `profile,anomaly,testgen,run,score,model` |
    | `TABLE_GROUP_ID` | Table groups to process (comma separated). Empty means every table group | empty |
    | `EXCLUDE_TABLE_GROUPS` | Table groups to leave out when the list above is empty | empty |
    | `ENVIRONMENT` | Only table groups with this environment label | empty (any) |
    | `SUITE_ID` | Suites for the `run` stage. Empty means every suite of the chosen table groups | empty |
    | `FLIGHT_PREFIX` | Prefix of the stage flight names | `gander-` |
    | `CONTINUE_ON_ERROR` | `true` keeps going after a failed stage | `false` |
    | `STAGE_TIMEOUT_SEC` | Longest a stage may take | `3600` |
    | `DRY_RUN` | `true` prints the plan and starts nothing | `false` |
    | `SKIP_ON_CRON` | A five field cron (UTC). On any day it would fire, this run does nothing. Used by the daily flight so it steps aside on the days the re-profiling flight runs | empty |
    | `GANDER_DB` | The Gander database | `gander` |

    A typical setup is two schedules of this flight: a daily one with `STAGES=run,score,model`, and a weekly one with the full list,
    so profiles and generated tests refresh weekly while the tests run daily.

    The `discover` stage runs `gander-discover` with its own configuration, because what to scan is a property of that flight.
    """)
    return


@app.cell
def _():
    import marimo as mo
    import os, sys, time
    from datetime import datetime, timezone
    import duckdb
    return datetime, duckdb, mo, os, sys, time, timezone


@app.cell
def _(os):
    GANDER_DB = os.environ.get("GANDER_DB", "gander")
    ALL_STAGES = ["discover", "profile", "anomaly", "testgen", "run", "score", "model"]
    FLIGHT_FOR = {"discover": "discover", "profile": "profiler", "anomaly": "anomaly",
                  "testgen": "testgen", "run": "runner", "score": "score", "model": "model"}

    def csv(name, default=""):
        return [x.strip() for x in os.environ.get(name, default).split(",") if x.strip()]

    STAGES = csv("STAGES", "profile,anomaly,testgen,run,score,model")
    TABLE_GROUPS = csv("TABLE_GROUP_ID")
    EXCLUDE_GROUPS = set(csv("EXCLUDE_TABLE_GROUPS"))
    ENVIRONMENT = os.environ.get("ENVIRONMENT", "").strip()
    SUITES = csv("SUITE_ID")
    PREFIX = os.environ.get("FLIGHT_PREFIX", "gander-")
    CONTINUE = os.environ.get("CONTINUE_ON_ERROR", "false").strip().lower() in ("1", "true", "yes")
    TIMEOUT = int(os.environ.get("STAGE_TIMEOUT_SEC", "3600") or 3600)
    DRY_RUN = os.environ.get("DRY_RUN", "false").strip().lower() in ("1", "true", "yes")
    SKIP_ON_CRON = os.environ.get("SKIP_ON_CRON", "").strip()
    return (ALL_STAGES, CONTINUE, DRY_RUN, SKIP_ON_CRON, ENVIRONMENT, EXCLUDE_GROUPS, FLIGHT_FOR,
            GANDER_DB, PREFIX, STAGES, SUITES, TABLE_GROUPS, TIMEOUT)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Starting a stage and waiting for it
    `MD_RUN_FLIGHT` returns at once with a run number, so waiting is a polling loop here. Settings are passed as the per-run
    `config`, which can only override keys the stage flight already defines. A stage passes when its run succeeds.
    """)
    return


@app.cell
def _(time):
    TERMINAL = ("SUCCEEDED", "FAILED", "CANCELLED")

    def sqlstr(v):
        return "'" + str(v).replace("'", "''") + "'"

    def config_map(cfg):
        if not cfg:
            return "NULL"
        return "MAP {" + ", ".join(f"{sqlstr(k)}: {sqlstr(v)}" for k, v in cfg.items()) + "}"

    def flight_id(con, name):
        rows = con.execute("SELECT flight_id FROM MD_LIST_FLIGHTS() WHERE owner_name = current_user AND flight_name = " + sqlstr(name)).fetchall()
        if len(rows) != 1:
            raise SystemExit(f"expected exactly one flight named {name!r}, found {len(rows)}")
        return str(rows[0][0])

    def run_stage(con, name, cfg, timeout):
        fid = flight_id(con, name)
        args = f"flight_id := {sqlstr(fid)}" + (f", config := {config_map(cfg)}" if cfg else "")
        run_number = con.execute(f"SELECT run_number FROM MD_RUN_FLIGHT({args})").fetchone()[0]
        print(f"  started {name} run {run_number}", flush=True)
        start = time.time()
        while True:
            time.sleep(5)
            status, code = con.execute(
                f"SELECT status, exit_code FROM MD_GET_FLIGHT_RUN(flight_id := {sqlstr(fid)}, run_number := {int(run_number)})"
            ).fetchone()
            status = str(status).replace("RUN_STATUS_", "")
            if status in TERMINAL:
                return status, code, fid, run_number
            if time.time() - start > timeout:
                return "TIMEOUT", None, fid, run_number

    def tail_logs(con, fid, run_number, n=12):
        try:
            rows = con.execute(
                f"SELECT * FROM MD_GET_FLIGHT_LOGS(flight_id := {sqlstr(fid)}, run_number := {int(run_number)})").fetchall()
            for r in rows[-n:]:
                print("    | " + " ".join(str(x) for x in r if x is not None)[:300], flush=True)
        except Exception as e:
            print(f"    (could not read logs: {str(e)[:120]})", flush=True)
    return run_stage, tail_logs


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Choosing what to process
    Table groups come from `TABLE_GROUP_ID`, or else from every row of `core.table_groups` (filtered by environment and the exclude list).
    The `run` stage gets the suites of those table groups, unless `SUITE_ID` names some. Both lists are worked out after `discover` and
    `testgen`, so newly created groups and suites are included.
    """)
    return


@app.cell
def _(ENVIRONMENT, EXCLUDE_GROUPS, SUITES, TABLE_GROUPS):
    def resolve_groups(con):
        if TABLE_GROUPS:
            return list(TABLE_GROUPS)
        rows = con.execute("SELECT table_group_id, coalesce(environment, '') FROM core.table_groups ORDER BY table_group_id").fetchall()
        return [g for g, env in rows if g not in EXCLUDE_GROUPS and (not ENVIRONMENT or env == ENVIRONMENT)]

    def resolve_suites(con, groups):
        if SUITES:
            return list(SUITES)
        if not groups:
            return []
        marks = ", ".join("?" for _ in groups)
        return [r[0] for r in con.execute(
            f"SELECT suite_id FROM core.test_suites WHERE table_group_id IN ({marks}) ORDER BY suite_id", groups).fetchall()]
    return resolve_groups, resolve_suites


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Run
    For each requested stage, in pipeline order: work out the table groups (and suites), start the stage flight with them,
    wait, and report. The first failed stage stops the run unless `CONTINUE_ON_ERROR=true`. The flight exits non-zero if any stage failed.
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## Alerts
    When `ALERTS` names `slack` or `teams`, a message is posted after a run that has **newly** failing tests (failed or errored now,
    not in that suite's run before) or a failed stage. Warnings are not sent. The message holds table, column and test names only,
    never measures or data values. Each webhook URL comes from a MotherDuck flights secret, as `SLACK_WEBHOOK_URL` or `TEAMS_WEBHOOK_URL`.
    """)
    return


@app.cell
def _(os):
    import json, urllib.request

    DIVE_TITLE = "Gander: data quality scores"
    SHOWN = 10  # failures listed by name; the rest are counted

    def new_failures(con, seen_runs):
        """Tests that fail or error in a run made since `seen_runs`, and did not in the same suite's run before it."""
        # generated tests get a new id each time they are regenerated, so they are matched on what they test; hand-written ones by id
        return con.execute("""
            WITH r AS (
                SELECT t.run_id, t.suite_id, t.run_id IN (SELECT unnest(?::VARCHAR[])) AS old, t.started_at FROM core.test_runs t),
            fresh AS (SELECT suite_id, arg_max(run_id, started_at) AS run_id FROM r WHERE NOT old GROUP BY suite_id),
            prev AS (SELECT suite_id, arg_max(run_id, started_at) AS run_id FROM r WHERE old GROUP BY suite_id),
            bad AS (
                SELECT x.run_id, x.database_name, x.schema_name, x.table_name, x.column_name, x.test_type, x.result_status,
                       CASE WHEN d.id IS NOT NULL AND d.last_auto_gen_date IS NULL THEN d.id END AS hand_id
                  FROM core.test_results x LEFT JOIN core.test_definitions d ON d.id = x.test_definition_id
                 WHERE x.result_status IN ('Failed', 'Error'))
            SELECT b.database_name, b.schema_name, b.table_name, b.column_name, coalesce(tt.test_name_short, b.test_type), b.result_status
              FROM fresh f JOIN bad b ON b.run_id = f.run_id
              LEFT JOIN prev p ON p.suite_id = f.suite_id
              LEFT JOIN meta.test_types tt ON tt.test_type = b.test_type
             WHERE NOT EXISTS (SELECT 1 FROM bad o WHERE o.run_id = p.run_id
                    AND (o.database_name, o.schema_name, o.table_name, o.test_type) IS NOT DISTINCT FROM (b.database_name, b.schema_name, b.table_name, b.test_type)
                    AND o.column_name IS NOT DISTINCT FROM b.column_name AND o.hand_id IS NOT DISTINCT FROM b.hand_id)
             ORDER BY b.result_status = 'Error', 1, 2, 3, 4, 5""", [list(seen_runs)]).fetchall()

    def alert_lines(db, failed_stages, failures, link=None):
        """The message as plain lines, or [] when there is nothing to say."""
        lines = []
        if failed_stages:
            lines.append(f"Gander ({db}): the run failed at: {', '.join(failed_stages)}")
        if failures:
            lines.append(f"Gander ({db}): {len(failures)} newly failing test{'s' if len(failures) > 1 else ''}")
            for database, schema, table, column, test, status in failures[:SHOWN]:
                name = ".".join(x for x in (database, schema, table, column) if x)
                lines.append(f"- {name}: {test}" + (" (could not run)" if status == "Error" else ""))
            if len(failures) > SHOWN:
                lines.append(f"- and {len(failures) - SHOWN} more")
        if lines and link:
            lines.append(link)
        return lines

    def payload(channel, lines):
        if channel == "slack":
            text = "\n".join(lines).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            return {"text": text}
        # Teams Workflows webhooks take an Adaptive Card
        body = [{"type": "TextBlock", "text": x, "wrap": True} for x in lines]
        return {"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "content": {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "type": "AdaptiveCard", "version": "1.4", "body": body}}]}

    def send_alerts(channels, lines):
        """Post to every channel. Returns the ones that failed, never printing a webhook URL."""
        failed = []
        for channel in channels:
            try:
                url = os.environ[f"{channel.upper()}_WEBHOOK_URL"]
                req = urllib.request.Request(url, json.dumps(payload(channel, lines)).encode(), {"Content-Type": "application/json"})
                urllib.request.urlopen(req, timeout=30).close()
                print(f"alert sent to {channel}", flush=True)
            except Exception as e:
                why = f"HTTP {e.code}" if hasattr(e, "code") else type(e).__name__
                print(f"alert to {channel} failed: {why}", flush=True)
                failed.append(channel)
        return failed

    def alert(con, db, channels, failed_stages, seen_runs):
        try:
            failures = new_failures(con, seen_runs)
        except Exception as e:  # no test tables yet, for one
            print(f"(could not look for new failures: {str(e)[:120]})", flush=True)
            failures = []
        link = None
        try:
            row = con.execute("SELECT id FROM MD_LIST_DIVES() WHERE title = ? AND owner_name = current_user", [DIVE_TITLE]).fetchone()
            link = f"https://app.motherduck.com/dives/{row[0]}/gander-data-quality-scores" if row else None
        except Exception:
            pass  # a message without a link is still worth sending
        lines = alert_lines(db, failed_stages, failures, link)
        return send_alerts(channels, lines) if lines else []

    def seen_test_runs(con):
        try:
            return [r[0] for r in con.execute("SELECT run_id FROM core.test_runs").fetchall()]
        except Exception:
            return []

    ALERTS = [x.strip().lower() for x in os.environ.get("ALERTS", "").split(",") if x.strip()]
    return ALERTS, alert, alert_lines, new_failures, payload, seen_test_runs, send_alerts


@app.cell
def _():
    def cron_fires_on(cron, day):
        """True when a five field cron would fire on `day` (a date), whatever the hour. Handles *, lists, ranges and steps."""
        def field(text, lo, hi):
            out = set()
            for part in text.split(","):
                rng, _, step = part.partition("/")
                a, b = (lo, hi) if rng == "*" else (tuple(int(x) for x in rng.split("-")) if "-" in rng else (int(rng), int(rng) if not step else hi))
                out.update(range(a, b + 1, int(step) if step else 1))
            return out
        _, _, dom, mon, dow = cron.split()
        wd = day.isoweekday() % 7  # cron: Sunday is 0 (and 7)
        dows = {d % 7 for d in field(dow, 0, 7)}
        by_dom, by_dow = day.day in field(dom, 1, 31), wd in dows
        if day.month not in field(mon, 1, 12):
            return False
        if dom != "*" and dow != "*":
            return by_dom or by_dow  # cron treats both restricted as "either"
        return by_dom and by_dow
    return (cron_fires_on,)


@app.cell
def _(ALERTS, ALL_STAGES, CONTINUE, DRY_RUN, FLIGHT_FOR, GANDER_DB, PREFIX, SKIP_ON_CRON, STAGES, TIMEOUT,
      alert, cron_fires_on, datetime, duckdb, os, resolve_groups, resolve_suites, run_stage, seen_test_runs, send_alerts, sys, tail_logs, timezone):
    def main():
        if os.environ.get("ALERT_TEST", "").strip().lower() == "true":
            if not ALERTS:
                sys.exit("ALERT_TEST: no channel is set. Add alerts to gander.yml and deploy.")
            failed = send_alerts(ALERTS, [f"Gander ({GANDER_DB}): this is a test message. Alerts are working."])
            sys.exit(f"the test message to {', '.join(failed)} did not get through" if failed else 0)
        if SKIP_ON_CRON and cron_fires_on(SKIP_ON_CRON, datetime.now(timezone.utc).date()):
            print(f"@flight-run skipped today the flight scheduled as '{SKIP_ON_CRON}' runs the full pipeline", flush=True)
            return
        unknown = [s for s in STAGES if s not in ALL_STAGES]
        if unknown:
            raise SystemExit(f"unknown stage(s) {unknown}; choose from {ALL_STAGES}")
        stages = [s for s in ALL_STAGES if s in STAGES]
        if not stages:
            raise SystemExit("STAGES is empty")
        con = duckdb.connect(f"md:{GANDER_DB}?attach_mode=single")
        print(f"stages: {' -> '.join(stages)}" + ("  (DRY RUN)" if DRY_RUN else ""), flush=True)
        seen_runs = seen_test_runs(con) if ALERTS else []
        failed = []
        for stage in stages:
            name = PREFIX + FLIGHT_FOR[stage]
            groups = resolve_groups(con) if stage not in ("discover", "model") else []
            if stage not in ("discover", "model") and not groups:
                print(f"@flight-run {stage} skipped no table groups", flush=True)
                continue
            cfg = {"GANDER_DB": GANDER_DB}
            if stage in ("profile", "anomaly", "score"):
                cfg["TABLE_GROUP_ID"] = ",".join(groups)
            elif stage == "testgen":
                cfg["TABLE_GROUP_ID"] = ",".join(groups)
                cfg["SUITE_ID"] = ",".join(f"{g}_auto" for g in groups)
            elif stage == "run":
                suites = resolve_suites(con, groups)
                if not suites:
                    print("@flight-run run skipped no suites", flush=True)
                    continue
                cfg["SUITE_ID"] = ",".join(suites)
            elif stage == "discover":
                cfg = {}
            elif stage == "model":
                cfg = {"GANDER_DB": GANDER_DB}  # the model covers the whole database, not one table group
            print(f"== {stage}: {name} " + (f"for {len(groups)} table group(s): {','.join(groups)}" if groups else ""), flush=True)
            if DRY_RUN:
                print(f"  would start with {cfg}", flush=True)
                continue
            print(f"@flight-run {stage} running", flush=True)
            status, code, fid, run_number = run_stage(con, name, cfg, TIMEOUT)
            if status == "SUCCEEDED":
                print(f"@flight-run {stage} succeeded", flush=True)
                continue
            print(f"@flight-run {stage} failed status={status} exit_code={code}", flush=True)
            tail_logs(con, fid, run_number)
            failed.append(stage)
            if not CONTINUE:
                break
        undelivered = alert(con, GANDER_DB, ALERTS, failed, seen_runs) if ALERTS and not DRY_RUN else []
        if failed:
            print(f"failed stage(s): {failed}", flush=True)
            sys.exit(1)
        if undelivered:
            sys.exit(f"every stage succeeded, but the alert to {', '.join(undelivered)} did not get through")
        print("all requested stages succeeded", flush=True)
    return (main,)


@app.cell
def _(main, mo):
    if mo.app_meta().mode == "script":
        main()
    return


if __name__ == "__main__":
    app.run()
