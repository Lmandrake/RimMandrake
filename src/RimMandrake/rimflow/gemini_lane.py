#!/usr/bin/env python3
"""Antigravity (`agy`) transport for the Workshop lane on Archmagi and Guardian (Gemini and Claude models)."""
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
BRIDGE_CLAUDE_MODEL_ORDER = (
    "claude-opus-5-5-medium",
    "claude-opus-5-5-high",
    "claude-opus-5-5-low",
    "claude-sonnet-5-5-high",
    "claude-sonnet-5-5-medium",
    "claude-sonnet-5-5-low",
)
KNOWN_MODELS = KNOWN_GEMINI_MODELS | KNOWN_CLAUDE_MODELS
# budget: danger=an in-game or bridge job sent to the agy claude+gpt pool when its 5-hour window is short empties the
# budget: pool mid-visit and stalls a live game session; evidence=MEASURED 2026-12-12 (ticket
# budget: RIMMANDRAKE_ROUTE_IN_GAME_VISIT_TO_ANY_PROVIDER): two Opus-high jobs empty the agy 5-hour pool in about 25 min
# budget: (~50% per job). Ends no work: the route waits until the 5-hour window resets or rises above the floor.
AGY_BRIDGE_MIN_5H_PCT = 50.0
_LISTED_CACHE = None


def account(pool=POOL):
    return {"account": pool, "hosts": ["Archmagi", "Guardian", WORK_DESKTOP], "left": None, "reset": None,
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


def bridge_claude_model(*, listed=None, preferred=None):
    """-> a runnable claude- model ID listed by 'agy models' for bridge/in-game work on Archmagi, or None when no
    runnable claude- model is listed."""
    if listed is None:
        import test_process

        if test_process.under_test() or os.environ.get(test_process.DOOR_MARK):
            listed = KNOWN_MODELS
        else:
            listed = listed_models(refresh=True)
    if not listed:
        return None
    claudes = sorted(m for m in listed if isinstance(m, str) and is_claude_model(m) and usable_model(m, listed=listed))
    if not claudes:
        return None
    if preferred and preferred in claudes:
        return preferred
    for cand in BRIDGE_CLAUDE_MODEL_ORDER:
        if cand in claudes:
            return cand
    opus = [m for m in claudes if "opus" in m]
    return opus[0] if opus else claudes[0]


def augur_snapshot_path():
    for env_key in ("AUGUR_SNAPSHOT", "AUGUR_LIVE_DIR", "AUGUR_HOME", "AGENT_STORAGE_ROOT", "RM_DATA_ROOT"):
        if os.environ.get(env_key, "").strip():
            import augur_snapshot as AS
            return AS.snapshot_path()
    wsl_root = Path("/mnt/d/ClaudeWork")
    if wsl_root.is_dir():
        return wsl_root / "augur" / "live" / "snapshot.json"
    return Path.home() / "ClaudeWork" / "augur" / "live" / "snapshot.json"


# budget: danger=a Gemini level that no longer describes the pool, so new work goes to a pool that burned past its line
# budget: after the reading; evidence=design/RimMandrake/gemini_level_reading_diagnosis_2026-12-11.md: Augur's meter
# budget: measures each 600 s, and the old 900 s limit (augur_snapshot.DEFAULT_MAX_AGE_S) read STALE in 81 of 8380
# budget: minutes; the fastest fall of the weekly level inside 2700 s was 3.0 points;
# budget: longest=1299s (the longest gap between two measurements, agy_level_census.py, 2026-12-06..11);
# budget: stays=a freshness tolerance that ends no live work: past it the level is STALE (no new Gemini job is sent,
# budget: never 0) and its reset stays known; ten times the gap would act on a level hours old
AGY_READING_MAX_AGE_S = 2700
HISTORY_NAME = "agy_readings.jsonl"     # one line per new reading of a pool: the plan's Gemini burn rate reads it
# budget: danger=a history file that grows with no bound; evidence=about 150 readings a pool a day at about 200 bytes is
# budget: 60 KB a day, so 8 days kept is about 0.5 MB; ends no work: past it the oldest lines are dropped.
HISTORY_MAX_BYTES = 1_000_000
HISTORY_KEEP_S = 8 * 86400              # over the 24 h burn window (numbers.forecast.burn_window_h) and one week
HISTORY_TAIL_BYTES = 65536              # the newest lines: the last reading of each pool and the dedup of a new one
_RISE_IS_RESET_PTS = 5.0                # a week's level never rises inside one week (0 rises over 1.5 in 140 h)


def history_file():
    """The history of Gemini readings, beside the account plan file."""
    import account_plan as AP
    return AP.plan_dir() / HISTORY_NAME


def _history_lines(path, tail=None):
    start = 0
    try:
        with open(path, "rb") as f:
            if tail:
                f.seek(0, 2)
                start = max(0, f.tell() - tail)
                f.seek(start)
            raw = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []
    out = []
    for ln in raw[1:] if start else raw:        # a read that began mid-file drops its first, partial line
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        if isinstance(d, dict) and type(d.get("at")) in (int, float) and type(d.get("week")) in (int, float):
            out.append(d)
    return out


def _record(path, grouped, now, *, rows=None):
    """Append each pool's reading that the history does not hold yet; drop the oldest lines past HISTORY_MAX_BYTES."""
    if not grouped:
        return rows
    if rows is None:
        rows = _history_lines(path, HISTORY_TAIL_BYTES)
    last = {}
    for d in rows:
        last[d.get("pool")] = max(last.get(d.get("pool"), 0.0), d["at"])
    new = []
    for pool_key, e in grouped.items():
        at, week = e.get("measured_at"), e.get("week_pct_left")
        if at is None or week is None or at <= last.get(pool_key, 0.0) or at > now + 300:
            continue
        new.append({"pool": pool_key, "at": at, "week": week, "week_resets_at": e.get("week_resets_s"),
                    "session": e.get("session_pct_left"), "session_resets_at": e.get("session_resets_s"),
                    "via": e.get("via")})
    if not new:
        return rows
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write("".join(json.dumps(d) + "\n" for d in new))
        rows = rows + new
        if path.stat().st_size > HISTORY_MAX_BYTES:
            keep = [d for d in _history_lines(path) if d["at"] >= now - HISTORY_KEEP_S]
            text = "".join(json.dumps(d) + "\n" for d in keep)
            while len(text) > HISTORY_MAX_BYTES // 2 and keep:
                keep = keep[len(keep) // 4 or 1:]
                text = "".join(json.dumps(d) + "\n" for d in keep)
            tmp = path.with_name(path.name + ".tmp%d" % os.getpid())
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, path)
            rows = keep
    except OSError:
        pass            # a history that cannot be written costs the burn rate only; the reading itself stands
    return rows


def _last_recorded(path, pool_key, *, rows=None):
    if rows is None:
        rows = _history_lines(path, HISTORY_TAIL_BYTES)
    rows = [d for d in rows if d.get("pool") == pool_key]
    if not rows:
        return None
    d = max(rows, key=lambda x: x["at"])
    return {"measured_at": d["at"], "week_pct_left": d["week"], "week_resets_s": d.get("week_resets_at"),
            "session_pct_left": d.get("session"), "session_resets_s": d.get("session_resets_at"), "via": d.get("via")}


def history_burn(pool_key, now, window_h, *, history_path=None):
    """Points of the week an hour that `pool_key` burned over the last `window_h` hours, from the history: the net
    fall inside each week, summed. The net fall, not the sum of each step down: the statusline reads tenths and
    `agy -p /usage` reads whole points rounded down, so readings of the two sources step down and up by up to 1.7 points
    with no work between them. None when under an hour is covered or the history cannot be read."""
    if history_path is None:
        history_path = history_file()   # a test that names no plan folder gets one that does not exist: None
    import account_plan as AP
    t0 = now - window_h * 3600
    rows = sorted({d["at"]: d for d in _history_lines(history_path)
                   if d.get("pool") == pool_key and t0 <= d["at"] <= now + 60}.values(), key=lambda d: d["at"])
    if len(rows) < 2 or rows[-1]["at"] - rows[0]["at"] < 3600:
        return None
    total, first = 0.0, rows[0]
    for a, b in zip(rows, rows[1:]):
        ra, rb = a.get("week_resets_at"), b.get("week_resets_at")
        moved = type(ra) in (int, float) and type(rb) in (int, float) and abs(ra - rb) > AP.AE.RESET_JITTER_S
        if moved or b["week"] - a["week"] > _RISE_IS_RESET_PTS:
            total += max(0.0, first["week"] - a["week"])
            first = b
    total += max(0.0, first["week"] - rows[-1]["week"])
    return total / ((rows[-1]["at"] - rows[0]["at"]) / 3600)


def _pool_row(entry, now, snap_stale, hold_cause):
    import account_plan as AP

    measured = entry.get("measured_at")
    age_s = (now - measured) if measured is not None else None
    age_min = round(max(0.0, age_s) / 60, 1) if age_s is not None else None
    stale = bool(snap_stale or age_s is None or not -60 <= age_s <= AGY_READING_MAX_AGE_S)
    if hold_cause:
        why = "Augur's snapshot has no Gemini reading now (%s); the reading of %s min ago %s" % (
            hold_cause, age_min, "is past the %d min limit" % (AGY_READING_MAX_AGE_S // 60) if stale else "holds")
    elif stale:
        why = "Antigravity quota reading is stale (%s min old; the limit is %d min)" % (
            age_min, AGY_READING_MAX_AGE_S // 60)
    else:
        why = ""
    rs, ss = entry.get("week_resets_s"), entry.get("session_resets_s")
    return {
        "source": "MEASURED" if entry.get("week_pct_left") is not None else "UNMEASURED",
        "week_pct_left": entry.get("week_pct_left"),
        "week_resets_at": AP.iso(rs) if type(rs) in (int, float) else None,
        "session_pct_left": entry.get("session_pct_left"),
        "session_resets_at": AP.iso(ss) if type(ss) in (int, float) else None,
        "age_min": age_min,
        "stale": stale,
        "why": why,
        "via": entry.get("via"),
        "held": bool(hold_cause),
    }


def read_augur_pools(now, *, snapshot_path=None, history_path=None):
    """Read both Antigravity pools (`agy` and `agy claude+gpt`) from Augur's live snapshot. Each new reading is
    recorded in the history (history_file(); a test names its own); when the snapshot has no reading of a pool (no
    file, or Augur's {"unknown": ...} block), the last recorded reading holds, with its age, until
    AGY_READING_MAX_AGE_S; past it the reading is stale and its reset stays known."""
    if snapshot_path is None:
        import test_process
        if test_process.under_test() or os.environ.get(test_process.DOOR_MARK):
            return {}
        snapshot_path = augur_snapshot_path()
        if history_path is None:
            history_path = history_file()
    path = Path(snapshot_path)
    grouped, snap_stale, cause = {}, False, ""
    if not path.is_file():
        cause = "no snapshot file %s" % path
    else:
        snap = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(snap, dict):
            raise ValueError(f"{path} has no snapshot object")
        ag = (snap.get("fleet") or {}).get("antigravity")
        rows = ag.get("rows") if isinstance(ag, dict) else None
        if not isinstance(rows, list) or not rows:
            cause = ("Augur: %s" % ag["unknown"]) if isinstance(ag, dict) and ag.get("unknown") else \
                "no fleet.antigravity rows"
            rows = []
        valid_until = snap.get("valid_until")
        snap_stale = type(valid_until) in (int, float) and math.isfinite(valid_until) and now > valid_until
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
            num_left = type(left) in (int, float) and math.isfinite(left)
            num_reset = type(resets_at) in (int, float) and math.isfinite(resets_at)
            if window == "weekly":
                if num_left:
                    entry["week_pct_left"] = float(left)
                    entry["via"] = str(row.get("source") or "augur")
                if num_reset:
                    entry["week_resets_s"] = float(resets_at)
            elif window in ("five hour", "5h"):
                if num_left:
                    entry["session_pct_left"] = float(left)
                if num_reset:
                    entry["session_resets_s"] = float(resets_at)
    out = {pool_key: _pool_row(entry, now, snap_stale, "") for pool_key, entry in grouped.items()}
    if history_path is not None:
        fresh = grouped if not snap_stale else {}
        missing = [k for k in (POOL, CLAUDE_POOL) if k not in out or out[k]["week_pct_left"] is None]
        if fresh or missing:
            rows = _history_lines(history_path, HISTORY_TAIL_BYTES)
            if fresh:
                rows = _record(history_path, fresh, now, rows=rows)
            for pool_key in missing:
                held = _last_recorded(history_path, pool_key, rows=rows)
                if held is not None:
                    out[pool_key] = _pool_row(held, now, False, cause or "no weekly row of this pool")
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


def read_agy_bridge_min_5h_pct(p=None):
    """-> float minimum 5-hour remainder (%) for agy claude+gpt bridge/in-game sends from control.db
    (`mod_pipeline.agy_bridge_min_5h_pct`), falling back to AGY_BRIDGE_MIN_5H_PCT when unmigrated."""
    try:
        import control_settings as CS
        val = CS.setting("mod_pipeline.agy_bridge_min_5h_pct", p=p)
        if type(val) in (int, float) and math.isfinite(val):
            return float(val)
    except Exception:  # noqa: BLE001 - SettingMissing before migration falls back to versioned floor
        pass
    return AGY_BRIDGE_MIN_5H_PCT


def agy_bridge_pool_wait(pools, now, *, min_5h_pct=None, control_db=None):
    """Return a wait reason when the `agy claude+gpt` pool is too short (or unreadable/stale) to start a bridge or
    in-game visit job, else None. Always a wait, never a failure: the route waits until the 5-hour pool recovers."""
    import account_plan as AP

    floor = float(min_5h_pct) if min_5h_pct is not None else read_agy_bridge_min_5h_pct(p=control_db)
    row = (pools or {}).get(CLAUDE_POOL)
    if not isinstance(row, dict) or not row:
        return f"{CLAUDE_POOL} pool remainder is unreadable (no reading); waiting before sending bridge work"
    if row.get("stale") or row.get("source") != "MEASURED":
        detail = row.get("why") or ("stale reading" if row.get("stale") else "unmeasured")
        return f"{CLAUDE_POOL} pool remainder is not freshly measured ({detail}); waiting before sending bridge work"
    reading = AP.reading(row, now)
    if reading["ok"] and reading["left"] <= 0:
        return f"{CLAUDE_POOL} has 0% weekly allowance left; waiting before sending bridge work"
    closed = AP.closed_short_window(row, now)
    if closed is not None:
        return AP.short_window_reason(CLAUDE_POOL, closed)
    sleft = row.get("session_pct_left")
    if type(sleft) not in (int, float) or not math.isfinite(sleft):
        return f"{CLAUDE_POOL} 5-hour pool remainder is unreadable; waiting before sending bridge work"
    if float(sleft) < floor:
        reset_s = AP.stamp(row.get("session_resets_at"))
        until = f" until {AP.pacific(reset_s)}" if reset_s is not None and reset_s > now else ""
        return (f"{CLAUDE_POOL} 5-hour pool is short ({float(sleft):g}% left < {floor:g}% floor{until}); "
                "waiting, never failing")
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
        with path.open("rb") as stream:
            end = stream.seek(0, 2)
            tail = b""
            while end:
                start = max(0, end - 4096)
                stream.seek(start)
                tail = stream.read(end - start) + tail
                lines = tail.splitlines()
                # Until BOF, the first line may be a partial record or a split UTF-8 character.
                for line in reversed(lines[1:] if start else lines):
                    if not line.strip():
                        continue
                    try:
                        stamp = json.loads(line.decode("utf-8")).get("time")
                        return datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
                    except (ValueError, AttributeError):
                        return None
                end = start
    except OSError:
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
        if args[0] == "merge-base" and result.returncode == 1:
            return "fails", "HEAD is not published on origin/main"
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
    import effort as EF

    resolved_effort = effort
    admitted = usable_model(model) if is_claude_model(model) else None
    if isinstance(model, str) and model.strip() and not admitted:
        rm, reff, rerr = EF.resolve_model("gemini", model, effort)
        if rerr is None:
            if rm != model:
                admitted = None
            model, resolved_effort = rm, reff
        elif effort is not None:
            if admitted is None:
                admitted = usable_model(model)
            if not admitted:
                return dict(account=pool_of(model), provider="gemini", model=model, state="refused", why=rerr)
    pool = pool_of(model)
    record = dict(account=pool, provider="gemini", model=model,
                  **({"effort": resolved_effort} if resolved_effort else {}))
    if admitted is None:
        admitted = usable_model(model)
    if not admitted:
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
        import agy_transport as AT
        argv = [agy_exe(), "--print", AT.prompt_argument(prompt, job or clone), "--model", model,
                "--dangerously-skip-permissions"]
        try:
            result = runner(argv, cwd=clone, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            timeout=RUN_HANG_S, env=AT.command_env())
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
