#!/usr/bin/env python3
"""outside_reviewer_keeper.py — keep the Archmagi Gemini outside reviewer running from a timer.

Page: design/specs/2026-12-05-outside-reviewer-keeper/boundary.md.
Item: RIMMANDRAKE_RUN_GEMINI_REVIEWER_ON_ARCHMAGI_BY_TIMER_NOT_BY_HAND.
Unit: src/RimMandrake/Utils/systemd/rm-outside-reviewer-keep.{service,timer}.

    outside_reviewer_keeper.py plan                 what one beat would do; writes nothing
    outside_reviewer_keeper.py tick [--apply]       one beat (the timer runs tick --apply)
    outside_reviewer_keeper.py run --unit <UNIT>    run one reviewer session in its own scratch clone

Exit codes (tick):
    0  healthy (reviewer live or launched cleanly)
    1  unexpected error or alarm could not be recorded
    2  unhealthy (signed out, could not look, or launch failed); one alarm raised
    3  paused by control store (pipe off)
"""
import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import time_budget  # noqa: E402

FAMILY = "outside_reviewer_keep"
FALLBACK_FAMILY = "outside_review_land"
SIGNAL = "outside_reviewer:down"
UNIT_PREFIX = "rm-gemini-outside-reviewer"
DEFAULT_AGY = os.path.expanduser("~/.local/bin/agy")
ROLE = "outside-reviewer"   # the reviewer's model lives in the control store: ./pipe model outside-reviewer


def __getattr__(name):
    """`DEFAULT_MODEL`: the reviewer's model, read from the control store at each access (role_models.py)."""
    if name == "DEFAULT_MODEL":
        return _role_model()
    raise AttributeError("module %r has no attribute %r" % (__name__, name))


def _role_model():
    import role_models as RM
    return RM.model(ROLE)
LIVE_STATES = frozenset(("active", "activating", "reloading"))

OK_RC = 0
ERROR_RC = 1
ALARM_RC = 2
PAUSED_RC = 3

REVIEWER_PROMPT = (
    "You are the outside reviewer of the RimMandrake repo. This checkout is yours alone. "
    "Read src/RimMandrake/rimflow/roles/outside_reviewer.md whole and do the review work that it describes "
    "(job kinds 1 through 5, in order: fresh reads of fixes, blind reviews of new machinery, scan of unread "
    "pipeline files, rulings digest, def audit; job kind 0 marked tickets are run separately by the Archmagi lane), "
    "one job after another, until no job is left for you. One fact differs from that page: you now run on "
    "Archmagi itself, in a WSL shell; every other rule of the page binds. Set RIMFLOW_SEAT=OUTSIDE_REVIEWER in "
    "each shell. Write the name of this machine, Archmagi, in the machine line of your first log entry."
)


def _iso(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def state_dir(override=None):
    if override:
        return Path(override)
    env_dir = os.environ.get("RM_OUTSIDE_REVIEWER_KEEP_DIR")
    if env_dir:
        return Path(env_dir)
    import doorbell
    return Path(doorbell.state_dir()) / FAMILY


def _real_state_dir():
    import doorbell
    return Path(doorbell.DEFAULT_STATE) / FAMILY


def agy_bin():
    found = shutil.which("agy")
    if found:
        return found
    return DEFAULT_AGY


def launch_family(control_mod):
    """Use outside_reviewer_keep when control.FAMILIES carries it; fall back on an older verified-pointer overlay."""
    if FAMILY in control_mod.FAMILIES:
        return FAMILY
    return FALLBACK_FAMILY


def _read_alarm_state(path):
    """Read alarm_state.json as a probe_result Answer (value | empty | could_not_look)."""
    import probe_result as PR
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return PR.empty()
    except OSError as exc:
        return PR.could_not_look(f"{path}: {exc}")
    try:
        data = json.loads(raw)
    except ValueError as exc:
        return PR.could_not_look(f"{path}: {exc}")
    if not isinstance(data, dict):
        return PR.could_not_look(f"{path}: expected JSON object")
    return PR.value(data)


def _write_json_atomic(path, payload):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"{p.name}.tmp.{os.getpid()}")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def _check_off():
    import control
    fam = launch_family(control)
    return control.blocked({"family": fam})


def _failure_detail(result):
    """Keep both output streams in the stored reason, with stderr last."""
    output = (result.stdout or "") + "\n" + (result.stderr or "")
    return " ".join(output.split())


def check_agy_signed_in(runner=subprocess.run, exe=None):
    """Read sign-in state first by running `agy models` and verifying exit code 0."""
    cmd = [exe or agy_bin(), "models"]
    try:
        res = runner(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=time_budget.CALL_S)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"agy models could not run: {exc}"
    if res.returncode != 0:
        detail = _failure_detail(res)
        suffix = f": {detail}" if detail else ""
        return False, f"agy models exited {res.returncode}{suffix}"
    return True, "agy models exited 0"


def parse_reviewer_units(stdout):
    """Parse `systemctl --user list-units --all --plain --no-legend --no-pager --full` output."""
    live = []
    failed = []
    for line in (stdout or "").splitlines():
        parts = line.split(maxsplit=4)
        if len(parts) < 4:
            continue
        unit, _load, active, _sub = parts[:4]
        if not unit.startswith(UNIT_PREFIX) or not unit.endswith(".service"):
            continue
        if active in LIVE_STATES:
            live.append(unit)
        elif active == "failed":
            failed.append(unit)
    return sorted(live), sorted(failed)


def read_reviewer_units(runner=subprocess.run):
    """-> (ok, live_units, failed_units, detail)."""
    argv = [
        "systemctl", "--user", "list-units", "--all", "--plain", "--no-legend", "--no-pager", "--full",
        UNIT_PREFIX + "*",
    ]
    try:
        res = runner(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=time_budget.CALL_S)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, [], [], f"systemctl list-units failed: {exc}"
    if res.returncode != 0:
        err = _failure_detail(res)
        return False, [], [], f"systemctl list-units exited {res.returncode}: {err}"
    live, failed = parse_reviewer_units(res.stdout)
    return True, live, failed, "ok"


def _reset_failed_units(units, runner=subprocess.run):
    if not units:
        return
    try:
        runner(["systemctl", "--user", "reset-failed", *units], stdin=subprocess.DEVNULL,
               capture_output=True, text=True, timeout=time_budget.CALL_S)
    except (OSError, subprocess.SubprocessError):
        pass


def build_launch_args(unit, model=None, state_override=None):
    """Arguments passed to control.launch_unit (never includes the launcher binary itself)."""
    model = model or _role_model()
    path_env = os.pathsep.join((os.path.expanduser("~/.local/bin"), os.environ.get("PATH", os.defpath)))
    # Keep failed units visible until the keeper can report and reset them.
    args = [
        "--user",
        "--description=Archmagi Gemini outside reviewer (" + unit + ")",
        "--setenv=PATH=" + path_env,
        "--setenv=PYTHONUNBUFFERED=1",
        "--setenv=RIMFLOW_SEAT=OUTSIDE_REVIEWER",
        "-p", "WorkingDirectory=" + REPO,
        "-p", "Nice=10",
        "--",
        sys.executable,
        os.path.abspath(__file__),
        "run",
        "--unit", unit,
        "--model", model,
    ]
    if state_override:
        args.extend(["--state-dir", str(state_override)])
    return args


def _default_launch(args, spec):
    import control
    spec = dict(spec, family=launch_family(control))
    return control.launch_unit(
        args,
        spec,
        capture_output=True,
        text=True,
        timeout=time_budget.CALL_S,
        stdin=subprocess.DEVNULL,
    )


def _default_signal(why, now, sdir=None):
    import incident
    import refusal_contract
    with open(refusal_contract.SCHEDULE, encoding="utf-8") as fh:
        sch = json.load(fh)
    told_path = None
    if sdir is not None and os.path.realpath(str(sdir)) != os.path.realpath(str(_real_state_dir())):
        if not os.environ.get("RM_OPS_WATCH_DIR"):
            Path(sdir).mkdir(parents=True, exist_ok=True)
            told_path = str(Path(sdir) / "told.jsonl")
    if not incident.signal(sch, SIGNAL, why, now, path=told_path):
        raise RuntimeError("incident ledger is off or route contains signal")
    return True


def plan(fx=None, now=None, model=None):
    """Pure/injectable plan for one beat. Reads switches, then `agy models`, then live reviewer units."""
    model = model or _role_model()
    fx = fx if fx is not None else {}
    now = time.time() if now is None else float(now)
    runner = fx.get("runner", subprocess.run)
    off_fn = fx.get("off", _check_off)

    try:
        off_why = off_fn()
    except Exception as exc:  # noqa: BLE001 — unreadable switches stop launching
        off_why = f"control store unreadable: {type(exc).__name__}: {exc}"
    if off_why:
        return {
            "at": now,
            "at_iso": _iso(now),
            "action": "paused",
            "status": "paused",
            "cause": "paused",
            "why": str(off_why),
            "signed_in": None,
            "live_units": [],
            "failed_units": [],
            "unit": None,
            "alarm": False,
            "healthy": True,
        }

    signed_in, agy_detail = check_agy_signed_in(runner=runner, exe=fx.get("agy"))
    if not signed_in:
        return {
            "at": now,
            "at_iso": _iso(now),
            "action": "alarm",
            "status": "signed_out",
            "cause": "signed_out",
            "why": f"outside reviewer cannot start on Archmagi: {agy_detail}",
            "signed_in": False,
            "live_units": [],
            "failed_units": [],
            "unit": None,
            "alarm": True,
            "healthy": False,
        }

    ok_units, live_units, failed_units, unit_detail = read_reviewer_units(runner=runner)
    if not ok_units:
        return {
            "at": now,
            "at_iso": _iso(now),
            "action": "alarm",
            "status": "could_not_look",
            "cause": "could_not_look",
            "why": f"outside reviewer state unreadable on Archmagi: {unit_detail}",
            "signed_in": True,
            "live_units": [],
            "failed_units": [],
            "unit": None,
            "alarm": True,
            "healthy": False,
        }

    if live_units:
        return {
            "at": now,
            "at_iso": _iso(now),
            "action": "none",
            "status": "live",
            "cause": None,
            "why": f"reviewer already live: {', '.join(live_units)}",
            "signed_in": True,
            "live_units": live_units,
            "failed_units": failed_units,
            "unit": live_units[0],
            "alarm": False,
            "healthy": True,
        }

    unit = f"{UNIT_PREFIX}-{int(now)}"
    has_failed = bool(failed_units)
    why = (
        f"previous reviewer unit failed ({', '.join(failed_units)}); planning restart as {unit}"
        if has_failed
        else f"no reviewer unit live and agy signed in; planning start of {unit}"
    )
    return {
        "at": now,
        "at_iso": _iso(now),
        "action": "start",
        "status": "would_start",
        "cause": "failed_unit" if has_failed else None,
        "why": why,
        "signed_in": True,
        "live_units": [],
        "failed_units": failed_units,
        "unit": unit,
        "model": model,
        "alarm": has_failed,
        "healthy": not has_failed,
    }


def _record_alarm(alarm_state, why, now, alarm_fn):
    """Deduplicate into one open alarm until cleared by a healthy beat. -> (new_state, alarm_error)."""
    was_open = bool(alarm_state.get("open"))
    trips = int(alarm_state.get("trips", 0)) + 1
    first_at = alarm_state.get("first_at") if was_open else _iso(now)
    err = None
    signalled = False
    if not was_open:
        try:
            alarm_fn(why, now)
            signalled = True
        except Exception as exc:  # noqa: BLE001
            err = f"{type(exc).__name__}: {exc}"
    new_state = {
        "open": True,
        "first_at": first_at,
        "last_at": _iso(now),
        "trips": trips,
        "why": why,
        "signalled": signalled or bool(alarm_state.get("signalled")),
    }
    if err:
        new_state["alarm_error"] = err
    return new_state, err


def _over_line():
    """-> (over, why) of this machine's load line, the hand launch's reading; (None, cause) when it cannot be read."""
    try:
        import machine_line as ML
        return ML.over_line(ML.read_local())
    except Exception as exc:  # noqa: BLE001  could not look: said, and the start goes on
        return None, "%s: %s" % (type(exc).__name__, exc)


def review_request(model=None, items=None):
    """A generic reviewer is independent only after reading that no fix-close read is waiting."""
    model = model or _role_model()
    req=dict(item='outside-reviewer:Archmagi',kind='review',family=FAMILY,needs='offline',
             provider_order='gemini',model=model,keep_model=True,pins={'machine':'Archmagi'},work='pipeline')
    import fresh_reader as FR
    try:
        if items is None:
            import model as LM
            items=LM.replay(LM.read()).items
        for iid,it in sorted(items.items()):
            state=it.get('state') if isinstance(it,dict) else it.state
            if state is None: raise ValueError('state of '+iid)
            if state in ('done','dropped','superseded') or not FR.is_reader(it): continue
            title=it.get('title') if isinstance(it,dict) else it.title
            paths,sha,maker=FR.parse_title(title)
            req.update(kind='fresh_reader',fix_kind='repair',parent_unit=maker,
                       fix_impact={'unread':['dependencies of fix '+str(sha or iid)]})
            return req
        req['independent_review']=True
    except Exception as exc:
        req['impact']={'unread':['reviewer close-gating queue: '+str(exc)]}
    return req


def tick(apply=False, state_dir_override=None, state_dir=None, fx=None, now=None, model=None):
    """Run one keeper beat. -> (exit_code, record)."""
    model = model or _role_model()
    fx = fx if fx is not None else {}
    now = time.time() if now is None else float(now)
    sdir = globals()["state_dir"](state_dir if state_dir is not None else state_dir_override)
    runner = fx.get("runner", subprocess.run)
    launch_fn = fx.get("launch", _default_launch)
    alarm_fn = fx.get("alarm", lambda why, ts: _default_signal(why, ts, sdir=sdir))

    rec = plan(fx=fx, now=now, model=model)
    alarm_path = sdir / "alarm_state.json"
    alarm_ans = _read_alarm_state(alarm_path)
    prev_alarm = alarm_ans.value if alarm_ans.kind == "value" else {"open": False, "trips": 0}

    if not apply:
        rec["alarm_open"] = bool(prev_alarm.get("open"))
        rec["alarm_trips"] = int(prev_alarm.get("trips", 0))
        if rec["action"] == "paused":
            return PAUSED_RC, rec
        if rec["action"] == "alarm":
            return ALARM_RC, rec
        return OK_RC, rec

    alarm_err = None
    if rec["action"] == "paused":
        rec["alarm_open"] = bool(prev_alarm.get("open"))
        rec["alarm_trips"] = int(prev_alarm.get("trips", 0))
        _write_json_atomic(sdir / "reading.json", rec)
        _write_json_atomic(sdir / "healthy.json", rec)
        return PAUSED_RC, rec

    if rec["action"] == "alarm":
        new_alarm, alarm_err = _record_alarm(prev_alarm, rec["why"], now, alarm_fn)
        _write_json_atomic(alarm_path, new_alarm)
        rec["alarm_open"] = True
        rec["alarm_trips"] = new_alarm["trips"]
        if alarm_err:
            rec["alarm_error"] = alarm_err
        _write_json_atomic(sdir / "reading.json", rec)
        return ERROR_RC if alarm_err else ALARM_RC, rec

    if rec["action"] == "none":
        cleared = {"open": False, "trips": 0, "cleared_at": _iso(now), "why": rec["why"]}
        _write_json_atomic(alarm_path, cleared)
        rec["alarm_open"] = False
        rec["alarm_trips"] = 0
        _write_json_atomic(sdir / "reading.json", rec)
        _write_json_atomic(sdir / "healthy.json", rec)
        return OK_RC, rec

    # Every actual reviewer start joins the same router queue. Off preserves the keeper's earlier behaviour.
    import waiting_starts as WS
    p = fx.get("waiting_policy") if "waiting_policy" in fx else WS.policy()
    if p.get("enabled"):
        import work_router as WR
        req = review_request(model, fx.get("items"))
        route = fx["route"](req) if "route" in fx else WR.route_start(req, binds=True)
        if not route.get("provider"):
            rec.update(status="waiting", action="wait", why=route.get("why") or "waiting for the work router",
                       alarm=False, healthy=True)
            _write_json_atomic(sdir / "reading.json", rec)
            return OK_RC, rec
        rec["router_request"] = req
    else:
        # With the policy off no router reads the machine, and the keeper started a reviewer at every beat whatever the
        # load: 10 in a row on Archmagi (2026-12-13, 12:55 to 3:40 AM PST) while the machine's load line refused
        # Pyrelands' fixer at every tick for 151 minutes. The line is a brake on every launch on the machine, so the
        # keeper reads it as a hand launch does (machine_line.over_line). A load that cannot be read is no verdict.
        over, load_why = fx["over_line"]() if "over_line" in fx else _over_line()
        if over:
            rec.update(status="waiting", action="wait", alarm=False, healthy=True,
                       why="the machine is at or over its load line, so no reviewer starts at this beat: %s" % load_why)
            _write_json_atomic(sdir / "reading.json", rec)
            return OK_RC, rec

    # action == "start"
    had_failed = bool(rec.get("failed_units"))
    if had_failed:
        _reset_failed_units(rec["failed_units"], runner=runner)

    unit = rec["unit"]
    launch_args = build_launch_args(
        unit,
        model=model,
        state_override=str(sdir) if (state_dir is not None or state_dir_override is not None) else None,
    )
    spec = {"family": FAMILY, "unit": unit}
    launch_ok = False
    launch_detail = ""
    try:
        res = launch_fn(launch_args, spec)
        if getattr(res, "refused", False):
            launch_detail = f"launch refused: {getattr(res, 'why', None) or 'control refused'}"
        elif res.returncode != 0:
            msg = _failure_detail(res)
            launch_detail = f"launch exited {res.returncode}: {msg}"
        else:
            launch_ok = True
    except Exception as exc:  # noqa: BLE001
        launch_detail = f"launch raised {type(exc).__name__}: {exc}"

    if not launch_ok:
        rec["status"] = "launch_failed"
        rec["cause"] = "launch_failed"
        rec["why"] = f"outside reviewer is stopped on Archmagi and failed to start ({unit}): {launch_detail}"
        rec["alarm"] = True
        rec["healthy"] = False
        new_alarm, alarm_err = _record_alarm(prev_alarm, rec["why"], now, alarm_fn)
        _write_json_atomic(alarm_path, new_alarm)
        rec["alarm_open"] = True
        rec["alarm_trips"] = new_alarm["trips"]
        if alarm_err:
            rec["alarm_error"] = alarm_err
        _write_json_atomic(sdir / "reading.json", rec)
        return ERROR_RC if alarm_err else ALARM_RC, rec

    if rec.get("router_request"):
        WS.started("outside-reviewer:Archmagi", unit, "Archmagi")
    rec["status"] = "started"
    if had_failed:
        # Raise one alarm for the stopped/failed previous unit; withhold healthy.json until a healthy run is seen.
        why = f"outside reviewer unit failed ({', '.join(rec['failed_units'])}); restarted as {unit}"
        rec["why"] = why
        rec["alarm"] = True
        rec["healthy"] = False
        new_alarm, alarm_err = _record_alarm(prev_alarm, why, now, alarm_fn)
        _write_json_atomic(alarm_path, new_alarm)
        rec["alarm_open"] = True
        rec["alarm_trips"] = new_alarm["trips"]
        if alarm_err:
            rec["alarm_error"] = alarm_err
        _write_json_atomic(sdir / "reading.json", rec)
        return ERROR_RC if alarm_err else ALARM_RC, rec

    cleared = {"open": False, "trips": 0, "cleared_at": _iso(now), "why": f"started {unit}"}
    _write_json_atomic(alarm_path, cleared)
    rec["alarm_open"] = False
    rec["alarm_trips"] = 0
    rec["healthy"] = True
    rec["why"] = f"started {unit}"
    _write_json_atomic(sdir / "reading.json", rec)
    _write_json_atomic(sdir / "healthy.json", rec)
    return OK_RC, rec


def _default_make_clone(unit):
    env = dict(os.environ)
    env["RM_SEAT"] = "BENCH"
    name = unit.removeprefix("rm-")
    cmd = [
        sys.executable,
        os.path.join(UTILS, "scratch_clone.py"),
        "clone",
        "outside reviewer (Gemini agy) on Archmagi",
        "--name", name,
        "--slim",
        "--fetch",
    ]
    res = subprocess.run(cmd, cwd=REPO, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                         timeout=time_budget.LAUNCH_S)
    if res.returncode != 0:
        err = _failure_detail(res)
        raise RuntimeError(f"scratch_clone.py exited {res.returncode}: {err}")
    lines = [ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip()]
    clone = lines[-1] if lines else ""
    if not clone or not os.path.isdir(clone):
        raise RuntimeError(f"scratch_clone.py returned missing clone path: {clone!r}")
    return clone


def _default_return_clone(clone_path, unit):
    import clone_park
    import run_store

    saved = {}
    try:
        path = Path(clone_path)
        resolved = path.resolve()
        import work_disk     # the scratch folder on either disk (design/specs/2026-12-11-stevedesktop-two-disks/)
        roots = [r.resolve() for r in work_disk.scratch_roots()]
        if (path.is_symlink() or not any(resolved.is_relative_to(r) for r in roots)
                or not (resolved / ".git").is_dir() or (resolved / ".git").is_symlink()):
            return {"status": "kept", "reason": "path is outside scratch clones"}
        effects = run_store.Effects({}, run_store.Store())
        bundle = effects.bundle_clone(unit, str(resolved), upstream="origin/main")
        if bundle:
            saved["bundle"] = bundle
        why = clone_park.remove_tree(str(resolved))
        if why:
            return dict(saved, status="kept", reason=f"removal failed: {why}")
        return dict(saved, status="freed")
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        return dict(saved, status="kept", reason=str(exc))


def run_reviewer(unit, state_dir_override=None, state_dir=None, model=None,
                 make_clone=None, return_clone=None, runner=None, now_fn=time.time, exe=None):
    """Run one outside-reviewer agy session in a fresh scratch clone of its own and return the clone on exit."""
    model = model or _role_model()
    import job_clone_return

    sdir = globals()["state_dir"](state_dir if state_dir is not None else state_dir_override)
    runs_dir = sdir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    log_path = runs_dir / f"{unit}.log"
    started_at = float(now_fn())
    clone_fn = make_clone or _default_make_clone
    ret_fn = return_clone or _default_return_clone

    clone = None
    rc = ERROR_RC
    error = None
    clone_return = None
    try:
        clone = clone_fn(unit)
        env = dict(os.environ)
        env["RIMFLOW_SEAT"] = "OUTSIDE_REVIEWER"
        env["RM_ROLE_UNIT"] = unit
        env["PATH"] = os.pathsep.join((os.path.expanduser("~/.local/bin"), env.get("PATH", os.defpath)))
        argv = [
            exe or agy_bin(),
            "--print", REVIEWER_PROMPT,
            "--model", model,
            "--dangerously-skip-permissions",
            "--output-format", "text",
        ]
        if runner is not None:
            res = runner(argv, cwd=clone, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                         timeout=job_clone_return.WHOLE_JOB_HANG_S)
            rc = int(res.returncode)
            log_path.write_text((res.stdout or "") + (res.stderr or ""), encoding="utf-8")
        else:
            with log_path.open("w", encoding="utf-8") as logf:
                res = subprocess.run(
                    argv,
                    cwd=clone,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=logf,
                    stderr=subprocess.STDOUT,
                    timeout=job_clone_return.WHOLE_JOB_HANG_S,
                )
                rc = int(res.returncode)
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
        rc = ERROR_RC
    finally:
        if clone:
            clone_return = ret_fn(clone, unit)

    ended_at = float(now_fn())
    record = {
        "unit": unit,
        "model": model,
        "clone": clone,
        "log": str(log_path),
        "started_at": started_at,
        "started_iso": _iso(started_at),
        "ended_at": ended_at,
        "ended_iso": _iso(ended_at),
        "rc": rc,
        "error": error,
        "clone_return": clone_return,
    }
    import waiting_starts as WS
    cause = WS.freeze_cause(unit)
    if rc != 0 and cause:
        record.update(system_failure=True, cause=cause)
    if WS.policy().get("enabled"):
        WS.ended(unit)
    _write_json_atomic(sdir / "last_run.json", record)
    return rc, record


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_plan = sub.add_parser("plan", help="show what one beat would do; writes nothing")
    p_plan.add_argument("--model", default=None, help="default: ./pipe model outside-reviewer")
    p_plan.add_argument("--state-dir")
    p_tick = sub.add_parser("tick", help="run one keeper beat")
    p_tick.add_argument("--apply", action="store_true", help="launch unit, write readings, raise/clear alarm")
    p_tick.add_argument("--model", default=None, help="default: ./pipe model outside-reviewer")
    p_tick.add_argument("--state-dir")
    p_run = sub.add_parser("run", help="run one reviewer session in a scratch clone of its own")
    p_run.add_argument("--unit", required=True)
    p_run.add_argument("--model", default=None, help="default: ./pipe model outside-reviewer")
    p_run.add_argument("--state-dir")
    args = ap.parse_args(argv)

    if args.cmd == "plan":
        rc, rec = tick(apply=False, state_dir=args.state_dir, model=args.model)
        print(json.dumps(rec, indent=2, sort_keys=True))
        return rc
    if args.cmd == "tick":
        rc, rec = tick(apply=args.apply, state_dir=args.state_dir, model=args.model)
        print("outside_reviewer_keeper: %s: %s" % (rec["status"], rec["why"]))
        return rc
    rc, rec = run_reviewer(unit=args.unit, state_dir=args.state_dir, model=args.model)
    print("outside_reviewer_keeper run: unit=%s rc=%d clone=%s" % (rec["unit"], rc, rec["clone"]))
    return rc


if __name__ == "__main__":
    sys.exit(main())
