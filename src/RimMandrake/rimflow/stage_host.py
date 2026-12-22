#!/usr/bin/env python3
"""stage_host.py - which machine starts a Maturation Pipeline run that needs no game: Archmagi, or SteveDesktop.

Item RIMMANDRAKE_PLACE_OFFLINE_MOD_STAGES_ON_STEVEDESKTOP_HE_RELEASED. Measured 2026-11-22 to 2026-11-29
(design/specs/2026-11-29-dispatcher-grill/one_page.md section 2.3): SteveDesktop ran under 3 live runs in 160 of 169
hours, 35 of them while Archmagi's load was at or over its line of 28, and that load came mostly from mod work, which
the Maturation tick started on Archmagi only. The owner, 2026-11-29 12:09 AM PST: "SteveDesktop is released from any
restrictions on work items. It resumes the same work as Archmagi as possible for its hardware and config to support".

The rule (page design/specs/2026-11-29-stage-host/boundary.md): a run of the tick that needs no game (a Stage 3 builder,
a blind judge, a steward, an offline fixer) starts on a host of list_dispatch.json `hosts` when Archmagi's load is at or
over its line (list_dispatch.machine_load: machine_load_per_core times the cores) and that host has room
(list_dispatch.host_room: its live runs, its account, its own gate, its disk). Archmagi keeps the run when it is under
its line, because some tools are on Archmagi only. A run that needs a game, resumes a session (the session's transcript
is on this machine), or is a Test Pilot sitting stays on Archmagi. A host's work switch (host_work_switch.py) still
refuses mod work. A reading that cannot be made places nothing: the run starts on Archmagi, as before, and the line says
why. maturation_dispatch.json `stage_hosts` false turns the rule off; `stage_hosts_not_for` names mods that a host
cannot work, with the reason.

  python3 src/RimMandrake/rimflow/stage_host.py show [<Mod>]     where an offline run of <Mod> would start now (reads ssh)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

_placed = {}        # host -> runs placed there by this process (one tick is one process): its room counts them


def stays(game=None, session=None, pilot=False, live=False):
    """-> why the run stays on Archmagi whatever the load, or None. Pure. The caller says what the run needs: an in-game
    visit is given its game, a fixer whose items need the game is live; the stage alone decides nothing (a steward at
    Stage 6 reads records, offline)."""
    if game:
        return "it drives %s, a game of Archmagi" % game
    if live:
        return "its work needs a live game"
    if pilot:
        return "it is a Test Pilot sitting on Archmagi's games"
    if session:
        return "it resumes session %s, whose transcript is on Archmagi" % session
    return None


def place(lane_cfg, mod, load, cores, hosts, placed=None, not_for=None):
    """-> (host or None, why). Pure but for the work switch file (list_dispatch.switch_refuses). `hosts` is
    list_dispatch.host_facts' reading, or a callable that makes it (called only when Archmagi is at its line, since the
    reading costs ssh calls)."""
    import list_dispatch as LD
    if not lane_cfg.get("hosts"):
        return None, "no host is configured (list_dispatch.json hosts)"
    if (not_for or {}).get(mod):
        return None, "%s is not for a host: %s" % (mod, not_for[mod])
    over, owhy, cnl = LD.machine_load(lane_cfg, load, cores)
    if cnl:
        return None, "Archmagi keeps it: %s" % cnl
    if not over:
        return None, "Archmagi keeps it: its load %s is under its line" % ("%.1f" % load if load is not None else "-")
    facts = hosts() if callable(hosts) else hosts
    host, why = LD.host_room(lane_cfg, facts, dict(placed or {}))
    if not host:
        return None, "Archmagi keeps it (%s), no host has room: %s" % (owhy, why)
    no = LD.switch_refuses(host, {"mod": mod})
    if no:
        return None, "Archmagi keeps it (%s): %s" % (owhy, no)
    return host, "%s; %s has room" % (owhy, LD._shown(host))


def where(cfg, mod, game=None, session=None, pilot=False, live=False, fx=None):
    """-> (host or None, why): the tick's one call. cfg is maturation_dispatch's. fx["stage_host"] stands in for the
    whole reading ({"lane": cfg, "load": n, "cores": n, "hosts": facts}); without it the live machine is read."""
    if not cfg.get("stage_hosts", True):
        return None, "maturation_dispatch.json stage_hosts is false"
    why = stays(game, session, pilot, live)
    if why:
        return None, "Archmagi keeps it: %s" % why
    try:
        r = (fx or {}).get("stage_host")
        if r is None and _under_selftest():
            return None, "Archmagi keeps it: a test process reads no machine (give fx stage_host)"
        if r is None:
            r = reading()
        elif callable(r):
            r = r()
        host, why = place(r["lane"], mod, r.get("load"), r.get("cores"), r.get("hosts"), _placed,
                          cfg.get("stage_hosts_not_for"))
    except Exception as e:      # noqa: BLE001 - could not look: the run starts here, as before, and says why
        return None, "Archmagi keeps it: the host reading failed (%s: %s)" % (type(e).__name__, e)
    return host, why


def _under_selftest():
    import test_process
    return test_process.under_test()


def booked(host):
    """A run placed on `host` started: this tick's later placements count it."""
    _placed[host] = _placed.get(host, 0) + 1


def reading():
    """-> the live reading: the lane's config, Archmagi's load and cores, and the hosts' facts (lazily, over ssh)."""
    import list_dispatch as LD
    lane = LD.load_cfg()
    ld = LD.load_now()
    return {"lane": lane, "load": ld.value if ld.ok else None, "cores": os.cpu_count(),
            "hosts": lambda: LD.host_facts(lane, {})}


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if not a or a[0] != "show":
        print(__doc__)
        return 2
    mod = a[1] if len(a) > 1 else "-"
    import list_dispatch as LD
    import maturation_dispatch as MD
    host, why = where(MD.load_cfg(), mod)
    print("%s: %s" % (LD._shown(host or "Archmagi"), why))
    return 0


if __name__ == "__main__":
    sys.exit(main())
