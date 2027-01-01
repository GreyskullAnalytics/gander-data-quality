#!/usr/bin/env python3
"""Gander: set up, run and remove Gander in your MotherDuck account. One file, no other tooling.

    export MOTHERDUCK_TOKEN=...        # a read/write token (or sign in when asked)
    python setup/gander.py init        # answer a few questions; writes gander.yml
    python setup/gander.py deploy      # database, flights, Dive and guide (safe to repeat)
    python setup/gander.py run         # load templates, discover, profile, test, score, build the model
    python setup/gander.py reset       # remove the Gander database and its flights (asks first)

The default way to run deploy is from GitHub Actions as a service account (.github/workflows/deploy.yml).

Needs: pip install duckdb pyyaml tzdata.  Gander is a reimagining of DataKitchen TestGen (Apache 2.0). See NOTICE.
"""
import argparse
import fnmatch
import os
import re
import sys
import time
import uuid
import zoneinfo
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "gander.yml"
TESTGEN_PIN = "6de7b3ed9ed0698ff32a0fec2a587269a30807fb"  # the TestGen commit the translation tests pass against
DIVE_TITLE = "Gander: data quality scores"
NEVER_SCAN = {"system", "temp", "md_information_schema", "sample_data", "my_db"}
TERMINAL = {"SUCCEEDED", "FAILED", "CANCELLED", "TIMED_OUT"}


def say(msg=""):
    print(msg, flush=True)


def ident(name):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", str(name)):
        raise SystemExit(f"{name!r} must be letters, digits and underscores, starting with a letter or underscore")
    return name


CHANNELS = ("slack", "teams")


def alerts(value):
    """alerts: slack, teams or a list of both. Empty or none means no alerts."""
    items = value if isinstance(value, list) else str(value or "").split(",")
    out = [str(x).strip().lower() for x in items if str(x).strip().lower() not in ("", "none")]
    if set(out) - set(CHANNELS):
        raise SystemExit("alerts must be slack, teams, both ([slack, teams]) or none")
    return sorted(set(out))


def share_with(value):
    """'' leaves sharing alone, none withdraws it, otherwise organization or a role name."""
    value = str(value or "").strip()
    if value and not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise SystemExit("share_with must be organization, none or a role name (letters, digits, _ and -)")
    return value


# configuration ----------------------------------------------------------------------------------------------------

def load_config(source=CONFIG):
    """Read gander.yml (a path or an already parsed dict), fill defaults and check it."""
    if isinstance(source, dict):
        raw = source
    else:
        if not Path(source).exists():
            raise SystemExit(f"{source} not found. Run `python setup/gander.py init` first (or copy gander.example.yml).")
        raw = yaml.safe_load(Path(source).read_text(encoding="utf-8")) or {}
    cfg = {"database": "gander", "scan": {}, "sources": {}, "schedule": {}, "testgen_ref": TESTGEN_PIN,
           "dive": True, "guide": True, "guide_access": "user", "share_with": "", "alerts": ""}
    cfg.update({k: v for k, v in raw.items() if k != "scan"})
    cfg["sources"] = cfg["sources"] or {}  # a section holding only comments, as in the example file, reads as None
    sched = cfg["schedule"] or {}
    if not isinstance(sched, dict) or set(sched) - {"daily", "reprofile"}:
        raise SystemExit("schedule must list daily and/or reprofile, each a five field cron (UTC). Run `init --force` to be asked again.")
    cfg["schedule"] = {k: str(sched.get(k) or "").strip() for k in ("daily", "reprofile")}
    for k, v in cfg["schedule"].items():
        if v and len(v.split()) != 5:
            raise SystemExit(f"schedule.{k} must be a five field cron (minute hour day month weekday), got '{v}'")
    cfg["scan"] = {"mode": "include", **(raw.get("scan") or {})}
    ident(cfg["database"])
    if cfg["scan"]["mode"] not in ("all", "include", "exclude"):
        raise SystemExit("scan.mode must be all, include or exclude")
    cfg["scan"]["databases"] = [str(d) for d in cfg["scan"].get("databases") or []]
    if cfg["scan"]["mode"] != "all" and not cfg["scan"]["databases"]:
        raise SystemExit("scan.databases is empty: list the databases (patterns such as sales_* work) Gander should scan")
    for name in cfg["sources"]:
        ident(name)
    if cfg["guide_access"] not in ("user", "organization"):
        raise SystemExit("guide_access must be user or organization")
    cfg["share_with"] = share_with(cfg["share_with"])
    cfg["alerts"] = alerts(cfg["alerts"])
    return cfg


def unmatched(scan, names):
    """Scan patterns that match no database this account can see: usually a typo, or a database not shared with it."""
    if scan["mode"] != "include":
        return []
    return [p for p in scan["databases"] if not any(fnmatch.fnmatch(n.lower(), p.lower()) for n in names)]


def flight_specs(cfg, root=ROOT):
    """One spec per flight package: the blueprint's source, requirements, limits and config, plus what gander.yml sets."""
    specs = []
    for bp in sorted((root / "flights").glob("*/blueprint.yml")):
        pkg = bp.parent
        eng = yaml.safe_load(bp.read_text(encoding="utf-8"))["resources"]["flights"]["engine"]
        conf = {k: str(v) for k, v in (eng.get("config") or {}).items()}
        conf["GANDER_DB"] = cfg["database"]
        if eng["name"] == "gander-metadata-loader":
            conf["SOURCE_REF"] = str(cfg["testgen_ref"] or "")
        if eng["name"] == "gander-run":
            conf["ALERTS"] = ",".join(cfg["alerts"])
        if eng["name"] == "gander-discover":
            conf.update(DISCOVER_MODE=cfg["scan"]["mode"], DATABASES=",".join(cfg["scan"]["databases"]))
        spec = {
            "name": eng["name"],
            "source": (pkg / eng["source"]).read_text(encoding="utf-8"),
            "requirements": (pkg / eng["requirements"]).read_text(encoding="utf-8"),
            "config": conf,
            "max_runtime_sec": int(eng.get("maxRuntimeSec", 3600)),
            "schedule": None,
        }
        if eng["name"] == "gander-run":
            # one package, two flights: a flight has one configuration, so the daily and the re-profiling run are separate
            full = {**spec, "name": "gander-reprofile", "config": {**conf, "STAGES": "profile,anomaly,testgen,run,score,model"},
                    "schedule": cfg["schedule"]["reprofile"] or None}
            daily = {**conf, "STAGES": "run,score,model"}
            if cfg["schedule"]["reprofile"]:
                daily["SKIP_ON_CRON"] = cfg["schedule"]["reprofile"]  # the full run already covers the days it fires
            spec = {**spec, "config": daily, "schedule": cfg["schedule"]["daily"] or None}
            specs.append(full)
        specs.append(spec)
    if not specs:
        raise SystemExit(f"no flight packages found under {root / 'flights'}")
    return specs


# MotherDuck ---------------------------------------------------------------------------------------------------------

FLIGHT_API = ("MD_CREATE_FLIGHT", "MD_UPDATE_FLIGHT", "MD_DELETE_FLIGHT", "MD_RUN_FLIGHT", "MD_LIST_FLIGHTS", "MD_LIST_FLIGHT_RUNS", "MD_GET_FLIGHT_LOGS")
DIVE_API = ("MD_LIST_DIVES", "MD_CREATE_DIVE", "MD_UPDATE_DIVE_CONTENT")
GUIDE_API = ("MD_LIST_GUIDES", "MD_CREATE_GUIDE", "MD_UPDATE_GUIDE")


def require(con, names):
    """MotherDuck's Flights, Dives and Guides functions are young and may be renamed. Say so plainly rather than failing on a SQL error halfway through."""
    have = {r[0].upper() for r in con.execute("SELECT DISTINCT function_name FROM duckdb_functions() WHERE function_name ILIKE 'md\\_%' ESCAPE '\\'").fetchall()}
    gone = [n for n in names if n not in have]
    if gone:
        raise SystemExit(f"This MotherDuck account does not offer {', '.join(gone)}. Gander needs it, and MotherDuck may have renamed it or not enabled Flights or Dives for you yet. Check the MotherDuck docs for the current name.")


def connect(extra=()):
    import duckdb
    try:
        zoneinfo.ZoneInfo("UTC")  # duckdb needs the data to return timestamps, and Windows Python ships without it
    except zoneinfo.ZoneInfoNotFoundError:
        raise SystemExit("This Python has no time zone data (usual on Windows). Run: pip install tzdata")
    con = duckdb.connect("md:")
    require(con, FLIGHT_API + tuple(extra))
    return con


def call(con, fn, **kw):
    """Run a MotherDuck table function with named arguments (values are bound, not interpolated)."""
    args = ", ".join(f"{k} := ?" for k in kw)
    cur = con.execute(f"SELECT * FROM {fn}({args})", list(kw.values()))
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def my_flights(con):
    # an admin account also lists other people's flights, which it can neither update nor run
    out, offset = {}, 0
    while True:
        rows = con.execute(f'SELECT flight_id, flight_name, owner_name = current_user FROM MD_LIST_FLIGHTS("LIMIT" := 50, "OFFSET" := {offset})').fetchall()
        for fid, name, mine in rows:
            if mine:
                out[name] = str(fid)
        if len(rows) < 50:
            return out
        offset += 50


def wait(con, fid, run_number, name, limit):
    last, start = None, time.time()
    while True:
        runs = con.execute('SELECT run_number, status FROM MD_LIST_FLIGHT_RUNS(flight_id := ?, "LIMIT" := 20)', [fid]).fetchall()
        status = str(next((st for n, st in runs if n == run_number), "RUN_STATUS_PENDING"))
        status = status.replace("RUN_STATUS_", "")
        if status != last:
            say(f"  {name}: {status.lower()}")
            last = status
        if status in TERMINAL:
            return status
        if time.time() - start > limit + 120:
            return "TIMED_OUT"
        time.sleep(5)


def run_flight(con, flights, name, config=None, limit=3600):
    fid = flights[name]
    kw = {"flight_id": fid}
    if config:
        kw["config"] = config
    row = call(con, "MD_RUN_FLIGHT", **kw)[0]
    status = wait(con, fid, row["run_number"], name, limit)
    if status != "SUCCEEDED":
        text = "\n".join(str(r[0]) for r in con.execute("SELECT logs FROM MD_GET_FLIGHT_LOGS(flight_id := ?, run_number := ?)", [fid, row["run_number"]]).fetchall())
        say("  last log lines:")
        for line in text.splitlines()[-40:]:
            say("    " + line)
        raise SystemExit(f"{name} {status.lower()}. Fix the problem above, then run the command again.")


# sharing ------------------------------------------------------------------------------------------------------------

def find_share(con, db):
    """(url, access, grants) of the share Gander makes of its database, or None."""
    return con.execute("SELECT url, access, grants FROM md_information_schema.owned_shares WHERE name = ? AND source_db_name = ?",
                       [f"{db}_share", db]).fetchone()


def grants(con, target):
    """(grantee_name, grantee_type) pairs, read by column name: shares and Dives return different columns."""
    cur = con.execute(f"SHOW GRANTS ON {target}")
    cols = [d[0].lower() for d in cur.description]
    return [(r[cols.index("grantee_name")], r[cols.index("grantee_type")]) for r in cur.fetchall()]


def share_database(con, db, who):
    """Make the database's share match share_with. Returns the URL others read it by, or None if nobody else can.

    Only role grants are changed: people granted by name keep their access unless share_with is none.
    """
    share = f"{db}_share"
    found = find_share(con, db)
    if not who:
        return found[0] if found and found[2] else None  # line removed or never set: leave it as it is
    if who != "none":
        con.execute(f'CREATE SHARE IF NOT EXISTS "{share}" FROM "{db}" (ACCESS RESTRICTED, VISIBILITY DISCOVERABLE, UPDATE AUTOMATIC)')
        found = find_share(con, db)
        if not found:
            raise SystemExit(f"'{share}' is already the share of another database. Rename or drop it, then deploy again.")
    if not found:
        return None
    if str(found[1]).upper() != "RESTRICTED":
        raise SystemExit(f"The share '{share}' has {found[1]} access, so share_with cannot control it. Drop it, then deploy again.")
    role = None if who == "none" else "explorer" if who == "organization" else who  # every member holds explorer
    for name, kind in grants(con, f'SHARE "{share}"'):
        if name != role and (who == "none" or kind == "role"):
            con.execute(f'REVOKE READ ON SHARE "{share}" FROM {"USER" if kind == "user" else "ROLE"} "{name}"')
    if not role:
        return None
    con.execute(f'GRANT READ ON SHARE "{share}" TO ROLE "{role}"')
    return found[0]


def share_object(con, what, obj_id, who, keep_org=False):
    """Make a Dive's or guide's grants match share_with, so they reach the same people as the data."""
    if not who:
        return
    target = f"{what} '{uuid.UUID(str(obj_id))}'"
    for name, kind in grants(con, target):
        if kind == "organization" and who != "organization" and not keep_org:
            con.execute(f"REVOKE READ ON {target} FROM ORGANIZATION")
        elif (kind == "role" and name != who) or (kind == "user" and who == "none"):
            con.execute(f'REVOKE READ ON {target} FROM {kind.upper()} "{name}"')
    if who == "none":
        return
    if what == "DIVE":
        con.execute("SELECT * FROM MD_UPDATE_DIVE_STATUS(id := ?::UUID, status := 'ready')", [str(obj_id)])
    con.execute(f"GRANT READ ON {target} TO " + ("ORGANIZATION" if who == "organization" else f'ROLE "{who}"'))


# alerts -------------------------------------------------------------------------------------------------------------

def alert_secrets(con, cfg, env):
    """Keep one MotherDuck flights secret per channel, holding its webhook URL. Returns the secret names to attach."""
    names = []
    for channel in cfg["alerts"]:
        name, var = f"{cfg['database']}_alerts_{channel}", f"{channel.upper()}_WEBHOOK_URL"
        url = (env.get(var) or "").strip()
        if url:
            # CREATE SECRET takes no bound values, so the URL is checked before it goes into the statement
            if not re.fullmatch(r"https://[^\s'\"\\]+", url):
                raise SystemExit(f"{var} is not an https URL")
            con.execute(f"CREATE OR REPLACE SECRET {name} IN motherduck (TYPE flights, PARAMS MAP {{'{var}': '{url}'}})")
        elif not con.execute("SELECT 1 FROM duckdb_secrets() WHERE lower(name) = lower(?)", [name]).fetchone():
            raise SystemExit(f"alerts lists {channel}, so set {var} (a repository secret when deploying from GitHub Actions) and deploy again.")
        names.append(name)
    return names


# commands -----------------------------------------------------------------------------------------------------------

DAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]


def hhmm(text):
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", text.strip())
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise SystemExit(f"'{text}' is not a time. Use HH:MM in UTC, for example 06:15.")
    return int(m[1]), int(m[2])


def daily_cron(text):
    if not text or text.strip().lower() in ("none", "no", "never"):
        return ""
    h, m = hhmm(text)
    return f"{m} {h} * * *"


def reprofile_cron(freq, ask=lambda q, d="": d):
    """Turn weekly / monthly / custom into a cron (UTC). ask supplies the follow-up answers; its default is used without a terminal."""
    freq = (freq or "never").strip().lower()
    if freq in ("never", "none", "no", ""):
        return ""
    if freq == "custom" or len(freq.split()) == 5:
        cron = freq if len(freq.split()) == 5 else ask("Five field cron in UTC (minute hour day month weekday), for example 30 4 * * 1")
        if len(cron.split()) != 5:
            raise SystemExit(f"'{cron}' is not a five field cron.")
        return cron
    if freq not in ("weekly", "monthly"):
        raise SystemExit(f"'{freq}' is not weekly, monthly, custom or never.")
    when = "Which weekday (mon..sun)" if freq == "weekly" else "Which day of the month (1-28)"
    day = ask(when, "mon" if freq == "weekly" else "1").strip().lower()
    h, m = hhmm(ask("At what time (UTC, HH:MM)", "04:30"))
    if freq == "weekly":
        if day[:3] not in DAYS:
            raise SystemExit(f"'{day}' is not a weekday.")
        return f"{m} {h} * * {DAYS.index(day[:3])}"
    if not day.isdigit() or not 1 <= int(day) <= 28:
        raise SystemExit("Day of the month must be 1 to 28, so every month has it.")
    return f"{m} {h} {int(day)} * *"


def cmd_init(args):
    if CONFIG.exists() and not args.force:
        raise SystemExit(f"{CONFIG.name} already exists. Edit it, or pass --force to overwrite it.")
    def ask(q, d=""):
        try:
            return input(f"{q}{f' [{d}]' if d else ''}: ").strip() or d
        except EOFError:  # no terminal attached: take the default
            return d
    database = ident(args.database or ask("Database Gander keeps its results in", "gander"))
    con = connect()
    found = con.execute("SELECT alias, type, fully_qualified_name FROM MD_ALL_DATABASES() ORDER BY alias").fetchall()
    visible = [r for r in found if r[0] not in NEVER_SCAN and r[0] != database]
    say("\nDatabases Gander can see:")
    for alias, typ, _ in visible:
        say(f"  {alias}  ({typ})")
    pats = args.scan or ask("\nWhich should it scan? Names or patterns, comma separated (for example sales_*)")
    patterns = [p.strip() for p in pats.split(",") if p.strip()]
    if not patterns:
        raise SystemExit("Nothing to scan. Run init again and name at least one database or pattern.")
    sources = {a: u for a, t, u in visible if "share" in str(t).lower() and any(fnmatch.fnmatch(a.lower(), p.lower()) for p in patterns)}
    daily = args.daily if args.daily is not None else ask("Run the tests and score every day at what time (UTC, HH:MM, 'none' = on demand only)", "06:15")
    freq = args.reprofile if args.reprofile is not None else ask("Re-profile the data and refresh the generated tests: weekly, monthly, custom or never", "weekly")
    schedule = {"daily": daily_cron(daily), "reprofile": reprofile_cron(freq, ask)}
    data = {"database": database, "scan": {"mode": "include", "databases": patterns}, "sources": sources,
            "schedule": schedule, "testgen_ref": TESTGEN_PIN, "dive": True, "guide": True, "guide_access": "user"}
    who = share_with(args.share_with if args.share_with is not None else
                     ask("Who else should see the results: a role name, organization, or blank for only the account that deploys"))
    if who:
        data["share_with"] = who
    CONFIG.write_text("# Written by `python setup/gander.py init`. Edit freely, then run `deploy`.\n"
                      + yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    say(f"\nWrote {CONFIG.name}: {len(sources)} share(s) registered. Next: python setup/gander.py deploy")


def cmd_deploy(args):
    cfg = load_config()
    specs = flight_specs(cfg)
    con = connect((DIVE_API if cfg["dive"] else ()) + (GUIDE_API if cfg["guide"] else ()))
    db = cfg["database"]

    say(f"1/4 Database '{db}'")
    sys.path.insert(0, str(Path(__file__).parent))
    import gander_setup
    gander_setup.main(["--db", db] + [x for n, u in cfg["sources"].items() for x in ("--source", f"{n}={u}")])

    say(f"2/4 Flights ({len(specs)})")
    names = [r[0] for r in con.execute("SELECT alias FROM MD_ALL_DATABASES()").fetchall()]
    for pattern in unmatched(cfg["scan"], names + list(cfg["sources"])):
        say(f"  warning: scan pattern '{pattern}' matches no database this account can see")
    existing = my_flights(con)
    secrets = alert_secrets(con, cfg, os.environ)
    for s in specs:
        kw = dict(source_code=s["source"], requirements_txt=s["requirements"], config=s["config"], max_runtime_sec=s["max_runtime_sec"])
        if s["schedule"]:
            kw["schedule_cron"] = s["schedule"]
        if secrets and s["name"] in ("gander-run", "gander-reprofile"):
            kw["flight_secret_names"] = secrets
        if s["name"] in existing:
            con.execute("CALL MD_UPDATE_FLIGHT(flight_id := ?, " + ", ".join(f"{k} := ?" for k in kw) + ")", [existing[s["name"]], *kw.values()])
            say(f"  updated {s['name']}")
            if s["name"] in ("gander-run", "gander-reprofile") and not s["schedule"]:
                # removing the schedule from gander.yml must stop the schedule too; an unscheduled flight refuses, which is fine
                try:
                    con.execute("CALL MD_UPDATE_FLIGHT(flight_id := ?, schedule_cron := '')", [existing[s["name"]]])
                    say("  removed the schedule")
                except Exception as e:
                    if "no schedule" not in str(e):
                        raise
        else:
            existing[s["name"]] = str(call(con, "MD_CREATE_FLIGHT", name=s["name"], **kw)[0]["flight_id"])
            say(f"  created {s['name']}")

    who = cfg["share_with"]
    share_url = share_database(con, db, who)
    if share_url:
        say(f"  others read it through the share '{db}_share'" + ("" if who else " (to stop, set share_with: none)"))
    elif who == "none":
        say("  sharing is off")
    else:
        say("  not shared: only this account can see the results (set share_with in gander.yml)")

    if cfg["dive"]:
        say("3/4 Dive")
        text = (ROOT / "dive/gander-scores.tsx").read_text(encoding="utf-8")
        url = share_url or f"md:{db}"  # only the owner can attach the database itself, so others need the share
        text = text.replace("path: 'md:gander'", f"path: '{url}'")
        res = f"[{{'url': '{url}', 'alias': 'gander'}}]"
        desc = "Gander data quality scores per table group, with history, dimensions, weakest tables and top issues."
        # own Dives only: a colleague's shared Gander Dive has the same title
        have = con.execute("SELECT id FROM MD_LIST_DIVES() WHERE title = ? AND owner_name = current_user", [DIVE_TITLE]).fetchall()
        if have:
            con.execute(f"SELECT * FROM MD_UPDATE_DIVE_CONTENT(id := ?, content := ?, description := ?, required_resources := {res})", [str(have[0][0]), text, desc])
            dive_id = have[0][0]
            say("  updated the Dive")
        else:
            dive_id = con.execute(f"SELECT id FROM MD_CREATE_DIVE(title := ?, content := ?, description := ?, required_resources := {res})", [DIVE_TITLE, text, desc]).fetchone()[0]
            say("  created the Dive")
        share_object(con, "DIVE", dive_id, who)
    if cfg["guide"]:
        say("4/4 Guide")
        pkg = ROOT / "guides/gander-model-guide"
        g = yaml.safe_load((pkg / "blueprint.yml").read_text(encoding="utf-8"))["resources"]["guides"]["guide"]
        content = (pkg / g["source"]).read_text(encoding="utf-8")
        have = [r for r in con.execute("SELECT id, title FROM MD_LIST_GUIDES(topic := ?) WHERE owner_name = current_user", [g["topic"]]).fetchall() if r[1] == g["title"]]
        if have:
            con.execute("SELECT * FROM MD_UPDATE_GUIDE(id := ?, content := ?, change_comment := ?)", [str(have[0][0]), content, "gander.py deploy"])
            guide_id = have[0][0]
            say("  updated the guide")
        else:
            guide_id = con.execute("SELECT id FROM MD_CREATE_GUIDE(title := ?, content := ?, topic := ?, description := ?, access := ?)",
                                   [g["title"], content, g["topic"], g["description"], cfg["guide_access"]]).fetchone()[0]
            say(f"  created the guide (access: {cfg['guide_access']})")
        share_object(con, "GUIDE", guide_id, who, keep_org=cfg["guide_access"] == "organization")
    say("\nDeployed. Next: python setup/gander.py run")


def needs_load(loaded_commit, ref, force=False):
    """The templates are converted once. Load them again only if never loaded, forced, or pinned to a different commit."""
    if force or not loaded_commit:
        return True
    return bool(re.fullmatch(r"[0-9a-f]{40}", ref or "")) and loaded_commit != ref


def cmd_run(args):
    cfg = load_config()
    con = connect()
    flights = my_flights(con)
    if args.test_alert:
        if not cfg["alerts"]:
            raise SystemExit("Add alerts: slack or teams to gander.yml and deploy first.")
        run_flight(con, flights, "gander-run", {"ALERT_TEST": "true"}, 300)
        say(f"Test message sent to {' and '.join(cfg['alerts'])}.")
        return
    missing = [n for n in ("gander-metadata-loader", "gander-discover", "gander-reprofile") if n not in flights]
    if missing:
        raise SystemExit(f"flights not deployed: {', '.join(missing)}. Run `python setup/gander.py deploy` first.")
    steps = [("gander-metadata-loader", None, 900), ("gander-discover", {"DRY_RUN": "false"}, 900),
             ("gander-reprofile", None, 5400)]
    if args.from_run:
        steps = steps[2:]
    else:
        try:
            row = con.execute(f'SELECT source_commit FROM "{cfg["database"]}".meta.load_log ORDER BY loaded_at DESC LIMIT 1').fetchone()
        except Exception:
            row = None  # no meta schema yet
        if not needs_load(row[0] if row else None, cfg["testgen_ref"], args.reload_templates):
            say(f"Templates already converted (TestGen {row[0][:7]}). Skipping the loader; use --reload-templates to load them again.")
            steps = steps[1:]
    for name, conf, limit in steps:
        say(f"== {name}")
        run_flight(con, flights, name, conf, limit)
    say(f"\nDone. Scores: SELECT * FROM {cfg['database']}.report.column_score LIMIT 10; or open the Dive '{DIVE_TITLE}'.")


def cmd_reset(args):
    cfg = load_config()
    con = connect()
    db = cfg["database"]
    flights = {n: i for n, i in my_flights(con).items() if n.startswith("gander-")}
    share = find_share(con, db)
    say(f"This will permanently delete:\n  database '{db}' (all profiles, tests and scores){f' and its share {db}_share' if share else ''}\n  {len(flights)} flight(s): {', '.join(sorted(flights)) or 'none'}")
    say("It will not touch any other database, flight, Dive or guide.")
    if not args.yes and input(f"Type the database name ({db}) to continue: ").strip() != db:
        raise SystemExit("Not confirmed. Nothing was deleted.")
    for name, fid in flights.items():
        con.execute("CALL MD_DELETE_FLIGHT(flight_id := ?)", [fid])
        say(f"  deleted flight {name}")
    if share:
        con.execute(f'DROP SHARE "{db}_share"')
    con.execute(f'DROP DATABASE IF EXISTS "{db}"')
    say(f"  dropped database {db}\nStart again with: python setup/gander.py deploy")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Set up, run and remove Gander in MotherDuck.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="write gander.yml")
    p.add_argument("--force", action="store_true")
    p.add_argument("--database")
    p.add_argument("--scan", help="comma separated database names or patterns, skips the question")
    p.add_argument("--daily", help="time of the daily test run, HH:MM in UTC, or none")
    p.add_argument("--reprofile", help="weekly, monthly, never, or a five field cron")
    p.add_argument("--share-with", help="a role name, organization or none")
    sub.add_parser("deploy", help="create or update the database, flights, Dive and guide")
    p = sub.add_parser("run", help="run the whole pipeline once")
    p.add_argument("--from-run", action="store_true", help="skip loading templates and discovery")
    p.add_argument("--test-alert", action="store_true", help="only post a test message to the alert channels")
    p.add_argument("--reload-templates", action="store_true", help="convert the TestGen templates again even if they are already loaded")
    p = sub.add_parser("reset", help="delete the Gander database and flights")
    p.add_argument("--yes", action="store_true", help="skip the typed confirmation")
    args = ap.parse_args(argv)
    {"init": cmd_init, "deploy": cmd_deploy, "run": cmd_run, "reset": cmd_reset}[args.cmd](args)


if __name__ == "__main__":
    main()
