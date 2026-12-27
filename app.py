"""College AI Call Desk: demo backend with SIMULATED calls. Run: python3 app.py"""
import json, os, re, sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer

db = sqlite3.connect("calls.db")
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY, name TEXT, parent TEXT, phone TEXT,
  dept TEXT, attendance INTEGER, consent INTEGER, opted_out INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, dept TEXT, below INTEGER, started INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY, task_id INTEGER, student_id INTEGER,
  state TEXT, transcript TEXT);
CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, call_id INTEGER, note TEXT, done INTEGER DEFAULT 0);
""")

def rows(sql, *a): return [dict(r) for r in db.execute(sql, a)]
def one(table, i):
    r = rows(f"SELECT * FROM {table} WHERE id=?", i)
    if not r: raise LookupError(f"{table} {i} not found")
    return r[0]

def add_student(b):
    cur = db.execute("INSERT INTO students(name,parent,phone,dept,attendance,consent) VALUES(?,?,?,?,?,?)",
        (b["name"], b["parent"], b["phone"], b["dept"], int(b["attendance"]), int(b.get("consent") is True)))
    return {"id": cur.lastrowid}

def add_task(b):
    cur = db.execute("INSERT INTO tasks(dept,below) VALUES(?,?)", (b["dept"], int(b.get("below", 75))))
    return {"id": cur.lastrowid}

def start_task(tid):
    t = one("tasks", tid)
    if t["started"]: raise ValueError("task already started")
    made = []
    for s in rows("SELECT * FROM students WHERE dept=? AND attendance<? AND consent=1 AND opted_out=0",
                  t["dept"], t["below"]):
        # A real system dials s["phone"] here through a telephony provider.
        hello = f"Hello, I am an AI assistant calling from the college. Am I speaking with {s['parent']}?"
        cur = db.execute("INSERT INTO calls(task_id,student_id,state,transcript) VALUES(?,?,?,?)",
                         (tid, s["id"], "verify", json.dumps([["ai", hello]])))
        made.append({"call_id": cur.lastrowid, "ai": hello})
    db.execute("UPDATE tasks SET started=1 WHERE id=?", (tid,))
    return made

def reply(cid, b):
    c = one("calls", cid)
    if c["state"] == "ended": raise ValueError("call has ended")
    s = one("students", c["student_id"])
    text = str(b["text"])
    words = set(re.findall(r"[a-z]+", text.lower()))
    state = c["state"]
    def escalate(note):
        db.execute("INSERT INTO requests(call_id,note) VALUES(?,?)", (cid, note))
    # Simple keyword rules. Replace this block with your AI model later.
    if "stop" in words:
        db.execute("UPDATE students SET opted_out=1 WHERE id=?", (s["id"],))
        say, state = "We will not send you automated calls again. Goodbye.", "ended"
    elif state == "verify":
        if words & {"yes", "speaking"} and not words & {"no", "not", "wrong"}:
            say = f"{s['name']}'s attendance is {s['attendance']} percent. Is there a reason you want us to note?"
            state = "talk"
        else:
            say, state = "Sorry to disturb you. Goodbye.", "ended"
    elif words & {"person", "staff", "human", "wrong", "sick", "certificate"}:
        escalate(text)
        say, state = "Thank you. A staff member will call you back.", "ended"
    elif words & {"ok", "okay", "no", "thanks"}:
        say, state = "Thank you. Goodbye.", "ended"
    else:
        escalate(text)
        say, state = "I am not sure about that, so I will ask a staff member to call you.", "ended"
    log = json.loads(c["transcript"]) + [["parent", text], ["ai", say]]
    db.execute("UPDATE calls SET state=?, transcript=? WHERE id=?", (state, json.dumps(log), cid))
    return {"ai": say, "state": state}

def dashboard(_=None):
    count = lambda q: db.execute(q).fetchone()[0]
    return {"calls": count("SELECT COUNT(*) FROM calls"),
            "ended": count("SELECT COUNT(*) FROM calls WHERE state='ended'"),
            "need_staff": count("SELECT COUNT(*) FROM requests WHERE done=0")}

def resolve(rid, b):
    one("requests", rid)
    db.execute("UPDATE requests SET done=1 WHERE id=?", (rid,))
    return {"done": True}

def call_detail(cid):
    c = one("calls", cid)
    c["transcript"] = json.loads(c["transcript"])
    return c

ROUTES = [
    ("GET", r"/dashboard", dashboard),
    ("GET", r"/students", lambda: rows("SELECT * FROM students")),
    ("POST", r"/students", add_student),
    ("GET", r"/tasks", lambda: rows("SELECT * FROM tasks ORDER BY id DESC")),
    ("POST", r"/tasks", add_task),
    ("POST", r"/tasks/(\d+)/start", lambda i, b: start_task(i)),
    ("GET", r"/calls", lambda: rows("SELECT id,task_id,student_id,state FROM calls")),
    ("GET", r"/calls/(\d+)", call_detail),
    ("POST", r"/calls/(\d+)/reply", reply),
    ("GET", r"/requests", lambda: rows("SELECT * FROM requests WHERE done=0")),
    ("POST", r"/requests/(\d+)/resolve", resolve),
]

class Handler(BaseHTTPRequestHandler):
    def send(self, code, data):
        out = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def send_dashboard_page(self, include_body=True):
        with open(os.path.join(os.path.dirname(__file__), "dashboard.html"), "rb") as page:
            out = page.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        if include_body:
            self.wfile.write(out)

    def handle_any(self, method):
        for m, pattern, fn in ROUTES:
            found = re.fullmatch(pattern, self.path)
            if m != method or not found: continue
            try:
                args = [int(x) for x in found.groups()]
                if method == "POST":
                    if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                        return self.send(415, {"error": "send application/json"})
                    size = int(self.headers.get("Content-Length", 0))
                    args.append(json.loads(self.rfile.read(size) or b"{}"))
                with db:
                    result = fn(*args) if not (method == "GET" and fn is dashboard) else dashboard()
                return self.send(200, result)
            except LookupError as e:
                return self.send(404 if "not found" in str(e) else 400, {"error": str(e)})
            except (ValueError, TypeError) as e:
                return self.send(400, {"error": str(e)})
        self.send(404, {"error": "no such route"})

    def do_GET(self):
        if self.path in ("/", "/dashboard.html"):
            return self.send_dashboard_page()
        self.handle_any("GET")

    def do_HEAD(self):
        if self.path in ("/", "/dashboard.html"):
            return self.send_dashboard_page(include_body=False)
        self.send_error(404)

    def do_POST(self): self.handle_any("POST")

if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    print(f"Running on http://{host}:{port}")
    HTTPServer((host, port), Handler).serve_forever()
