"""Serves dist/ and answers SQL for the demo Dive.   python serve.py demo.duckdb [port]"""
import datetime as dt
import decimal
import http.server
import json
import pathlib
import sys

import duckdb

ROOT = pathlib.Path(__file__).resolve().parent
con = duckdb.connect(":memory:")
con.execute(f"ATTACH '{pathlib.Path(sys.argv[1]).resolve().as_posix()}' AS gander (READ_ONLY)")


def plain(v):
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (dt.datetime, dt.date)):
        return v.isoformat()
    return str(v)


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/app.js"):
            return self.send((ROOT / "dist" / "app.js").read_bytes(), "text/javascript")
        self.send(b'<!doctype html><meta charset="utf-8"><body style="margin:0"><div id="root"></div><script src="/app.js"></script>', "text/html")

    def do_POST(self):
        sql = self.rfile.read(int(self.headers["Content-Length"])).decode()
        try:
            cur = con.cursor().execute(sql)
            names = [d[0] for d in cur.description]
            out = {"rows": [dict(zip(names, r)) for r in cur.fetchall()]}
        except Exception as e:  # noqa: BLE001
            out = {"error": str(e)}
        self.send(json.dumps(out, default=plain).encode(), "application/json")


http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[2]) if len(sys.argv) > 2 else 8765), H).serve_forever()
