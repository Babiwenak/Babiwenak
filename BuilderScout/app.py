"""BuilderScout local backend. Only the local page may submit requests."""

import base64
import json
import sqlite3
import sys
import threading
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import discover as d
import model as m

ROOT = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8741"


def db():
    d.HOME.mkdir(exist_ok=True)
    c = sqlite3.connect(d.HOME / "scout.db")
    c.executescript("""CREATE TABLE IF NOT EXISTS attacks(id INTEGER PRIMARY KEY,data TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS patches(kind TEXT,pixels BLOB UNIQUE);""")
    return c


def frame(body):
    import vision

    return vision.decode(base64.b64decode(body["image"].split(",")[-1], validate=True))


def history(c):
    return (json.loads(row[0]) for row in c.execute("select data from attacks"))


def save(c, b):
    army = b["army"]
    if army not in list(m.armies(b["n"], [True] * 4)) or not all(
        type(v) is int for v in army
    ):
        raise ValueError("Check camp counts and troop types.")
    if (
        b["lane"] not in m.EDGES
        or type(b["result"]) is not int
        or not 0 <= b["result"] <= 100
    ):
        raise ValueError("Use a stage-one result from 0 to 100.")
    row = {
        "features": m.features(b["points"]),
        "army": army,
        "lane": b["lane"],
        "result": b["result"],
        "source": str(b.get("source", ""))[:160],
    }
    with c:
        res = c.execute(
            "insert or ignore into attacks(data) values(?)", (json.dumps(row),)
        )
        if not res.rowcount:
            raise ValueError("This result was already recorded.")
        return res.lastrowid


def dispatch(path, b):
    if path == "/scan":
        import vision

        return {"picks": vision.scan(b["id"])}
    if path == "/refresh":
        return {
            "count": d.refresh("clash of clans builder base BH10 attack strategy", 0)[
                0
            ],
            "queue": d.queue(),
        }
    if path == "/preview":
        import vision

        im, t = vision.preview(b["id"], float(b["time"]))
        return {
            "time": t,
            "image": "data:image/jpeg;base64,"
            + base64.b64encode(vision.cv.imencode(".jpg", im)[1]).decode(),
        }
    with closing(db()) as c:
        if path == "/init":
            return {
                "kinds": m.KINDS,
                "edges": m.EDGES,
                "units": m.UNITS,
                "demos": m.DEMOS,
                "queue": d.queue(),
                "count": c.execute("select count(*) from attacks").fetchone()[0],
                "patches": c.execute("select count(*) from patches").fetchone()[0],
            }
        if path == "/rank":
            return {"plans": m.rank(b["points"], b["n"], b["allowed"], history(c))}
        if path == "/record":
            return {"id": save(c, b)}
        if path == "/undo":
            with c:
                c.execute("delete from attacks where id=?", (b["id"],))
            return {}
        if path in ["/teach", "/detect"]:
            import vision

            img = frame(b)
            if path == "/teach":
                m.validate(b["points"])
                samples = list(vision.patches(img, b["points"]))
                if not samples:
                    raise ValueError(
                        "Center the marks on distinct buildings, away from the image edges."
                    )
                with c:
                    c.executemany(
                        "insert or ignore into patches values(?,?)",
                        samples,
                    )
                    c.execute(
                        "delete from patches where rowid not in (select rowid from patches order by rowid desc limit 80)"
                    )
                return {
                    "patches": c.execute("select count(*) from patches").fetchone()[0]
                }
            return {"points": vision.locate(img, c.execute("select * from patches"))}
    raise ValueError("Unknown route")


class Server(BaseHTTPRequestHandler):
    def send(self, code, data, content="application/json"):
        if type(data) is not bytes:
            data = json.dumps(data, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", content)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; img-src 'self' data: blob:; media-src blob:",
        )
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        paths = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/style.css": ("style.css", "text/css"),
            "/ui.js": ("ui.js", "text/javascript"),
        }
        if self.headers.get("Host") != URL[7:] or self.path not in paths:
            return self.send(404, {})
        name, mime = paths[self.path]
        self.send(200, (ROOT / name).read_bytes(), mime)

    def do_POST(self):
        if (
            self.headers.get("Host") != URL[7:]
            or self.headers.get("Origin") != URL
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send(403, {})
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 3000000:
                raise ValueError("Frame too large.")
            result = dispatch(self.path, json.loads(self.rfile.read(size)))
        except ImportError:
            return self.send(
                400, {"error": "Install requirements.txt for vision features."}
            )
        except Exception as err:
            return self.send(400, {"error": str(err)[:160]})
        self.send(200, result)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8741), Server)
    print(URL, flush=True)
    if "--no-browser" not in sys.argv:
        threading.Timer(0.3, webbrowser.open, args=[URL]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
