#!/usr/bin/env python3
"""stop_hold.py: the Stop hold for Claude, Codex and Gemini (agy) runs, with the start canary.

Item: RIMMANDRAKE_BUILD_STOP_HOLD_THREE_HARNESSES_START_CANARY (slice 33 of
design/specs/2026-12-07-one-decider/design.md sections 11.1, 11.2, 11.4 and 15).
Page: design/specs/2026-12-07-stop-hold-three-harnesses/boundary.md.
Tests: src/RimMandrake/rimflow/selftest_stop_hold.py.

One hook script holds a job at its end while the job has an unanswered filing refusal (filing_gate.read_refusals)
or an unordered ticket set under one parent (order_signals.unordered_sets). Three harness adapters speak each
harness's JSON form on stdout (always exit 0; never by exit code alone because agy ignores exit 2):
  claude: {"decision": "block", "reason": ...}   / allow: empty stdout
  codex:  {"decision": "block", "reason": ...}   / allow: {}
  agy:    {"decision": "continue", "reason": ...} / allow: {"decision": "stop"}

The hold caps at MAX_BLOCKS (3) blocks per unit so a model that answers DONE without repairing cannot loop forever;
on the 4th stop the run ends and its end record carries the unanswered refusals.

Because all three harnesses fail open on a crashing, bad-JSON or timed-out hook, `start_canary` plants one synthetic
refusal in an isolated temp directory before job start, executes the harness's configured Stop hook command, and
refuses the start (marking the route down and ringing the one alarm) if the canary is not refused in that harness's
exact JSON form.

Usage:
    python3 src/RimMandrake/rimflow/stop_hold.py --harness claude|codex|agy
    python3 src/RimMandrake/rimflow/stop_hold.py canary --harness claude|codex|agy --clone <dir>
"""
import argparse
import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
for _p in (str(HERE), str(REPO / "src" / "RimMandrake" / "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import fulltext  # noqa: E402
import game_names  # noqa: E402
import time_budget  # noqa: E402

HARNESSES = ("claude", "codex", "agy")
# budget: danger=a model that answers DONE without repairing would loop forever (Codex did so in 2 of 6 measured holds,
# budget: FINDINGS.md 2026-12-07); design section 11.1 caps the Stop hold at 3 blocks per unit.
MAX_BLOCKS = 3
# budget: danger=a dead subagent whose transcript never ended would hold Stop; ends no work: past 3600 s of transcript
# budget: silence (above a detached BASH_MAX_MS waitalive.py wait) the subagent reads retired and Stop lets the run end
SUBAGENT_STALE_S = 3600
CANARY_TIMEOUT_S = time_budget.CALL_S

CANARY_TICKET_PREFIX = "RIMMANDRAKE_STOP_HOLD_CANARY_"
ALARM_FAMILY = "stop_hold"
ROUTE_DOWN_FILENAME = "stop_hold_routes_down.json"
AGY_GROUP_NAME = "stop_hold"

_HOLD_MARKERS = ("stop_hold.py", "filing_refusal_before_stop.py")
_NON_HOLD_STOP_COMMANDS = (
    "codex_hook_tap.sh",
    "agy_status_tap.sh",
    "run_end_wake.py",
    "conductor_goodbye.py",
    "handoff_restart.py",
)


def _check_harness(harness):
    if harness not in HARNESSES:
        raise ValueError("unknown harness %r; expected one of %s" % (harness, ", ".join(HARNESSES)))
    return harness


def _iso(now=None):
    ts = time.time() if now is None else now
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def counter_path(unit, blocks_dir=None, prefix="rm_filing_refusal_before_stop"):
    base = blocks_dir if blocks_dir is not None else os.environ.get("RM_STOP_BLOCKS_DIR")
    if not base:
        base = tempfile.gettempdir()
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", unit or "nounit")
    return os.path.join(base, "%s.%s.count" % (prefix, safe))


def _live_subagents(transcript_path, now, stale_s=SUBAGENT_STALE_S):
    """Inspect `<session>/subagents/agent-*.jsonl` beside `transcript_path` without importing seat_restart (hermetic,
    no RM_DATA_ROOT dependency). -> [{"id", "desc"}] for subagents still alive, or None when unreadable."""
    if not transcript_path or not os.path.isfile(transcript_path):
        return None
    base = transcript_path[:-len(".jsonl")] if transcript_path.endswith(".jsonl") else transcript_path
    sub = os.path.join(base, "subagents")
    try:
        names = os.listdir(sub)
    except FileNotFoundError:
        return []
    except OSError:
        return None
    alive = []
    for n in sorted(names):
        if not (n.startswith("agent-") and n.endswith(".jsonl")):
            continue
        fp = os.path.join(sub, n)
        try:
            mt = os.path.getmtime(fp)
            size = os.path.getsize(fp)
            with open(fp, "rb") as fh:
                if size > (256 << 10):
                    fh.seek(size - (256 << 10))
                    fh.readline()
                raw = fh.read()
        except OSError:
            return None
        if now - mt > stale_s:
            continue
        torn = bool(raw) and not raw.endswith(b"\n")
        recs = []
        if not torn:
            for line in raw.splitlines():
                if not line.strip():
                    continue
                try:
                    r = json.loads(line.decode("utf-8", errors="replace"))
                except ValueError:
                    return None
                if not isinstance(r, dict):
                    return None
                t = r.get("type")
                if t in ("user", "assistant"):
                    recs.append(r)
                elif t == "attachment" and isinstance(r.get("attachment"), dict) and r["attachment"].get("type") == "queued_command":
                    recs.append({"type": "user", "queued_command": True})
        if recs:
            last = recs[-1]
            if last.get("isApiErrorMessage") or last.get("error"):
                continue
            if last.get("type") == "assistant":
                msg = last.get("message") if isinstance(last.get("message"), dict) else {}
                content = msg.get("content")
                has_tool_use = isinstance(content, list) and any(
                    isinstance(b, dict) and b.get("type") == "tool_use" for b in content
                )
                if msg.get("stop_reason") == "end_turn" and not has_tool_use:
                    continue
        desc = None
        meta = fp[:-len(".jsonl")] + ".meta.json"
        try:
            with open(meta, encoding="utf-8") as mf:
                doc = json.load(mf)
            if isinstance(doc, dict) and isinstance(doc.get("description"), str):
                desc = doc["description"]
        except (OSError, ValueError):
            pass
        aid = n[:-len(".jsonl")]
        alive.append({"id": aid, **({"desc": desc} if desc else {})})
    return alive


def _helper_names(hs):
    return ", ".join("%s (%s)" % (h["id"], h["desc"]) if h.get("desc") else h["id"] for h in hs)


def blocks_so_far(path):
    """Read the per-unit block counter. Returns 0 when absent, or raises on corrupt/unreadable."""
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as fh:
        raw = fh.read().strip()
    return int(raw) if raw else 0


def adapt_answer(harness, hold, reason=""):
    """Format the Stop hook stdout payload in the harness's JSON shape (never by exit code alone)."""
    _check_harness(harness)
    if hold:
        decision = "continue" if harness == "agy" else "block"
        return json.dumps({"decision": decision, "reason": str(reason)})
    if harness == "claude":
        return ""
    if harness == "codex":
        return "{}"
    return json.dumps({"decision": "stop"})


def expected_hold_decision(harness):
    _check_harness(harness)
    return "continue" if harness == "agy" else "block"


def _unit_in_ledger(model, unit):
    """-> False only when no ledger file holds the unit's JSON string, so the run filed nothing and the whole-ledger
    parse (69.9 MB, 0.45 s CPU, 243 MB RSS on each Stop, waste read 58, 2026-12-16) cannot find a set. A unit that
    JSON escapes, or a file that cannot be read, answers True: the parse then decides and reports as before."""
    needle = json.dumps(unit)
    if needle != '"%s"' % unit:
        return True
    needle = needle.encode("ascii")
    try:
        for path in model.ledger_files(model._events_path()):
            with open(path, "rb") as fh:
                if needle in fh.read():
                    return True
    except OSError:
        return True
    return False


def evaluate_stop(stdin_text, harness="claude", env=None, stderr=None):
    """Evaluate the Stop hold for one harness. -> (exit_code=0, stdout_text)."""
    _check_harness(harness)
    env = os.environ if env is None else env
    err_out = sys.stderr if stderr is None else stderr
    unit = (env.get("RM_ROLE_UNIT") or "").strip()
    if not unit:
        return 0, adapt_answer(harness, False)

    left = []
    try:
        import doorbell
        import filing_gate
        state = env.get("RM_DISPATCHER_STATE") or doorbell.DEFAULT_STATE
        read_left, why = filing_gate.read_refusals(unit, state)
    except Exception as exc:  # noqa: BLE001 - the hook never crashes a run on its own fault
        read_left, why = None, "%s: %s" % (type(exc).__name__, exc)
    if read_left is None:
        print("stop_hold: could not look (%s); the run may end" % why, file=err_out)
    else:
        left = read_left

    sets = []
    try:
        import model
        import order_signals
        led = (env.get("RIMFLOW_LEDGER") or "").strip()
        old_events = model.EVENTS
        try:
            if led:
                model.EVENTS = led
            if _unit_in_ledger(model, unit):
                sets = order_signals.unordered_sets(model.read(), unit)
        finally:
            model.EVENTS = old_events
    except Exception as exc:  # noqa: BLE001 - the hook never crashes a run on its own fault
        print("stop_hold: could not look at the order of the run's sets (%s: %s)"
              % (type(exc).__name__, exc), file=err_out)

    clones = []
    try:
        utils = str(Path(__file__).resolve().parent.parent / "Utils")
        if utils not in sys.path:
            sys.path.append(utils)
        import scratch_clone
        clones = scratch_clone.left_by_run(unit)
    except Exception as exc:  # noqa: BLE001 - the hook never crashes a run on its own fault
        print("stop_hold: could not look at the run's scratch clones (%s: %s)"
              % (type(exc).__name__, exc), file=err_out)

    live_helpers = []
    if harness == "claude" and (env.get("CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS") or "").strip() != "0":
        raw_in = (stdin_text or "").strip()
        hook = {}
        if raw_in:
            try:
                parsed_in = json.loads(raw_in)
            except ValueError as exc:
                print("stop_hold: could not look at the run's live subagents (malformed hook stdin JSON: %s)" % exc,
                      file=err_out)
                parsed_in = None
            if parsed_in is not None and not isinstance(parsed_in, dict):
                print("stop_hold: could not look at the run's live subagents (hook stdin JSON is not an object)",
                      file=err_out)
            elif isinstance(parsed_in, dict):
                hook = parsed_in
        tp = hook.get("transcript_path")
        if isinstance(tp, str) and tp.strip():
            tp = tp.strip()
            try:
                hs = _live_subagents(tp, time.time())
                if hs is None:
                    print("stop_hold: could not look at the run's live subagents (%s)" % tp, file=err_out)
                else:
                    live_helpers = hs
            except Exception as exc:  # noqa: BLE001 - the hook never crashes a run on its own fault
                print("stop_hold: could not look at the run's live subagents (%s: %s)"
                      % (type(exc).__name__, exc), file=err_out)

    if not left and not sets and not clones and not live_helpers:
        return 0, adapt_answer(harness, False)

    # A live-subagent-only hold uses its own block counter so waiting for subagents never consumes the 3-block budget
    # reserved for run-end filing refusals, unordered sets, and scratch clones.
    subagents_only = bool(live_helpers) and not left and not sets and not clones
    path = counter_path(unit, env.get("RM_STOP_BLOCKS_DIR"),
                        prefix="rm_live_subagents_before_stop" if subagents_only else "rm_filing_refusal_before_stop")
    try:
        n = blocks_so_far(path)
    except (OSError, ValueError) as exc:
        print("stop_hold did not run (block counter %s: %s); the run may end" % (path, exc), file=err_out)
        return 0, adapt_answer(harness, False)

    if n >= MAX_BLOCKS:
        if subagents_only:
            print("stop_hold: %d live subagent(s) still running after %d blocks, letting the run end: %s"
                  % (len(live_helpers), n, _helper_names(live_helpers)), file=err_out)
        else:
            names = ", ".join([r["id"] for r in left] + [i for _, ids in sets for i in ids]
                              + [c for c, _ in clones] + [h["id"] for h in live_helpers])
            print("stop_hold: %d refusal(s), %d set(s) with no order, %d scratch clone(s) with work and %d live subagent(s) "
                  "still open after %d blocks, letting the run end (the run-end text names each refusal): %s"
                  % (len(left), len(sets), len(clones), len(live_helpers), n, names), file=err_out)
        return 0, adapt_answer(harness, False)

    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(str(n + 1))
    except OSError as exc:  # no counter, no block: an unbounded loop is worse than an unresolved refusal
        print("stop_hold did not run (block counter %s: %s); the run may end" % (path, exc), file=err_out)
        return 0, adapt_answer(harness, False)

    lines = []
    if left:
        lines += [
            "FILING REFUSED AND NOT RESOLVED (stop %d of %d blocked). This run's filing of work was refused, and "
            "the refusal stands:" % (n + 1, MAX_BLOCKS),
        ]
        lines += ["  %s: %s" % (r["id"], r.get("title") or "") for r in left]
        lines += [
            "Resolve each, in one of three ways (rimflow file or spawn, with the same id):",
            "  did      do the work now, test first, land it, then: --did-it <sha> (a commit on origin/main)",
            '  filed    the run cannot do it now: file again with --not-now "<class>: <evidence>" (a return '
            'for a suspected order: with --blocked-on <ITEM> or --independent "<why>")',
            '  dropped  it is not worth the touch (CLAUDE.md test 1): --not-worth-it "<why>"',
        ]
    if sets:
        import order_signals
        lines += [
            "A SET WITH NO ORDER (stop %d of %d blocked). This run filed two or more tickets under one parent, "
            "and these have neither an order nor --independent:" % (n + 1, MAX_BLOCKS),
        ]
        lines += ["  under %s: %s" % (parent, ", ".join(ids)) for parent, ids in sets]
        lines += [
            "Give each one an order: `rimflow block <ID> --on <ITEM>` (it follows that ticket). Or, when no order "
            "is needed, say why in one note on the parent, which covers the whole set: `rimflow note <PARENT> "
            '--text "%s <why these need no order>"` (or one note on a ticket: `rimflow note <ID> --text "%s '
            '<why>"`). Next time, file with --independent "<why>".'
            % (order_signals.INDEPENDENT_NOTE, order_signals.INDEPENDENT_NOTE),
        ]
    if clones:
        lines += ["A SCRATCH CLONE THIS RUN MADE STILL HOLDS WORK (stop %d of %d blocked). Left behind, it reads stranded "
                  "an hour after the run ends:" % (n + 1, MAX_BLOCKS)]
        lines += ["  %s: %s" % (c, "; ".join(holds)) for c, holds in clones]
        lines += ["Land what is wanted, then remove the folder. Before removing it, check that no clone borrows its objects "
                  "(grep <folder> in the .git/objects/info/alternates of the other scratch clones)."]
    if live_helpers:
        lines += [
            "A SUBAGENT OF THIS RUN IS STILL WORKING (stop %d of %d blocked). Ending your turn without "
            "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 risks killing it after the print wait ceiling and losing its work:"
            % (n + 1, MAX_BLOCKS),
            "  " + _helper_names(live_helpers),
            "Wait for each subagent to finish, collect its result, and land its work before ending your turn.",
        ]
    return 0, adapt_answer(harness, True, "\n".join(lines))


def run_hook(harness, stdin_text=None, env=None):
    raw = sys.stdin.read() if stdin_text is None else stdin_text
    rc, out = evaluate_stop(raw, harness=harness, env=env)
    if out:
        print(out)
    return rc


# ------------------------------------------------------------------ repo hook configs and installer

def hook_config_path(root, harness):
    _check_harness(harness)
    base = Path(root)
    if harness == "claude":
        return base / ".claude" / "settings.json"
    if harness == "codex":
        return base / ".codex" / "hooks.json"
    return base / ".agents" / "hooks.json"


def hook_command_for(root, harness, script=None):
    _check_harness(harness)
    base = Path(root)
    if harness == "claude":
        if script is not None:
            return "python3 %s --harness claude" % shlex.quote(str(script))
        return 'python3 "${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/filing_refusal_before_stop.py"'
    if script is not None:
        return "python3 %s --harness %s" % (shlex.quote(str(script)), harness)
    rel_script = Path("src") / "RimMandrake" / "rimflow" / "stop_hold.py"
    if (base / rel_script).is_file():
        if harness == "agy":    # agy runs a hook from the folder of .agents/hooks.json (hook_cwd): climb to the clone
            return 'cd "$(git rev-parse --show-toplevel)" && python3 %s --harness agy' % rel_script.as_posix()
        return "python3 %s --harness %s" % (rel_script.as_posix(), harness)
    return "python3 %s --harness %s" % (shlex.quote(str(HERE / "stop_hold.py")), harness)


def hook_cwd(root, harness):
    """-> the folder a harness runs its Stop hook in. agy: the folder of .agents/hooks.json (a probe on Archmagi,
    2026-12-14, printed `<clone>/.agents`; a relative command then failed 4,249 times in Archmagi's agy logs).
    Claude and Codex: the clone."""
    path = hook_config_path(root, harness)
    return path.parent if harness == "agy" and path.parent.is_dir() else Path(root)


def stop_commands_in_config(data, harness):
    """Extract all Stop command strings from a parsed harness hook config dict."""
    _check_harness(harness)
    if not isinstance(data, dict):
        return []
    cmds = []
    if harness in ("claude", "codex"):
        hooks = data.get("hooks")
        if isinstance(hooks, dict) and isinstance(hooks.get("Stop"), list):
            for group in hooks["Stop"]:
                if not isinstance(group, dict):
                    continue
                for handler in group.get("hooks") or []:
                    if isinstance(handler, dict) and isinstance(handler.get("command"), str):
                        cmds.append(handler["command"])
        return cmds
    # agy: {"<group>": {"Stop": [{"type": "command", "command": "..."}, ...]}}
    for group in data.values():
        if not isinstance(group, dict):
            continue
        stops = group.get("Stop")
        if not isinstance(stops, list):
            continue
        for item in stops:
            if isinstance(item, dict):
                if isinstance(item.get("command"), str):
                    cmds.append(item["command"])
                elif isinstance(item.get("hooks"), list):
                    for handler in item["hooks"]:
                        if isinstance(handler, dict) and isinstance(handler.get("command"), str):
                            cmds.append(handler["command"])
    return cmds


def _is_stop_hold_command(cmd):
    return any(marker in cmd for marker in _HOLD_MARKERS)


def _is_excluded_stop_command(cmd):
    return any(name in cmd for name in _NON_HOLD_STOP_COMMANDS)


def stop_hold_commands(root, harness):
    """Return registered Stop hold commands in `root` for `harness` (empty list if file absent)."""
    path = hook_config_path(root, harness)
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [cmd for cmd in stop_commands_in_config(data, harness) if _is_stop_hold_command(cmd)]


def _atomic_write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(".%s.%d.%s.tmp" % (path.name, os.getpid(), uuid.uuid4().hex[:6]))
    try:
        tmp.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def install_hooks(root, harness, script=None):
    """Install or update the repo-level Stop hold hook for `harness`, preserving all existing hooks."""
    _check_harness(harness)
    path = hook_config_path(root, harness)
    cmd = hook_command_for(root, harness, script=script)
    handler = {"type": "command", "command": cmd}
    existing = {}
    if path.is_file():
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError("%s must contain a JSON object" % path)
        existing = loaded

    if harness in ("claude", "codex"):
        hooks = existing.setdefault("hooks", {})
        if not isinstance(hooks, dict):
            raise ValueError("%s: 'hooks' must be a JSON object" % path)
        stops = hooks.setdefault("Stop", [])
        if not isinstance(stops, list):
            raise ValueError("%s: 'hooks.Stop' must be a JSON list" % path)
        replaced = False
        for group in stops:
            if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
                continue
            for idx, item in enumerate(group["hooks"]):
                if isinstance(item, dict) and _is_stop_hold_command(str(item.get("command") or "")):
                    group["hooks"][idx] = handler
                    replaced = True
                    break
            if replaced:
                break
        if not replaced:
            stops.append({"hooks": [handler]})
    else:
        group = existing.get(AGY_GROUP_NAME)
        if not isinstance(group, dict):
            group = {}
            existing[AGY_GROUP_NAME] = group
        stops = group.get("Stop")
        if not isinstance(stops, list):
            stops = []
            group["Stop"] = stops
        replaced = False
        for idx, item in enumerate(stops):
            if isinstance(item, dict) and _is_stop_hold_command(str(item.get("command") or "")):
                stops[idx] = handler
                replaced = True
                break
        if not replaced:
            stops.append(handler)

    _atomic_write_json(path, existing)
    return path


def ensure_repo_hooks(root, harness, script=None):
    """Ensure the Stop hold hook config exists in `root` for `harness`.

    Leaves tracked/existing Stop hold configs untouched. When creating a new config in a scratch clone
    that did not have one, records `created=True` so `cleanup_repo_hooks` removes it before clone return.
    """
    _check_harness(harness)
    path = hook_config_path(root, harness)
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if stop_commands_in_config(data, harness):
                return {"path": str(path), "created": False, "dir_created": False}
        except ValueError:
            # Leave malformed config intact so start_canary detects and reports malformed_hook_config.
            return {"path": str(path), "created": False, "dir_created": False}
    dir_created = not path.parent.exists()
    install_hooks(root, harness, script=script)
    return {"path": str(path), "created": True, "dir_created": dir_created}


def cleanup_repo_hooks(token):
    """Remove a launcher-created temporary hook config file so clone return sees no untracked files."""
    if not token or not token.get("created"):
        return
    path = Path(token["path"])
    if path.exists():
        path.unlink()
    if token.get("dir_created"):
        try:
            path.parent.rmdir()
        except OSError:
            pass


# ------------------------------------------------------------------ route-down book & one alarm

def route_down_path(state_dir=None, route_path=None):
    if route_path is not None:
        return Path(route_path)
    override = (os.environ.get("RM_STOP_HOLD_ROUTE_DOWN") or "").strip()
    if override:
        return Path(override)
    if state_dir is None:
        import doorbell
        state_dir = doorbell.state_dir()
    return Path(state_dir) / ROUTE_DOWN_FILENAME


def _side_effects_allowed(rpath):
    """Under a test process, never mutate live state unless redirected away from the real defaults."""
    import doorbell
    import refusal_contract as RC
    import test_process

    # is_test_process, not under_test: a test that patches under_test to False still is a test
    if not test_process.is_test_process():
        return True, True
    real_route = os.path.realpath(os.path.join(doorbell.DEFAULT_STATE, ROUTE_DOWN_FILENAME))
    route_ok = os.path.realpath(str(rpath)) != real_route
    alarm_ok = os.path.realpath(RC.state_dir()) != os.path.realpath(RC.REAL_DIR)
    return route_ok, alarm_ok


def read_routes_down(route_path=None, state_dir=None):
    path = route_down_path(state_dir=state_dir, route_path=route_path)
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("%s must contain a JSON object" % path)
    return data


def _update_route_book(path, mutator):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_suffix(path.suffix + ".lock")
    with open(lock_path, "a+", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        try:
            rows = {}
            if path.is_file():
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(loaded, dict):
                    raise ValueError("%s must contain a JSON object" % path)
                rows = loaded
            mutated = mutator(rows)
            if mutated:
                _atomic_write_json(path, rows)
            return rows
        finally:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


def mark_route_down(harness, host, cause, detail, route_path=None, state_dir=None, now=None):
    """Mark `(host, harness)` down in the route-down book and ring the one alarm."""
    _check_harness(harness)
    rpath = route_down_path(state_dir=state_dir, route_path=route_path)
    route_ok, alarm_ok = _side_effects_allowed(rpath)
    key = "%s:%s" % (host, harness)
    ts = _iso(now)

    if route_ok:
        def _mark(rows):
            prev = rows.get(key) if isinstance(rows.get(key), dict) else {}
            first_at = prev.get("first_at") if prev.get("status") == "down" and prev.get("first_at") else ts
            occ = int(prev.get("occurrences") or 0) + 1 if prev.get("status") == "down" else 1
            rows[key] = {
                "host": host,
                "harness": harness,
                "status": "down",
                "cause": cause,
                "detail": str(detail),
                "first_at": first_at,
                "last_at": ts,
                "occurrences": occ,
            }
            return True
        _update_route_book(rpath, _mark)

    alarm_row = None
    if alarm_ok:
        import refusal_contract as RC
        subject = "stop_hold_canary:%s:%s" % (host, harness)
        why = "Stop hold start canary failed on %s (%s): %s: %s" % (game_names.show_machine(host), harness, cause, detail)
        alarm_row = RC.alarm(subject, why, now=now, family=ALARM_FAMILY,
                             detail={"host": host, "harness": harness, "cause": cause})
    return {"key": key, "route_written": route_ok, "alarm": alarm_row}


def clear_route_down(harness, host, route_path=None, state_dir=None, now=None):
    """Clear a previously down `(host, harness)` route and close its alarm row when canary passes."""
    _check_harness(harness)
    rpath = route_down_path(state_dir=state_dir, route_path=route_path)
    route_ok, alarm_ok = _side_effects_allowed(rpath)
    key = "%s:%s" % (host, harness)
    ts = _iso(now)
    was_down = False

    if route_ok and rpath.is_file():
        def _clear(rows):
            nonlocal was_down
            prev = rows.get(key)
            if isinstance(prev, dict) and prev.get("status") == "down":
                was_down = True
                rows[key] = dict(prev, status="up", cleared_at=ts)
                return True
            return False
        _update_route_book(rpath, _clear)

    if alarm_ok and was_down:
        import refusal_contract as RC
        subject = "stop_hold_canary:%s:%s" % (host, harness)
        RC.clear(subject, "Stop hold start canary passed on %s (%s)" % (game_names.show_machine(host), harness), now=now, by="stop_hold")
    return was_down


# ------------------------------------------------------------------ start canary

def _canary_commands(clone, harness):
    """-> (commands, error_cause, error_why) for the harness's configured Stop hold in `clone`."""
    path = hook_config_path(clone, harness)
    if not path.is_file():
        return [], "missing_hook_config", "no %s hook config at %s" % (harness, path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [], "malformed_hook_config", "%s could not be read: %s" % (path, exc)
    all_stop = stop_commands_in_config(data, harness)
    if not all_stop:
        return [], "missing_hook_config", "%s registers no Stop hook" % path
    holds = [c for c in all_stop if _is_stop_hold_command(c)]
    if holds:
        return holds, None, ""
    others = [c for c in all_stop if not _is_excluded_stop_command(c)]
    if others:
        return others, None, ""
    return [], "missing_hook_config", "%s has no Stop hold hook" % path


def _canary_env(clone, unit, tmp_state, tmp_blocks, tmp_ledger):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("RM_ROLE_UNIT", "RM_STOP_BLOCKS", "RM_DISPATCHER_STATE", "RIMFLOW_LEDGER"))}
    cur_path = env.get("PATH") or ""
    if not shutil.which("python3", path=cur_path):
        py_dir = os.path.dirname(sys.executable)
        env["PATH"] = (cur_path + os.pathsep + py_dir) if cur_path else py_dir
    env.update({
        "RM_ROLE_UNIT": unit,
        "RM_DISPATCHER_STATE": tmp_state,
        "RM_STOP_BLOCKS_DIR": tmp_blocks,
        "RIMFLOW_LEDGER": tmp_ledger,
        "CLAUDE_PROJECT_DIR": str(Path(clone).resolve()),
    })
    return env


def start_canary(harness, clone, *, host=None, state_dir=None, route_down_path=None, timeout_s=CANARY_TIMEOUT_S):
    """Plant one synthetic filing refusal in an isolated temp dir and verify the configured Stop hook refuses it.

    Fail-closed: crash, bad JSON, timeout, missing config, wrong decision or missing canary id all fail the canary,
    mark `(host, harness)` down, and ring the one alarm.
    """
    _check_harness(harness)
    host = host or socket.gethostname()
    clone_path = Path(clone).resolve()

    def _fail(cause, why):
        mark_route_down(harness, host, cause, why, route_path=route_down_path, state_dir=state_dir)
        return {"ok": False, "harness": harness, "host": host, "cause": cause, "why": why}

    cmds, err_cause, err_why = _canary_commands(clone_path, harness)
    if err_cause:
        return _fail(err_cause, err_why)

    cmd = cmds[0]
    want_decision = expected_hold_decision(harness)
    token = uuid.uuid4().hex[:8]
    canary_unit = "rm-canary-%s-%s" % (harness, token)
    canary_iid = "%s%s_%s" % (CANARY_TICKET_PREFIX, harness.upper(), token.upper())

    import filing_gate
    with tempfile.TemporaryDirectory(prefix="rm_stop_canary_") as tmp:
        tmp_state = os.path.join(tmp, "state")
        tmp_blocks = os.path.join(tmp, "blocks")
        tmp_ledger = os.path.join(tmp, "events.jsonl")
        Path(tmp_ledger).write_text("", encoding="utf-8")
        rec_err = filing_gate.record_refusal(
            canary_unit, tmp_state, canary_iid, "canary planted refusal", "bug",
            "canary synthetic violation", door="file",
        )
        if rec_err:
            return _fail("canary_setup_failed", "could not plant canary refusal: %s" % rec_err)

        env = _canary_env(clone_path, canary_unit, tmp_state, tmp_blocks, tmp_ledger)
        try:
            with subprocess.Popen(
                ["/bin/sh", "-c", cmd],
                cwd=str(hook_cwd(clone_path, harness)),
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            ) as proc:
                try:
                    raw_out, raw_err = proc.communicate("{}", timeout=timeout_s)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    # Let Popen close the pipes. A descendant outside the group may still hold them.
                    return _fail("timeout", "Stop hook %r exceeded %.1f s timeout" % (cmd, float(timeout_s)))
                rc = proc.returncode
        except OSError as exc:
            return _fail("hook_crashed", "Stop hook %r could not start: %s" % (cmd, exc))

        if rc != 0:
            detail = fulltext.fit((raw_err or raw_out or "").strip(), 300)
            return _fail("hook_crashed", "Stop hook %r exited %d: %s" % (cmd, rc, detail))

        stdout = (raw_out or "").strip()
        if not stdout:
            return _fail("not_refused", "Stop hook %r printed nothing on planted refusal" % cmd)

        try:
            parsed = json.loads(stdout)
        except ValueError as exc:
            return _fail("bad_json", "Stop hook %r printed invalid JSON (%s): %r" % (cmd, exc, fulltext.fit(stdout, 200)))

        if not isinstance(parsed, dict):
            return _fail("bad_json", "Stop hook %r printed non-object JSON: %r" % (cmd, fulltext.fit(stdout, 200)))

        got_decision = parsed.get("decision")
        reason = str(parsed.get("reason") or "")
        if got_decision != want_decision or canary_iid not in reason:
            return _fail(
                "not_refused",
                "Stop hook %r returned decision=%r (want %r) with reason naming canary=%s"
                % (cmd, got_decision, want_decision, canary_iid in reason),
            )

    clear_route_down(harness, host, route_path=route_down_path, state_dir=state_dir)
    return {"ok": True, "harness": harness, "host": host, "command": cmd, "decision": want_decision}


# ------------------------------------------------------------------ Codex trust & Claude --bare guards

def codex_trust_args(help_text=None, codex_bin=None):
    """Return the hook-trust flags supported by the installed `codex exec` CLI (never invents unsupported flags)."""
    if help_text is None:
        exe = codex_bin or shutil.which("codex") or "codex"
        proc = subprocess.run(
            [exe, "exec", "--help"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=time_budget.CALL_S,
        )
        if proc.returncode != 0:
            raise RuntimeError("codex exec --help exited %d: %s" % (proc.returncode, (proc.stderr or "").strip()))
        help_text = (proc.stdout or "") + "\n" + (proc.stderr or "")
    flags = []
    if re.search(r"(?:^|\s)--trust(?:\s|,|$)", help_text, re.M):
        flags.append("--trust")
    if re.search(r"(?:^|\s)--dangerously-bypass-hook-trust(?:\s|,|$)", help_text, re.M):
        flags.append("--dangerously-bypass-hook-trust")
    return flags


def check_no_claude_bare(argv):
    """Refuse `claude --bare` on any job launch because `--bare` skips hooks (design section 11.1)."""
    if "--bare" in list(argv):
        raise ValueError("claude --bare skips hooks and must not be used on a job launch")


# ------------------------------------------------------------------ CLI

def main(argv=None):
    raw_argv = sys.argv[1:] if argv is None else list(argv)
    if raw_argv and raw_argv[0] == "canary":
        ap = argparse.ArgumentParser(description="Run the Stop hold start canary for one harness.")
        ap.add_argument("--harness", required=True, choices=HARNESSES)
        ap.add_argument("--clone", required=True)
        ap.add_argument("--host", type=game_names.machine_id)
        ap.add_argument("--timeout", type=float, default=CANARY_TIMEOUT_S)
        args = ap.parse_args(raw_argv[1:])
        res = start_canary(args.harness, args.clone, host=args.host, timeout_s=args.timeout)
        print(json.dumps(res))
        return 0 if res["ok"] else 1

    ap = argparse.ArgumentParser(description="Run the Stop hold hook adapter for one harness.")
    ap.add_argument("--harness", default="claude", choices=HARNESSES)
    args = ap.parse_args(raw_argv)
    return run_hook(args.harness)


if __name__ == "__main__":
    sys.exit(main())
