#!/usr/bin/env python3
"""conhost_reap.py: end a headless Windows console host that spins for ever. Dry run by default; --apply ends.

A headless conhost.exe can keep one processor busy for days after its Windows program has ended (Guardian, five on
2026-12-25, four on 2026-12-27 at 43 processor hours each; the busy reading held launches off the machine). Lesson:
infrastructure/state/lessons/20261226T033844Z-BENCH-guardian-headless-conhost-spins.md.

A process is ended only when all hold: its name is conhost.exe; its command line has --headless; it used over 0.7 of
one processor between two readings at least 10 minutes apart; it is over 1 hour old. Anything that could not be read
ends nothing and prints COULD NOT LOOK. Page: design/specs/2026-12-27-conhost-reap/boundary.md.

Runs on Guardian after each hourly scratch reap (the rm-scratch-reap drop-in of systemd/stevedesktop).
Reading: ~/.local/state/rm-conhost-reap/ (state.json: the last reading of each host; ended.log: one line for each
ended process, with its parent and start time).

    conhost_reap.py            say what would be ended; writes nothing
    conhost_reap.py --apply    end them, keep the readings, write ended.log

Exit: 0 read (ended something or nothing), 3 the reading failed (COULD NOT LOOK), 1 an end failed.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "infrastructure" / "stevedesktop" / "rm_ssd"))
from rm_ssd_check import interop_env  # noqa: E402  a systemd unit has no WSL_INTEROP; this picks a live socket

PS = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
# budget: danger=a powershell.exe that never returns holds the reaper's oneshot unit active, so no later run fires;
# budget: evidence=Windows calls from Guardian have hung (infrastructure/stevedesktop/RUNBOOK.md); longest=4s
PS_TIMEOUT_S = 300
NAME = "conhost.exe"
HEADLESS = re.compile(r"(^|\s)--headless(\s|$)")
# The three limits guard one danger: ending the console of live work. A live build's console prints for minutes, not for
# an hour at a full processor.
MIN_CORES = 0.7
MIN_GAP_S = 600
MIN_AGE_S = 3600
EPOCH_TICKS = 621_355_968_000_000_000    # .NET ticks (100 ns) at 1970-01-01 UTC
STATE_DIR = Path.home() / ".local" / "state" / "rm-conhost-reap"
END, KEEP, BLIND = "END", "KEEP", "COULD NOT LOOK"
RC_END_FAILED, RC_BLIND = 1, 3

READ_PS = r"""
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
$all = @(Get-CimInstance Win32_Process)
$by = @{}; foreach ($p in $all) { $by[[int]$p.ProcessId] = $p }
$rows = @(foreach ($p in $all) {
  if ($p.Name -ne 'conhost.exe') { continue }
  $pa = $by[[int]$p.ParentProcessId]
  $ticks = $null; if ($p.CreationDate) { $ticks = [string]$p.CreationDate.ToUniversalTime().Ticks }
  $cpu = $null; if ($null -ne $p.KernelModeTime -and $null -ne $p.UserModeTime) { $cpu = ($p.KernelModeTime + $p.UserModeTime) / 1e7 }
  # A parent younger than its child is another process that got the old parent's id.
  $parent = $null; if ($pa -and $p.CreationDate -and $pa.CreationDate -le $p.CreationDate) { $parent = $pa.Name }
  [pscustomobject]@{ pid = [int]$p.ProcessId; name = $p.Name; cmd = $p.CommandLine; ticks = $ticks; cpu_s = $cpu
                     ppid = [int]$p.ParentProcessId; parent = $parent }
})
[pscustomobject]@{ now = [string][DateTime]::UtcNow.Ticks; rows = $rows } | ConvertTo-Json -Depth 4 -Compress
"""


def epoch(ticks: str) -> float:
    return (int(ticks) - EPOCH_TICKS) / 1e7


def judge(row: dict, prev: dict | None, now: float) -> tuple[str, str]:
    """-> (END | KEEP | COULD NOT LOOK, why). `prev` is {"cpu_s", "at"} of this same process, or None."""
    if (row.get("name") or "").lower() != NAME:
        return KEEP, "not " + NAME
    if not row.get("ticks"):
        return BLIND, "no start time"
    if row.get("cpu_s") is None:
        return BLIND, "no processor time"
    age = now - epoch(row["ticks"])
    if age <= MIN_AGE_S:
        return KEEP, "young: %d s old" % age
    if not prev:
        return KEEP, "first reading"
    gap = now - prev["at"]
    if gap < MIN_GAP_S:
        return KEEP, "readings %d s apart" % gap
    cores = (row["cpu_s"] - prev["cpu_s"]) / gap
    if cores <= MIN_CORES:
        return KEEP, "%.2f of one processor over %d s" % (cores, gap)
    said = "%.2f of one processor over %d s, %.1f h old" % (cores, gap, age / 3600)
    if not row.get("cmd"):
        return BLIND, "no command line, at " + said
    if not HEADLESS.search(row["cmd"]):
        return KEEP, "not --headless, at " + said
    return END, said


def key(row: dict) -> str:
    return "%s:%s" % (row["pid"], row["ticks"])     # the start time keeps a reused process id apart


def step(reading: dict, state: dict) -> tuple[list[tuple[dict, str, str]], dict, float]:
    """One reading against the kept ones -> ([(row, verdict, why)], the state to keep, the reading's time). A kept
    reading stays until one at least MIN_GAP_S later replaces it."""
    now = epoch(reading["now"])
    out, keep = [], {}
    for row in reading["rows"]:
        k = key(row) if row.get("ticks") else None
        prev = state.get(k) if k else None
        out.append((row, *judge(row, prev, now)))
        if k and prev and 0 <= now - prev["at"] < MIN_GAP_S:
            keep[k] = prev
        elif k and row.get("cpu_s") is not None:
            keep[k] = {"cpu_s": row["cpu_s"], "at": now}
        elif k and prev:
            keep[k] = prev
    return out, keep, now


def powershell(script: str) -> tuple[str | None, str]:
    """-> (stdout, "") or (None, why)."""
    enc = base64.b64encode(script.encode("utf-16-le")).decode()
    try:
        r = subprocess.run([PS, "-NoProfile", "-NonInteractive", "-EncodedCommand", enc], capture_output=True,
                           text=True, errors="replace", timeout=PS_TIMEOUT_S, stdin=subprocess.DEVNULL,
                           env=interop_env(), cwd="/mnt/c")
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "powershell.exe: %s: %s" % (type(e).__name__, e)
    if r.returncode != 0:
        return None, "powershell.exe rc=%d: %s" % (r.returncode, (r.stderr or r.stdout).strip()[-300:])  # cut-ok: the end of an error for one journal line
    return r.stdout, ""


def read_processes() -> tuple[dict | None, str]:
    text, why = powershell(READ_PS)
    if text is None:
        return None, why
    try:
        reading = json.loads(text.strip().lstrip("\ufeff"))
        int(reading["now"])
        assert isinstance(reading["rows"], list)
    except (ValueError, KeyError, TypeError, AssertionError):
        return None, "the process list did not read: %r" % text.strip()[:200]  # cut-ok: a sample of unreadable output for one journal line
    return reading, ""


def end_script(row: dict) -> str:
    """Check the identity and end it using the process object's retained Windows handle."""
    # Process.Handle opens and retains a handle that StartTime and Kill reuse on Windows.
    # Win32_Process.CreationDate carries microseconds, so compare at that precision.
    return (r"""$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
$p = Get-Process -Id %d -ErrorAction SilentlyContinue
if (-not $p) { 'GONE'; exit 0 }
try {
  $null = $p.Handle
  $ticks = $p.StartTime.ToUniversalTime().Ticks
  if ($p.ProcessName -ne '%s' -or ($ticks - ($ticks %% 10)) -ne %d) { 'CHANGED'; exit 0 }
  $p.Kill()
  'ENDED'
} finally {
  $p.Dispose()
}
""" % (int(row["pid"]), NAME.removesuffix(".exe"), int(row["ticks"])))


def end_process(row: dict) -> tuple[str, str]:
    """-> (ENDED | GONE | CHANGED, "") or ("FAILED", why)."""
    text, why = powershell(end_script(row))
    if text is None:
        return "FAILED", why
    said = text.strip().splitlines()[-1:] or [""]
    if said[0] not in ("ENDED", "GONE", "CHANGED"):
        return "FAILED", "answered %r" % text.strip()[:200]  # cut-ok: a sample of an odd answer for one journal line
    return said[0], ""


def local(t: float) -> str:
    return datetime.fromtimestamp(t, ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d %I:%M:%S %p %Z")


def describe(row: dict) -> str:
    return "pid=%s parent=%s:%s started=%s" % (row["pid"], row.get("ppid"), row.get("parent") or "gone",
                                               local(epoch(row["ticks"])) if row.get("ticks") else "unread")


def load_state(path: Path) -> dict:
    try:
        state = json.loads(path.read_text())
        assert all(isinstance(v["cpu_s"], (int, float)) and isinstance(v["at"], (int, float)) for v in state.values())
        return state
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, AssertionError) as e:
        print("COULD NOT LOOK at the kept readings (%s: %s): this run counts as the first one" % (path, type(e).__name__))
        return {}


def main(argv=None, read=read_processes, end=end_process, state_dir: Path = STATE_DIR) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="end the spinning hosts and keep the readings")
    a = ap.parse_args(argv)
    t0 = time.monotonic()
    reading, why = read()
    if reading is None:
        print("conhost reap: COULD NOT LOOK, nothing ended: " + why)
        return RC_BLIND
    state_path = state_dir / "state.json"
    rows, keep, now = step(reading, load_state(state_path))
    ended = failed = 0
    for row, verdict, why in rows:
        if verdict == BLIND:
            print("conhost reap: COULD NOT LOOK at %s: %s" % (describe(row), why))
        if verdict != END:
            continue
        if not a.apply:
            print("conhost reap: WOULD END %s: %s" % (describe(row), why))
            continue
        result, detail = end(row)
        if result == "ENDED":
            ended += 1
            line = "%s ENDED %s: %s" % (local(now), describe(row), why)
            print("conhost reap: " + line)
            state_dir.mkdir(parents=True, exist_ok=True)
            with open(state_dir / "ended.log", "a") as f:
                f.write(line + "\n")
        else:
            failed += result == "FAILED"
            print("conhost reap: %s %s %s" % (result, describe(row), detail))
    if a.apply:
        state_dir.mkdir(parents=True, exist_ok=True)
        tmp = state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(keep))
        os.replace(tmp, state_path)
    print("conhost reap: %d %s read, %d ended, %d end failed, %.0f s" % (len(rows), NAME, ended, failed, time.monotonic() - t0))
    return RC_END_FAILED if failed else 0


if __name__ == "__main__":
    sys.exit(main())
