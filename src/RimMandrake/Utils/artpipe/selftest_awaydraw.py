#!/usr/bin/env python3
"""Tests for the second machine's part of design/specs/2026-11-24-art-daemon-over-the-one-door/boundary.md: a real daemon and
a real awaydraw service on this machine, a fake worker that draws, and a fake `ssh` that only joins the two. No network, no
Codex.

    python3 src/RimMandrake/Utils/artpipe/selftest_awaydraw.py [t_name ...]     exit 0 all pass, 1 a failure
"""
from __future__ import annotations

import base64
import contextlib
import json
import os
import re
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("ARTPIPE_STATE_DIR", tempfile.mkdtemp(prefix="awaydraw_state_"))
import awaydraw  # noqa: E402
import selftest_artpipe as SA  # noqa: E402

FAKE_SSH = """#!%s
import os, socket, sys, threading
assert "-W" in sys.argv and sys.argv[-1] == "guardian", sys.argv
try:
    s = socket.create_connection(("127.0.0.1", int(os.environ["FAKE_SSH_PORT"])))
except OSError as e:
    sys.exit("channel 0: open failed: connect failed: %%s" %% e)
def out():
    while (b := s.recv(65536)):
        sys.stdout.buffer.write(b); sys.stdout.buffer.flush()
    os._exit(0)
threading.Thread(target=out, daemon=True).start()
while (b := os.read(0, 65536)):
    s.sendall(b)
s.shutdown(socket.SHUT_WR)
""" % sys.executable
WORKER = """import json, os, runpy, sys
a = sys.argv
row = {"id": os.path.basename(a[a.index("--out") + 1])[:-4], "home": a[a.index("--codex-home") + 1], "pid": os.getpid(),
       "image": a[a.index("--image") + 1] if "--image" in a else None}
if row["image"]:
    row["image_hex"] = open(row["image"], "rb").read().hex()
with open(os.environ["CALLS"], "a") as f:
    f.write(json.dumps(row) + "\\n")
sys.path.insert(0, %r)
sys.argv[0] = %r
runpy.run_path(sys.argv[0], run_name="__main__")
""" % (str(HERE), str(SA.MOCK_WORKER))
# The service with a clock for its housekeeping that runs an hour each second; the age of a file is still the real one.
FAST_HOURS = """import sys, time, types
sys.path.insert(0, sys.argv.pop(1))
import awaydraw
awaydraw.time = types.SimpleNamespace(time=time.time, sleep=time.sleep, monotonic=lambda: time.monotonic() * 3600)
sys.exit(awaydraw.main())
"""


class Scene(SA.Queue):
    """A queue here, and an away service with a sign-in folder of its own."""

    def __init__(self, tmp: Path, control: dict):
        super().__init__(tmp)
        self.calls = tmp / "calls.jsonl"
        self.calls.touch()
        self.worker = tmp / "worker.py"
        self.worker.write_text(WORKER)
        (tmp / "bin").mkdir()
        ssh = tmp / "bin" / "ssh"
        ssh.write_text(FAKE_SSH)
        ssh.chmod(0o755)
        self.away_home = tmp / "_away_home"
        self.away_home.mkdir()
        (self.away_home / "auth.json").write_text((self.codex_home / "auth.json").read_text())
        (tmp / "control.json").write_text(json.dumps(control))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.env = dict(os.environ, PATH="%s:%s" % (tmp / "bin", os.environ["PATH"]), FAKE_SSH_PORT=str(self.port),
                        CALLS=str(self.calls), ARTPIPE_MOCK_CONTROL=str(tmp / "control.json"),
                        ARTPIPE_LEGIBILITY_THRESHOLDS="", ARTPIPE_HOUSEKEEPING_S="0.3", ARTPIPE_PREFLIGHT_RECHECK_S="1")
        self.service = None
        self.program = [str(HERE / "awaydraw.py")]

    def serve(self, offers: int, *extra):
        self.service = subprocess.Popen(
            [sys.executable, *self.program, "serve", "--offers", str(offers), "--port", str(self.port),
             "--work-dir", str(self.root / "away_work"), "--worker-script", str(self.worker), "--codex-home",
             str(self.away_home), *extra], env=self.env, stdout=subprocess.DEVNULL, stderr=open(self.root / "serve.log", "a"))
        wait(lambda: self.ask({"ask": "ready"}), "the service never answered: " + (self.root / "serve.log").read_text())
        return self.service

    def daemon(self, *extra):
        argv = self.daemon_args("-N", "1", "--away", "guardian", *extra)
        argv[argv.index("--worker-script") + 1] = str(self.worker)
        return subprocess.Popen(argv, env=self.env, stdout=open(self.root / "daemon.log", "a"), stderr=subprocess.STDOUT)

    def connect(self):
        s = socket.create_connection(("127.0.0.1", self.port), timeout=30)
        return s, s.makefile("rwb")

    def ask(self, msg):
        try:
            s, f = self.connect()
        except OSError:
            return None
        with s, f:
            f.write(json.dumps(msg).encode() + b"\n")
            f.flush()
            return json.loads(f.readline() or "null")

    def rows(self):
        return [json.loads(x) for x in self.calls.read_text().splitlines()]

    def drawn_away(self):
        return [r["id"] for r in self.rows() if r["home"] == str(self.away_home)]

    def names(self, where):
        return sorted(p.stem for p in where.glob("*.json") if not p.name.endswith(".manifest.json"))

    def close(self):
        if self.service and self.service.poll() is None:
            self.service.kill()
        self.service and self.service.wait()


@contextlib.contextmanager
def scene(control=None):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        q = Scene(Path(td), control or {})
        try:
            yield q
        finally:
            q.close()


def wait(fn, why, limit=40):
    end = time.time() + limit
    while time.time() < end:
        if (got := fn()):
            return got
        time.sleep(0.05)
    raise AssertionError(why)


def eq(a, b, why=""):
    if a != b:
        raise AssertionError("%s: %r != %r" % (why, a, b))


def draw_request(job, **over):
    return {"ask": "draw", "subcmd": "generate", "prompt": "p", "name": job + ".png", "timeout": 60, "schema": "{}",
            "effort": "low", "job_name": job, "image": None, **over}


def alive(pid):
    try:
        return open("/proc/%d/stat" % pid).read().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False


def t_a_picture_drawn_away_arrives_like_one_drawn_here():
    ids = ["j%d" % i for i in range(6)]
    with scene({i: {"behavior": "ok", "sleep_s": 0.6} for i in ids}) as q:
        for i in ids:
            SA.make_job(q.pending, i, q.reference)
        q.serve(2)
        d = q.daemon("--once")
        eq(d.wait(300), 0, (q.root / "daemon.log").read_text()[-1500:])
        eq(sorted(r["id"] for r in q.rows()), ids, "each job is drawn once")
        away = q.drawn_away()
        assert 2 <= len(away) < 6, "both machines draw at the same time: %s" % away
        eq((q.names(q.done), q.names(q.failed), q.names(q.pending), q.names(q.active)), (ids, [], [], []))
        log = {r["id"]: r for r in map(json.loads, q.throughput_log.read_text().splitlines())}
        for i in ids:
            m = json.loads((q.done / (i + ".manifest.json")).read_text())
            eq((m["status"], m["drawn_on"], log[i]["drawn_on"]), ("ok", "guardian" if i in away else None) +
               ("guardian" if i in away else None,), i)
            assert (q.artsrc / i / (i + ".png")).read_bytes()[:4] == b"\x89PNG"
        for r in q.rows():
            eq(bytes.fromhex(r["image_hex"]), q.reference.read_bytes(), "the reference travels whole")
        eq(list((q.root / "away_work").iterdir()), [], "nothing stays on the other machine")


def t_a_dropped_drawing_goes_back_to_pending():
    with scene({"a": {"behavior": "ok", "sleep_s": 2}, "b": {"behavior": "ok", "sleep_s": 2}}) as q:
        SA.make_job(q.pending, "a", q.reference, priority=1)
        SA.make_job(q.pending, "b", q.reference, priority=2)
        q.serve(1)
        d = q.daemon("--once")
        lost = wait(q.drawn_away, "nothing was drawn away")
        q.service.kill()            # as systemd ends the unit: the drawing's own process group goes too
        os.killpg(os.getpgid([r["pid"] for r in q.rows() if r["id"] == lost[0]][0]), signal.SIGKILL)
        eq(d.wait(300), 0, (q.root / "daemon.log").read_text()[-1500:])
        eq((q.names(q.done), q.names(q.failed)), (["a", "b"], []))
        manifest = json.loads((q.done / (lost[0] + ".manifest.json")).read_text())
        eq(manifest["drawn_on"], None, "drawn here after the drop")
        eq(manifest["daemon_attempts"], 1, "only the successful local drawing spends an attempt")


def t_a_machine_that_does_not_answer_holds_nothing():
    with scene() as q:
        SA.make_job(q.pending, "a", q.reference)
        d = q.daemon("--once")
        eq(d.wait(300), 0, (q.root / "daemon.log").read_text()[-1500:])
        eq(([r["home"] for r in q.rows()], q.names(q.done)), ([str(q.codex_home)], ["a"]))


def t_a_dead_login_away_stops_only_that_machine():
    with scene({"a": {"behavior": "ok", "sleep_s": 1}}) as q:
        SA.make_job(q.pending, "a", q.reference, priority=1)
        SA.make_job(q.pending, "b", q.reference, priority=2)
        q.worker.write_text(WORKER.replace("runpy.run_path", "if '_away_home' in row['home']:\n"
                            "    sys.exit('[image] VERDICT=AUTH KIND=failed exit=1')\nrunpy.run_path"))
        q.serve(1)
        q.env["ARTPIPE_PREFLIGHT_RECHECK_S"] = "600"
        d = q.daemon("--once")
        eq(d.wait(300), 0, (q.root / "daemon.log").read_text()[-1500:])
        eq((q.names(q.done), q.names(q.failed), q.drawn_away()), (["a", "b"], [], ["b"]))
        assert "codex channel disabled" not in (q.root / "daemon.log").read_text()


def t_a_changed_offer_is_taken_without_a_restart():
    ids = ["j%d" % i for i in range(5)]
    with scene({i: {"behavior": "ok", "sleep_s": 3} for i in ids}) as q:
        d = q.daemon()
        try:
            time.sleep(1.5)
            q.serve(3)
            wait(lambda: "guardian offers 3" in (q.root / "daemon.log").read_text(), "the offer was not seen")
            for i in ids:
                SA.make_job(q.pending, i, q.reference)
            wait(lambda: len(q.drawn_away()) >= 3, "three are drawn away")
            eq((len(q.rows()), len(q.names(q.active))), (4, 4), "one here and three there, no more")
        finally:
            d.send_signal(signal.SIGINT)
            d.wait(300)        # hang guard; a new daemon reads the whole art ledger at its first picture: 30 s measured


def t_no_signin_offers_nothing():
    with scene() as q:
        q.serve(4)
        eq(q.ask({"ask": "ready"})["offers"], 4)
        (q.away_home / "auth.json").unlink()
        r = q.ask({"ask": "ready"})
        eq(r["offers"], 0)
        assert "NO_SIGNIN" in r["why"] or "sign" in r["why"].lower(), r


def t_a_lost_caller_ends_its_drawing():
    with scene({"a": {"behavior": "ok", "sleep_s": 60}}) as q:
        q.serve(1)
        s, f = q.connect()
        f.write(json.dumps(draw_request("a")).encode() + b"\n")
        f.flush()
        pid = wait(q.rows, "the drawing never started")[0]["pid"]
        f.close()
        s.close()
        wait(lambda: not alive(pid), "the drawing went on for nobody", 10)
        wait(lambda: not list((q.root / "away_work").iterdir()), "its folder stayed", 10)
        eq(q.ask({"ask": "ready"})["offers"], 1, "the service goes on")
    # A worker actively writing into its scratch folder must be killed before the folder is removed, else rmtree
    # races with live writes (ENOTEMPTY) and leaves draw_* behind after SIGKILL.
    with scene() as q:
        q.worker.write_text(
            "import json, os, subprocess, sys\n"
            "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'])\n"
            "door = os.environ['GPT_DOOR_SCRATCH']\n"
            "os.makedirs(door, exist_ok=True)\n"
            "for i in range(400):\n"
            "    open(os.path.join(door, 'f%d' % i), 'wb').close()\n"
            "with open(os.environ['CALLS'], 'a') as f:\n"
            "    f.write(json.dumps({'pid': os.getpid(), 'child': child.pid}) + '\\n')\n"
            "i = 0\n"
            "while True:\n"
            "    os.makedirs(door, exist_ok=True)\n"
            "    try:\n"
            "        open(os.path.join(door, 'live_%d' % (i % 64)), 'wb').close()\n"
            "    except OSError:\n"
            "        pass\n"
            "    i += 1\n"
        )
        q.serve(1)
        s, f = q.connect()
        f.write(json.dumps(draw_request("busy")).encode() + b"\n")
        f.flush()
        row = wait(q.rows, "the busy drawing never started")[0]
        f.close()
        s.close()
        try:
            wait(lambda: not alive(row["pid"]), "the busy drawing went on for nobody", 10)
            wait(lambda: not alive(row["child"]), "what the worker started went on for nobody", 10)
        finally:
            if alive(row["child"]):
                os.kill(row["child"], signal.SIGKILL)
        wait(lambda: not list((q.root / "away_work").iterdir()), "its folder stayed while the worker was writing", 10)


def t_a_stop_finishes_the_running_drawing():
    with scene({"a": {"behavior": "ok", "sleep_s": 2}}) as q:
        p = q.serve(1)
        with ThreadPoolExecutor(1) as pool:
            got = pool.submit(q.ask, draw_request("a"))
            wait(q.rows, "the drawing never started")
            p.send_signal(signal.SIGTERM)
            time.sleep(0.7)
            eq(q.ask({"ask": "ready"}), None, "a stopping service takes nothing new")
            r = got.result(30)
        eq((r["code"], base64.b64decode(r["png"])[:4]), (0, b"\x89PNG"))
        eq(p.wait(15), 0)


def t_the_thread_index_is_there_before_a_drawing():
    with scene() as q:
        with contextlib.closing(sqlite3.connect(q.away_home / "state_5.sqlite")) as db:
            db.execute("create table threads (id)")
            db.execute("insert into threads values ('old')")
            db.commit()
        q.env["CODEX_SQLITE_HOME"] = str(q.root / "fast" / "sqlite")

        def rows():
            with contextlib.closing(sqlite3.connect(q.root / "fast/sqlite/state_5.sqlite")) as db:
                return db.execute("select id from threads").fetchall()
        q.serve(1)
        eq(rows(), [("old",)], "the first start copies it")
        with contextlib.closing(sqlite3.connect(q.root / "fast/sqlite/state_5.sqlite")) as db:
            db.execute("insert into threads values ('new')")
            db.commit()
        q.close()
        q.serve(1)
        eq(rows(), [("old",), ("new",)], "a later start leaves it")


def t_old_codex_files_do_not_fill_the_work_disk():
    with scene() as q:
        kept = q.root / "codex"
        old, new, other = kept / "sessions/1/old.jsonl", kept / "generated_images/a/new.png", q.root / "_away_home/old.jsonl"
        for f in (old, new, other):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("x")
        for f in (old, other):
            os.utime(f, (time.time() - awaydraw.KEEP_S - 60,) * 2)
        q.program = ["-c", FAST_HOURS, str(HERE)]
        q.serve(1, "--codex-files", str(kept))
        wait(lambda: not old.exists(), "a file older than KEEP_S stayed")
        eq((new.exists(), old.parent.exists(), (kept / "sessions").is_dir(), other.exists()), (True, False, True, True),
           "a new file, the mounted folders and every other folder stay")
        late = kept / "sessions/late.jsonl"         # grows old while the service runs
        late.write_text("x")
        os.utime(late, (time.time() - awaydraw.KEEP_S - 60,) * 2)
        wait(lambda: not late.exists(), "a file that grew old after the start stayed")


def t_the_index_keeps_no_row_of_a_deleted_session():
    def thread(ago):
        h = "%012x" % int((time.time() - ago) * 1000)
        return "%s-%s-7000-8000-000000000001" % (h[:8], h[8:])
    old, new = thread(awaydraw.KEEP_S + 60), thread(60)

    def fill(folder):
        folder.mkdir(parents=True, exist_ok=True)
        for name, table, col in (("state_5", "threads", "id"), ("thread_history_1", "thread_items", "thread_id")):
            with contextlib.closing(sqlite3.connect(folder / (name + ".sqlite"))) as db:
                db.execute("create table %s (%s text primary key, words text)" % (table, col))
                db.executemany("insert into %s values (?, 'x')" % table, [(old,), (new,), ("no-codex-id",)])
                db.commit()

    def ids(folder):
        with contextlib.closing(sqlite3.connect(folder / "state_5.sqlite", timeout=30)) as a, \
                contextlib.closing(sqlite3.connect(folder / "thread_history_1.sqlite", timeout=30)) as b:
            return ([r[0] for r in a.execute("select id from threads order by 1")],
                    [r[0] for r in b.execute("select thread_id from thread_items order by 1")])
    both, kept = sorted([old, new, "no-codex-id"]), sorted([new, "no-codex-id"])
    with scene() as q:
        fast = q.root / "fast" / "sqlite"
        fill(fast)
        fill(q.away_home)
        q.env["CODEX_SQLITE_HOME"] = str(fast)
        q.program = ["-c", FAST_HOURS, str(HERE)]
        q.serve(1, "--codex-files", str(q.root / "codex"))
        wait(lambda: ids(fast) == (kept, kept), "the index still holds a session older than KEEP_S: %r" % (ids(fast),))
        late = thread(awaydraw.KEEP_S + 120)        # grows old while the service runs
        for name, table in (("state_5", "threads"), ("thread_history_1", "thread_items")):
            with contextlib.closing(sqlite3.connect(fast / (name + ".sqlite"), timeout=30)) as db:
                db.execute("insert into %s values (?, 'x')" % table, (late,))
                db.commit()
        wait(lambda: ids(fast) == (kept, kept), "a session that grew old after the start stayed: %r" % (ids(fast),))
        eq(ids(q.away_home), (both, both), "the sign-in folder's own index stays whole")
        awaydraw.prune_index(q.away_home, time.time() - awaydraw.KEEP_S, q.away_home)
        eq(ids(q.away_home), (both, both), "also when a unit names the sign-in folder as the index")


def t_the_index_gives_the_room_of_old_rows_back_to_the_disk():
    # Codex's index is auto_vacuum=incremental and nothing runs the vacuum: 4.0 GB on Guardian held 3.9 GB of free pages (2027-01-01).
    for mode in ("incremental", "none"):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            index, home = root / "sqlite", root / "home"
            index.mkdir()
            home.mkdir()
            f = index / "thread_history_1.sqlite"
            with contextlib.closing(sqlite3.connect(f, isolation_level=None)) as db:     # stays open: a drawing holds the index
                db.execute("pragma auto_vacuum=%s" % mode)
                db.execute("pragma journal_mode=wal")
                db.execute("create table thread_items (thread_id text, words blob)")
                for _ in range(64):
                    db.execute("insert into thread_items values ('no-codex-id', zeroblob(262144))")
                db.execute("delete from thread_items")                                   # free pages that an earlier prune left
                db.execute("pragma wal_checkpoint(truncate)")
                full = f.stat().st_size
                awaydraw.prune_index(index, time.time() - awaydraw.KEEP_S, home)
                db.execute("pragma wal_checkpoint(passive)")
                eq((db.execute("pragma freelist_count").fetchone()[0], f.stat().st_size < full // 10), (0, True),
                   "auto_vacuum=%s: free pages and a smaller file (%d -> %d bytes)" % (mode, full, f.stat().st_size))


def t_the_unit_draws_on_the_work_disk_and_comes_back():
    unit = (HERE.parent / "systemd/stevedesktop/rm-art-away.service").read_text()
    for want in ("Restart=always", "WantedBy=default.target", "KillMode=mixed", "--work-dir /home/mandrake/rmbig/",
                 "CODEX_SQLITE_HOME=/home/mandrake/rmbig/", "GPT_DOOR_THUMB_DIR=/home/mandrake/rmbig/",
                 "GPT_DOOR_SLOT_DIR=/home/mandrake/rmbig/", "--codex-files /home/mandrake/rmbig/artaway/codex",
                 *("BindPaths=/home/mandrake/rmbig/artaway/codex/%s:/home/mandrake/.codex/%s\n" % (d, d) for d in
                   ("sessions", "generated_images", "tmp", "thread-writer-locks", "shell_snapshots")),
                 "/home/mandrake/rm/dispatch/src/RimMandrake/Utils/artpipe/awaydraw.py serve"):
        assert want in unit, "the unit lacks %r" % want
    offers, slots = (re.search(x + r"(\d+)", unit)[1] for x in ("--offers ", "GPT_DOOR_IMAGE_SLOTS="))
    eq(offers, slots, "the door's slots of this service are its offers")
    # a restart of the service loses no picture: systemd waits out the outer end of the longest request before it kills
    import artpiped, drawtogether, imagecall  # noqa: PLC0415, E401
    longest = imagecall.worst_case_s(max(artpiped.DEFAULT_TIMEOUT_GENERATE_S, artpiped.DEFAULT_TIMEOUT_EDIT_S)
                                     * drawtogether.MAX_TOGETHER)
    stop = re.findall(r"^TimeoutStopSec=(.*)$", unit, re.M)
    m = re.fullmatch(r"(\d+)(s|sec|min|h)?|infinity", stop[-1] if stop else "")
    waits = 0 if not m else float("inf") if not m[1] else int(m[1]) * {"min": 60, "h": 3600}.get(m[2], 1)
    assert waits >= longest, "a stop kills a drawing: TimeoutStopSec=%s, the longest takes %d s" % (stop[-1:], longest)
    drop = (HERE.parent / "systemd/rm-artpiped.service.d/workers8.conf").read_text()
    assert "--away stevedesktop-wsl" in drop, "the daemon's unit names the other machine"


def t_a_claim_does_not_read_the_whole_queue_again():
    import artpiped  # noqa: PLC0415 - only this test needs the daemon's module
    with tempfile.TemporaryDirectory() as tmp:
        d = {n: Path(tmp) / n for n in ("pending", "active", "done", "failed", "art")}
        for p in d.values():
            p.mkdir()

        def put(name, **kw):
            (d["pending"] / (name + ".json")).write_text(json.dumps(dict(
                {"id": name, "priority": 5, "created": "2026-12-25T00:00:00Z"}, **kw)))
        for i in range(60):
            put("j%02d" % i)
        now, reads, real = [0.0], [], artpiped._job_text
        seen = artpiped.QueueReadings(clock=lambda: now[0])

        def claim():
            return artpiped.claim_next(d["pending"], d["active"], channel_blocked=lambda ch: False, done_dir=d["done"],
                                       failed_dir=d["failed"], artsrc_dir=d["art"], readings=seen).stem
        artpiped._job_text = lambda path: (reads.append(path.name), real(path))[1]
        try:
            eq([claim() for _ in range(5)], ["j00", "j01", "j02", "j03", "j04"], "the claim order")
            assert len(reads) <= 60 + 5 * 3, "5 claims from 60 waiting jobs read %d files" % len(reads)
            put("late", priority=0)
            eq(claim(), "late", "a job that arrives is seen at the next claim")
            put("j59", priority=0)
            now[0] = artpiped.QUEUE_READ_FRESH_S + 1
            eq(claim(), "j59", "a changed priority is seen after QUEUE_READ_FRESH_S")
            eq(claim(), "j05", "the order goes on")
            put("j06", derive_from="nobody_drew_this")
            eq(claim(), "j07", "the job is read again before it is taken: a hold set a moment ago holds")
        finally:
            artpiped._job_text = real


def t_a_slow_machine_away_does_not_slow_this_one():
    import artpiped  # noqa: PLC0415 - only these tests need the daemon's module

    def after_eight(place):
        with tempfile.TemporaryDirectory() as tmp:
            q, d = SA.Queue(Path(tmp)), artpiped.Detector()
            for i in range(8):
                SA.make_job(q.pending, "j%d" % i, q.reference, channel="codex")
                row = {"id": "j%d" % i, "channel": "codex", "status": "ok", "worker_status": "ok", "validator": "PASS",
                       "elapsed_s": 307.0, "attempt_elapsed_s": 307.0, "mode": "generate", "meter_before": None,
                       "meter_after": None, "daemon_attempts": 1, "drawn_on": place}
                artpiped.finalize_job(artpiped.claim_next(q.pending, q.active), row, q.done, q.failed, q.active,
                                      q.throughput_log, d, artpiped.GeminiBudget(1.0, q.throughput_log), 16)
            return d.current_n(16)
    eq(after_eight("guardian"), 16, "eight slow pictures of the other machine cut the count of both")
    assert after_eight(None) < 16, "a slowdown here still cuts the count"


def main() -> int:
    tests = [t_a_changed_offer_is_taken_without_a_restart, t_a_claim_does_not_read_the_whole_queue_again,
             t_a_dead_login_away_stops_only_that_machine,
             t_a_dropped_drawing_goes_back_to_pending, t_a_lost_caller_ends_its_drawing,
             t_a_machine_that_does_not_answer_holds_nothing, t_a_picture_drawn_away_arrives_like_one_drawn_here,
             t_a_slow_machine_away_does_not_slow_this_one, t_a_stop_finishes_the_running_drawing, t_no_signin_offers_nothing, t_old_codex_files_do_not_fill_the_work_disk,
             t_the_index_keeps_no_row_of_a_deleted_session,
             t_the_index_gives_the_room_of_old_rows_back_to_the_disk, t_the_thread_index_is_there_before_a_drawing, t_the_unit_draws_on_the_work_disk_and_comes_back]
    tests = [t for t in tests if not sys.argv[1:] or t.__name__ in sys.argv[1:]]

    def one(t):
        try:
            t()
            return "PASS  " + t.__name__, 0
        except Exception as e:  # noqa: BLE001 - a test that raises is a failure with its cause, never a skip
            return "FAIL  %s  -- %s: %s" % (t.__name__, type(e).__name__, str(e)[-900:]), 1
    with ThreadPoolExecutor(3) as pool:
        bad = 0
        for line, n in pool.map(one, tests):
            print(line, flush=True)
            bad += n
    print("%d of %d failed" % (bad, len(tests)) if bad else "ALL PASS (%d tests)" % len(tests))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
