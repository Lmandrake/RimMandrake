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

ROLE = "gemini-lane"    # the default model lives in the control store: ./pipe model gemini-lane (role_models.py)


def __getattr__(name):
    """`DEFAULT_MODEL`: the lane's default model, read from the control store at each access; never a constant."""
    if name == "DEFAULT_MODEL":
        import role_models as RM
        return RM.model(ROLE)
    raise AttributeError("module %r has no attribute %r" % (__name__, name))


POOL = "agy"
CLAUDE_POOL = "agy claude+gpt"
AUGUR_POOL_MAP = {"gemini models": POOL, "claude and gpt models": CLAUDE_POOL}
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

