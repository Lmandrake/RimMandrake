"""scene_world.py - everything outside the scene library that a name touches: the driver lock, the bridge, the repo, the disk.

Page: design/specs/2026-11-23-scene-library/boundary.md. The tests put scene_fake.FakeWorld in its place (scene.WORLD)."""
import errno
import glob
import json
import os
import re
import select
import subprocess
import sys
import tempfile
import time

import time_budget  # noqa: E402

from scene_core import CallFailed, Fault, ReplyLost

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
# budget: danger=a bridge call that never answers holds the scene and its game; never reached in the 14 days to 2026-11-24; no
# budget: record of its run
CALL_TIMEOUT_S = 600.0      # a hang guard (boundary.md LIMITS): the older layers use the same


def _unc(p):
    return p.lower().startswith(("\\\\wsl.localhost\\", "\\\\wsl$\\"))


def _wsl(distro, *argv):
    """The command that runs `argv` in the WSL distro with no shell between: without --exec, wsl.exe hands the joined line to
    the login shell (zsh here), which globs a pathspec like `:(top,literal)<path>` and splits a purpose with spaces."""
    return ["wsl.exe", "-d", distro, "--exec"] + list(argv)


def _import(name, *dirs):
    for d in dirs:
        if d not in sys.path:
            sys.path.append(d)
    return __import__(name)


LOCK_CHILD_DROPS = ("RM_GAME_INSTANCE", "RIMFLOW_DRIVER_LOCK")


def lock_child_env(environ, gen_var):
    """The environment of the WSL child that holds a lock for a Windows driver: without this process's generation and the game pins.
    A dropped name leaves WSLENV too: WSL passes a name that WSLENV lists and this process lacks as an EMPTY value, and an empty
    RIMFLOW_DRIVER_LOCK reads as "no lock path" (game_lock.lock_path), so ArchBig's lock could not be taken (2026-11-24)."""
    drop = (gen_var,) + LOCK_CHILD_DROPS
    env = {k: v for k, v in environ.items() if k not in drop}
    if "WSLENV" in env:
        env["WSLENV"] = ":".join(w for w in env["WSLENV"].split(":") if w and w.split("/")[0] not in drop)
    return env


class RealBridge(object):
    """One bridge socket to one named game. A lost reply is told apart from an answered error."""

    def __init__(self, letter):
        gi = _import("game_instance", HERE)
        os.environ.update(gi.env(letter))           # the client's own guards (driver lock, log folder) follow the named game
        if letter == gi.DEFAULT:
            for k in ("RM_GAME_INSTANCE", "RIMFLOW_DRIVER_LOCK", "GABP_SERVER_PORT", "GABP_TOKEN", "RM_GAME_USERDATA", "RM_GAME_LOGDIR"):
                os.environ.pop(k, None)
        self.rb = _import("rimbridge_client", HERE)
        self.letter, self.gi = letter, gi
        self.S = None
        self._open()

    def _endpoint(self):
        """(host, port, token) of the named game as it runs NOW: each launch writes a new token, so a socket reopened after
        the game restarted (a judge loop's fixer redeploys and restarts the game it holds) must read it again
        (selftest_live_evidence_reconnect.py TOKEN)."""
        if self.letter == self.gi.DEFAULT:
            return self.rb.resolve_endpoint()
        return ("127.0.0.1", self.gi.port(self.letter), self.gi.read_token(self.letter))

    def _open(self):
        if getattr(self, "letter", None) is not None:      # a bridge made with a fixed endpoint (a test's stub) keeps it
            self.where = self._endpoint()
        host, port, token = self.where
        if not token:
            raise Fault("NO_GAME", detail="no bridge token for that game: it is not up")
        self.S = self.rb.RimBridge(host=host, port=port, token=token, timeout=CALL_TIMEOUT_S, client_name="scene.py")
        self.S.static_reads = True
        try:
            self.S.connect()
        except self.rb.RimBridgeError as e:
            raise Fault("NO_GAME", detail="the bridge did not answer (python.exe, not WSL python, reaches it): %s" % e)

    def tools(self):
        try:
            return self.S.list_tools()
        except self.rb.RimBridgeError as e:
            raise CallFailed("tools/list: %s" % e)

    def call(self, tool, args):
        if self.S is None or self.S.sock is None:
            self._open()
        try:
            out = self.S.call(tool, args, check=True)
        except (self.rb.DriverHeldError, self.rb.DeadlineError, self.rb.UnknownParameterError, self.rb.RetiredToolError,
                self.rb.IndeterminateError) as e:
            raise CallFailed("%s: %s" % (type(e).__name__, e))     # refused before it was sent
        except self.rb.RimBridgeError as e:
            if " failed: " in str(e):
                raise CallFailed(str(e))
            self.close()                                           # a timed-out connection is never used again
            cid = getattr(e, "indeterminate_cid", None)
            reconcile = (lambda note: self.rb.reconcile_resolve(cid, "applied", note)) if cid else None
            raise ReplyLost("%s: %s" % (tool, e), reconcile=reconcile)
        d = self.rb._reply_dict(out)[0]
        if not isinstance(d, dict):
            raise CallFailed("%s: the reply is not an object: %r" % (tool, str(d)))
        return d

    def close(self):
        if self.S is not None:
            self.S.close()
            self.S = None


# The relay: WSL2 in NAT mode refuses 127.0.0.1:<bridge port>, and only python.exe reaches the game. A WSL tool that needs
# a few bridge calls (judge_beside's live look) keeps its own interpreter and sends each call through one python.exe child
# that holds a RealBridge (item RIMMANDRAKE_ROUTE_LIVE_LOOK_TO_BRIDGE_FROM_WSL). One JSON line each way, marked, so a
# stray print in the child is never read as an answer.
RELAY_MARK = b"RMRELAY "
# budget: danger=a python.exe that never starts or never connects holds the look and its game; longest=5.1s (python.exe
# budget: relay start to its NO_GAME answer from this WSL clone, ArchSmall and ArchBig down, 2026-12-04); 120 s is over 10x
RELAY_START_S = 120.0
# budget: danger=a relay child that hangs inside a call holds the look and its game; longest=600s (the child's own bridge
# budget: call ends at CALL_TIMEOUT_S, the hang guard of the older layers); this guard fires only when the child is stuck
RELAY_CALL_S = CALL_TIMEOUT_S + 60.0
_CROSS = ("RM_HOST_GUARD_GEN", "RM_HOST_GUARD_GAME", "RIMFLOW_SEAT", "RM_DRIVER_PID", "RM_DATA_ROOT/p")
_GAME_KEYS = ("RM_GAME_INSTANCE", "RIMFLOW_DRIVER_LOCK", "GABP_SERVER_PORT", "GABP_TOKEN", "RM_GAME_USERDATA", "RM_GAME_LOGDIR")


def bridge(letter):
    """-> the bridge to the named game for this interpreter: the socket on Windows, the python.exe relay elsewhere."""
    return RealBridge(letter) if os.name == "nt" else RelayBridge(letter)


def relay_env(letter, base=None):
    """The environment of the python.exe relay child: aimed at the named game, with the take it drives under (the
    generation, the seat, the driver pid, the data root) named in WSLENV so that it crosses to Windows."""
    gi = _import("game_instance", HERE)
    env = dict(os.environ if base is None else base)
    if letter == gi.DEFAULT:
        for k in _GAME_KEYS:
            env.pop(k, None)
    else:
        env.update(gi.env(letter))
    have = [w for w in env.get("WSLENV", "").split(":") if w and (w.split("/")[0] in env or w.split("/")[0] not in _GAME_KEYS)]
    names = [w.split("/")[0] for w in have]
    for k in _CROSS:
        if k.split("/")[0] in env and k.split("/")[0] not in names:
            have.append(k)
    env["WSLENV"] = ":".join(have)
    return env


def _relay_argv(letter):
    script = os.path.abspath(__file__)
    try:
        script = subprocess.run(["wslpath", "-w", script], capture_output=True, text=True,
                                timeout=time_budget.CALL_S).stdout.strip() or script
    except (OSError, subprocess.SubprocessError):
        pass
    return ["python.exe", script, "relay", str(letter)]


class RelayBridge(object):
    """RealBridge's call() and close(), answered by a python.exe child that holds the socket. A call the child could not
    answer is ReplyLost (sent, outcome unknown); a refusal or an answered error is CallFailed, as in RealBridge."""

    def __init__(self, letter, argv=None, env=None, start_s=RELAY_START_S, call_s=RELAY_CALL_S):
        self.letter, self.start_s, self.call_s = letter, start_s, call_s
        self.argv = argv or _relay_argv(letter)
        self.env = env if env is not None else relay_env(letter)
        self.P, self._buf = None, b""
        self._open()

    def _open(self):
        try:
            self.P = subprocess.Popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=self.env, bufsize=0)
        except OSError as e:
            self.P = None
            raise Fault("NO_GAME", detail="the bridge relay (python.exe) could not start: %s" % e)
        self._buf = b""
        first = self._read(time.monotonic() + self.start_s)
        if first is None or "ready" not in first:
            why = (first or {}).get("detail") or (first or {}).get("msg") or "the relay gave no ready line"
            name = (first or {}).get("name") or "NO_GAME"
            self._kill()
            raise Fault(name, detail="the bridge relay (python.exe) did not reach the game: %s" % why)

    def _send(self, data, deadline):
        """Write the whole request, returning False if the pipe cannot take it before the deadline."""
        fd = self.P.stdin.fileno()
        os.set_blocking(fd, False)
        remaining = memoryview(data)
        while remaining:
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([], [fd], [], left)[1]:
                return False
            try:
                written = os.write(fd, remaining)
            except BlockingIOError:
                continue
            remaining = remaining[written:]
        return True

    def _read(self, deadline):
        """-> the next marked message, or None when the child ended or the wait ran out."""
        fd = self.P.stdout.fileno()
        while True:
            while b"\n" in self._buf:
                line, self._buf = self._buf.split(b"\n", 1)
                line = line.rstrip(b"\r")
                if line.startswith(RELAY_MARK):
                    try:
                        return json.loads(line[len(RELAY_MARK):].decode("utf-8"))
                    except ValueError:
                        continue
            left = deadline - time.monotonic()
            if left <= 0:
                return None
            ready, _, _ = select.select([fd], [], [], left)
            if not ready:
                return None
            chunk = os.read(fd, 65536)
            if not chunk:
                return None
            self._buf += chunk

    def _kill(self):
        if self.P is not None:
            try:
                self.P.kill()
                self.P.wait(timeout=time_budget.CALL_S)
            except (OSError, subprocess.SubprocessError):
                pass
        self.P = None

    def tools(self):
        return self._exchange("tools/list", {}, "tools")["tools"]

    def call(self, tool, args):
        return self._exchange(tool, args, "call")

    def _exchange(self, tool, args, op):
        if self.P is None or self.P.poll() is not None:
            self._kill()
            self._open()
        deadline = time.monotonic() + self.call_s
        request = json.dumps({"op": op, "tool": tool, "args": args}).encode("utf-8") + b"\n"
        try:
            sent = self._send(request, deadline)
        except OSError as e:
            self._kill()
            raise CallFailed("%s: the bridge relay took no call: %s" % (tool, e))
        ans = self._read(deadline) if sent else None
        if ans is None:
            self._kill()                                   # a relay that did not answer is never used again
            raise ReplyLost("%s: the bridge relay gave no reply" % tool)
        if "ok" in ans:
            if not isinstance(ans["ok"], dict):
                raise CallFailed("%s: the reply is not an object: %r" % (tool, ans["ok"]))
            return ans["ok"]
        kind, msg = ans.get("error"), ans.get("msg") or ""
        if kind == "CallFailed":
            raise CallFailed(msg)
        if kind == "Fault":
            raise Fault(ans.get("name") or "COULD_NOT_LOOK", detail=ans.get("detail") or msg)
        raise ReplyLost(msg or "%s: the bridge relay lost the reply" % tool)

    def close(self):
        if self.P is None:
            return
        try:
            self.P.stdin.write(b'{"op": "close"}\n')
            self.P.stdin.flush()
            self.P.stdin.close()
            self.P.wait(timeout=time_budget.CALL_S)
        except (OSError, subprocess.SubprocessError):
            pass
        self._kill()


def serve_relay(letter, inp, out):
    """The python.exe half: one RealBridge to the named game, one call per input line, until close or end of input."""
    def send(obj):
        out.write(RELAY_MARK + json.dumps(obj).encode("utf-8") + b"\n")
        out.flush()
    try:
        b = RealBridge(letter)
    except Fault as e:
        send({"error": "Fault", "name": e.name, "detail": e.detail})
        return 2
    send({"ready": True})
    try:
        for line in iter(inp.readline, b""):
            try:
                msg = json.loads(line.decode("utf-8"))
            except ValueError:
                continue
            if msg.get("op") == "close":
                break
            try:
                send({"ok": {"tools": b.tools()} if msg.get("op") == "tools" else b.call(msg.get("tool"), msg.get("args") or {})})
            except CallFailed as e:
                send({"error": "CallFailed", "msg": str(e)})
            except Fault as e:
                send({"error": "Fault", "name": e.name, "detail": e.detail})
            except Exception as e:  # noqa: BLE001  (ReplyLost, or a fault mid-call: the outcome is not known)
                send({"error": "ReplyLost", "msg": "%s: %s" % (type(e).__name__, e)})
    finally:
        b.close()
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "relay":
        out = os.fdopen(os.dup(sys.stdout.fileno()), "wb", buffering=0)
        sys.stdout = sys.stderr                  # a print in the client never reaches the relay's channel
        return serve_relay(argv[1], sys.stdin.buffer, out)
    sys.stderr.write("usage: python.exe scene_world.py relay <game>\n")
    return 2


def _scene_trace_row(line):
    if b'"kind":"scene"' in line:
        try:
            row = json.loads(line.decode("utf-8", errors="replace"))
        except ValueError:
            return None
        # Some scene payloads (such as a breach) supply a second kind key.
        # The raw envelope identifies the row, and the decoded payload keeps its kind.
        if isinstance(row, dict) and isinstance(row.get("run"), str) and type(row.get("seq")) is int:
            return row
    return None


# A read, a write or a listing of /mnt/c or /mnt/d is a 9p call that needs one 64 kB buffer (msize=65536), and while the
# kernel cannot hand that out the call is refused with ENOMEM and passes a moment later ('page allocation failure:
# order:4' in p9_fcall_init, 35 in 2.7 h on Archmagi under a load of 20 to 31, 2026-12-13). A scene reads the game's
# records there at every poll of a run, so one refusal ended a check of a range visit ('jawa/safe_advance: OSError:
# [Errno 12] Cannot allocate memory', DirectSun 2026-12-12 and 2026-12-13). The waits are deploy_index._read_retry's,
# measured there: a refusal lasts seconds. The limit guards a scene and its game held by a drive that never answers.
ENOMEM_WAITS = (0.5, 1, 2, 4, 8)


def wait_out_enomem(act):
    """-> act(), tried again after each wait while the drive refuses it with ENOMEM; the last refusal is raised.
    `act` must leave nothing half done when it raises."""
    for wait in ENOMEM_WAITS:
        try:
            return act()
        except OSError as e:
            if e.errno != errno.ENOMEM:
                raise
            time.sleep(wait)
    return act()


class _TraceSegment:
    """Index complete lines by run, keeping decoded rows for only the current reader. A read that raises part way
    leaves the index true for the lines it took, so the same read made again goes on from there."""

    def __init__(self):
        self.stamp = None
        self.offset = 0
        self.anchor = b""
        self.spans = {}
        self.run = None
        self.rows = []
        self.tail = None

    def read(self, path, run):
        stat = os.stat(path)
        stamp = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)
        changed = self.stamp != stamp
        if changed or (run != self.run and run in self.spans):
            with open(path, "rb") as stream:
                if changed:
                    self.update(stream, stamp, run)
                else:
                    self.select(stream, run)
        elif run != self.run:
            self.run = run
            self.rows = []
        if self.tail is not None and self.tail["run"] == run:
            return [*self.rows, self.tail]
        return self.rows

    def select(self, stream, run):
        if run == self.run:
            return
        rows = []
        if run in self.spans:
            start, end = self.spans[run]
            stream.seek(start)
            for line in stream.read(end - start).splitlines():
                row = _scene_trace_row(line)
                if row is not None and row["run"] == run:
                    rows.append(row)
        self.run, self.rows = run, rows      # only a whole read names the run: a refused one is made again

    def update(self, stream, stamp, run):
        if self.stamp is not None:
            rewritten = stamp[:2] != self.stamp[:2] or stamp[2] <= self.stamp[2]
            # The writer appends. A replaced tail also detects a truncate-and-grow
            # between polls, which size by itself would mistake for an append.
            if not rewritten and self.anchor:
                stream.seek(self.offset - len(self.anchor))
                rewritten = stream.read(len(self.anchor)) != self.anchor
            if rewritten:
                self.__init__()
        self.select(stream, run)
        self.tail = None
        stream.seek(self.offset)
        for line in stream:
            row = _scene_trace_row(line)
            if not line.endswith(b"\n"):
                self.tail = row
                break
            end = self.offset + len(line)
            if row is not None:
                row_run = row["run"]
                start, _ = self.spans.get(row_run, (self.offset, end))
                self.spans[row_run] = start, end
                if row_run == run:
                    self.rows.append(row)
            self.offset = end
            self.anchor = line
        self.stamp = stamp


class RealWorld(object):
    sleep = staticmethod(time.sleep)
    clock = staticmethod(time.time)

    def __init__(self):
        self._trace_readers = {}
        self.letter = None          # the game that connect() reached last
        self._far_trace = None      # the copies of a Nomad game's trace files; the folder goes with this object
        self._known_procs = {}      # game_watcher.read_known: the heartbeat file of each game's known process
        if os.name != "nt":         # the health read before each s.run lists the game processes: one warm shell answers
            _import("game_instance", HERE).warm_list(True)

    # ---- the driver lock
    def lock_take(self, letter, purpose, with_owner=None, despite=None):
        """-> {code: 0 | 75 | 3 | 4 | 2, line, inherited}; 4: the game's companion is old or missing (companion_guard.py). `inherited`: this process drives under a take that is not its own.
        with_owner: his words that he is present (`--with-owner`): the take passes the game's pipe hold
        and records the words on the lock (game_lock.claim). His OWNER lock still refuses.
        despite: a run's reason to act under the game's pipe hold (walk_stage.py --despite-hold, scene.Session's
        RM_DESPITE_HOLD): the take passes the pipe hold only (game_lock.claim's despite).
        A Windows python cannot claim (rimflow's model needs fcntl), so a WSL child of this process holds the lock: it is
        `game_lock.py run <g> -- cat`, and its input closes when this process ends, however it ends."""
        gl, hg = _import("game_lock", RIMFLOW), _import("host_guard", RIMFLOW)
        with_owner = with_owner.strip() if isinstance(with_owner, str) and with_owner.strip() else None
        despite = despite.strip() if isinstance(despite, str) and despite.strip() else None
        q = gl.query(letter, pipe=not (with_owner or despite))   # his words or a run's reason pass the pipe hold; claim still reads the store
        if q["state"] == "HELD" and q["code"] == gl.EX_HELD:   # never past his hold, nor past a hold store not read
            cur, _problem = gl.driver_lock._read(gl.lock_path(letter))
            mine = os.environ.get(hg.ENV_GEN) and cur and str(cur.get("generation")) == os.environ[hg.ENV_GEN]
            # a take of this clone's window is ours to drive under; the take of another scene of this clone is not: it ends with it
            window = os.name == "nt" and cur and hg._windows_in_holders_clone(cur) and not str(cur.get("purpose")).startswith("scene.open ")
            if cur is None:                         # freed between the two reads
                q = gl.query(letter, pipe=not (with_owner or despite))
            elif mine or q.get("mine") or window:
                return {"code": 0, "line": "drives under the take of %s" % q["line"], "inherited": True}
        if q["code"] != 0:
            return {"code": q["code"], "line": q["line"], "inherited": False}
        if os.name != "nt":
            # companion: a game whose JawaBench companion is old or missing is refused exit 4 with its REPAIR line
            # (companion_guard.py; design/specs/2026-12-16-old-companion-claim-guard/boundary.md)
            r = gl.claim(letter, purpose, identity=hg.self_identity(), with_owner=with_owner, despite=despite, companion=True)
            if r["code"] == 0 and r.get("generation") is not None:
                os.environ[hg.ENV_GEN] = str(r["generation"])
            return {"code": r["code"], "line": r["line"], "inherited": bool(r.get("reentrant"))}
        distro = gl.driver_lock._wsl_distro()
        if not distro:
            return {"code": 2, "line": "the WSL distro that holds the lock records is not known from here", "inherited": False}
        if _unc(RIMFLOW):
            script = "/" + os.path.join(RIMFLOW, "game_lock.py")[2:].split("\\", 2)[2].replace("\\", "/")
        else:
            # budget: danger=a hung wsl.exe (interop) holds the lock take, and so the scene; never reached in the 14 days to
            # budget: 2026-11-24; no record of its run
            script = subprocess.run(_wsl(distro, "wslpath", "-u", os.path.join(RIMFLOW, "game_lock.py")), capture_output=True, text=True, timeout=60).stdout.strip()
        env = lock_child_env(os.environ, hg.ENV_GEN)
        p = subprocess.Popen(_wsl(distro, "python3", script, "run", letter, "--for", purpose)
                             + (["--with-owner", with_owner] if with_owner else [])
                             + (["--despite-hold", despite] if despite else []) + ["--", "cat"], stdin=subprocess.PIPE,
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env=env)
        said = p.stderr.readline().strip()          # one line: held, or the refusal; an end of file is a child that died
        m = re.search(r"held for .*\(gen (\d+)", said)
        if m:
            self._holder = p
            os.environ[hg.ENV_GEN] = m.group(1)
            return {"code": 0, "line": said, "inherited": "inherited" in said}
        p.stdin.close()
        rc = p.wait(60)                             # 60 s: a hang guard on a child that has already said why it ends
        return {"code": rc if rc in (75, 3, 4, 2) else 2, "line": said or "the lock holder ended with exit %s and said nothing" % rc, "inherited": False}

    def lock_release(self, letter):
        gl, hg = _import("game_lock", RIMFLOW), _import("host_guard", RIMFLOW)
        os.environ.pop(hg.ENV_GEN, None)
        if os.name == "nt":
            p, self._holder = getattr(self, "_holder", None), None
            if p is None:
                return "already free"
            p.stdin.close()
            try:
                p.wait(60)
            except subprocess.TimeoutExpired:
                p.kill()
                return "NOT RELEASED: the holder did not end in 60 s and was killed"
            q = gl.query(letter)
            return "released" if q["code"] == 0 or q.get("generation") is not None and q["state"] == "HELD" and not q.get("mine") else "NOT RELEASED: %s" % q["line"]
        path = gl.lock_path(letter)
        cur, problem = gl.driver_lock._read(path)
        if problem or not cur:
            return "already free" if not problem else "COULD NOT LOOK: %s" % problem
        r = gl.driver_lock.release(path, cur.get("seat"), hg.self_identity())
        return "released" if r.get("ok") else "NOT RELEASED: %s" % r.get("why")

    def connect(self, letter):
        self.letter = letter
        return bridge(letter)

    def game_health(self, letter):
        return _import("game_watcher", HERE).read_known(letter, self._known_procs)

    # ---- who drives
    def me(self):
        return _import("host_guard", RIMFLOW).self_identity()

    def alive(self, ident):
        """True, False, or None (cannot inspect)."""
        return _import("driver_lock", RIMFLOW).process_alive(ident or {})

    # ---- the repo
    def wanted(self, mods):
        """-> [(name, packageId, part, {dll: [paths]} or None)]. An unknown tier or mod raises KeyError naming it."""
        if isinstance(mods, str):
            msb = _import("modset_builder", HERE)
            if mods not in msb.TIERS:
                raise KeyError("%r is no tier (modset_builder.py --list)" % mods)
            by = self._folders()
            out = []
            for pid in msb.TIERS[mods]["want"]:
                f = by.get(pid.lower())
                out.append((f or pid, pid.lower(), None, self._dlls(f) if f else {}))
            return out
        bm = _import("build_match", RIMFLOW)
        out = []
        for m in mods:
            pid = bm.mod_package_id(REPO, m)
            if not pid:
                raise KeyError("%r is no mod folder under src/RimMandrake with an About.xml" % m)
            comp = bm.composed_into(REPO, m)
            if comp == bm.COMPOSE_UNREADABLE:
                raise Fault("COULD_NOT_LOOK", detail="Biomes.compose.json could not be read: whether %s is composed is unknown" % m)
            out.append((m, (comp[0] if comp else pid).lower(), m if comp else None, self._dlls(m)))
        return out

    def _folders(self):
        bm = _import("build_match", RIMFLOW)
        top = os.path.join(REPO, "src", "RimMandrake")
        out = {}
        for m in sorted(os.listdir(top)):
            pid = bm.mod_package_id(REPO, m) if os.path.isdir(os.path.join(top, m, "About")) else None
            if pid:
                out[pid.lower()] = m
        return out

    def _dlls(self, mod):
        return _import("loaded_build", RIMFLOW).dlls(os.path.join(REPO, "src", "RimMandrake", mod))

    def judge_loaded(self, reply, pid, dlls, key, part):
        """loaded_build's verdict with the source at this commit on both sides and the running list as the expected list."""
        lb = _import("loaded_build", RIMFLOW)
        return lb.judge(reply, pid, dlls, dlls, expected_ids=reply.get("packageIds"), expected_game=key, part=part)

    def canonical(self):
        cs = _import("canonical_saves", HERE)
        try:
            return cs.read(REPO)
        except cs.Unreadable as e:
            raise Fault("COULD_NOT_LOOK", detail=str(e))

    def companion_hash(self):
        return _import("companion_identity", os.path.join(REPO, "src", "RimMandrake", "bridgetools")).srchash_worktree(REPO)

    def git(self, *args):
        """-> (exit code, stdout). Cannot run: raises Fault COULD_NOT_LOOK."""
        repo = REPO
        cmd = ["git", "-C", repo]
        if os.name == "nt" and _unc(repo):
            distro, _, rest = repo[2:].split("\\", 1)[1].partition("\\")      # the clone lives in WSL: its own git reads it
            cmd = _wsl(distro, "git", "-C", "/" + rest.replace("\\", "/"))
        try:
            # budget: danger=a hung git (interop, drvfs) holds the scene and its game; never reached in the 14 days to
            # budget: 2026-11-24; no record of its run
            p = subprocess.run(cmd + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        except (OSError, subprocess.SubprocessError) as e:
            raise Fault("COULD_NOT_LOOK", detail="git could not be run: %s" % e)
        return p.returncode, p.stdout if p.returncode == 0 else p.stdout + p.stderr

    # ---- the disk
    def run_dir(self, label):
        import rmpaths
        base = (rmpaths.rm_win if os.name == "nt" else rmpaths.rm_str)("scratch", "scene_runs")
        d = os.path.join(base, "%s_%s_%d" % (time.strftime("%Y%m%dT%H%M%S"), "".join(c if c.isalnum() else "_" for c in label), os.getpid()))
        os.makedirs(d, exist_ok=True)
        return d

    # ---- the stage files (scene_stations.py): one made file per stage save, one live file per game
    def _stage_path(self, *parts):
        import rmpaths
        return (rmpaths.rm_win if os.name == "nt" else rmpaths.rm_str)("scratch", "scene_stages", *parts)

    def stage_state(self, key):
        """-> the live stage file of the map that this game holds, or None when the map is not a made stage."""
        try:
            with open(self._stage_path("live", key + ".json"), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def stage_save(self, key, text):
        p = self._stage_path("live", key + ".json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(p + ".tmp", p)

    def stage_loaded(self, key, where):
        """A save was loaded on this game: its made stage file becomes the live one, or the live one is removed. -> one line."""
        made = None if where.startswith("fresh:") else self._stage_path("made", where + ".json")
        if made and os.path.exists(made):
            with open(made, encoding="utf-8") as f:
                self.stage_save(key, f.read())
            return "the stage of %s: its stations are all clean (a fresh load)" % where
        try:
            os.remove(self._stage_path("live", key + ".json"))
        except FileNotFoundError:
            pass
        return "%s is not a made stage: no station allocator" % where

    def stage_made(self, save, text):
        p = self._stage_path("made", save + ".json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def save(self, path, text, append=False):
        if os.name != "nt" and re.match(r"^[A-Za-z]:\\", str(path)):
            import game_paths
            path = game_paths.win_to_wsl(str(path))
        def write():
            # an append that the drive refuses part way is cut back to where it began, so no row is left torn or doubled
            start = (os.path.getsize(path) if os.path.exists(path) else 0) if append else None
            try:
                with open(path, "a" if append else "w", encoding="utf-8") as f:
                    f.write(text)
            except OSError:
                if start is not None:
                    try:
                        os.truncate(path, start)
                    except OSError:
                        pass
                raise
        wait_out_enomem(write)

    def picture_path(self, run_dir, name):
        """-> where the game writes a picture of this run: an absolute path in the game's own spelling (python.exe: Windows)."""
        p = os.path.join(run_dir, name + ".png")
        if os.name != "nt":
            try:
                p = subprocess.run(["wslpath", "-w", p], capture_output=True, text=True, timeout=time_budget.CALL_S).stdout.strip() or p
            except (OSError, subprocess.SubprocessError):
                pass
        return p

    def file_stamp(self, path):
        """-> (size, mtime) of a file this machine can read, or None when there is none."""
        if os.name != "nt" and re.match(r"^[A-Za-z]:\\", path):
            path = "/mnt/%s/%s" % (path[0].lower(), path[3:].replace("\\", "/"))
        try:
            st = os.stat(path)
            return st.st_size, st.st_mtime_ns
        except OSError:
            return None

    def read_trace(self, folder, writer, run):
        """-> the records of one run in seq order, or [] (looked, none yet). An unreadable folder raises Fault."""
        if folder and folder.startswith("/rw/") and self.letter:       # a path in the container of a game on Nomad
            ng = _import("nomad_game", HERE)
            if self._far_trace is None:
                self._far_trace = tempfile.TemporaryDirectory(prefix="rm_far_trace_")
            try:
                ng.of(self.letter).follow(folder, writer, self._far_trace.name)
            except (ng.NoAnswer, ng.Fault, ng.game_instance.InstanceError, subprocess.TimeoutExpired) as e:
                raise Fault("COULD_NOT_LOOK", detail="the game's record folder could not be read: %s" % e)
            folder = self._far_trace.name
        return read_trace(folder, writer, run, self._trace_readers)


def read_trace(folder, writer, run, cache=None):
    """-> the records of run `run` in the game's record folder `folder` written by session `writer`, in seq order, or []
    (looked, none yet). An unreadable folder raises Fault. cache: {} kept between calls, so a segment already read is
    read again only from where it grew."""
    out = []
    if folder and os.name != "nt":
        import game_paths
        folder = game_paths.win_to_wsl(folder)
    if not folder or not os.path.isdir(folder):
        raise Fault("COULD_NOT_LOOK", detail="the game's record folder could not be read: %r" % folder)
    readers = (cache if cache is not None else {}).setdefault((folder, writer), {})
    paths = sorted(glob.glob(os.path.join(folder, "tps_*_%s_*.jsonl" % writer)))
    for path in readers.keys() - set(paths):
        del readers[path]
    for path in paths:
        segment = readers.get(path)
        if segment is None:
            segment = readers[path] = _TraceSegment()
        try:
            out.extend(wait_out_enomem(lambda: segment.read(path, run)))
        except FileNotFoundError:
            # Retention can unlink a segment between listing it and opening it.
            del readers[path]
        except OSError as e:
            if e.errno != errno.ENOMEM:
                raise
            raise Fault("COULD_NOT_LOOK", detail="the game's record %s could not be read: the drive refused each of %d "
                        "reads with ENOMEM (%s)" % (os.path.basename(path), len(ENOMEM_WAITS) + 1, e))
    return sorted(out, key=lambda r: r["seq"])


if __name__ == "__main__":
    sys.exit(main())
