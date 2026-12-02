#!/usr/bin/env python3
"""Zero-spawn reader for Augur's `snapshot.json` (`fleet.codex`, `fleet.antigravity`,
`fleet.genai`, `fleet.accounts`).

Never spawns a subprocess and never calls `account_usage.py` (preserving non-circularity:
Augur calls `account_usage.py now --json` as its upstream Claude account provider).
Returns `None` whenever the snapshot or signal is absent, unreadable, `off`, `unknown`,
malformed, or older than `max_age_s` (default 900 s), so callers fall back cleanly.
"""
from __future__ import annotations

from datetime import datetime
import json
import math
import os
from pathlib import Path
import re
import time

DEFAULT_MAX_AGE_S = 900.0
_FUTURE_SKEW_S = 300.0


def _to_posix(raw: str) -> str:
    if os.name == "nt":
        return raw
    m = re.match(r"^([a-zA-Z]):[\\/](.*)$", raw)
    if not m:
        return raw
    return f"/mnt/{m.group(1).lower()}/{m.group(2).replace(chr(92), '/')}"


def snapshot_path() -> Path:
    """Resolve Augur's live `snapshot.json` path from environment or standard machine root."""
    explicit = os.environ.get("AUGUR_SNAPSHOT", "").strip()
    if explicit:
        return Path(_to_posix(explicit)).expanduser()
    live_dir = os.environ.get("AUGUR_LIVE_DIR", "").strip()
    if live_dir:
        return Path(_to_posix(live_dir)).expanduser() / "snapshot.json"
    augur_home = os.environ.get("AUGUR_HOME", "").strip()
    if augur_home:
        return Path(_to_posix(augur_home)).expanduser() / "live" / "snapshot.json"
    storage_root = os.environ.get("AGENT_STORAGE_ROOT", "").strip()
    if storage_root:
        return Path(_to_posix(storage_root)).expanduser() / "augur" / "live" / "snapshot.json"
    rm_root = os.environ.get("RM_DATA_ROOT", "").strip()
    if rm_root:
        return Path(_to_posix(rm_root)).expanduser().parent / "augur" / "live" / "snapshot.json"
    return Path.home() / "ClaudeWork" / "augur" / "live" / "snapshot.json"


def _is_finite_number(val) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def _to_epoch(val) -> float | None:
    if _is_finite_number(val):
        return float(val)
    if isinstance(val, str) and val.strip():
        try:
            return datetime.fromisoformat(val.strip().replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
    return None


def _is_fresh(ts: float | None, now: float, max_age_s: float) -> bool:
    return ts is not None and (now - ts) <= max_age_s and ts <= now + _FUTURE_SKEW_S


def load_snapshot(now: float | None = None, max_age_s: float = DEFAULT_MAX_AGE_S,
                  path: Path | str | None = None) -> tuple[dict | None, float | None]:
    """Return `(doc, snap_ts)` when `snapshot.json` exists, parses as a JSON object, is not
    `off`, and its `written_at`/`ts` is within `max_age_s` of `now`; else `(None, None)`."""
    p = Path(path) if path is not None else snapshot_path()
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, None
    if not isinstance(doc, dict) or doc.get("off") is True:
        return None, None
    now_s = time.time() if now is None else float(now)
    snap_ts = _to_epoch(doc.get("written_at"))
    if snap_ts is None:
        snap_ts = _to_epoch(doc.get("ts"))
    if not _is_fresh(snap_ts, now_s, max_age_s):
        return None, None
    return doc, snap_ts


def _fleet_signal(name: str, now: float | None = None, max_age_s: float = DEFAULT_MAX_AGE_S,
                  path: Path | str | None = None) -> tuple[dict | None, float | None]:
    now_s = time.time() if now is None else float(now)
    doc, snap_ts = load_snapshot(now=now_s, max_age_s=max_age_s, path=path)
    if doc is None:
        return None, None
    sig = (doc.get("fleet") or {}).get(name)
    if not isinstance(sig, dict) or sig.get("unknown"):
        return None, None
    obs_ts = _to_epoch(sig.get("observed_at"))
    if obs_ts is not None and not _is_fresh(obs_ts, now_s, max_age_s):
        return None, None
    return sig, (obs_ts if obs_ts is not None else snap_ts)


def read_codex(now: float | None = None, max_age_s: float = DEFAULT_MAX_AGE_S,
               path: Path | str | None = None) -> dict | None:
    """Read fresh weekly `fleet.codex` reading from Augur `snapshot.json`, or `None`."""
    now_s = time.time() if now is None else float(now)
    sig, fallback_ts = _fleet_signal("codex", now=now_s, max_age_s=max_age_s, path=path)
    if sig is None:
        return None
    left = sig.get("left_pct")
    if not _is_finite_number(left) or left < 0.0 or left > 100.0:
        return None
    window_min = sig.get("window_min")
    if window_min is not None and (isinstance(window_min, bool) or window_min != 10080):
        return None
    if "measured_at" in sig:
        measured_at = _to_epoch(sig.get("measured_at"))
        if not _is_fresh(measured_at, now_s, max_age_s):
            return None
    else:
        measured_at = fallback_ts
    resets_at = _to_epoch(sig.get("resets_at"))
    left_f = round(float(left), 1)
    return {
        "left_pct": left_f,
        "used_pct": round(100.0 - left_f, 1),
        "resets_at": resets_at,
        "measured_at": measured_at,
        "window_min": window_min,
        "source": str(sig.get("source") or "augur"),
    }


def read_antigravity(now: float | None = None, max_age_s: float = DEFAULT_MAX_AGE_S,
                     path: Path | str | None = None) -> list[dict] | None:
    """Read fresh `fleet.antigravity.rows` from Augur `snapshot.json`, or `None`."""
    now_s = time.time() if now is None else float(now)
    sig, fallback_ts = _fleet_signal("antigravity", now=now_s, max_age_s=max_age_s, path=path)
    if sig is None:
        return None
    raw_rows = sig.get("rows")
    if not isinstance(raw_rows, list) or not raw_rows:
        return None
    rows = []
    for entry in raw_rows:
        if not isinstance(entry, dict):
            continue
        pool, window, left = entry.get("pool"), entry.get("window"), entry.get("left_pct")
        if not isinstance(pool, str) or not pool.strip() or not isinstance(window, str) or not window.strip():
            continue
        if not _is_finite_number(left) or left < 0.0 or left > 100.0:
            continue
        if "measured_at" in entry:
            measured_at = _to_epoch(entry.get("measured_at"))
            if not _is_fresh(measured_at, now_s, max_age_s):
                continue
        else:
            measured_at = fallback_ts
        rows.append({
            "pool": pool.strip(),
            "window": window.strip(),
            "left_pct": round(float(left), 1),
            "resets_at": _to_epoch(entry.get("resets_at")),
            "measured_at": measured_at,
            "source": str(entry.get("source") or sig.get("source") or "augur"),
        })
    return rows or None


def read_genai(now: float | None = None, max_age_s: float = DEFAULT_MAX_AGE_S,
               path: Path | str | None = None) -> list[dict] | None:
    """Read fresh `fleet.genai.rows` from Augur `snapshot.json`, or `None`."""
    now_s = time.time() if now is None else float(now)
    sig, fallback_ts = _fleet_signal("genai", now=now_s, max_age_s=max_age_s, path=path)
    if sig is None:
        return None
    raw_rows = sig.get("rows")
    if not isinstance(raw_rows, list) or not raw_rows:
        return None
    rows = []
    for entry in raw_rows:
        if not isinstance(entry, dict) or not entry.get("account") or entry.get("unknown"):
            continue
        left = entry.get("left_pct")
        if not _is_finite_number(left) or left < 0.0 or left > 100.0:
            continue
        if "measured_at" in entry:
            measured_at = _to_epoch(entry.get("measured_at"))
            if not _is_fresh(measured_at, now_s, max_age_s):
                continue
        else:
            measured_at = fallback_ts
        rows.append({
            "account": str(entry["account"]),
            "active": bool(entry.get("active")),
            "left_pct": round(float(left), 1),
            "measured_at": measured_at,
        })
    return rows or None


def read_accounts(now: float | None = None, max_age_s: float = DEFAULT_MAX_AGE_S,
                  path: Path | str | None = None) -> dict[str, dict] | None:
    """Read fresh `fleet.accounts.rows` from Augur `snapshot.json` keyed by account name, or `None`."""
    now_s = time.time() if now is None else float(now)
    sig, fallback_ts = _fleet_signal("accounts", now=now_s, max_age_s=max_age_s, path=path)
    if sig is None:
        return None
    raw_rows = sig.get("rows")
    if not isinstance(raw_rows, list) or not raw_rows:
        return None
    out = {}
    for entry in raw_rows:
        if not isinstance(entry, dict) or not entry.get("account") or entry.get("unknown"):
            continue
        if "measured_at" in entry:
            measured_at = _to_epoch(entry.get("measured_at"))
            if not _is_fresh(measured_at, now_s, max_age_s):
                continue
        else:
            measured_at = fallback_ts
        left = entry.get("left_pct")
        row = {
            "account": str(entry["account"]),
            "left_pct": round(float(left), 1) if _is_finite_number(left) else None,
            "resets_at": _to_epoch(entry.get("resets_at")),
            "measured_at": measured_at,
            "measured_on": entry.get("measured_on"),
            "source": str(entry.get("source") or "MEASURED"),
        }
        if _is_finite_number(entry.get("fable_left_pct")):
            row["fable_left_pct"] = round(float(entry["fable_left_pct"]), 1)
        out[row["account"]] = row
    return out or None
