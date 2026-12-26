#!/usr/bin/env python3
"""machine_line: one machine's load line, read the same way by ops watch's alarm and by a hand launch's hold.

Page: design/specs/2026-11-29-machine-load-watch/boundary.md. Item:
RIMMANDRAKE_WATCH_MACHINE_LOAD_OPS_MEASURES_NONE_HAND_LAUNCHES_SKIP.

The line is list_dispatch.json `machine_load_per_core` times the machine's cores: the same key that the lane's own gate
(list_dispatch.machine_load) reads, so the lane, ops watch and a hand launch hold at one line. A reading is
{"load1", "load5", "load15", "cores"}, or {"could_not_look": why}: a load that cannot be read is said, never read as 0.

  hand_hold(reading, cfg)   -> (held text or None, note or None): a hand launch holds while the larger of the 1 and 5
                               minute load averages is at or over the line (the lane gate's own reading)
  over_line(reading, cfg)   -> (over, why): the same reading as hand_hold, for ./publish's check line
  sustained_over(reading, cfg) -> (over, why): ops watch rings while the 5 minute load AND the 15 minute load are at or
                               over the ALARM line (alarm_line_of): the 15 minute average says the 5 minute load has
                               stayed there, so one burst of builds does not ring
  alarm_line_of(cores, cfg)  -> the alarm's own line: alarm_load_per_core times the cores, or the launch line when the
                               key is absent. An alarm on the launch line itself relapses on every crossing, because
                               the gates steer the load to that line (RELAPSE_DISK_FIX_DIED_TWICE)
"""
import base64
import json
import math
import os
if __package__:
    from .settings_source import settings_path
else:
    from settings_source import settings_path

HERE = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_CFG = os.path.join(HERE, "list_dispatch.json")
CFG = _DEFAULT_CFG
# The whole machine's load (the user, 2026-12-10: "We need total machine load now just wsl load. That is not a valuable
# number."). Each machine runs its games on the Windows side and its runs inside WSL. /proc/loadavg sees only WSL, and
# counts tasks that wait on the disk. Read 2026-12-10 9:36 PM PST: SteveDesktop WSL load 0.35 per CPU while the machine
# was 46% busy (the two games alone took 2.3 CPUs); Archmagi WSL load 1.20 per CPU while WSL used 7.1 of 14 CPUs.
# The machine load is: the CPUs that Windows reads busy (games, the WSL VM, all else) + the threads that Windows holds
# ready with no CPU (its processor queue) + WSL's own CPU pressure (the share of the last 10 s in which a WSL task
# waited for a CPU, from /proc/pressure/cpu, times WSL's CPUs). 1.00 per CPU = every CPU busy and nothing waiting.
# The count of runnable WSL tasks at one instant was tried first and dropped: it read 21 while Windows read the
# machine 58% busy (2026-12-10), a burst of one moment.
# The disk is in the load too: + the share of the last minute in which EVERY waiting WSL task was stalled on the disk
# (the "full" line of /proc/pressure/io, avg60), times WSL's CPUs. In that share no WSL CPU does work, so a run started
# then only joins the stall. Read 2026-12-12 about 11:15 AM PST on SteveDesktop: io full avg60=68.12 and avg300=68.68, 51
# tasks blocked on the disk, 24 run units live, and the load without the disk read 0.78 per CPU: "room for 4 more".
# A working disk reads low: Archmagi read io full avg60=3.62 at the same minute, with tree checks running.
# The stall counts DISK_WEIGHT times. A jammed disk leaves the CPUs idle (the tasks wait), so the plain share never
# reached the launch line: SteveDesktop, 12:13 PM PST the same day, read 20% busy with io full avg60=68.01 and a Windows
# disk queue of 16 to 54, a sum of 16.0 against the line of 22.5, and the Codex lane started four more jobs there
# between 11:39 and 11:57. With 2.5 a disk stalled half of the last minute reads 1.25 per WSL CPU by itself (the launch
# line set 2026-12-02); the stalls measured in that jam were 46 to 78. A stall of 26, read at 11:40 while the jam
# eased, adds 0.65 per CPU and closes the line only with busy CPUs beside it.
# The stall counts only beside a jam (disk_jam). "full" is the share of time in which every WAITING task waits on the
# disk, so on a WSL with few tasks one git or cp makes it high while the CPUs and the disk have room. Guardian,
# 2026-12-25 about 6:50 PM PST: full avg60 13.4 to 20.4, 62% busy, WSL load average 7, and Windows' disk queue 0.9 on D:
# and 0.3 on C:; the stall added 6 to 9 to the load, and launches were refused at 24.06 and 26.58 against 22.5. In 40
# samples taken there at 6:55 PM, 0 to 2 tasks were blocked while full avg60 read 7 to 9. The jam of 2026-12-12 had a
# disk queue of 16 to 54, 51 blocked tasks and a WSL load average of 72 on 18 CPUs.
DISK_WEIGHT = 2.5
# a jam by the disk itself: the deepest of Windows' physical disks (Avg. Disk Queue Length, mean of the read's samples)
# is at or over this. The shortest queue read in the jam was 16, the longest on a calm disk 1.25: half of the shortest jam.
# A queue can be deep while few tasks wait on it (Guardian, 2026-12-25 7:03 PM PST: queue 16.3, full avg60 6.9): the
# stall then counts, and its own small size keeps it small (3.1 of the 20.4 read)
JAM_DISK_QUEUE = 8.0
# a jam by the tasks: WSL's 1 minute load average less the CPUs that are busy (the tasks that wait) is at or over this
# many for each WSL CPU. 2026-12-12: 72 - 14 = 58 on 18 CPUs; the calm evening of 2026-12-25: 7 - 11, none. The count of
# blocked tasks at one instant is no evidence: it read 0, 19, 3 and 18 within 8 s on a calm disk
JAM_BLOCKED_PER_CPU = 1.0
WIN_POWERSHELL = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
WIN_SCRIPT = ("$s=(Get-Counter '\\Processor(_Total)\\% Processor Time','\\System\\Processor Queue Length',"
              "'\\PhysicalDisk(*)\\Avg. Disk Queue Length' "
              "-SampleInterval 1 -MaxSamples 3).CounterSamples; "
              "$b=($s | Where-Object { $_.Path -like '*processor time' } | Measure-Object CookedValue -Average).Average; "
              "$q=($s | Where-Object { $_.Path -like '*processor queue length' } | Measure-Object CookedValue -Average).Average; "
              "$d=($s | Where-Object { $_.Path -like '*disk queue length' -and $_.InstanceName -ne '_total' } | "
              "Group-Object InstanceName | ForEach-Object { ($_.Group | Measure-Object CookedValue -Average).Average } | "
              "Measure-Object -Maximum).Maximum; "
              "'{0:F2} {1:F2} {2} {3:F2}' -f $b,$q,[Environment]::ProcessorCount,$d")
WIN_B64 = base64.b64encode(WIN_SCRIPT.encode("utf-16-le")).decode("ascii")
# budget: danger=a Windows counter read that never answers holds each launch and tick that asks for the load;
# budget: evidence=the read took 4.1 s and 4.4 s on Archmagi and SteveDesktop (2026-12-10), and 5.7 s with the disk
# budget: counter on SteveDesktop at 100% busy (2026-12-25); 60 s is 10 times that; a
# budget: read that this limit ends is no reading of the machine: the WSL load stands in, and the reading says so
WIN_READ_S = 60
WIN_MARK = "WIN"
# what a host prints for its reading over ssh: the mark and Windows' line (busy percent, queue length, CPUs, disk
# queue; absent when Windows cannot be read), then /proc/loadavg's line, WSL's CPU count, WSL's CPU pressure line and the "full"
# line of WSL's disk pressure
REMOTE_CMD = ("echo %s; timeout %d %s -NoProfile -EncodedCommand %s 2>/dev/null | tail -n 1; "
              "cat /proc/loadavg; nproc; head -n 1 /proc/pressure/cpu; sed -n 2p /proc/pressure/io" % (WIN_MARK, WIN_READ_S, WIN_POWERSHELL, WIN_B64))
# the local reading is taken at most this often; between readings the last one stands
CACHE_S = 30
FLAG = "--despite-load"


def _is_default_cfg(path):
    return os.path.abspath(os.fspath(path)) == os.path.abspath(_DEFAULT_CFG)


def _store_settings():
    import sys
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import control_settings as S
    return S


def _load_json_file(path):
    with open(settings_path(path), encoding="utf-8") as fh:
        d = json.load(fh)
    if not isinstance(d, dict):
        raise ValueError("%s holds %s, not an object" % (path, type(d).__name__))
    return d


def lane_cfg(path=None):
    """-> list_dispatch settings as a dict (steering keys from the control store for the default path).
    Raises OSError, ValueError, SettingMissing or SettingUnreadable when it cannot be read."""
    target = CFG if path is None else path
    if not _is_default_cfg(target):
        return _load_json_file(target)
    with open(settings_path(_DEFAULT_CFG), encoding="utf-8") as fh:
        d = json.load(fh)
    if not isinstance(d, dict):
        raise ValueError("%s holds %s, not an object" % (_DEFAULT_CFG, type(d).__name__))
    store = _store_settings()
    d = store.overlay_step("ticket-lane-steering", d)
    d["alarm_load_per_core"] = store.setting("ticket_lane.alarm_load_per_core")
    return d


def line_of(cores, cfg=None):
    """-> (line, per core, why not). The line is machine_load_per_core times cores; None with the cause when either
    cannot be read. Pure when cfg is given."""
    if cfg is None:
        if _is_default_cfg(CFG):
            per = _store_settings().setting("ticket_lane.machine_load_per_core")
        else:
            try:
                cfg = lane_cfg()
            except (OSError, ValueError) as e:
                return None, None, "list_dispatch.json could not be read: %s" % e
            per = cfg.get("machine_load_per_core")
    else:
        per = cfg.get("machine_load_per_core")
    if not isinstance(per, (int, float)) or isinstance(per, bool) or per <= 0 or not math.isfinite(per):
        return None, None, "list_dispatch.json machine_load_per_core is %r, not a finite number over 0" % (per,)
    if not isinstance(cores, int) or isinstance(cores, bool) or cores <= 0:
        return None, per, "the core count could not be read (%r)" % (cores,)
    return float(per) * cores, float(per), None


def alarm_line_of(cores, cfg=None):
    """-> (line, per core, why not): ops watch's alarm line. alarm_load_per_core times cores; with no such key, the
    launch line (line_of). A key that is not a finite number at or over machine_load_per_core is no line, with its cause: an
    alarm under the launch line rings on a load that the gates do not yet hold. Pure when cfg is given."""
    if cfg is None:
        import sys
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import control as C
        try:
            cfg = lane_cfg()
        except (OSError, ValueError, C.Unreadable, C.Refused) as e:
            return None, None, "control store / list_dispatch.json could not be read: %s" % e
    line, launch_per, why = line_of(cores, cfg)
    if line is None or "alarm_load_per_core" not in cfg:
        return line, launch_per, why
    per = cfg.get("alarm_load_per_core")
    if not isinstance(per, (int, float)) or isinstance(per, bool) or per < launch_per or not math.isfinite(per):
        return None, None, ("list_dispatch.json alarm_load_per_core is %r, not a finite number at or over machine_load_per_core "
                            "(%g)" % (per, launch_per))
    return float(per) * cores, float(per), None


def _figure(v):
    """-> v as a float when it is a finite number at or over 0, else None. Pure."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
        return None
    return float(v)


def disk_jam(disk_queue, wsl_load1, busy_cpus, wsl_cpus):
    """-> True when the disk is jammed: its queue is deep (JAM_DISK_QUEUE), or many WSL tasks wait (WSL's 1 minute load
    average less the busy CPUs, at or over JAM_BLOCKED_PER_CPU for each WSL CPU). False when both read calm. None when
    neither shows a jam and one could not be read: no reading of a calm disk. Pure."""
    dq, l1 = _figure(disk_queue), _figure(wsl_load1)
    if dq is not None and dq >= JAM_DISK_QUEUE:
        return True
    if l1 is not None and l1 - busy_cpus >= JAM_BLOCKED_PER_CPU * wsl_cpus:
        return True
    return None if dq is None or l1 is None else False


def machine_load(busy_pct, queue, win_cpus, wsl_wait_pct=None, wsl_cpus=None, wsl_io_full_pct=None, disk_queue=None,
                 wsl_load1=None):
    """-> the whole machine's load: busy CPUs + Windows' ready queue + WSL's CPU pressure (percent of time a task
    waited) times WSL's CPUs + DISK_WEIGHT times WSL's disk stall (percent of time every waiting task was stalled on
    the disk) times WSL's CPUs, or None when the Windows figures are not finite numbers in range. The stall counts
    beside a jam, or when the evidence of a jam could not be read (disk_jam); beside a calm disk it adds nothing. Pure."""
    try:
        b, q, n = float(busy_pct), float(queue), int(win_cpus)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(b) and math.isfinite(q)) or b < 0 or b > 100.5 or q < 0 or n <= 0:
        return None
    extra = 0.0
    if (isinstance(wsl_wait_pct, (int, float)) and math.isfinite(wsl_wait_pct) and 0 <= wsl_wait_pct <= 100
            and isinstance(wsl_cpus, int) and wsl_cpus > 0):
        extra = float(wsl_wait_pct) / 100.0 * wsl_cpus
    if (isinstance(wsl_io_full_pct, (int, float)) and not isinstance(wsl_io_full_pct, bool)
            and math.isfinite(wsl_io_full_pct) and 0 <= wsl_io_full_pct <= 100
            and isinstance(wsl_cpus, int) and wsl_cpus > 0
            and disk_jam(disk_queue, wsl_load1, b / 100.0 * n, wsl_cpus) is not False):
        extra += DISK_WEIGHT * float(wsl_io_full_pct) / 100.0 * wsl_cpus
    return b / 100.0 * n + q + extra


def stand_in_load1(load1, wsl_wait_pct, wsl_cpus, wsl_io_full_pct):
    """-> the 1 minute load that stands in when Windows cannot be read: WSL's own, or the part of machine_load that WSL
    reads itself (its CPU pressure and its weighted disk stall, with nothing counted for Windows) when that is larger.
    The machine's load is at least that part. A jammed disk is also what makes the Windows read fail: Guardian,
    2026-12-23 11:28Z, read io full avg60=71.90 and no Windows line, and WSL's 21.31 alone was under the launch line of
    22.5, so work could start onto the jam. Pure."""
    part = machine_load(0.0, 0.0, 1, wsl_wait_pct, wsl_cpus, wsl_io_full_pct)
    return max(load1, part)


def _pressure_pct(line, kind="some", avg="avg10"):
    """-> the percent of one line of a /proc/pressure file (default: the avg10 of the "some" line, the CPU reading;
    the disk reading is the avg60 of the "full" line), or None when the line is not that line. Pure."""
    f = (line or "").split()
    if not f or f[0] != kind:
        return None
    for tok in f[1:]:
        if tok.startswith(avg + "="):
            try:
                v = float(tok[len(avg) + 1:])
            except ValueError:
                return None
            return v if math.isfinite(v) and 0 <= v <= 100 else None
    return None


def _win_line(line):
    """-> (busy percent, queue length, CPUs, deepest disk queue) from Windows' line, or None when it is not that line.
    The disk queue is None when the line has no such figure (its counter could not be read). Pure."""
    f = (line or "").split()
    if len(f) not in (3, 4):
        return None
    try:
        b, q, n = float(f[0]), float(f[1]), int(f[2])
    except ValueError:
        return None
    try:
        dq = _figure(float(f[3])) if len(f) == 4 else None
    except ValueError:
        dq = None
    return (b, q, n, dq) if machine_load(b, q, n) is not None else None


def parse(text):
    """-> a reading from REMOTE_CMD's output, or {"could_not_look": why}. With Windows' line the three loads are the
    whole machine's load (machine_load) and "source" is "machine". Without it (an older host, or Windows could not be
    read) they are WSL's load averages, the 1 minute one no lower than WSL's own disk and CPU stall (stand_in_load1), and
    "source" is "wsl": a known under-reading, said, never taken for the machine."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    win = None
    if lines and lines[0] == WIN_MARK:
        lines = lines[1:]
        if lines:
            win = _win_line(lines[0])
            if win is not None:
                lines = lines[1:]
    if len(lines) < 2:
        return {"could_not_look": "the load reading has %d line(s), want the loadavg line and the core count" % len(lines)}
    f = lines[0].split()
    try:
        l1, l5, l15 = (float(x) for x in f[:3])
        cores = int(lines[1])
    except (ValueError, IndexError):
        return {"could_not_look": "the load reading %r does not parse" % "\n".join(lines[:2])}
    if any(x != x or x < 0 for x in (l1, l5, l15)) or cores <= 0:
        return {"could_not_look": "the load reading %r is out of range" % "\n".join(lines[:2])}
    wait = _pressure_pct(lines[2]) if len(lines) > 2 else None
    io_full = _pressure_pct(lines[3], "full", "avg60") if len(lines) > 3 else None
    if win is None:
        out = {"load1": stand_in_load1(l1, wait, cores, io_full), "load5": l5, "load15": l15, "cores": cores, "source": "wsl"}
        if io_full is not None:
            out["io_full_pct"] = io_full
        return out
    total = machine_load(win[0], win[1], win[2], wait, cores, io_full, win[3], l1)
    out = {"load1": total, "load5": total, "load15": total, "cores": win[2], "source": "machine",
           "busy_pct": win[0], "queue": win[1], "wsl_load1": l1}
    if io_full is not None:
        out["io_full_pct"] = io_full
    if win[3] is not None:
        out["disk_queue"] = win[3]
    return out


try:
    import posix                # os.getloadavg IS posix.getloadavg; a test's stub replaces the os attribute only
    _LIVE_LOADAVG = posix.getloadavg
except (ImportError, AttributeError):
    _LIVE_LOADAVG = getattr(os, "getloadavg", None)


def _cache_path():
    import sys
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import doorbell
    return os.path.join(doorbell.state_dir(), "machine_load.json")


def smooth(prev, x, dt_s):
    """-> (1 min, 5 min, 15 min) averages after one new reading x taken dt_s after prev (a tuple of three, or None).
    Each average moves toward x by 1 - exp(-dt/its minutes). With no prev, or a prev older than 15 minutes, all three
    start at x. Pure."""
    if prev is None or dt_s is None or dt_s < 0 or dt_s > 900:
        return (x, x, x)
    return tuple(p + (1.0 - math.exp(-dt_s / tau)) * (x - p) for p, tau in zip(prev, (60.0, 300.0, 900.0)))


def _probe():
    import sys
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import probe_result
    return probe_result


def _read_windows(runner=None):
    """-> probe_result: (busy percent, queue length, CPUs, disk queue or None) read from Windows now, or could_not_look/failed(cause)."""
    import subprocess
    PR = _probe()
    try:
        r = (runner or subprocess.run)([WIN_POWERSHELL, "-NoProfile", "-EncodedCommand", WIN_B64],
                                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=WIN_READ_S)
    except (OSError, subprocess.SubprocessError) as e:
        return PR.could_not_look("Windows' CPU counters: %s: %s" % (type(e).__name__, e))
    out = [ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip()]
    win = _win_line(out[-1]) if out else None
    if win is None:
        return PR.failed("Windows' CPU counters answered %r (exit %s), not busy percent, queue length and CPUs" % (
            (out[-1] if out else ""), r.returncode))
    return PR.value(win)


def _wsl_wait_pct():
    """-> probe_result: the percent of the last 10 s in which a WSL task waited for a CPU, or could_not_look/failed."""
    PR = _probe()
    try:
        with open("/proc/pressure/cpu", encoding="ascii") as fh:
            line = fh.readline()
    except OSError as e:
        return PR.could_not_look("/proc/pressure/cpu: %s" % e)
    pct = _pressure_pct(line)
    return PR.failed("/proc/pressure/cpu's first line is %r" % line.strip()) if pct is None else PR.value(pct)


def _wsl_io_full_pct():
    """-> probe_result: the percent of the last minute in which every waiting WSL task was stalled on the disk."""
    PR = _probe()
    try:
        with open("/proc/pressure/io", encoding="ascii") as fh:
            lines = fh.read().splitlines()
    except OSError as e:
        return PR.could_not_look("/proc/pressure/io: %s" % e)
    pct = _pressure_pct(lines[1], "full", "avg60") if len(lines) > 1 else None
    return PR.failed("/proc/pressure/io has no full line with avg60: %r" % lines[:2]) if pct is None else PR.value(pct)


def machine_loadavg(now=None, read_windows=_read_windows, path=None):
    """-> (1 min, 5 min, 15 min) of the WHOLE machine's load (machine_load), read at most every CACHE_S seconds and
    smoothed over the readings in machine_load.json. When Windows cannot be read: WSL's os.getloadavg() with the 1
    minute load no lower than WSL's own stall (stand_in_load1; an under-reading of the machine, better than no brake),
    and the cache keeps why."""
    import time
    now = time.time() if now is None else now
    path = path or _cache_path()
    rec = None
    try:
        with open(path, encoding="utf-8") as fh:
            rec = json.load(fh)
    except (OSError, ValueError):
        rec = None
    ok = (isinstance(rec, dict) and isinstance(rec.get("at"), (int, float)) and isinstance(rec.get("avg"), list)
          and len(rec["avg"]) == 3 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in rec["avg"]))
    if ok and rec.get("source") == "machine" and 0 <= now - rec["at"] < CACHE_S:
        return tuple(float(v) for v in rec["avg"])
    got = read_windows()
    wait = _wsl_wait_pct()
    io = _wsl_io_full_pct()
    if not got.ok:
        # Windows could not be read: WSL's averages stand in, and the cache keeps why (the next caller reads again)
        _note_stand_in(path, rec if ok else None, now, got.cause)
        l1, l5, l15 = (float(v) for v in os.getloadavg())
        return (stand_in_load1(l1, wait.value if wait.ok else None, os.cpu_count(), io.value if io.ok else None), l5, l15)
    win = got.value
    disk_queue = win[3] if len(win) > 3 else None
    try:
        wsl_load1 = float(os.getloadavg()[0])
    except OSError as e:
        wsl_load1, load1_why = None, "could not look: %s" % e
    x = machine_load(win[0], win[1], win[2], wait.value if wait.ok else None, os.cpu_count(),
                     io.value if io.ok else None, disk_queue, wsl_load1)
    prev = tuple(float(v) for v in rec["avg"]) if ok and rec.get("source") == "machine" else None
    avg = smooth(prev, x, (now - rec["at"]) if prev is not None else None)
    _write_cache(path, {"at": now, "avg": list(avg), "source": "machine", "busy_pct": win[0], "queue": win[1],
                        "cpus": win[2], "now": x, "wsl_wait": wait.value if wait.ok else "could not look: %s" % wait.cause,
                        "wsl_io_full": io.value if io.ok else "could not look: %s" % io.cause,
                        "disk_queue": disk_queue if disk_queue is not None else "could not look: no figure in Windows' line",
                        "wsl_load1": wsl_load1 if wsl_load1 is not None else load1_why})
    return avg


def _write_cache(path, rec):
    """Write the cache. A write that fails leaves the old file: this caller keeps its reading and the next caller
    reads Windows again."""
    tmp = "%s.%d.tmp" % (path, os.getpid())
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(rec, fh)
        os.replace(tmp, path)
    except OSError as e:
        import sys
        print("machine_line: the load cache %s was not written: %s" % (path, e), file=sys.stderr)


def _note_stand_in(path, rec, now, cause):
    """Keep in the cache that the last reading was WSL's stand-in and why; the machine's averages stay as they were."""
    keep = dict(rec) if isinstance(rec, dict) else {}
    keep["stand_in_at"], keep["stand_in_why"] = now, str(cause)
    _write_cache(path, keep)


def loadavg():
    """The one reader of this machine's load: the whole machine (machine_loadavg), Windows side included. Under the
    door's flag (test_process.DOOR_MARK) the live reading raises TEST READ LIVE STATE (test_process.TestReadLiveState);
    a stubbed os.getloadavg passes and is returned as it is (a test's own load)."""
    if os.getloadavg is _LIVE_LOADAVG:
        import sys
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import test_process
        test_process.refuse_live_read("the machine load (os.getloadavg)")
        return machine_loadavg()
    return os.getloadavg()


def read_local(getloadavg=None, cpu_count=os.cpu_count):
    """-> this machine's reading, or {"could_not_look": why}. getloadavg None: loadavg() (guarded under the door)."""
    try:
        l1, l5, l15 = (getloadavg or loadavg)()
    except OSError as e:
        return {"could_not_look": "the load average could not be read: %s" % e}
    cores = cpu_count()
    if not cores:
        return {"could_not_look": "the core count could not be read"}
    return {"load1": float(l1), "load5": float(l5), "load15": float(l15), "cores": int(cores)}


def per_cpu(load, cores):
    """-> load divided by the CPU count, rounded to two decimals (1.00 = every CPU busy), or None when either cannot be
    read as a finite load at or over 0 and a whole CPU count over 0. Pure."""
    if isinstance(load, bool) or not isinstance(load, (int, float)) or not math.isfinite(load) or load < 0:
        return None
    if isinstance(cores, bool) or not isinstance(cores, int) or cores <= 0:
        return None
    return round(float(load) / cores, 2)


def per_cpu_text(load, cores):
    """-> the one wording of a machine's load for a person: load per CPU first, the raw load and the CPU count in brackets
    ("1.44 per CPU (load 20.13, 14 CPUs)"). A load or a core count that cannot be read -> "COULD NOT LOOK (...)", never 0.
    Pure."""
    val = per_cpu(load, cores)
    if val is None:
        return "COULD NOT LOOK (load %s, CPUs %s)" % (
            "unreadable" if per_cpu(load, 1) is None else "%g" % round(float(load), 2),
            "unreadable" if per_cpu(0, cores) is None else cores)
    return "%.2f per CPU (load %g, %d CPU%s)" % (val, round(float(load), 2), cores, "" if cores == 1 else "s")


def _loads(r, deciding=None):
    """-> one reading for a person: the load that decides, per CPU first (default: the larger of the 1 and 5 minute
    averages, the lane gate's reading), then the three raw averages."""
    d = max(r["load1"], r["load5"]) if deciding is None else deciding
    return "%s; averages 1 min %.1f, 5 min %.1f, 15 min %.1f" % (per_cpu_text(d, r["cores"]), r["load1"], r["load5"],
                                                              r["load15"])


def sustained_over(reading, cfg=None):
    """-> (over, why). Over: the 5 minute and the 15 minute load averages are both at or over the alarm line
    (alarm_line_of). A reading or a line that cannot be read -> (None, its cause): no verdict. Pure when cfg is given."""
    if "could_not_look" in reading:
        return None, reading["could_not_look"]
    if cfg is None:
        import sys
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import control as C
        try:
            cfg = lane_cfg()
        except (OSError, ValueError, C.Unreadable, C.Refused) as e:
            return None, "control store / list_dispatch.json could not be read: %s" % e
    line, per, why = alarm_line_of(reading.get("cores"), cfg)
    if line is None:
        return None, why
    key = "alarm_load_per_core" if "alarm_load_per_core" in cfg else "machine_load_per_core"
    over = reading["load5"] >= line and reading["load15"] >= line
    return over, "%s: %s the alarm line of %g (%g per core, list_dispatch.json %s)" % (
        _loads(reading, min(reading["load5"], reading["load15"])),
        "the 5 and 15 minute loads are at or over" if over else "under", line, per, key)


def over_line(reading, cfg=None):
    """-> (over, why). Over: the larger of the 1 and 5 minute load averages is at or over the line (the lane gate's
    reading, and the hand launch's). A reading or a line that cannot be read -> (None, its cause): no verdict. Used by
    ./publish's check line (treecheck_slots.load_over). Pure when cfg is given."""
    if "could_not_look" in reading:
        return None, reading["could_not_look"]
    line, per, why = line_of(reading.get("cores"), cfg)
    if line is None:
        return None, why
    over = max(reading["load1"], reading["load5"]) >= line
    return over, "%s: %s the line of %g (%g per core, list_dispatch.json machine_load_per_core)" % (
        _loads(reading), "at or over" if over else "under", line, per)


def hand_hold(reading, cfg=None, host="this machine"):
    """-> (held, note). held: the text of a hold when the larger of the 1 and 5 minute load averages is at or over the
    line, with its path to pass (FLAG and a reason). note: a could-not-look line, and the launch goes on. Pure when cfg
    is given."""
    if "could_not_look" in reading:
        return None, "NOTE: the hand launch's load hold did not look (%s); the launch goes on" % reading["could_not_look"]
    line, per, why = line_of(reading.get("cores"), cfg)
    if line is None:
        return None, "NOTE: the hand launch's load hold did not look (%s); the launch goes on" % why
    if max(reading["load1"], reading["load5"]) < line:
        return None, None
    import game_names
    return ("HELD: the load on %s (%s) is at or over its line of %g (%g per core, list_dispatch.json "
            "machine_load_per_core), and a hand launch waits while it is. "
            "Launch it later, start it on a machine under its line (--host NAME), or, if it must start now, name why: "
            "%s \"<why it cannot wait>\"" % (game_names.show_machine(host), _loads(reading), line, per, FLAG)), None
