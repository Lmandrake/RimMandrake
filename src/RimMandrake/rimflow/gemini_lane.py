#!/usr/bin/env python3
"""Antigravity (`agy`) transport for the Archmagi Workshop lane (Gemini and Claude models)."""
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

_UTILS = str(Path(__file__).resolve().parent.parent / "Utils")
if _UTILS not in sys.path:
    sys.path.insert(0, _UTILS)

ROLE = "gemini-lane"    # the lane's default model lives in the control store: ./pipe model gemini-lane (role_models.py)


def __getattr__(name):
    """`DEFAULT_MODEL`: the lane's default model, read from the control store at each access; never a constant."""
    if name == "DEFAULT_MODEL":
        import role_models as RM
        return RM.model(ROLE)
    raise AttributeError("module %r has no attribute %r" % (__name__, name))
POOL = "agy"
CLAUDE_POOL = "agy claude+gpt"
AUGUR_POOL_MAP = {"gemini models": POOL, "claude and gpt models": CLAUDE_POOL}
WORK_DESKTOP = "Work Desktop"
WORKER = Path("infrastructure/agents/gemini_worker")

# Model catalog fixture for offline simulations.
KNOWN_GEMINI_MODELS = frozenset((
    "gemini-4-neon-high", "gemini-4-neon-xhigh", "gemini-4-neon-medium", "gemini-4-neon-low",
    "gemini-4-carbon-high", "gemini-4-carbon-medium", "gemini-4-carbon-low",
    "gemini-4-hydrogen-high", "gemini-4-hydrogen-xhigh", "gemini-4-hydrogen-medium", "gemini-4-hydrogen-low",
))
KNOWN_CLAUDE_MODELS = frozenset((
    "claude-opus-5-5-low", "claude-opus-5-5-medium", "claude-opus-5-5-high",
    "claude-sonnet-5-5-low", "claude-sonnet-5-5-medium", "claude-sonnet-5-5-high",
))
KNOWN_MODELS = KNOWN_GEMINI_MODELS | KNOWN_CLAUDE_MODELS
_LISTED_CACHE = None


def account(pool=POOL):
    return {"account": pool, "hosts": ["Archmagi", WORK_DESKTOP], "left": None, "reset": None,
            "budget_basis": "one Claude Max account"}


def is_claude_model(model):
    return bool(isinstance(model, str) and model.startswith("claude-"))


def pool_of(model):
    return CLAUDE_POOL if is_claude_model(model) else POOL


def parse_agy_models(text):
    """Parse runnable gemini-/claude- model IDs from `agy models` stdout, excluding orchestrators."""
    models = set()
    for line in re.split(r"[\r\n]+", text or ""):
        parts = line.strip().split()
        if not parts:
            continue
        token = parts[0]
        if re.fullmatch(r"(?:gemini|claude)-[a-z0-9-]+", token) and "orchestrator" not in token:
            models.add(token)
    return frozenset(models)


def listed_models_reading(*, runner=None, refresh=False):
    """Read runnable models from `agy models` as a probe_result Answer."""
    global _LISTED_CACHE
    import probe_result as PR

    if runner is None:
        import test_process
        if test_process.under_test() or os.environ.get(test_process.DOOR_MARK):
            return PR.empty()
        if _LISTED_CACHE is not None and not refresh:
            return PR.value(_LISTED_CACHE)
        exe = shutil.which("agy") or os.path.expanduser("~/.local/bin/agy")
        if not os.path.exists(exe):
            return PR.empty()
        import time_budget
        try:
            res = subprocess.run([exe, "models"], stdin=subprocess.DEVNULL, capture_output=True,
                                 text=True, timeout=time_budget.CALL_S)
        except (OSError, subprocess.SubprocessError) as exc:
            return PR.could_not_look(f"agy models failed: {exc}")
        if res.returncode != 0:
            return PR.could_not_look(f"agy models exited {res.returncode}")
        _LISTED_CACHE = parse_agy_models(res.stdout)
        return PR.value(_LISTED_CACHE)
    res = runner(["agy", "models"], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if res.returncode != 0:
        return PR.could_not_look(f"agy models exited {res.returncode}")
    return PR.value(parse_agy_models(res.stdout))


def listed_models(*, runner=None, refresh=False):
    """Read runnable models from `agy models`. Returns None under tests or if `agy` is unavailable."""
    reading = listed_models_reading(runner=runner, refresh=refresh)
    return reading.value if reading.kind == "value" else None


def usable_model(model, *, listed=None):
    if not isinstance(model, str) or not re.fullmatch(r"(?:gemini|claude)-[a-z0-9-]+", model):
        return False
    if "orchestrator" in model:
        return False
    if listed is None:
        import test_process

        if test_process.under_test() or os.environ.get(test_process.DOOR_MARK):
            listed = KNOWN_MODELS
        else:
            listed = listed_models(refresh=True)
    return listed is not None and model in listed


def augur_snapshot_path():
    for env_key in ("AUGUR_SNAPSHOT", "AUGUR_LIVE_DIR", "AUGUR_HOME", "AGENT_STORAGE_ROOT", "RM_DATA_ROOT"):
        if os.environ.get(env_key, "").strip():
            import augur_snapshot as AS
            return AS.snapshot_path()
    wsl_root = Path("/mnt/d/ClaudeWork")
    if wsl_root.is_dir():
        return wsl_root / "augur" / "live" / "snapshot.json"
    return Path.home() / "ClaudeWork" / "augur" / "live" / "snapshot.json"


def read_augur_pools(now, *, snapshot_path=None):
    """Read both Antigravity pools (`agy` and `agy claude+gpt`) from Augur's live snapshot."""
    import account_plan as AP

    if snapshot_path is None:
        import test_process
        if test_process.under_test() or os.environ.get(test_process.DOOR_MARK):
            return {}
        snapshot_path = augur_snapshot_path()
    path = Path(snapshot_path)
    if not path.is_file():
        return {}
    snap = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(snap, dict):
        raise ValueError(f"{path} has no snapshot object")
    ag = (snap.get("fleet") or {}).get("antigravity")
    if not isinstance(ag, dict):
        return {}
    rows = ag.get("rows")
    if not isinstance(rows, list) or not rows:
        return {}
    valid_until = snap.get("valid_until")
    snap_stale = type(valid_until) in (int, float) and math.isfinite(valid_until) and now > valid_until
    grouped = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        pool_key = AUGUR_POOL_MAP.get(str(row.get("pool") or "").strip().lower())
        if not pool_key:
            continue
        entry = grouped.setdefault(pool_key, {})
        window = str(row.get("window") or "").strip().lower()
        left = row.get("left_pct")
        resets_at = row.get("resets_at")
        measured_at = row.get("measured_at")
        if type(measured_at) in (int, float) and math.isfinite(measured_at):
            prev = entry.get("measured_at")
            entry["measured_at"] = measured_at if prev is None else min(prev, measured_at)
        if window == "weekly":
            if type(left) in (int, float) and math.isfinite(left):
                entry["week_pct_left"] = float(left)
            if type(resets_at) in (int, float) and math.isfinite(resets_at):
                entry["week_resets_at"] = AP.iso(resets_at)
        elif window in ("five hour", "5h"):
            if type(left) in (int, float) and math.isfinite(left):
                entry["session_pct_left"] = float(left)
            if type(resets_at) in (int, float) and math.isfinite(resets_at):
                entry["session_resets_at"] = AP.iso(resets_at)
    import augur_snapshot as AS

    out = {}
    for pool_key, entry in grouped.items():
        measured = entry.get("measured_at")
        age_s = (now - measured) if measured is not None else None
        stale = bool(snap_stale or age_s is None or not -60 <= age_s <= AS.DEFAULT_MAX_AGE_S)
        out[pool_key] = {
            "source": "MEASURED" if "week_pct_left" in entry else "UNMEASURED",
            "week_pct_left": entry.get("week_pct_left"),
            "week_resets_at": entry.get("week_resets_at"),
            "session_pct_left": entry.get("session_pct_left"),
            "session_resets_at": entry.get("session_resets_at"),
            "age_min": round(max(0.0, age_s) / 60, 1) if age_s is not None else None,
            "stale": stale,
            "why": "Antigravity quota reading is stale" if stale else "",
        }
    return out


def advice(now=None):
    """-> {"state": OK | LINE | UNMEASURED, "why": one line}: the account plan's answer for the Gemini pool
    (`./acct can-use agy`), the door that paces Codex (codex_advice.advice) read for Gemini. OK: the pool is over its
    leave line; LINE: at or under it; UNMEASURED: no plan step, no reading, or the plan could not be read."""
    if os.environ.get("RM_UNDER_SELFTEST") and not os.environ.get("RM_ACCOUNT_PLAN_DIR"):
        return {"state": "UNMEASURED", "why": "selftest child: the live account plan is not read"}
    import account_plan as AP
    try:
        rc, line = AP.meter_answer(AP.AGY, now)
    except Exception as e:  # noqa: BLE001  a gate that broke is could not look, by name
        return {"state": "UNMEASURED", "why": "COULD NOT LOOK: the account plan broke (%s: %s)" % (type(e).__name__, e)}
    return {"state": {AP.OK: "OK", AP.NO: "LINE"}.get(rc, "UNMEASURED"), "why": line}


def pool_room_refusal(pool, pools, now):
    """Return a refusal reason if `pool` has a fresh MEASURED exhausted weekly or 5-hour window, else None."""
    import account_plan as AP

    row = (pools or {}).get(pool)
    if not row:
        return None
    reading = AP.reading(row, now)
    if reading["ok"] and reading["left"] <= 0:
        return f"{pool} has 0% weekly allowance left"
    closed = AP.closed_short_window(row, now)
    if closed is not None:
        return AP.short_window_reason(pool, closed)
    return None


def desktop_room(root, now=None):
    from account_plan import NOTICE_FRESH_S

    now = time.time() if now is None else now
    try:
        room = json.loads((Path(root) / WORKER / "whole_job_room.json").read_text())
    except (OSError, ValueError) as exc:
        return {"why": f"worker has not confirmed whole-job pickup ({exc})"}
    if not isinstance(room, dict):
        return {"why": "the Work Desktop whole-job reading is not an object"}
    at = room.get("at")
    if type(at) not in (int, float) or not 0 <= now - at <= NOTICE_FRESH_S:
        # a busy worker advertises once per free slot, so in a long pass the file ages; a claim record of the worker
        # within the same window is its sign of life (2026-12-07: stale at 02:17 PST, claims at 01:59 and 02:14)
        alive = last_claim_at(root)
        if type(at) not in (int, float) or alive is None or not 0 <= now - alive <= NOTICE_FRESH_S:
            return {"why": "the Work Desktop whole-job reading is stale"}
    if room.get("protocol") != 1 or room.get("ready") is not True:
        return {"why": room.get("why") or "the Work Desktop worker cannot take a whole job"}
    return {"load": room.get("load"), "cores": room.get("cores"), "why": None}


def last_claim_at(root):
    """-> the epoch of the newest record in the worker's published claims.jsonl, or None when there is none or the file
    cannot be read (then the room's own time decides)."""
    from datetime import datetime

    path = Path(root) / "infrastructure" / "state" / "gemini_worker" / "claims.jsonl"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        if not line.strip():
            continue
        try:
            return datetime.fromisoformat(str(json.loads(line).get("time")).replace("Z", "+00:00")).timestamp()
        except (ValueError, AttributeError):
            return None
    return None


def desktop_job(attempt):
    from codex_host import valid_attempt

    if not valid_attempt(attempt):
        raise ValueError("invalid Work Desktop attempt")
    return WORKER / "jobs" / attempt


_STATUS_LAST_PASS_RX = re.compile(r"(?im)^\s*-\s*\*\*Last pass:\*\*\s*(.+?)\s*$")
_PACIFIC_PASS_RX = re.compile(
    r"^(\d{4}-\d{2}-\d{2})\s+(\d{2}):(\d{2})(?::(\d{2}))?\s+(PST|PDT|UTC)$"
)
_ISO_PASS_RX = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")


def parse_status_last_pass(text):
    """Parse `- **Last pass:** ...` from `infrastructure/agents/gemini_worker/STATUS.md` -> epoch float or None."""
    from datetime import datetime, timedelta, timezone

    if not text:
        return None
    match = _STATUS_LAST_PASS_RX.search(text)
    if not match:
        return None
    raw = match.group(1).strip()
    pm = _PACIFIC_PASS_RX.match(raw)
    if pm:
        tz_map = {"PST": timezone(timedelta(hours=-8)), "PDT": timezone(timedelta(hours=-7)), "UTC": timezone.utc}
        ymd, hh, mm, ss, tz_name = pm.groups()
        y, mo, d = (int(part) for part in ymd.split("-"))
        return datetime(y, mo, d, int(hh), int(mm), int(ss or 0), tzinfo=tz_map[tz_name]).timestamp()
    if _ISO_PASS_RX.match(raw):
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
    return None


def _desktop_last_pass_from_git(git):
    """Read the Work Desktop worker's newest pass epoch on origin/main from STATUS.md and the newest advertise commit."""
    candidates = []
    status_read = git("show", f"origin/main:{WORKER}/STATUS.md")
    if status_read.returncode == 0:
        ts = parse_status_last_pass(status_read.stdout)
        if ts is not None:
            candidates.append(ts)
    adv_read = git("log", "-n", "1", "--grep=^gemini-worker: advertise", "--format=%ct", "origin/main")
    if adv_read.returncode == 0:
        lines = (adv_read.stdout or "").strip().splitlines()
        if lines and lines[0].strip().isdigit():
            candidates.append(float(lines[0].strip()))
    return max(candidates) if candidates else None


def desktop_send(_host, packet):
    import effort as EF
    import list_dispatch as LD
    from whole_jobs import job_prompt, room_refusal, unit_of

    root = Path(LD.REPO)
    why = room_refusal(LD.load_cfg(), desktop_room(root))
    if why:
        return 75, why, None
    out_packet = dict(packet)
    if out_packet.get("provider") == "gemini" and not (
            out_packet.get("model") and is_claude_model(out_packet["model"]) and usable_model(out_packet["model"])):
        rm, reff, rerr = EF.resolve_model("gemini", out_packet.get("model"), out_packet.get("effort"))
        if rerr is None:
            out_packet["model"] = rm
            out_packet["effort"] = reff
    folder = desktop_job(out_packet["attempt"])
    (root / folder).mkdir(parents=True, exist_ok=True)
    files = {"item.txt": out_packet["item"] + "\n", "prompt.md": job_prompt(out_packet, desktop=True),
             "request.json": json.dumps(out_packet, indent=2) + "\n"}
    for name, content in files.items():
        path = root / folder / name
        with path.open("x", encoding="utf-8") as out:
            out.write(content)
    answer = subprocess.run(["./publish", "-m", f"Route {packet['item']} to Work Desktop",
                             *(str(folder / name) for name in files)], cwd=root, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, timeout=LD.LAUNCH_TIMEOUT_S)
    if answer.returncode:
        return answer.returncode, (answer.stderr or answer.stdout).strip(), None
    return 0, "the job folder reached the worker's queue", unit_of(packet)


def desktop_read(_host, attempt):
    from codex_host import SSH_READ_S
    import job_result as JR
    import list_dispatch as LD

    folder = desktop_job(attempt)
    git = lambda *args: subprocess.run(["git", *args], cwd=LD.REPO, stdin=subprocess.DEVNULL,
                                       capture_output=True, text=True, timeout=SSH_READ_S)
    try:
        fetched = git("fetch", "--quiet", "origin", "main")
        if fetched.returncode:
            detail = JR.plain_cause(fetched.stderr) or "git fetch from origin/main failed"
            raise OSError(f"git fetch from origin/main failed for {WORK_DESKTOP} receipt ({detail})")
        read = git("show", f"origin/main:{folder}/receipt.json")
        if read.returncode:
            detail = JR.plain_cause(read.stderr) or f"git repository origin/main does not have {folder}/receipt.json"
            # origin/main was read and holds no receipt: the worker has not picked the attempt up (no_receipt), which
            # codex_lane.retire_closed_unpicked and codex_lane.desktop_awaiting_pass read; a failed fetch above stays a
            # plain could-not-look. A job folder that is not on origin/main either never reached the worker's queue
            # (no_folder: codex_lane.sync_host_results).
            folder_read = git("cat-file", "-e", f"origin/main:{folder}/request.json")
            last_pass = _desktop_last_pass_from_git(git)
            return {"alive": None, "no_receipt": True, "no_folder": folder_read.returncode != 0,
                    "worker_last_pass": last_pass,
                    "why": JR.not_read(f"{WORK_DESKTOP} receipt is not on origin/main ({detail})")}
        row = json.loads(read.stdout)
        if not isinstance(row, dict) or row.get("attempt") != attempt or row.get("state") not in (
                "running", "done", "void", "stalled", "error", "killed", "hang guard"):
            raise ValueError("the worker receipt does not identify this attempt and its state")
        if row["state"] == "running":
            return {"alive": True, "started_at": row.get("started_at")}
        result = {"state": "whole_returned" if row["state"] == "done" else "void",
                  "outcome": row["state"], "why": row.get("why"), "result_path": str(folder / "DONE.md")}
        if row["state"] == "void" and row.get("started_at") is None:
            result["never_started"] = True      # the worker handed it back before pickup (its scope refusals)
        return {"alive": False, "result": result, "finished_at": row.get("ended_at")}
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        detail = JR.plain_cause(str(exc)) or f"{WORK_DESKTOP} receipt could not be read"
        if WORK_DESKTOP.lower() not in detail.lower():
            detail = f"{WORK_DESKTOP} receipt: {detail}"
        return {"alive": None, "why": JR.not_read(detail)}


def published_check(effect, clone):
    """Read an outcome from a clean clone whose HEAD is on main."""
    import codex_lane
    import time_budget

    for args in (("fetch", "--quiet", "origin", "main"),
                 ("merge-base", "--is-ancestor", "HEAD", "origin/main"),
                 ("status", "--porcelain", "--untracked-files=all")):
        result = subprocess.run(["git", *args], cwd=clone, check=False, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=time_budget.CALL_S)
        if result.returncode:
            return "could_not_look", result.stderr.strip() or "publication could not be verified"
        if args[0] == "status" and result.stdout:
            return "fails", "the reader clone still has uncommitted changes"
    return codex_lane.run_check(effect, clone)


def agy_exe():
    """The agy binary by a path that a unit can run: a systemd unit's PATH may lack ~/.local/bin."""
    local = os.path.expanduser("~/.local/bin/agy")
    return shutil.which("agy") or (local if os.path.exists(local) else "agy")


# budget: danger=an agy session that never returns holds a lane slot and its clone for good; evidence=the worker's session
# budget: hang guard gemini_worker.WHOLE_SESSION_HANG_S (24 h) is the one measured need of an agy whole session, and a Claude
# budget: run has no wall limit. Until 2026-12-07 this call took codex_lane.GIT_TIMEOUT_S (3,600 s, a git call's limit) and
# budget: voided a mod ticket's Gemini try at one hour.
RUN_HANG_S = 24 * 60 * 60


def _local_machine():
    try:
        from whole_jobs import local_host
        return local_host()
    except Exception:  # noqa: BLE001
        return "Archmagi"


def _maybe_mark_route_down(machine, pool, why, *, canary=None, quota_refusal=False,
                           control_db=None, now=None, alarm_fn=None, force_kind=None):
    import control as C
    kind, cause = ((force_kind, why) if force_kind
                   else C.classify_route_failure(why, harness="agy", canary=canary,
                                                 state="void", quota_refusal=quota_refusal))
    if not kind:
        return False, why
    try:
        C.mark_route_down(machine or _local_machine(), "agy", pool, cause,
                          reason_kind=kind, p=control_db, now=now, alarm_fn=alarm_fn)
    except Exception:  # noqa: BLE001 - a broken mark write never crashes a worker result
        pass
    return True, cause


def run(clone, prompt, model, job, effect, *, effort=None, runner=subprocess.run, check=None, canary=None,
        machine=None, control_db=None, now=None, alarm_fn=None):
    """Run one named agy model (gemini-* or claude-*) and keep the provider answer separate from the checked outcome."""
    import codex_lane
    import effort as EF

    resolved_effort = effort
    if isinstance(model, str) and model.strip() and not (is_claude_model(model) and usable_model(model)):
        rm, reff, rerr = EF.resolve_model("gemini", model, effort)
        if rerr is None:
            model, resolved_effort = rm, reff
        elif effort is not None and not usable_model(model):
            return dict(account=pool_of(model), provider="gemini", model=model, state="refused", why=rerr)
    pool = pool_of(model)
    record = dict(account=pool, provider="gemini", model=model,
                  **({"effort": resolved_effort} if resolved_effort else {}))
    if not usable_model(model):
        return dict(record, state="refused",
                    why="name a gemini- or claude- model listed by 'agy models' (effort.py valid gemini names: %s)"
                    % EF.valid_model_names("gemini"))
    hook_token = None
    run_canary = canary is not None or runner is subprocess.run
    try:
        if run_canary:
            import stop_hold
            hook_token = stop_hold.ensure_repo_hooks(clone, "agy")
            canary_res = (canary or (lambda c: stop_hold.start_canary("agy", c)))(clone)
            if not canary_res.get("ok"):
                why = str(canary_res.get("why") or "start canary failed")
                marked, _ = _maybe_mark_route_down(machine, pool, "start canary not refused: " + why,
                                                   canary=canary_res, control_db=control_db, now=now,
                                                   alarm_fn=alarm_fn, force_kind="canary_failed")
                return dict(record, state="void", why="canary failed: " + why, canary=canary_res,
                            **({"route_down": True} if marked else {}))
        argv = [agy_exe(), "--print", prompt, "--model", model, "--dangerously-skip-permissions"]
        try:
            result = runner(argv, cwd=clone, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            timeout=RUN_HANG_S)
        except (OSError, subprocess.SubprocessError) as exc:
            force = "missing_program" if isinstance(exc, FileNotFoundError) else None
            msg = "agy program not found" if isinstance(exc, FileNotFoundError) else str(exc)
            marked, cause = _maybe_mark_route_down(machine, pool, msg, control_db=control_db, now=now,
                                                   alarm_fn=alarm_fn, force_kind=force)
            return dict(record, state="void", why=cause if marked else str(exc),
                        **({"route_down": True} if marked else {}))
    finally:
        if hook_token is not None:
            import stop_hold
            stop_hold.cleanup_repo_hooks(hook_token)
    answer = result.stdout or ""
    Path(job, "answer.md").write_text(answer, encoding="utf-8")
    if result.returncode:
        detail = (result.stderr or answer).strip()
        quota = bool(re.search(r"resource.exhausted|quota|rate.limit", detail, re.I))
        force = "missing_program" if (not quota and result.returncode == 127) else None
        msg = "agy program not found" if force == "missing_program" else detail
        marked, cause = _maybe_mark_route_down(machine, pool, msg, quota_refusal=quota,
                                               control_db=control_db, now=now, alarm_fn=alarm_fn, force_kind=force)
        return dict(record, state="void", quota_refusal=quota,
                    why=(cause if marked else detail) or "agy exited %d" % result.returncode,
                    **({"route_down": True} if marked else {}))
    if not effect:
        return dict(record, state="whole_returned", why="Gemini returned; this item names no outcome check")
    outcome, why = (check or published_check)(effect, clone)
    return dict(record, state="whole_returned", outcome=outcome, why=why)
