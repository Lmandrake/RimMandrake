#!/usr/bin/env python3
"""publish_watchdog.py - an observer outside every run reads the publish door's line each minute and acts.

    publish_watchdog.py tick [--rm-root R] [--main-repo D] [--log PATH] [--no-relay]
    publish_watchdog.py show [--rm-root R]          the last reading (reading.json) and the last outcome lines

Run by rm-publish-watchdog.timer on each machine (Archmagi and SteveDesktop, src/RimMandrake/Utils/systemd/). Each tick
reads the machine's two gates under RM_ROOT (.treecheck-slots: the wide slots; .check-slots: the per-check line) and acts:

  - a slot whose lock is free but whose record names a holder (the holder died without dropping it: a dropped slot's
    record is emptied, treecheck_slots.Gate.drop): the record is cleared;
  - a slot whose lock is held while the holder its record names is dead: said (an inherited lock; nothing is killed);
  - a ticket in the line with no lock on it (its waiter died): removed;
  - a waiter in the wide line for over STUCK_S while a slot under the machine's count (treecheck_slots.slots_n, the
    machine's settings file) stood free at two ticks in a row: said once, with its cause when it can be read (a waiter
    whose ticket count is under the free slot began under an older count);
  - a waiter or a holder of the wide line whose work is already on origin/main (landed_content.on_main: the content of
    the paths its clone's HEAD changes, not `git cherry`) at two ticks in a row: SIGTERM to that publish process (its
    own handler kills its checks, and every `finally` runs). The fixed ./publish leaves by itself at its next wait report
    (30 s); this ends a publish of the code before, and a holder in the middle of a long check batch.

Each act is one outcome line: in outcomes.jsonl beside the gates (RM_ROOT/.publish-watchdog/) and, on a machine with a
Conductor log, in that log (head PUBLISH WATCHDOG). Archmagi's tick also relays each new outcome line of SteveDesktop
(which has no Conductor log) by ssh. A gate or a host that cannot be read reads "unknown", said once when it turns
unknown and once when it can be read again; never "free".

Page: design/specs/2026-12-03-publish-watchdog/boundary.md. Item RIMMANDRAKE_END_PUBLISH_WAIT_WHEN_WORK_ALREADY_ON_MAIN
(the owner, 2026-12-03: "this must never happen again. It's not even CPU bound").
Exit: 0 looked (acts named on stdout); 5 could not look at this machine's gates (said).
"""
import argparse
import calendar
import fcntl
import json
import os
import shlex
import signal
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
sys.path.insert(0, UTILS)
sys.path.insert(0, HERE)

MACHINE_RM_ROOT = "/home/mandrake/rm"
GATES = (".treecheck-slots", ".check-slots")     # publish.TREECHECK_GATE, publish.CHECK_GATE
DROPS_MARK = "[drops]"                           # treecheck_slots.DROPS_MARK: the holder's drop empties its record
WIDE = ".treecheck-slots"
HOME = ".publish-watchdog"                       # under RM_ROOT: state.json, outcomes.jsonl, reading.json
HEAD = "PUBLISH WATCHDOG"
# budget: danger=a waiter beside a free slot waited unseen for 105 min on SteveDesktop (2026-12-03); evidence=a waiter
# budget: takes a free slot within POLL_S (0.2 s) when its reach allows: ten minutes is the brief's line, far past any take
STUCK_S = 600
# budget: ends no work: two looks at least this far apart before an act on a publish that is on main or stuck: a fixed
# budget: ./publish leaves by itself at its next wait report (SAY_S, 30 s), so the watchdog acts only where it does not
CONFIRM_S = 50
# budget: danger=a hung ssh holds the tick, and systemd starts no other, so neither machine's line is read; evidence=none
# budget: measured of a hang (ConnectTimeout 10 s bounds only the connect); longest=1s (one measured run, 0.35 s, 2026-12-03)
SSH_S = 60
# budget: danger=a hung fetch holds the tick, and no line is read; evidence=none measured of a hang; longest=3.7s
# budget: (time_budget's call record: a fetch 3.7 s at load 20 to 52)
FETCH_S = 120
TAIL = 400                                       # the other machine's outcome lines read per tick (a few days' acts)
RELAY_HOSTS = {"SteveDesktop": "mandrake@stevedesktop-wsl"}   # run_host.HOSTS: the WSL door of each other machine


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def rm_root_of(arg=None):
    return arg or os.environ.get("PUBLISH_RM_ROOT") or MACHINE_RM_ROOT


def host_name():
    h = socket.gethostname().lower()
    return "SteveDesktop" if "steve" in h else "Archmagi" if "arch" in h else socket.gethostname()


# ---- reading a gate ----------------------------------------------------------------------------------------------

def _probe(path):
    """-> ("free", fd) holding the lock, ("held", None), raising OSError when it cannot be opened."""
    fd = os.open(path, os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return "held", None
    return "free", fd


def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:                                          # a zombie is dead for this purpose
        with open("/proc/%d/stat" % pid) as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except (OSError, IndexError):
        return True


def start_ticks(pid):
    try:
        with open("/proc/%d/stat" % pid) as f:
            return f.read().rsplit(")", 1)[1].split()[19]
    except (OSError, IndexError):
        return None


def cmdline(pid):
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as f:
            return [x.decode("utf-8", "replace") for x in f.read().split(b"\0") if x]
    except OSError:
        return []


def is_publish(argv):
    """True when the process runs ./publish: an argument whose base name is `publish` or `publish.py` (publish_job's
    worker runs `python3 .../publish.py ...`), not a word that merely holds it (selftest_publish_watchdog.py)."""
    return any(os.path.basename(a) in ("publish", "publish.py") for a in argv[:3])


def _record_pid(text):
    w = text.strip().split(" ", 1)[0] if text.strip() else ""
    return int(w) if w.isdigit() else None


def read_gate(gdir, act=True):
    """-> {"slots": [{i, state, pid, alive, record}], "waiters": [{name, pid, since, n}], "acts": [outcome dicts]}.
    act: clear a dead holder's record and remove a dead waiter's ticket (each an outcome). Raises OSError: could not
    look at the gate."""
    out = {"slots": [], "waiters": [], "acts": [], "quiet_cleared": 0}
    names = sorted(os.listdir(gdir))
    for name in names:
        if not (name.startswith("slot.") and name[5:].isdigit()):
            continue
        p = os.path.join(gdir, name)
        state, fd = _probe(p)
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                rec = f.read().strip()
            pid = _record_pid(rec)
            s = {"i": int(name[5:]), "state": state, "pid": pid, "record": rec[:200],  # cut-ok: a lock-holder line
                 "alive": pid_alive(pid) if pid else None}
            if state == "free" and rec and act and not rec.endswith(DROPS_MARK):
                # a holder of the code before left its record at an ordinary drop: no death, so no line
                os.ftruncate(fd, 0)
                out["quiet_cleared"] += 1
                s["record"] = ""
            elif state == "free" and rec and act:
                os.ftruncate(fd, 0)               # under the slot's own lock: no holder can be writing it
                out["acts"].append({"kind": "dead-holder-record", "key": "%s:%s:%s" % (gdir, name, rec[:60]),  # cut-ok: a key
                                    "text": "%s %s: the record names holder pid %s, which no longer holds it (it died "
                                            "without dropping it); record cleared, the slot is free" % (
                                                os.path.basename(gdir), name, pid if pid else "?")})
                s["record"] = ""
            elif state == "held" and pid and not s["alive"]:
                out["acts"].append({"kind": "held-by-dead-holder", "key": "%s:%s:%s" % (gdir, name, pid),
                                    "text": "%s %s is locked, but the holder its record names (pid %s) is dead: an "
                                            "inherited lock; read /proc/locks for its owner. Nothing was killed"
                                            % (os.path.basename(gdir), name, pid)})
            out["slots"].append(s)
        finally:
            if fd is not None:
                os.close(fd)
    qdir = os.path.join(gdir, "queue")
    if os.path.isdir(qdir):
        for name in sorted(os.listdir(qdir)):
            if name.startswith("."):
                continue
            parts = name.split("-")
            p = os.path.join(qdir, name)
            try:
                state, fd = _probe(p)
            except FileNotFoundError:
                continue                          # it left the line between the listing and the look
            if fd is not None:                    # no lock: its waiter is dead
                try:
                    if act:
                        os.unlink(p)
                finally:
                    os.close(fd)
                if act:
                    out["acts"].append({"kind": "dead-waiter-ticket", "key": "%s:%s" % (gdir, name),
                                        "text": "%s: removed the ticket of a dead waiter (pid %s)" % (
                                            os.path.basename(gdir), parts[1] if len(parts) > 1 else "?")})
                continue
            try:
                with open(p) as f:
                    t = f.read().strip()
            except OSError:
                t = ""
            n = int(t[2:].split()[0]) if t.startswith("n=") and t[2:].split() and t[2:].split()[0].isdigit() else None
            out["waiters"].append({"name": name, "pid": int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None,
                                   "since": int(parts[0]) / 1e9 if parts[0].isdigit() else None, "n": n})
    return out


# ---- the work of a publish process, on main? ---------------------------------------------------------------------

def clone_of(pid):
    """-> the git top of the publish process's working folder, or None when it cannot be read."""
    try:
        cwd = os.readlink("/proc/%d/cwd" % pid)
    except OSError:
        return None
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True,
                           timeout=FETCH_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def fetch_main(main_repo):
    """-> (True, None) after a fetch of origin in main_repo, or (False, why)."""
    try:
        r = subprocess.run(["git", "fetch", "-q", "origin"], cwd=main_repo, capture_output=True, text=True,
                           timeout=FETCH_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, "git fetch in %s: %s" % (main_repo, e)
    return (True, None) if r.returncode == 0 else (False, "git fetch in %s exited %d: %s" % (
        main_repo, r.returncode, (r.stderr or "").strip()[:200]))  # cut-ok: a reason line


def work_on_main(pid, main_repo):
    """-> (verdict, sha, why, clone): landed_content.on_main of the clone of publish process `pid` against main_repo's
    origin/main. verdict None: could not look."""
    import landed_content
    clone = clone_of(pid)
    if clone is None:
        return None, None, "the working folder of pid %d cannot be read" % pid, None
    v, sha, why = landed_content.on_main(clone, "HEAD", "origin/main", main_repo=main_repo)
    return v, sha, why, clone


# ---- state and lines ---------------------------------------------------------------------------------------------

def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def conductor_log_path():
    p = os.environ.get("RM_CONDUCTOR_LOG")
    if p:
        return p
    import re
    import detached_helper as D
    return D.conductor_log_path()


def write_line(text, now, log_path):
    """One line in the Conductor log, when this machine has one (its folder exists). -> the path, or None."""
    if not log_path or not os.path.isdir(os.path.dirname(log_path)):
        return None
    import re
    import detached_helper as D
    import handoff_record as HR
    rec = None
    if not re.search(r"died without|dead waiter|no longer holds|can be read again|reads again", text):
        if "cannot be read" in text:
            kind, outcome, reason = "origin/main cannot be read", "failed", "no-tool"
        else:
            kind, outcome, reason = "other watchdog line", "info", "-"
        rec, _ = HR.shadow_write({"writer": "publish_watchdog", "ticket": "none", "about": "run:publish_watchdog",
                                  "kind": kind, "outcome": outcome, "reason": reason,
                                  "evidence": "publish_watchdog", "text": "%s: %s" % (HEAD, text)}, now=now)
    return D.conductor_line(text, now, log_path, head=HEAD, owed=HR.old_line_owed(rec))


class Ticker:
    def __init__(self, rm_root, main_repo, log_path, now=None, host=None, killer=os.kill, ssh=None, relay=True,
                 fetch=None):
        self.rm_root, self.main_repo, self.log_path = rm_root, main_repo, log_path
        self.now = time.time() if now is None else now
        self.host, self.killer, self.ssh, self.relay = host or host_name(), killer, ssh or _ssh_read, relay
        self.fetch = fetch or fetch_main
        self.home = os.path.join(rm_root, HOME)
        os.makedirs(self.home, exist_ok=True)
        self.state_path = os.path.join(self.home, "state.json")
        self.state = _load(self.state_path, {})
        for k in ("seen", "said", "relayed"):
            self.state.setdefault(k, {})
        self.lines = []

    def outcome(self, kind, key, text, once=True):
        """Record one act: outcomes.jsonl, the Conductor log (when here), stdout. once: a key said before is not said
        again while it stays in the state (an unknown is said once until it reads again)."""
        if once and key in self.state["said"]:
            self.state["said"][key]["last"] = self.now
            return
        rec = {"at": iso(self.now), "host": self.host, "kind": kind, "key": key, "text": text}
        with open(os.path.join(self.home, "outcomes.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
        try:
            write_line("%s: %s" % (self.host, text), self.now, self.log_path)
        except OSError as e:
            print("the Conductor log could not be written: %s" % e, file=sys.stderr)
        self.state["said"][key] = {"at": self.now, "last": self.now}
        self.lines.append("%s %s: %s" % (kind, self.host, text))
        print("%s: %s" % (kind, text))

    def known_again(self, key, text):
        """A key that read unknown reads again: one line, and the key leaves the state."""
        if key in self.state["said"]:
            del self.state["said"][key]
            self.outcome("readable-again", key + ":again", text, once=False)

    def confirmed(self, key):
        """True when `key` was also seen at an earlier tick at least CONFIRM_S ago; records this sighting."""
        first = self.state["seen"].get(key)
        self.state["seen"][key] = first if first is not None else self.now
        self._seen_now.add(key)
        return first is not None and self.now - first >= CONFIRM_S

    def tick(self):
        import treecheck_slots
        self._seen_now = set()
        reading = {"at": iso(self.now), "host": self.host, "gates": {}, "records_cleared": 0}
        looked_any = False
        main_ok = None
        for gate in GATES:
            gdir = os.path.join(self.rm_root, gate)
            if not os.path.isdir(gdir):
                reading["gates"][gate] = "absent"
                continue
            try:
                g = read_gate(gdir)
            except OSError as e:
                reading["gates"][gate] = "unknown"
                self.outcome("unknown", "unknown:%s" % gate, "%s cannot be read (%s): its line reads unknown, not free"
                             % (gdir, e))
                continue
            looked_any = True
            self.known_again("unknown:%s" % gate, "%s can be read again" % gdir)
            reading["records_cleared"] += g["quiet_cleared"]
            for a in g["acts"]:
                self.outcome(a["kind"], a["key"], a["text"], once=False)
            reading["gates"][gate] = {"held": [s["i"] for s in g["slots"] if s["state"] == "held"],
                                      "waiters": len(g["waiters"])}
            if gate != WIDE:
                continue
            n = treecheck_slots.slots_n(self.rm_root)
            reading["gates"][gate]["count"] = n
            held = {s["i"] for s in g["slots"] if s["state"] == "held"}
            free = [i for i in range(n) if i not in held]
            for w in g["waiters"]:
                if not w["since"] or self.now - w["since"] < STUCK_S or not free:
                    continue
                key = "stuck:%s:%s" % (w["name"], free[0])
                if not self.confirmed(key):
                    continue
                cause = ("its ticket says n=%d, under the free slot.%d: it began under an older count and runs code that "
                         "does not read the count again" % (w["n"], free[0]) if w["n"] is not None and w["n"] <= free[0]
                         else "its ticket says n=%s; the cause cannot be read from the line" % w["n"])
                self.outcome("stuck-waiter", key, "the publish pid %s has waited %d min for a tree-check slot while "
                             "slot.%d stood free at two looks (the machine's count is %d): %s"
                             % (w["pid"], (self.now - w["since"]) // 60, free[0], n, cause))
            # who holds or waits in the wide line, and is their work already on main?
            procs = [("holder of slot.%d" % s["i"], s["pid"]) for s in g["slots"]
                     if s["state"] == "held" and s["pid"] and s["alive"]]
            procs += [("waiter", w["pid"]) for w in g["waiters"] if w["pid"]]
            if procs and main_ok is None:
                main_ok, why = self.fetch(self.main_repo)
                if not main_ok:
                    self.outcome("unknown", "unknown:main", "origin/main cannot be read (%s): no publish is judged on "
                                 "main this tick" % why)
                else:
                    self.known_again("unknown:main", "origin/main can be read again")
            if not main_ok:
                continue
            for role, pid in procs:
                v, sha, why, clone = work_on_main(pid, self.main_repo)
                if v is not True:
                    continue
                st = start_ticks(pid)
                key = "onmain:%d:%s" % (pid, st)
                if not self.confirmed(key):
                    continue
                if not is_publish(cmdline(pid)) or start_ticks(pid) != st:
                    continue                      # not a publish, or the pid was reused: nothing to end
                try:
                    self.killer(pid, signal.SIGTERM)
                    did = "sent SIGTERM; its place in the line is free"
                except OSError as e:
                    did = "SIGTERM failed (%s)" % e
                self.outcome("ended-on-main", key, "the publish pid %d (%s, clone %s) holds work already on "
                             "origin/main at %s (%s): %s" % (pid, role, clone, (sha or "?")[:12], why, did))
        # a key not seen this tick is no longer pending
        self.state["seen"] = {k: v for k, v in self.state["seen"].items() if k in self._seen_now}
        if self.relay:
            for name, target in ((n, t) for n, t in RELAY_HOSTS.items() if n != self.host):
                reading.setdefault("relayed", {})[name] = self.relay_host(name, target)
        # a said key that is not an unknown is forgotten after a day: the state stays small
        self.state["said"] = {k: v for k, v in self.state["said"].items()
                              if k.startswith("unknown:") or self.now - v.get("last", v.get("at", 0)) < 86400}
        _save(self.state_path, self.state)
        reading["acts"] = self.lines
        _save(os.path.join(self.home, "reading.json"), reading)
        return 0 if looked_any or all(v == "absent" for v in reading["gates"].values()) else 5

    def relay_host(self, name, target):
        """Each outcome line of `name` that this machine has not relayed goes into this machine's Conductor log once.
        A host that cannot be read reads unknown (said once until it reads again). -> a short reading."""
        if not self.log_path or not os.path.isdir(os.path.dirname(self.log_path)):
            return "no Conductor log here"
        text, why = self.ssh(target, "tail -n %d ~/rm/%s/outcomes.jsonl 2>/dev/null; echo; echo READING; "
                                     "cat ~/rm/%s/reading.json 2>/dev/null; exit 0" % (TAIL, HOME, HOME))
        key = "unknown:host:%s" % name
        if text is None:
            self.outcome("unknown", key, "%s cannot be read (%s): its publish line reads unknown, not free" % (name, why))
            return "unknown"
        lines, _, rtext = text.partition("\nREADING\n")
        try:
            r = json.loads(rtext) if rtext.strip() else None
        except ValueError:
            r = None
        at = r.get("at") if isinstance(r, dict) else None
        try:
            age = self.now - calendar.timegm(time.strptime(at, "%Y-%m-%dT%H:%M:%SZ")) if at else None
        except (TypeError, ValueError):
            age = None
        stale = "stale:host:%s" % name
        reading_unknown = age is None or age > 10 * 60
        if reading_unknown:
            self.outcome("unknown", stale, "%s's publish watchdog has no reading %s: its line reads unknown, not free"
                         % (name, "since %s" % at if at else "at all"))
        else:
            self.known_again(stale, "%s's publish watchdog reads again" % name)
        self.known_again(key, "%s can be read again" % name)
        last = self.state["relayed"].get(name, "")
        newest = last
        n = 0
        for ln in lines.splitlines():
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            stamp = "%s %s" % (rec.get("at", ""), rec.get("key", ""))
            if stamp <= last:
                continue
            write_line("%s (relayed): %s" % (name, rec.get("text", "")), self.now, self.log_path)
            newest, n = max(newest, stamp), n + 1
        self.state["relayed"][name] = newest
        return "unknown" if reading_unknown else "%d new line(s)" % n


def _ssh_read(target, cmd):
    """-> (stdout, None) or (None, why)."""
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", target, cmd], capture_output=True,
                           text=True, timeout=SSH_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "ssh %s: %s" % (target, e)
    if r.returncode:
        return None, "ssh %s exited %d: %s" % (target, r.returncode, (r.stderr or "").strip()[:200])  # cut-ok: a reason
    return r.stdout, None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("verb", choices=("tick", "show"))
    ap.add_argument("--rm-root")
    ap.add_argument("--main-repo", help="the clone whose origin/main the on-main looks read (default: this repo)")
    ap.add_argument("--log", help="the Conductor log (default: detached_helper.conductor_log_path)")
    ap.add_argument("--no-relay", action="store_true")
    a = ap.parse_args(argv)
    root = rm_root_of(a.rm_root)
    if a.verb == "show":
        home = os.path.join(root, HOME)
        print(json.dumps(_load(os.path.join(home, "reading.json"), {"reading": "none yet"}), indent=1))
        try:
            with open(os.path.join(home, "outcomes.jsonl"), encoding="utf-8") as f:
                for ln in f.readlines()[-10:]:  # cut-ok: the last lines shown, the file keeps all
                    print(ln.rstrip())
        except OSError:
            print("no outcome lines yet")
        return 0
    main_repo = a.main_repo or os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    return Ticker(root, main_repo, a.log or conductor_log_path(), relay=not a.no_relay).tick()


if __name__ == "__main__":
    sys.exit(main())
