#!/usr/bin/env python3
"""awaydraw.py: pictures of the one art queue drawn on a second machine.

The daemon (artpiped.py --away HOST, on Archmagi) keeps the queue, the prompt, the gates and the registry. This service on
the other machine (rm-art-away.service on Guardian) only makes the picture call, the same imagecall.call, and sends the
picture back. The two talk through `ssh -W` to a port on the loopback address: one connection is one drawing, a line of JSON
each way. A connection that ends early ends its drawing. Page: design/specs/2026-11-24-art-daemon-over-the-one-door/boundary.md.

    awaydraw.py serve --offers N      the service: it tells the daemon to use N slots; SIGTERM finishes what is being drawn
    awaydraw.py ready HOST            what HOST offers now
    awaydraw.py prune-index HOME      the service runs it each hour on its own thread index ($CODEX_SQLITE_HOME), never on HOME's
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import json
import os
import shutil
import signal
import socketserver
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import imagecall  # noqa: E402
import image_skills  # noqa: E402

PORT = 47631
MAX_OFFER = 32          # the daemon's thread pool has room for this many; the service refuses to offer more
KEEP_S = 6 * 3600        # danger: 250 pictures an hour of 1.5 MB fill the fast disk, where every test of Guardian runs, in 5 days
VACUUM_PAGES = 10000     # 40 MB of 4 KB pages in one write, so that a drawing waits for no long one
READY_S = 60            # danger: a hung ssh stops the daemon's claims, which wait on this answer; a measured one takes 0.3 s
ALIVE = ("-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=8")


# ------------------------------------------------------------------------------------------------- the daemon's side

class Lost(Exception):
    """The other machine did not answer, or stopped in the middle."""


def answers(host: str, msg: dict, timeout: float):
    """Each line that the service sends about `msg`, as it comes. Close it to end the connection. Raises Lost."""
    p = subprocess.Popen(["ssh", *ALIVE, "-W", "127.0.0.1:%d" % PORT, host],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    kill = threading.Timer(timeout, p.kill)
    kill.start()
    try:
        p.stdin.write(json.dumps(msg).encode() + b"\n")
        p.stdin.flush()                     # and stays open: its end tells the service that nobody waits any more
        while True:
            yield json.loads(p.stdout.readline())
    except (OSError, ValueError) as exc:
        p.kill()
        raise Lost("%s did not answer: %s %s" % (host, exc, p.stderr.read().decode(errors="replace").strip()[-300:])) from exc
    finally:
        kill.cancel()
        p.kill()
        for pipe in (p.stdin, p.stdout, p.stderr):
            with contextlib.suppress(OSError):          # what was not sent is lost with the line
                pipe.close()
        p.wait()


def ask(host: str, msg: dict, timeout: float) -> tuple[dict | None, str]:
    """-> (the one answer, "") or (None, why)."""
    try:
        with contextlib.closing(answers(host, msg, timeout)) as lines:
            return next(lines), ""
    except Lost as exc:
        return None, str(exc)


def ready(host: str) -> tuple[int, str]:
    """-> (how many slots the machine offers now, why)."""
    r, why = ask(host, {"ask": "ready"}, READY_S)
    return (min(int(r["offers"]), MAX_OFFER), r["why"]) if r else (0, why)


def call(host: str, subcmd: str, prompt: str, out_png: Path, timeout: int, schema_path: Path, last_msg_path: Path,
         reference, reasoning_effort: str, job_name: str | None) -> imagecall.Call:
    """imagecall.call, made on `host`. No answer is `could_not_start`: the job is not at fault."""
    r, why = ask(host, {"ask": "draw", "subcmd": subcmd, "prompt": prompt, "name": out_png.name, "timeout": timeout,
                        "schema": Path(schema_path).read_text(), "effort": reasoning_effort, "job_name": job_name,
                        "image": [Path(reference).name, _b64(Path(reference))] if reference else None},
                 imagecall.worst_case_s(timeout) + READY_S)
    if r is None or "error" in r:
        return imagecall.Call(2, "", why or r["error"], 0.0, False, "AWAY", "could_not_start")
    if r["message"] is not None:
        Path(last_msg_path).write_text(r["message"])
    return _taken(r, out_png)


def call_many(host: str, shots: list, timeout: int, reasoning_effort: str, job_name: str | None, on_result) -> None:
    """imagecall.call_many, made on `host`. A picture without an answer is `could_not_start`: its job is not at fault."""
    left = {s.key: s for s in shots}
    images = list(dict.fromkeys(str(s.image) for s in shots if s.image))
    msg = {"ask": "draw_many", "timeout": timeout, "effort": reasoning_effort, "job_name": job_name,
           "images": [[Path(i).name, _b64(Path(i))] for i in images],
           "shots": [{"key": s.key, "prompt": s.prompt, "image": images.index(str(s.image)) if s.image else None,
                      "transparent": s.transparent, "agent_writes": s.agent_writes} for s in shots]}
    why = "%s ended its answer early" % host
    try:
        with contextlib.closing(answers(host, msg, imagecall.worst_case_s(timeout * len(shots)) + READY_S)) as lines:
            for r in lines:
                if "key" not in r:                      # the end of the request, or what broke there
                    why = r.get("error") or why
                    break
                if r["key"] in left:
                    on_result(r["key"], _taken(r, left.pop(r["key"]).out))
    except Lost as exc:
        why = str(exc)
    for key in left:
        on_result(key, imagecall.Call(2, "", why, 0.0, False, "AWAY", "could_not_start"))


def _told(c: imagecall.Call, png: Path) -> dict:
    return {"code": c.code, "out": c.out, "err": c.err, "elapsed": c.elapsed, "timed_out": c.timed_out, "outcome": c.outcome,
            "kind": c.kind, "png": _b64(png)}


def _taken(r: dict, out_png: Path) -> imagecall.Call:
    if r["png"]:
        out_png.parent.mkdir(parents=True, exist_ok=True)
        part = out_png.with_name("." + out_png.name + ".part")
        part.write_bytes(base64.b64decode(r["png"]))
        os.replace(part, out_png)
    return imagecall.Call(*(r[k] for k in ("code", "out", "err", "elapsed", "timed_out", "outcome", "kind")))


def _b64(p: Path) -> str | None:
    return base64.b64encode(p.read_bytes()).decode() if p.is_file() else None


# ----------------------------------------------------------------------------------------------- the other machine's side

def prune(folder: Path, older_than: float) -> None:
    """Remove the files under `folder` that were last written before `older_than`, and the folders that this leaves empty.
    The first level stays: the unit mounts it into ~/.codex."""
    for at, _dirs, files in os.walk(folder, topdown=False):
        for f in (Path(at) / n for n in files):
            with contextlib.suppress(OSError):
                if f.lstat().st_mtime < older_than:
                    f.unlink()
        if len(Path(at).relative_to(folder).parts) > 1:
            with contextlib.suppress(OSError):          # not empty
                if Path(at).stat().st_mtime < older_than or files:
                    os.rmdir(at)


def give_back(db: sqlite3.Connection) -> None:
    """Return the free pages of an incremental-vacuum index to the disk; Codex never does. Danger: 3.9 GB of the 4.0 GB of
    Guardian's thread history were free pages (2027-01-01), on the disk where every test runs. A few pages in each write."""
    if db.execute("pragma auto_vacuum").fetchone()[0] != 2:
        return
    for _ in range(0, db.execute("pragma freelist_count").fetchone()[0], VACUUM_PAGES):
        db.executescript("pragma incremental_vacuum(%d);" % VACUUM_PAGES)


def prune_index(folder: Path, older_than: float, home: Path) -> int:
    """Delete the rows of the sessions begun before `older_than` from the thread index in `folder`, one session at a time, so
    that a drawing waits for no long write. Their files are gone (`prune`). `home` is the sign-in folder: its index is the
    user's and stays whole. A thread id is a UUID of version 7: it begins with the milliseconds of its start. -> rows deleted"""
    if folder.resolve() == home.resolve():
        return 0
    ms = "%012x" % int(older_than * 1000)
    gone = 0
    for f in sorted([*folder.glob("state_*.sqlite"), *folder.glob("thread_history_*.sqlite")]):
        with contextlib.closing(sqlite3.connect(f, timeout=60, isolation_level=None)) as db:
            db.execute("pragma foreign_keys=on")
            tables = [t for (t,) in db.execute("select name from sqlite_master where type='table'")]
            for t in tables:
                col = "id" if t == "threads" else "thread_id"
                if col not in [r[1] for r in db.execute('pragma table_info("%s")' % t)]:
                    continue
                for (i,) in db.execute('select distinct %s from "%s" where %s < ? and %s glob ?' % (col, t, col, col),
                                       (ms[:8] + "-" + ms[8:], "????????-????-7*")).fetchall():
                    gone += db.execute('delete from "%s" where %s = ?' % (t, col), (i,)).rowcount
            give_back(db)
    return gone


class Service(socketserver.ForkingTCPServer):
    allow_reuse_address = True
    block_on_close = True       # a stop waits for the pictures being drawn
    max_children = 4 * MAX_OFFER
    request_queue_size = MAX_OFFER
    pruned = float("-inf")
    pruning = None              # the last run of prune-index; the next one reaps it

    def service_actions(self):
        super().service_actions()
        if self.args.codex_files and time.monotonic() - self.pruned > KEEP_S / 6:
            self.pruned = time.monotonic()
            prune(self.args.codex_files, time.time() - KEEP_S)
            if os.environ.get("CODEX_SQLITE_HOME"):     # beside the service: 4 GB of old rows took 52 s (2026-12-27)
                self.pruning = subprocess.Popen([sys.executable, __file__, "prune-index", str(imagecall.home(self.args.codex_home))])


class Handler(socketserver.StreamRequestHandler):
    """One connection, in a process of its own."""

    def handle(self):
        a = self.server.args
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        self.server.socket.close()          # else the port stays open here after the service stopped listening
        msg = json.loads(self.rfile.readline() or b"{}")
        if msg.get("ask") == "ready":
            ok, why = imagecall.ready(a.codex_home)
            return self.answer({"offers": a.offers if ok else 0, "why": why})
        if msg.get("ask") not in ("draw", "draw_many"):
            return None
        tmp = Path(tempfile.mkdtemp(prefix="draw_", dir=a.work_dir))
        pid = os.fork()
        if pid == 0:
            try:
                os.setpgid(0, 0)
                try:
                    if msg["ask"] == "draw_many":
                        r = draw_many(msg, tmp, a.worker_script, a.codex_home, self.answer)
                    else:
                        r = draw(msg, tmp, a.worker_script, a.codex_home)
                except Exception:  # noqa: BLE001 - whatever broke here is this machine's fault, never the job's
                    r = {"error": traceback.format_exc()[-1500:]}
                shutil.rmtree(tmp, ignore_errors=True)
                print("%s %s" % (msg.get("name") or "a request of %d" % len(msg["shots"]),
                                 r.get("outcome") or r.get("error") or r.get("code") or "ended"), flush=True)
                with contextlib.suppress(OSError):
                    self.answer(r)
            finally:
                os._exit(0)
        with contextlib.suppress(OSError):
            os.setpgid(pid, pid)
        lock, reaped = threading.Lock(), [False]
        threading.Thread(target=self.end_with_the_caller, args=(pid, lock, reaped), daemon=True).start()
        try:
            os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT)
        finally:
            with lock:
                reaped[0] = True
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(pid, signal.SIGKILL)
            with contextlib.suppress(ChildProcessError):
                os.waitpid(pid, 0)
            for _ in range(50):             # danger: a SIGKILLed grandchild mid-syscall can still create one entry
                shutil.rmtree(tmp, ignore_errors=True)
                if not tmp.exists():
                    break
                time.sleep(0.02)

    def answer(self, r):
        self.wfile.write(json.dumps(r).encode() + b"\n")

    def end_with_the_caller(self, pid, lock, reaped):
        """The caller sends nothing after its request, so the end of its line means that nobody waits for the picture. The
        image command dies with this group, and Codex dies with the image command (gpt_door._tied)."""
        try:
            self.connection.recv(1)
        except OSError:
            pass
        with lock:
            if not reaped[0]:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(pid, signal.SIGKILL)


def draw(msg: dict, tmp: Path, worker_script: Path, codex_home) -> dict:
    out, last, schema, ref = tmp / Path(msg["name"]).name, tmp / "last_message.json", tmp / "schema.json", None
    schema.write_text(msg["schema"])
    if msg["image"]:
        name, data = msg["image"]
        ref = tmp / "in" / Path(name).name
        ref.parent.mkdir()
        if data is not None:                # a reference that is not there is BAD_INPUT, the door's own word
            ref.write_bytes(base64.b64decode(data))
    os.environ["GPT_DOOR_SCRATCH"] = str(tmp / "door")
    c = imagecall.call(worker_script, msg["subcmd"], msg["prompt"], out, msg["timeout"], schema, last, ref, None,
                       msg["effort"], False, codex_home, job_name=msg["job_name"])
    return {**_told(c, out), "message": last.read_text() if last.is_file() else None}


def draw_many(msg: dict, tmp: Path, worker_script: Path, codex_home, answer) -> dict:
    """Each picture goes back in a line of its own as soon as it is there. -> the line that ends the answer."""
    images = []
    for i, (name, data) in enumerate(msg["images"]):
        images.append(tmp / "in" / str(i) / Path(name).name)
        images[-1].parent.mkdir(parents=True)
        if data is not None:                # a picture that is not there is BAD_INPUT, the door's own word
            images[-1].write_bytes(base64.b64decode(data))
    shots = {s["key"]: imagecall.Shot(s["key"], s["prompt"], tmp / "out" / ("%d.png" % n), None if s["image"] is None else
                                      images[s["image"]], s["transparent"], s["agent_writes"]) for n, s in enumerate(msg["shots"])}
    os.environ["GPT_DOOR_SCRATCH"] = str(tmp / "door")

    def settled(key, c):
        print("%s %s" % (key, c.outcome or c.code), flush=True)
        answer({"key": key, **_told(c, shots[key].out)})
        shots[key].out.unlink(missing_ok=True)
    imagecall.call_many(worker_script, list(shots.values()), msg["timeout"], msg["effort"], codex_home, msg["job_name"], settled)
    return {"end": True}


def seed_index(home: Path) -> None:
    """Codex keeps its thread index in $CODEX_SQLITE_HOME. Where there is none it reads every old session first, which takes
    longer than a picture's deadline: the first drawings would fail. So a missing index is a copy of the one in `home`."""
    to = os.environ.get("CODEX_SQLITE_HOME")
    for old in sorted(home.glob("state_*.sqlite")) if to else ():
        new = Path(to) / old.name
        if not new.exists():
            new.parent.mkdir(parents=True, exist_ok=True)
            part = new.with_name("part_" + new.name)
            part.unlink(missing_ok=True)
            with contextlib.closing(sqlite3.connect("file:%s?mode=ro" % old, uri=True)) as src, \
                    contextlib.closing(sqlite3.connect(part)) as dst:
                src.backup(dst)
            part.rename(new)


def serve(a) -> int:
    if not 1 <= a.offers <= MAX_OFFER:
        raise SystemExit("--offers %d is not 1 to %d" % (a.offers, MAX_OFFER))
    shutil.rmtree(a.work_dir, ignore_errors=True)       # what a killed service left; nothing here outlives a drawing
    a.work_dir.mkdir(parents=True)
    seed_index(imagecall.home(a.codex_home))
    with Service(("127.0.0.1", a.port), Handler) as s:
        s.args = a
        signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=s.shutdown).start())
        print("awaydraw: offers %d on port %d, work in %s" % (a.offers, a.port, a.work_dir), flush=True)
        s.serve_forever()
        print("awaydraw: stopped listening; the pictures being drawn are finished first", flush=True)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--offers", type=int, required=True)
    s.add_argument("--work-dir", type=Path, required=True)
    s.add_argument("--codex-files", type=Path, default=None,
                   help="the folder of Codex's sessions and pictures of this service: files older than KEEP_S go")
    s.add_argument("--port", type=int, default=PORT)
    s.add_argument("--worker-script", type=Path, default=image_skills.CODEX_IMAGE)
    s.add_argument("--codex-home", type=Path, default=None, help="tests only")
    x = sub.add_parser("prune-index")
    x.add_argument("home", type=Path)
    r = sub.add_parser("ready")
    r.add_argument("host")
    a = ap.parse_args(argv)
    if a.cmd == "serve":
        return serve(a)
    if a.cmd == "prune-index":
        print("awaydraw: %d old rows left the thread index" % prune_index(
            Path(os.environ["CODEX_SQLITE_HOME"]), time.time() - KEEP_S, a.home), flush=True)
        return 0
    n, why = ready(a.host)
    print("%s offers %d: %s" % (a.host, n, why))
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main())
