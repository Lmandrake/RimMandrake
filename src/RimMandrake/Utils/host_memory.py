#!/usr/bin/env python3
"""host_memory.py - which program holds the memory of Archmagi, and one Conductor log line when it stays short.

Page of promises: design/specs/2026-12-30-archmagi-upkeep/memory_boundary.md.

    host_memory.py            the reading now: free memory of Windows, then the largest holders with their sizes

upkeep.py calls watch() on each pass (about every 2.5 min). It reads the free memory from Augur's windows-host.json, and asks
Windows for the holders only when free memory has stayed under LINE_GB for LOW_FOR_S. Then the Conductor log gets one line, and
no other until free memory has been over CLEAR_GB. It frees nothing, stops no process, and rings no phone.

WHY IT DOES NOT HAND THE DISK CACHE OF LINUX BACK (`echo 1 > /proc/sys/vm/drop_caches`), measured on Archmagi 2026-12-30
1:21 to 1:30 PM PST, every 5 s, with the machine at its usual work (load 20 to 24):
                          WSL held    Linux disk cache    Windows free    read from the disk
  the 2 minutes before    27.1 GB     20.6 GB             6.8 GB          5.5 GB in 120 s
  17 s after              25.0 GB      8.4 GB             7.5 GB
  48 s after (lowest)     23.6 GB      9.5 GB             8.2 GB
  78 s after              24.1 GB     13.4 GB             9.8 GB
  108 s after             27.3 GB     20.1 GB             6.7 GB          21.7 GB in 108 s
Windows gained 3 GB at the most, for about 60 s, and all of it was gone after 108 s. A second act, with compact_memory after
it, was back at 27.2 GB in 78 s. So the act helps for under two minutes and costs about 17 GB of extra reading: no line and
no pause between two acts makes it worth its cost. What bounds the cache is the ceiling of WSL (`memory=28GB` in
C:\\Users\\Mandrake\\.wslconfig), which is read only when WSL starts.

Exit: 0 read, 3 COULD NOT LOOK.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, "..", "rimflow"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

GB = 1 << 30
# One loaded game holds about 6 GB (two held 12 GB on 2026-12-30), so under 6 GB the next game start pushes others to the disk.
# In the 7 days to 2026-12-30 (9481 minutes of telemetry) free memory was under 6 GB 54 times, and only 3 of those lasted 5
# minutes or more: about 3 lines a week. Under 5 GB for 5 minutes: 2; under 7 GB: 8.
LINE_GB = 6.0
LOW_FOR_S = 300
CLEAR_GB = 8.0
# Two passes further apart than this leave minutes unread. Of 1499 gaps between passes to 2026-12-30 the median was 136 s and
# the 99th of 100 was 340 s: a slow pass of a busy machine must not end the count, or a shortage under load is never told.
GAP_S = 400
STALE_S = 180           # Augur takes the reading about each 55 s; older than this it says nothing about now
SILENT_S = 3600         # a reading that is missing for so long is a fault of the reader, said as one
TOP = 5
# budget: danger=a powershell.exe that never returns holds the metronome's one beat; longest=1.6 s
CALL_S = 60
NAMES = {"vmmemWSL": "WSL", "vmmem": "WSL", "RimWorldWin64": "RimWorld"}
PS = ("Get-Process | Group-Object ProcessName | ForEach-Object { '{0}|{1}|{2}' -f $_.Name, $_.Count, "
      "($_.Group | Measure-Object WorkingSet64 -Sum).Sum }")


def host_file():
    import rmpaths
    return os.path.join(os.environ.get("AUGUR_HOME") or str(rmpaths.rm_data_root().parent / "augur"), "live", "windows-host.json")


def free_now(now, path=None):
    """-> (free GB, total GB, when it was read). Raises OSError when there is no reading."""
    try:
        with open(path or host_file(), encoding="utf-8") as f:
            r = json.load(f)
        return r["free_kb"] / (1 << 20), r["total_kb"] / (1 << 20), r["observed_at"]
    except (ValueError, KeyError, TypeError) as e:
        raise OSError("Augur's windows-host.json does not read: %s: %s" % (type(e).__name__, e))


def holders(run=None):
    """-> [(name, processes, bytes in memory)], largest first. Raises OSError when Windows gave no list."""
    env = None
    if run is None:
        import test_process
        if test_process.under_test():
            raise test_process.TestReadLiveState("a test reads no live process list (host_memory)")
        sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "infrastructure", "stevedesktop", "rm_ssd"))
        from rm_ssd_check import interop_env    # a systemd unit has no WSL_INTEROP
        run, env = subprocess.run, interop_env()
    import open_front
    try:
        r = run([open_front.POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", PS], capture_output=True, text=True,
                errors="replace", timeout=CALL_S, stdin=subprocess.DEVNULL, env=env)
    except (OSError, subprocess.SubprocessError) as e:
        raise OSError("powershell.exe: %s: %s" % (type(e).__name__, e))
    out = []
    for ln in (r.stdout or "").splitlines():
        p = ln.strip().split("|")
        if len(p) == 3 and p[1].isdigit() and p[2].isdigit():
            out.append((NAMES.get(p[0], p[0]), int(p[1]), int(p[2])))
    if not out:
        raise OSError("Windows gave no process list (exit %s): %s" % (r.returncode, ((r.stderr or "") + (r.stdout or "")).strip()))
    return sorted(out, key=lambda x: -x[2])


def linux_cache(path="/proc/meminfo"):
    """-> the bytes of Linux memory that are only a copy of what stands on the disk."""
    got = {}
    with open(path, encoding="ascii") as f:
        for ln in f:
            k, _, v = ln.partition(":")
            got[k] = int(v.split()[0]) * 1024
    return got["Cached"] + got["Buffers"] + got["SReclaimable"] - got.get("Shmem", 0)


def holders_text(rows, cache):
    said = []
    for name, n, size in rows[:TOP]:
        more = " (%.1f GB of it disk cache of Linux)" % (cache / GB) if name == "WSL" and cache is not None else \
            " in %d processes" % n if n > 1 else ""
        said.append("%s %.1f GB%s" % (name, size / GB, more))
    return ", ".join(said)


def _cache():
    try:
        return linux_cache()
    except (OSError, KeyError, ValueError):
        return None


def watch(now, d=None, read=free_now, ask=holders, tell=None):
    """One look, for upkeep.py. -> ([what it says], cause of a fault or None)."""
    import upkeep
    p = os.path.join(d or upkeep.udir(), "host_memory.json")
    try:
        st = upkeep._read(p)
    except (OSError, ValueError):
        st = {}
    try:
        free, total, at = read(now)
        why = None if now - at <= STALE_S else "its reading is %d min old" % ((now - at) / 60)
    except OSError as e:
        free, why = None, str(e)
    last = st.get("at")
    if why:                     # the record keeps the age of the last good reading, which rm-deadman reads too
        said = "UNMEASURED: %s" % why
        if st.pop("low_since", None):   # minutes that were not read break the count of a shortage
            upkeep._write(p, st)
        return [said], said if last is None or now - last >= SILENT_S else None
    new = {"at": now, "free_gb": round(free, 1), "line_gb": LINE_GB, "told": st.get("told"), "holders": st.get("holders")}
    out = None
    if free > CLEAR_GB:
        new["told"] = None
    if free < LINE_GB:
        # a gap in the readings breaks the count: what was not read is not known to have been short
        new["low_since"] = st["low_since"] if st.get("low_since") and now - last <= GAP_S else now
        if now - new["low_since"] >= LOW_FOR_S and not new["told"]:
            try:
                new["holders"] = holders_text(ask(), _cache())
            except OSError as e:
                upkeep._write(p, new)
                return None, "the holders could not be read: %s" % e
            line = "MEMORY SHORT on Archmagi: Windows has %.1f GB free of %.0f, under %g GB for %d min. Largest holders: %s." % (
                free, total, LINE_GB, (now - new["low_since"]) / 60, new["holders"])
            (tell or _tell)(line, now)
            new["told"] = now
            out = [line]
    upkeep._write(p, new)
    return out, None


def _tell(line, now):
    import conductor_log_guard as CLG
    CLG.append(CLG.LIVE, "\n%s — %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), line))


def main():
    now = time.time()
    try:
        free, total, at = free_now(now)
        print("Windows on Archmagi: %.1f GB free of %.0f, read %d s ago%s" % (
            free, total, now - at, "" if now - at <= STALE_S else " (OLD)"))
    except OSError as e:
        print("free memory COULD NOT LOOK: %s" % e)
    try:
        rows = holders()
    except OSError as e:
        print("COULD NOT LOOK: %s" % e)
        return 3
    print("largest holders: " + holders_text(rows, _cache()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
