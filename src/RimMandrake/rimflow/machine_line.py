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
# what a host prints for its reading over ssh: /proc/loadavg's line, then its core count
REMOTE_CMD = "cat /proc/loadavg; nproc"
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


def parse(text):
    """-> a reading from REMOTE_CMD's output (/proc/loadavg's line, then nproc), or {"could_not_look": why}."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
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
    return {"load1": l1, "load5": l5, "load15": l15, "cores": cores}


try:
    import posix                # os.getloadavg IS posix.getloadavg; a test's stub replaces the os attribute only
    _LIVE_LOADAVG = posix.getloadavg
except (ImportError, AttributeError):
    _LIVE_LOADAVG = getattr(os, "getloadavg", None)


def loadavg():
    """os.getloadavg(): the one reader of this machine's load. Under the door's flag (test_process.DOOR_MARK) the live
    reading raises TEST READ LIVE STATE (test_process.TestReadLiveState); a stubbed os.getloadavg passes."""
    if os.getloadavg is _LIVE_LOADAVG:
        import sys
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import test_process
        test_process.refuse_live_read("the machine load (os.getloadavg)")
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
    return ("HELD: the load on %s (%s) is at or over its line of %g (%g per core, list_dispatch.json "
            "machine_load_per_core), and a hand launch waits while it is. "
            "Launch it later, start it on a machine under its line (--host NAME), or, if it must start now, name why: "
            "%s \"<why it cannot wait>\"" % (host, _loads(reading), line, per, FLAG)), None
