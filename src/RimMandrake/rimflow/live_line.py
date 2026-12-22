#!/usr/bin/env python3
"""The `live` line: what makes "done" mean "running" (parallel_review_2026-10-31/folded_into_operations.md section 5).

    unit=rm-foo.timer reading=<path> max_age=6h
    unit=rm-foo.timer max_age=6h          the reading is the timer's own last firing
    unit=rm-foo.path                      a .path unit enabled and armed (it fires only on demand, so no age)
    hook=block_foo.py
    role=Operations max_age=2d            a Dispatcher role's last launch
    once: one-off data repair

A unit line may add `host=<machine>` (a key of HOSTS): off that machine, check() asks it over ssh, so a helper on one
machine can prove a promise on another (design/specs/2026-11-24-live-line-host/boundary.md).

parse() and needs_line() are pure. check() asks systemd and the disk; a reading must be younger than max_age AND newer
than the commit it proves (`not_before`), or an old reading would prove a new commit. Shared by relentless.py and by
LIVE_PROOF_ENFORCE_DONE_MEANS_RUNNING's `close --live`.

A reading older than the commit while the commit itself is younger than max_age is NOT YET, not broken: the unit has
not had its cadence to run since (LIVECHECK_FIX_JUMPS_THE_GUN; fourteen fixes ended live_broken minutes after landing).
check() still returns a reason (the close gate refuses), but as a NotYet, which not_yet() tells apart so a caller waits.
Once the commit is older than max_age with no newer reading, the unit missed its cadence: that is broken.

A timer's last firing older than max_age while the service run is still in flight, inside the service's own
finite TimeoutStartUSec, holds: the timer cannot fire again until that run ends (_in_flight;
design/specs/2026-12-06-live-line-run-in-flight/boundary.md). A `reading=` line is judged by its reading alone.

A service that something else also starts restarts the timer's countdown at the end of each run, so the timer may never
fire while the work runs often. The service's last run, begun after the firing and ended success, stands as the firing
(_on_demand_run; the same page, version 0.2.0).

A long run that finishes Result=success leaves the timer in its OnUnitInactiveSec cooldown while LastTriggerUSec and
ExecMainStartTimestamp are already older than max_age; a clean exit within max_age of now holds (_recently_finished;
the same page, version 0.3.0).
"""
import json
import os
import re
import subprocess
import time
from datetime import datetime
import game_names

AGE_RX = re.compile(r"^(\d+)([smhd])$")
AGE_S = {"s": 1, "m": 60, "h": 3600, "d": 86400}
# a reading may be written the owner's way (D:\\ClaudeWork\\...); from WSL that string names no file, so check() reads it
# under the drive's mount. OPS_MEMORY_VET_THEN_WIRE_AFTER_WATCH: a live memory.json read "absent" for three gens.
DRIVE_RX = re.compile(r"^([A-Za-z]):[\\/](.*)$")
MOUNT_ROOT = "/mnt"
# host= key -> (its hostname, the ssh target that reaches it). SteveDesktop reaches Archmagi as archmagi-wsl (RUNBOOK).
HOSTS = {"archmagi": ("archmagi", "mandrake@archmagi-wsl"), "stevedesktop": ("stevedesktop", "mandrake@stevedesktop-wsl")}


def local_path(path):
    """-> `path` as this machine can open it: X:\\a\\b becomes <MOUNT_ROOT>/x/a/b; anything else is returned as is."""
    m = DRIVE_RX.match(path or "")
    if not m:
        return path
    return "%s/%s/%s" % (MOUNT_ROOT, m.group(1).lower(), m.group(2).replace("\\", "/"))
# a change to one of these does nothing until something runs it, so its close must say what runs it
NEEDS_LIVE_RX = re.compile(r"(^|/)(\.claude/hooks/|.*systemd/.*\.(service|timer)$|dispatcher_schedule\.json$|"
                           r"ops_watch_rules\.json$)")


def parse(line):
    """-> {"kind": "unit", "unit", "reading", "max_age_s"} | {"kind": "hook", "hook"} | {"kind": "once", "why"}.
    Raises ValueError on anything else."""
    s = (line or "").strip()
    if s.startswith("once:"):
        why = s[5:].strip()
        if not why:
            raise ValueError("once: needs a reason")
        return {"kind": "once", "why": why}
    fields = dict(p.split("=", 1) for p in s.split() if "=" in p)
    if len(fields) != len(s.split()) or not fields:
        raise ValueError("not a live line: %r" % line)
    if not all(fields.values()):
        raise ValueError("empty value: %r" % line)
    host = fields.pop("host", None)
    if host is not None:
        key = game_names.machine_key(host) or host.lower()
        if key not in HOSTS:
            raise ValueError("unknown host=%s (known: %s)" % (host, ", ".join(map(game_names.show_machine, sorted(HOSTS)))))
        if "unit" not in fields:
            raise ValueError("host= goes only on a unit line: %r" % line)
        p = parse(" ".join("%s=%s" % kv for kv in fields.items()))
        p["host"] = key
        return p
    if set(fields) == {"hook"}:
        return {"kind": "hook", "hook": fields["hook"]}
    if set(fields) == {"unit"}:
        if not fields["unit"].endswith(".path"):
            raise ValueError("only a .path unit is proved by being armed alone; %s needs max_age=" % fields["unit"])
        return {"kind": "unit", "unit": fields["unit"], "reading": None, "max_age_s": None}
    if set(fields) in ({"unit", "reading", "max_age"}, {"unit", "max_age"}, {"role", "max_age"}):
        m = AGE_RX.match(fields["max_age"])
        if not m:
            raise ValueError("max_age must look like 6h, got %r" % fields["max_age"])
        age = int(m.group(1)) * AGE_S[m.group(2)]
        if "role" in fields:
            return {"kind": "role", "role": fields["role"], "max_age_s": age}
        if "reading" not in fields and not fields["unit"].endswith(".timer"):
            raise ValueError("only a .timer is its own reading; %s needs reading=<path>" % fields["unit"])
        return {"kind": "unit", "unit": fields["unit"], "reading": fields.get("reading"), "max_age_s": age}
    raise ValueError("not a live line: %r" % line)


def needs_line(paths):
    """-> the changed paths that oblige a live line. Pure."""
    return [p for p in paths if NEEDS_LIVE_RX.search(p)]


DESIGN_ONLY_LINE = "once: design-only change, nothing runs"


def prose_only(paths):
    """True when every changed path is design prose (design/** or *.md outside infrastructure/state) and none needs a
    line: an alarm-prefixed item whose commit only edits prose has nothing to keep running. Pure."""
    if not paths or needs_line(paths):
        return False
    return all((p.startswith("design/") or (p.endswith(".md") and not p.startswith("infrastructure/state/")))
               for p in paths)


def _here():
    import socket
    return (os.environ.get("RM_LIVE_HOSTNAME") or socket.gethostname()).lower()


def _via(host, runner):
    """-> a runner that runs argv on `host` (over ssh when it is not this machine), or `runner` itself."""
    if not host or HOSTS[host][0] == _here():
        return runner
    import shlex
    target = HOSTS[host][1]

    def remote(argv, **kw):
        r = runner(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", target, shlex.join(argv)], **kw)
        if r.returncode == 255:      # ssh itself failed: never let an empty stdout read as a unit's answer
            raise OSError("ssh %s: %s" % (target, (r.stderr or "").strip()))
        return r
    return remote


def _remote_mtime(path, runner):
    """-> the file's mtime on the far machine, or None when it is absent there."""
    r = runner(["stat", "-c", "%Y", path], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
    got = (r.stdout or "").strip()
    return int(got) if r.returncode == 0 and got.isdigit() else None


def _systemctl(verb, unit, runner):
    try:
        r = runner(["systemctl", "--user", verb, unit], capture_output=True, text=True, timeout=30,
                   stdin=subprocess.DEVNULL)
        return (r.stdout or "").strip()
    except Exception as e:  # noqa: BLE001
        return "error %s" % type(e).__name__


def settings_paths():
    """Hooks are wired in the user's settings or in the settings of the clone this runs from."""
    here = os.path.dirname(os.path.abspath(__file__))
    return [os.path.expanduser("~/.claude/settings.json"),
            os.path.normpath(os.path.join(here, "..", "..", "..", ".claude", "settings.json"))]


def _hook(name, settings, root=None):
    """None | why not. A whole-name match: `foo.py` is not wired by `block_foo.py`. The file must exist too, under the
    project the settings file sits in, or under `root` for a settings copy kept elsewhere (selftest_hook_promises_wired)."""
    paths = [settings] if settings else settings_paths()
    rx = re.compile(r"(?<![\w.-])%s(?![\w.-])" % re.escape(name))
    readable = 0
    for path in paths:
        try:
            with open(path, encoding="utf-8") as f:
                got = json.load(f)
            if got.get("disableAllHooks"):
                return "%s disables all hooks" % path
            text = json.dumps(got.get("hooks") or {})
        except (OSError, ValueError):
            continue
        readable += 1
        if rx.search(text):
            home = root or os.path.dirname(os.path.dirname(path))     # the commands name it relative to the project
            # the documented `"$CLAUDE_PROJECT_DIR"/.claude/hooks/x.py` closes its quote before the path: join them back
            norm = re.sub(r'\\?"\$\{?CLAUDE_PROJECT_DIR(?::-[^}"\\]*)?\}?\\?"/', "$CLAUDE_PROJECT_DIR/", text)
            tokens = re.findall(r"[^\s\"']*/" + re.escape(name), norm) or [os.path.join(".claude", "hooks", name)]
            found = [os.path.join(home, os.path.expandvars(os.path.expanduser(re.sub(r"^\$\{?CLAUDE_PROJECT_DIR(:-[^}]*)?\}?/", "", t)))) for t in tokens]
            if not any(os.path.exists(t) for t in found):
                return "hook %s is wired in %s but %s is absent" % (name, path, found[0])
            return None
    if not readable:
        return "settings unreadable: %s" % ", ".join(paths)
    return "hook %s is not wired in %s" % (name, ", ".join(paths))


METRONOME_TIMER = "rm-metronome.timer"
PHASES = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils", "systemd",
                                       "metronome_phases.json"))


def metronome_owner(unit, phases=None):
    """-> the metronome phase that owns this old timer (metronome_phases.json `owns`), or None. At cutover the old
    timer is disabled on purpose (OPS_RESTART_UNSTICK_FOUNDRY_HDDT), so a promise on it is judged as the metronome.
    An unreadable table owns nothing: the old timer is judged as written."""
    if not unit.endswith(".timer"):
        return None
    try:
        with open(phases or PHASES, encoding="utf-8") as f:
            table = json.load(f)
        for name, ph in (table.get("phases") or {}).items():
            if unit in (ph.get("owns") or []):
                return name
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    return None


def _timer_last(unit, runner):
    """-> epoch of the timer's last firing | None."""
    got = _systemctl_show(unit, "LastTriggerUSec", runner)
    return int(got) if got.isdigit() and int(got) else None    # --timestamp=unix: whole seconds


def _systemctl_show(unit, prop, runner):
    try:
        r = runner(["systemctl", "--user", "show", "--timestamp=unix", "-P", prop, unit], capture_output=True,
                   text=True, timeout=30, stdin=subprocess.DEVNULL)
        if r.returncode != 0:
            return ""
        return (r.stdout or "").strip().lstrip("@")
    except Exception as e:  # noqa: BLE001
        return "error %s" % type(e).__name__


ISO_Z_RX = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
SLOT_RX = re.compile(r"^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})$")


def _key_floor(key):
    """-> an epoch no later than the launch a `done` key records | None. A run-now key carries the request's UTC
    time, a slot key its local HH:MM, both made before the launch; any other key gives only the start of its local
    day. Never the END of the day: that dated a launch hours late (LIVE_ROLE_FIX_END_OF_DAY_ALIBI)."""
    m = ISO_Z_RX.search(key)
    if m:
        return datetime.strptime(m.group(0) + "+0000", "%Y-%m-%dT%H:%M:%SZ%z").timestamp()
    m = SLOT_RX.match(key)
    if m:
        return datetime.strptime("%s %s" % m.groups(), "%Y-%m-%d %H:%M").timestamp()
    return datetime.strptime(key[:10], "%Y-%m-%d").timestamp()


def _role_last(role, state_path=None):
    """-> the epoch of a role's newest launch | None. A run on record (`runs[].at`, written when it starts; kept two
    days) is the exact time; an older launch only in `done` is dated no later than it happened (_key_floor), so an
    early launch never proves a later commit and freshness never runs long."""
    path = state_path or os.path.join(os.environ.get("RM_DISPATCHER_STATE", "/mnt/d/ClaudeWork/rimmandrake/dispatcher"),
                                      "state.json")
    try:
        with open(path, encoding="utf-8") as f:
            rs = json.load(f)["roles"][role]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    got = []
    for r in (rs.get("runs") if isinstance(rs, dict) else None) or []:
        if isinstance(r, dict) and isinstance(r.get("at"), (int, float)) and not isinstance(r.get("at"), bool):
            got.append(float(r["at"]))
    done = rs.get("done") if isinstance(rs, dict) else None
    for k, v in (done.items() if isinstance(done, dict) else ()):
        if v == "launch" and isinstance(k, str):
            try:
                got.append(_key_floor(k))
            except ValueError:
                continue
    return max(got) if got else None


class NotYet(str):
    """A reason that is a wait, not a failure: the reading predates the commit, and the unit's cadence since has not run out."""


def not_yet(why):
    return isinstance(why, NotYet)


def _predates(name, now, not_before, max_age_s):
    """-> the reason a reading older than the commit fails: NotYet while the commit is within one cadence (max_age)."""
    if now - not_before <= max_age_s:
        return NotYet("%s predates the commit it should prove; not yet: its next run is due within %d s of the commit"
                      % (name, max_age_s))
    return "%s predates the commit it should prove, and nothing newer came in the %d s since" % (name, max_age_s)


def check(line, settings=None, now=None, not_before=0, runner=subprocess.run, state_path=None, phases=None):
    """-> None when the line holds, else why not. `settings` is one settings.json to look in, instead of the two
    defaults. A timer a metronome phase owns (`phases`, default the real table) is judged as rm-metronome.timer."""
    try:
        p = parse(line)
    except ValueError as e:
        return str(e)
    now = time.time() if now is None else now
    if p["kind"] == "once":
        return None
    if p["kind"] == "hook":
        return _hook(p["hook"], settings)
    if p["kind"] == "role":
        t = _role_last(p["role"], state_path)
        if t is None:
            return "role %s has no recorded launch" % p["role"]
        if t < not_before:
            return _predates("role %s's last launch" % p["role"], now, not_before, p["max_age_s"])
        if now - t > p["max_age_s"]:
            return "role %s last launched %d s ago (max %d)" % (p["role"], now - t, p["max_age_s"])
        return None
    host = p.get("host")
    remote = _via(host, runner) is not runner
    runner = _via(host, runner)
    unit, owner = p["unit"], metronome_owner(p["unit"], phases)
    if owner:          # disabled on purpose at cutover; the metronome runs its work now
        unit = METRONOME_TIMER
    for verb, want in (("is-enabled", "enabled"), ("is-active", "active")):
        got = _systemctl(verb, unit, runner)
        if got != want:
            via = " (its phase %s owns %s)" % (owner, p["unit"]) if owner else ""
            return "%s: %s says %r, wanted %r%s" % (unit, verb, got, want, via)
    if p["max_age_s"] is None:   # a .path unit: enabled and armed is the promise; it fires only when asked
        return None
    if p["reading"]:
        try:
            mt = _remote_mtime(p["reading"], runner) if remote else os.path.getmtime(local_path(p["reading"]))
        except OSError as e:
            return "reading %s is absent%s" % (p["reading"], " (%s)" % e if remote else "")
        if mt is None:
            return "reading %s is absent on %s" % (p["reading"], game_names.show_machine(host))
        name = "reading %s" % p["reading"]
    else:
        mt = _timer_last(unit, runner)
        if mt is None:
            return "%s has no last firing" % unit
        name = "last firing of %s" % unit
        run = _on_demand_run(unit, mt, runner)
        if run:
            mt, name = run
    if mt - now > 300:
        return "%s is dated %d s in the future" % (name, mt - now)
    if mt < not_before:        # before the age test: a stale reading under a fresh commit is still a wait
        return _predates(name, now, not_before, p["max_age_s"])
    if now - mt > p["max_age_s"]:
        why = "%s is %d s old (max %d)" % (name, now - mt, p["max_age_s"])
        if p["reading"]:          # a run in flight excuses the firing's age, never a reading's
            return why
        flight = _in_flight(unit, mt, now, runner, not_before=not_before)
        if flight is True:
            return None
        if flight:
            return why + flight
        if _recently_finished(unit, mt, now, p["max_age_s"], runner, not_before=not_before):
            return None
        return why
    return None


SPAN_S = {"us": 1e-6, "ms": 1e-3, "s": 1, "min": 60, "h": 3600, "d": 86400, "w": 604800, "M": 2629800, "y": 31557600}
SPAN_RX = re.compile(r"(\d+(?:\.\d+)?)(us|ms|s|min|h|d|w|M|y)")
FINISHED_SUBSTATES = ("dead", "exited")


def _span_s(text):
    """systemd's time span ('1h', '1min 30s', '500ms') -> seconds | None (infinity, empty or unreadable)."""
    parts = (text or "").split()
    if not parts:
        return None
    total = 0.0
    for part in parts:
        m = SPAN_RX.fullmatch(part)
        if not m:
            return None
        total += float(m.group(1)) * SPAN_S[m.group(2)]
    return int(total) if total == int(total) else total


def _on_demand_run(timer, fired, runner):
    """A service that something else also starts (the pipeline starts rm-maturation-page.service on each change)
    restarts the timer's OnUnitInactiveSec countdown at the end of every run, so the timer may never fire while the
    work runs each minute (RIMMANDRAKE_ROUTE_WHOLE_JOBS_TO_ROOMY_MACHINE_STEVEDESKTOP_IDLE, 2026-12-10: "22820 s old"
    with the page built a minute before). -> (its start, a name) for the service's last run when that run has ended
    success and began after the firing | None: the firing is judged as before. A run in flight is `_in_flight`'s."""
    if not timer.endswith(".timer"):
        return None
    svc = (_systemctl_show(timer, "Triggers", runner).split() or [""])[0]
    if not svc.endswith(".service"):
        return None
    if _systemctl_show(svc, "SubState", runner) not in FINISHED_SUBSTATES:
        return None
    if _systemctl_show(svc, "Result", runner) != "success":
        return None
    start = _systemctl_show(svc, "ExecMainStartTimestamp", runner)
    if not start.isdigit() or int(start) <= fired:
        return None
    return int(start), "last run of %s (started after the timer's last firing)" % svc


def _in_flight(timer, fired, now, runner, not_before=0):
    """A timer cannot fire while its triggered service is still running (OnUnitInactiveSec), so the firing ages through
    a long run of a unit that works (BENCH_WIRE_BACKSTOP_STILL_ON_GOODBYE, 2026-12-06: an 812 s beat read as an outage;
    RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT, 2026-12-16: an on-demand run merged with a timer elapse
    280 s later). -> True: the run is in flight, inside its own finite TimeoutStartUSec (the hang guard systemd
    enforces) and started no earlier than `not_before` | a ' (...)' tail that says the run is past that timeout |
    None: no such run, or it cannot be read; the age is judged as before."""
    if not timer.endswith(".timer"):
        return None
    svc = (_systemctl_show(timer, "Triggers", runner).split() or [""])[0]
    if not svc.endswith(".service"):
        return None
    if _systemctl_show(svc, "SubState", runner) not in ("start", "running"):
        return None
    start = _systemctl_show(svc, "ExecMainStartTimestamp", runner)
    if not start.isdigit():
        return None
    start_t = int(start)
    if start_t <= 0 or start_t - now > 300:
        return None
    if not_before and start_t < not_before:
        return None
    limit = _span_s(_systemctl_show(svc, "TimeoutStartUSec", runner))
    if not limit:
        return None
    if now - start_t <= limit:
        return True
    return " (its run in flight is past its %d s timeout)" % limit


def _recently_finished(timer, fired, now, max_age_s, runner, not_before=0):
    """A long run (longer than max_age, inside its finite timeout) that ended Result=success leaves the timer in its
    OnUnitInactiveSec cooldown while LastTriggerUSec and ExecMainStartTimestamp are already older than max_age
    (RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT, 2026-12-16: 4809 s old 278 s after exit, 22 s before
    the next firing). -> True when the service finished cleanly at or after `fired`, within `max_age_s` of `now`,
    and began no earlier than `not_before`."""
    if not timer.endswith(".timer"):
        return False
    svc = (_systemctl_show(timer, "Triggers", runner).split() or [""])[0]
    if not svc.endswith(".service"):
        return False
    if _systemctl_show(svc, "SubState", runner) not in FINISHED_SUBSTATES:
        return False
    if _systemctl_show(svc, "Result", runner) != "success":
        return False
    start = _systemctl_show(svc, "ExecMainStartTimestamp", runner)
    exited = _systemctl_show(svc, "ExecMainExitTimestamp", runner)
    if not start.isdigit() or not exited.isdigit():
        return False
    start_t, exited_t = int(start), int(exited)
    if start_t <= 0 or exited_t < start_t or exited_t < fired:
        return False
    if not_before and start_t < not_before:
        return False
    if exited_t - now > 300:
        return False
    return now - exited_t <= max_age_s


def can_see(runner=subprocess.run):
    """Can this process ask systemd at all? A blind sweep must hold, never read every unit as dead."""
    try:
        r = runner(["systemctl", "--user", "is-system-running"], capture_output=True, text=True, timeout=30,
                   stdin=subprocess.DEVNULL)
    except Exception:  # noqa: BLE001
        return False
    return (r.stdout or "").strip() in ("running", "degraded", "starting", "initializing", "maintenance")


# The close gate off the pipeline host (design/specs/2026-11-24-live-gate-on-pipeline-host/boundary.md): a SteveDesktop
# helper closing an Archmagi promise read rm-metronome.timer as "not-found" here and was refused (2026-11-24).
DEADMAN_TIMER = "rm-deadman.timer"
LIVE_SSH_DEFAULT = "mandrake@archmagi-wsl"
LIVE_CLONE_DEFAULT = "~/rm/dispatch"
SSH_TIMEOUT_S = 90      # hang guard only (a read-only ssh + one live check: ~2 s measured 2026-11-24), far above a real call
_REMOTE_PY = ("import sys; sys.path.insert(0, 'src/RimMandrake/rimflow'); import live_line as L; "
              "r = L.check(sys.argv[1], not_before=float(sys.argv[2])); "
              "print('HOLDS' if r is None else ('NOTYET ' if L.not_yet(r) else 'WHY ') + ' '.join(str(r).split()))")


def pipeline_host_answers(runner=subprocess.run):
    """Is this machine the pipeline host? The deadman rechecks every promise where it runs, so there the local answer is final."""
    return _systemctl("is-enabled", DEADMAN_TIMER, runner) == "enabled"


def check_where_run(line, not_before=0, runner=subprocess.run, env=None):
    """-> None when the line holds where the pipeline runs, else why not. A local hold, or a local failure on the
    pipeline host, is the answer; off it, the host's own live_line.check decides, read-only over ssh."""
    why = check(line, not_before=not_before, runner=runner)
    env = os.environ if env is None else env
    target = env.get("RIMFLOW_LIVE_SSH", LIVE_SSH_DEFAULT)
    if why is None or not target or pipeline_host_answers(runner):
        return why
    import shlex
    clone = env.get("RIMFLOW_LIVE_CLONE", LIVE_CLONE_DEFAULT)
    cmd = "cd %s && python3 -B -c %s %s %s" % (clone, shlex.quote(_REMOTE_PY), shlex.quote(line),
                                                shlex.quote(repr(float(not_before or 0))))
    blind = "COULD NOT LOOK at the pipeline host %s (here: %s)" % (target, why)
    try:
        r = runner(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", target, cmd], capture_output=True,
                   text=True, timeout=SSH_TIMEOUT_S, stdin=subprocess.DEVNULL)
    except Exception as e:  # noqa: BLE001
        return "%s: %s" % (blind, type(e).__name__)
    if r.returncode != 0:
        return "%s: ssh exit %s" % (blind, r.returncode)
    last = next((s.strip() for s in reversed((r.stdout or "").splitlines()) if s.strip()), "")
    if last == "HOLDS":
        return None
    if last.startswith("NOTYET "):
        return NotYet("on %s: %s" % (target, last[7:]))
    if last.startswith("WHY "):
        return "on %s: %s" % (target, last[4:])
    return "%s: no verdict printed" % blind
