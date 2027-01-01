"""Checks for the parts of gander.py that need no MotherDuck: config rules and the flight specs it deploys."""
import pathlib
from pathlib import Path
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import gander  # noqa: E402

n = 0


def check(cond, msg):
    global n
    if not cond:
        raise SystemExit("FAIL: " + msg)
    n += 1
    print("ok  ", msg)


def fails(raw):
    try:
        gander.load_config(raw)
    except SystemExit as e:
        return str(e)
    return None


cfg = gander.load_config({"scan": {"databases": ["prod_*"]}})
check(cfg["database"] == "gander" and cfg["scan"]["mode"] == "include", "defaults fill in")
check(cfg["testgen_ref"] == gander.TESTGEN_PIN, "TestGen is pinned by default")
check(fails({"scan": {"databases": []}}) is not None, "an empty scan list is refused")
check(fails({"scan": {"mode": "all"}}) is None, "scanning everything needs no list")
check(fails({"database": "bad name", "scan": {"databases": ["x"]}}) is not None, "database names are checked")
check(fails({"scan": {"mode": "some", "databases": ["x"]}}) is not None, "scan.mode is checked")
check(fails({"scan": {"databases": ["x"]}, "sources": {"a-b": "md:_share/x"}}) is not None, "source names are checked")
check(fails({"scan": {"databases": ["x"]}, "guide_access": "public"}) is not None, "guide access is checked")

example = gander.load_config(Path(__file__).resolve().parents[1] / "gander.example.yml")
check(example["sources"] == {} and gander.flight_specs(example), "the example settings file works as copied")

specs = {s["name"]: s for s in gander.flight_specs(gander.load_config({"database": "dq", "schedule": {"daily": "0 6 * * *", "reprofile": "30 4 * * 1"},
                                                                         "scan": {"databases": ["prod_*", "sales"]}}))}
check(len(specs) == 10, "the nine flights are found, with the run flight twice")
check(all(s["config"]["GANDER_DB"] == "dq" for s in specs.values()), "every flight points at the configured database")
check(specs["gander-discover"]["config"]["DATABASES"] == "prod_*,sales", "discovery gets the scan list")
check(specs["gander-discover"]["config"]["DISCOVER_MODE"] == "include", "discovery gets the scan mode")
check(specs["gander-metadata-loader"]["config"]["SOURCE_REF"] == gander.TESTGEN_PIN, "the loader gets the pinned ref")
check(gander.needs_load(None, "a" * 40) and gander.needs_load("a" * 40, "a" * 40, force=True), "templates load when missing or forced")
check(not gander.needs_load("a" * 40, "a" * 40) and gander.needs_load("a" * 40, "b" * 40), "templates load again only when the pin changes")
check(not gander.needs_load("a" * 40, "main"), "a branch name never forces a reload")
check(specs["gander-run"]["schedule"] == "0 6 * * *" and specs["gander-reprofile"]["schedule"] == "30 4 * * 1"
      and specs["gander-anomaly"]["schedule"] is None, "only the daily and re-profile flights are scheduled")
check(specs["gander-run"]["config"]["STAGES"] == "run,score,model" and specs["gander-reprofile"]["config"]["STAGES"].startswith("profile"), "the two flights run different stages")
check(specs["gander-run"]["config"]["SKIP_ON_CRON"] == "30 4 * * 1" and specs["gander-reprofile"]["config"]["SKIP_ON_CRON"] == "", "the daily flight steps aside on re-profiling days")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flights/gander-metadata-loader/tests"))
from flightdefs import load  # noqa: E402
import datetime as dt  # noqa: E402
fires = load(Path(__file__).resolve().parents[1] / "flights/gander-run/src/flight.py", ["cron_fires_on"], {})["cron_fires_on"]
mon, tue, first = dt.date(2026, 12, 14), dt.date(2026, 12, 15), dt.date(2026, 12, 1)
check(fires("30 4 * * 1", mon) and not fires("30 4 * * 1", tue), "a weekly cron fires on its weekday only")
check(fires("30 4 1 * *", first) and not fires("30 4 1 * *", mon), "a monthly cron fires on its day of the month only")
check(fires("0 3 * * 1,4", dt.date(2026, 12, 17)) and fires("0 3 * * 1-5", tue) and not fires("0 3 * * 0", mon), "lists, ranges and Sunday as 0 work")
check(fires("0 3 1 * 1", mon) and fires("0 3 1 * 1", first) and not fires("0 3 1 * 1", tue), "with both a day and a weekday, either one fires")
check(fires("0 3 */2 * *", dt.date(2026, 12, 3)) and not fires("0 3 */2 * *", dt.date(2026, 12, 2)), "steps work")
check(fails({"scan": {"mode": "all"}, "schedule": "0 6 * * *"}) is not None and fails({"scan": {"mode": "all"}, "schedule": {"daily": "6am"}}) is not None, "schedules are checked")
check(gander.daily_cron("06:15") == "15 6 * * *" and gander.daily_cron("none") == "", "daily time becomes a cron")
check(gander.reprofile_cron("weekly") == "30 4 * * 1" and gander.reprofile_cron("monthly") == "30 4 1 * *", "weekly and monthly defaults")
check(gander.reprofile_cron("weekly", lambda q, d="": {"Which weekday (mon..sun)": "Sun"}.get(q, d)) == "30 4 * * 0", "weekly takes a weekday")
check(gander.reprofile_cron("custom", lambda q, d="": "0 3 * * 1,4") == "0 3 * * 1,4" and gander.reprofile_cron("never") == "", "custom and never")
check(fails({"scan": {"mode": "all"}}) is None and gander.load_config({"scan": {"mode": "all"}})["schedule"] == {"daily": "", "reprofile": ""}, "no schedule by default")
check(all(s["source"].startswith("import marimo") and "duckdb" in s["requirements"] for s in specs.values()), "sources and requirements are read")
def fails_with(fn):
    try:
        fn()
    except SystemExit as e:
        return str(e)


class FakeCon:
    def execute(self, sql):
        return self

    def fetchall(self):
        return [("md_create_flight",), ("MD_RUN_FLIGHT",)]


check(fails_with(lambda: gander.require(FakeCon(), ("MD_CREATE_FLIGHT", "MD_RUN_FLIGHT"))) is None, "preflight passes when the functions exist")
check("MD_DELETE_FLIGHT" in (fails_with(lambda: gander.require(FakeCon(), ("MD_CREATE_FLIGHT", "MD_DELETE_FLIGHT"))) or ""), "preflight names a missing function")

check(gander.load_config({"scan": {"mode": "all"}, "alerts": "Slack"})["alerts"] == ["slack"]
      and gander.load_config({"scan": {"mode": "all"}, "alerts": ["teams", "slack"]})["alerts"] == ["slack", "teams"]
      and gander.load_config({"scan": {"mode": "all"}})["alerts"] == [] and fails({"scan": {"mode": "all"}, "alerts": "email"}) is not None, "alerts takes slack, teams, both or nothing")


class SecretCon:
    def __init__(self, have=()):
        self.have, self.sql = have, []

    def execute(self, sql, args=()):
        self.sql.append(sql)
        self.found = bool(args) and args[0] in self.have
        return self

    def fetchone(self):
        return (1,) if self.found else None


acfg = {"database": "gander", "alerts": ["slack"]}
sc = SecretCon()
check(gander.alert_secrets(sc, acfg, {"SLACK_WEBHOOK_URL": "https://hooks.example/x"}) == ["gander_alerts_slack"]
      and "TYPE flights" in sc.sql[0], "a webhook URL becomes a flights secret")
check(gander.alert_secrets(SecretCon(have=["gander_alerts_slack"]), acfg, {}) == ["gander_alerts_slack"], "an existing secret is kept")
check(fails_with(lambda: gander.alert_secrets(SecretCon(), acfg, {})) is not None, "a channel without a URL is refused")
check(fails_with(lambda: gander.alert_secrets(SecretCon(), acfg, {"SLACK_WEBHOOK_URL": "https://x'); DROP"})) is not None, "a URL with quotes is refused")

def no_zone(name):
    raise gander.zoneinfo.ZoneInfoNotFoundError(name)


real_zone, gander.zoneinfo.ZoneInfo = gander.zoneinfo.ZoneInfo, no_zone
check("tzdata" in str(fails_with(gander.connect)), "missing time zone data is reported before anything is created")
gander.zoneinfo.ZoneInfo = real_zone

import duckdb  # noqa: E402
run_flight_py = Path(__file__).resolve().parents[1] / "flights/gander-run/src/flight.py"
fn = load(run_flight_py, ["new_failures", "alert_lines", "payload"], {"os": __import__("os")})
db = duckdb.connect()
db.execute("CREATE SCHEMA core; CREATE SCHEMA meta")
db.execute("CREATE TABLE core.test_runs(run_id VARCHAR, suite_id VARCHAR, started_at TIMESTAMP)")
db.execute("CREATE TABLE core.test_results(run_id VARCHAR, test_definition_id VARCHAR, test_type VARCHAR, database_name VARCHAR, schema_name VARCHAR, table_name VARCHAR, column_name VARCHAR, result_status VARCHAR)")
db.execute("CREATE TABLE core.test_definitions(id VARCHAR, last_auto_gen_date TIMESTAMP)")
db.execute("CREATE TABLE meta.test_types(test_type VARCHAR, test_name_short VARCHAR)")
db.execute("INSERT INTO core.test_runs VALUES ('a', 's', '2027-01-01'), ('b', 's', '2027-01-02')")
db.execute("INSERT INTO core.test_definitions VALUES ('h1', NULL), ('h2', NULL), ('g2', now())")
db.execute("""INSERT INTO core.test_results VALUES
    ('a', 'g1', 'Row_Ct', 'd', 'main', 't', NULL, 'Failed'), ('b', 'g2', 'Row_Ct', 'd', 'main', 't', NULL, 'Failed'),
    ('a', 'h1', 'CUSTOM', 'd', 'main', 't', NULL, 'Failed'), ('b', 'h1', 'CUSTOM', 'd', 'main', 't', NULL, 'Failed'),
    ('b', 'h2', 'CUSTOM', 'd', 'main', 't', NULL, 'Error'),
    ('a', 'g3', 'Unique', 'd', 'main', 't', 'id', 'Passed'), ('b', 'g4', 'Unique', 'd', 'main', 't', 'id', 'Failed'),
    ('b', 'g5', 'Unique', 'd', 'main', 't', 'x', 'Warning')""")
got = fn["new_failures"](db, ["a"])
check([(r[3], r[4], r[5]) for r in got] == [("id", "Unique", "Failed"), (None, "CUSTOM", "Error")],
      "only newly failing tests are alerted, and a regenerated test is not new")
check(fn["new_failures"](db, ["a", "b"]) == [], "a run that tests nothing alerts nothing")
lines = fn["alert_lines"]("gander", ["score"], got * 7, "https://example/dive")
check(lines[0].endswith("failed at: score") and "14 newly failing tests" in lines[1] and "- and 4 more" in lines and lines[-1] == "https://example/dive", "the message lists ten and counts the rest")
check(fn["alert_lines"]("gander", [], []) == [], "nothing new, nothing sent")
check(fn["payload"]("slack", ["<b> & c"])["text"] == "&lt;b&gt; &amp; c"
      and fn["payload"]("teams", ["a", "b"])["attachments"][0]["content"]["body"][1]["text"] == "b", "Slack and Teams get their own formats")

check(gander.unmatched({"mode": "include", "databases": ["prod_*", "Sales", "typo_*"]}, ["PROD_raw", "sales"]) == ["typo_*"]
      and gander.unmatched({"mode": "exclude", "databases": ["x"]}, []) == [], "scan patterns that match nothing are reported")


class FlightCon(FakeCon):
    def fetchall(self):
        return [("1", "gander-run", False), ("2", "gander-run", True), ("3", "gander-score", False)]


check(gander.my_flights(FlightCon()) == {"gander-run": "2"}, "another account's flights are not ours")


class ShareCon:
    """Records sharing SQL; answers the share lookup and SHOW GRANTS."""

    def __init__(self, share=None, grants=()):
        self.share, self.grants, self.sql = share, list(grants), []

    def execute(self, sql, params=None):
        self.sql.append(sql)
        self.rows = self.grants if sql.startswith("SHOW") else [self.share] if self.share else []
        # the real column orders differ: a share lists its owner first, a Dive does not
        names = ["share_owner"] * sql.startswith("SHOW GRANTS ON SHARE") + ["grantee_name", "grantee_type"]
        self.description = [(c,) for c in names]
        if sql.startswith("SHOW GRANTS ON SHARE"):
            self.rows = [("svc", *r) for r in self.rows]
        return self

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows

    def changes(self):
        return [s for s in self.sql if s.startswith(("GRANT", "REVOKE", "CREATE", "DROP"))]


shared = ("md:_share/gander_share/x", "RESTRICTED", [{"grantee_name": "analyst"}])
con = ShareCon()
check(gander.share_database(con, "gander", "") is None and not con.changes(), "nothing is shared until share_with is set")
check(gander.share_database(ShareCon(shared), "gander", "") == shared[0], "removing the line leaves an existing share in use")
con = ShareCon(shared, [("analyst", "role"), ("ann", "user")])
check(gander.share_database(con, "gander", "finance") == shared[0] and con.changes()[1:] == [
    'REVOKE READ ON SHARE "gander_share" FROM ROLE "analyst"', 'GRANT READ ON SHARE "gander_share" TO ROLE "finance"'],
    "a new role replaces the old one and keeps people granted by name")
con = ShareCon(shared, [("analyst", "role"), ("ann", "user")])
check(gander.share_database(con, "gander", "none") is None and len(con.changes()) == 2 and all(s.startswith("REVOKE") for s in con.changes()), "none withdraws every grant")
con = ShareCon(shared)
gander.share_database(con, "gander", "organization")
check(con.changes()[-1].endswith('TO ROLE "explorer"'), "organization grants the share to explorer")
check(fails_with(lambda: gander.share_database(ShareCon(("u", "ORGANIZATION", [])), "gander", "finance")) is not None, "a wider share made elsewhere is refused")
dive = "80000000-0000-4000-8000-000000000001"
con = ShareCon(grants=[("x", "organization")])
gander.share_object(con, "DIVE", dive, "finance")
check(con.changes() == [f"REVOKE READ ON DIVE '{dive}' FROM ORGANIZATION", f"GRANT READ ON DIVE '{dive}' TO ROLE \"finance\""], "the Dive reaches the same people as the share")
con = ShareCon()
gander.share_object(con, "DIVE", dive, "")
check(not con.sql, "the Dive's grants are left alone without share_with")
con = ShareCon(grants=[("x", "organization")])
gander.share_object(con, "GUIDE", dive, "admin", keep_org=True)
check(con.changes() == [f"GRANT READ ON GUIDE '{dive}' TO ROLE \"admin\""] and not any("DIVE_STATUS" in q for q in con.sql),
      "the guide reaches share_with and stays org wide if guide_access says so")
check(fails({"scan": {"mode": "all"}, "share_with": 'a" b'}) is not None and gander.load_config({"scan": {"mode": "all"}, "share_with": None})["share_with"] == "", "share_with is checked")

# the version is written in two places; they must agree
root = Path(__file__).resolve().parents[1]
check(f"GANDER_VERSION = '{(root / 'VERSION').read_text().strip()}'" in (root / "dive" / "gander-scores.tsx").read_text(encoding="utf-8"), "VERSION and the Dive agree")
print(f"\nall {n} checks passed")
