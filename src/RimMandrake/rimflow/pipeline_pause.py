"""pipeline_pause.py: does a stop of everything, or of one mod, hold this start now? (`./pipe off all|<Mod>`)

Item RIMMANDRAKE_ADD_PAUSE_ALL_AND_UP_NEXT_HOLD_LEAKED. The stop is a switch of the control store (control.py). A store
that cannot be read reads as a stop, never as running.
"""
import datetime as dt
import os
import time

from mod_owner_hold import key     # the hold's one decider, so a stop and a hold agree


def store_entries(now=None):
    """-> (the `all` entry or None, {mod: entry}) of the control store's control-layer switches (control.py: `pipe off
    all|<Mod>`): {"why", "by", "at", "until", "act", "mod"}. On SteveDesktop they are Archmagi's
    copy's (control_snapshot.use_snapshot), never the local store's. Raises control.Unreadable."""
    import control as C
    now = time.time() if now is None else now
    snap_env = (os.environ.get("RM_CONTROL_SNAPSHOT") or "").strip()
    SNAP = None
    try:
        import control_snapshot as SNAP
    except ModuleNotFoundError as e:     # a checkout without the ssh-bearing module (the Work Desktop's) reads its own store unless RM_CONTROL_SNAPSHOT asks for a copy
        if e.name != "control_snapshot" or snap_env:
            raise C.Unreadable("control_snapshot import failed: %s" % e) from e
    except ImportError as e:
        raise C.Unreadable("control_snapshot import failed: %s" % e) from e
    if SNAP is not None and SNAP.use_snapshot():
        sw, _, why = C._switches_of_copy(now)
        if sw is None:
            raise C.Unreadable("Archmagi's copy of the switches: %s" % why)
        rows = [dict(r, who="Archmagi's copy", ts=None) for r in sw
                if r["layer"] == "control" and (r["scope"] == "all" or str(r["scope"]).startswith("mod:"))]
    else:
        rows = C._q("SELECT s.scope, s.why, s.until, s.who, s.act, s.extra, a.ts FROM switches s LEFT JOIN acts a "
                    "ON a.id = s.act WHERE s.layer = 'control' AND (s.scope = 'all' OR s.scope LIKE 'mod:%')")
    al, mods = None, {}
    for r in rows:
        if r["until"] is not None and now >= float(r["until"]):
            continue
        if C._extra(r).get("provider"):     # `pipe off --provider X` stops X's runs only, at admission (run_passes)
            continue
        e = {"why": r["why"], "by": r["who"] or "?", "at": float(r["ts"] if r["ts"] is not None else now),
             "until": r["until"], "act": r["act"]}
        if r["scope"] == "all":
            al = e
        else:
            e["mod"] = r["scope"][4:]
            mods[e["mod"]] = e
    return al, mods


def pac(t):
    return dt.datetime.fromtimestamp(float(t)).strftime("%Y-%m-%d %-I:%M %p")


def line(e):
    return "%s; by %s since %s; %s" % (e.get("why"), e.get("by") or "?", pac(e["at"]),
                                       "until %s, then it ends by itself" % pac(e["until"]) if e.get("until")
                                       else "until lifted (`./pipe on %s --why ...`)" % (e.get("mod") or "all"))


def blocks(mod=None, now=None):
    """-> why `mod` (None: any work) may not start now, or None."""
    import control as C
    try:
        al, mods = store_entries(now)
    except C.Unreadable as e:
        return "PAUSED: the control store cannot be read (%s), so nothing starts until it can" % e
    if al:
        return "PAUSED (all): %s" % line(al)
    e = mods.get(key(mod)) if mod else None
    return "PAUSED (%s): %s" % (key(mod), line(e)) if e else None
