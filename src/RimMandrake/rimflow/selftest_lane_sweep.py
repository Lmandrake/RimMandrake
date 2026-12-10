#!/usr/bin/env python3
"""selftest_lane_sweep.py - the offline sweep of the ticket lane and the work bundles (lane_sweep.py).

Item RIMMANDRAKE_BUILD_LANE_BUNDLE_SWEEP_FIVE_STUCK_STATES_SEEN; page design/specs/2026-11-27-lane-bundle-sweep/boundary.md
(each t_ function is one promise of it, by name). Each *_found test plants one stuck state that was measured live
(design/specs/2026-11-26-simulation-census/evidence.md, rank 2, and the FlowWorks bundle WB-mod-FlowWorks-20261126-113858)
and asserts that the sweep reports it; t_shipped_code_sweeps_clean asserts that the shipped code reports nothing.
The sweep tests print their worst value, its limit and how many cases they read. The fixture reading test prints its
call counts. Offline: a fake clock, a scratch ledger and stores;
nothing launches, closes or publishes. Written before lane_sweep.py, and seen failing on a sweep that cannot see each
fault before it passed.
"""
import os
import tempfile
import sys
import time
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
FAILS = []


def chk(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def LS():
    import lane_sweep
    return lane_sweep


def seen(res, kind, regime):
    """-> the findings of `kind` in `regime`."""
    return [f for f in res["findings"] if f["kind"] == kind and f["regime"] == regime]


def found(name, regime, plant, kind):
    """One planted fault: the sweep of `regime` with `plant` reports a finding of `kind`, and the same regime on the
    shipped code reports none of that kind (so the finding is the plant's, not the regime's)."""
    S = LS()
    bad = S.sweep([regime], plant=plant)
    good = S.sweep([regime])
    hit, clean = seen(bad, kind, regime), seen(good, kind, regime)
    print("     %s: planted %s: %d finding(s) of %s; worst %s, limit %s, cases %d; shipped: %d of that kind, cases %d"
          % (name, plant, len(hit), kind, bad["worst"], bad["limit"], bad["cases"], len(clean), good["cases"]))
    for f in hit[:2]:
        print("       %s" % S.line(f))
    chk(bool(hit), "%s: the sweep reports the planted %s (%s in regime %s)" % (name, plant, kind, regime))
    chk(not clean, "%s: the shipped code shows no %s in regime %s" % (name, kind, regime))
    chk(bad["cases"] > 0 and good["cases"] > 0, "%s: the sweep read cases (%d planted, %d shipped)" % (
        name, bad["cases"], good["cases"]))


def t_block_on_a_finished_ticket_found():
    """evidence rank 2: a block whose predecessor was already closed held 16 h. Plant: block_facts as it read before
    its fix (a closed predecessor still blocks)."""
    found("block on a finished ticket", "block", "block_on_done", "no_ender")


def t_chain_limit_with_no_next_step_found():
    """evidence rank 2: a ticket at the chain limit waited 39 h with no next step. Plant: the Conductor's stops view
    without its chain_stop row, so nobody is told and nothing grants the next run."""
    found("chain limit with no next step", "chain", "chain_no_row", "untold")


def t_load_line_hold_without_end_found():
    """evidence rank 2: the machine-load line held the lane 2.2 h, and nothing tells anyone when it does not fall.
    Plant: the Conductor's stops view without its machine_load notice."""
    found("load-line hold without end", "load_held", "load_no_row", "untold")


def t_bundle_member_rightly_left_open_restarts_found():
    """The FlowWorks bundle WB-mod-FlowWorks-20261126-113858 restarted 5 times, and the Conductor log said "5 of at
    most 3 today" (a daily limit that a bundle does not have). Plant: the continuation line as it read before."""
    found("bundle member rightly left open restarts", "bundle_left_open", "loc_old_line", "false_count")
    S = LS()
    res = S.sweep(["bundle_left_open"])
    b = res["bundles"].get("bundle_left_open") or []
    ends = [x.get("state") for x in b]
    restarts = max([int(x.get("restarts") or 0) for x in b] or [0])
    print("     bundles %s, restarts %d (5 members end one per run, the 6th stays rightly LEFT OPEN)" % (ends, restarts))
    chk(restarts == 5, "bundle member rightly left open: the bundle restarts once per run that ends a member (%d of 5)"
        % restarts)
    chk(ends and ends[-1] == "raised", "bundle member rightly left open: the restart that ends none raises it to the "
        "Conductor (%s)" % (ends[-1] if ends else None))


def t_one_ticket_bundles_found():
    """The Workshop lane launched one bundle per ticket of one system (one-ticket bundles). Plant: system_of without
    the item table, so a ticket with no home of its own stops joining its parent's home."""
    found("one-ticket bundles", "home", "system_per_ticket", "split")


def t_live_bundle_with_no_run_found():
    """A bundle left live with no running unit and no continuation step due must be a no_ender. Plant: note_end a
    no-op, so the bundle stays live after its members close."""
    found("live bundle with no run", "home", "bundle_no_end", "no_ender")
    S = LS()
    hit = [f for f in seen(S.sweep(["home"], plant="bundle_no_end"), "no_ender", "home")
           if str(f.get("decision") or "").startswith("bundle ")]
    chk(bool(hit), "live bundle with no run: the no_ender names the bundle (%d)" % len(hit))


def t_shipped_code_sweeps_clean():
    S = LS()
    t0 = time.time()
    res = S.sweep(S.REGIMES)
    took = time.time() - t0
    print("     %d regime(s), %d case(s), %d finding(s); worst %s, limit %s (%s); %.1f s" % (
        len(S.REGIMES), res["cases"], len(res["findings"]), res["worst"], res["limit"], res.get("worst_at"), took))
    for f in res["findings"][:8]:
        print("       %s" % S.line(f))
    chk(not res["findings"], "shipped code: no ticket or bundle stays in a state that nothing ends (%d finding(s))"
        % len(res["findings"]))
    for regime in S.REGIMES:
        count = res["ticks_checked"].get(regime, 0)
        chk(count == 144, "shipped code: %s checked %d of 144 ticks" % (regime, count))
    chk(set(S.REGIMES) >= {"idle", "block", "chain", "load_held", "load_burst", "bundle_left_open", "home", "death",
                           "refuse", "wait"}, "shipped code: the written range is swept (%s)" % ", ".join(S.REGIMES))


def t_sweep_uses_fixture_readings():
    S = LS()
    import codex_lane as CL
    import list_dispatch as LD
    import mod_work as MW
    import role_launch as RL
    import work_router as WR
    from probe_result import empty

    import handoff_record as HR
    load_cfg = LD.load_cfg
    live_reads = []
    real_read_events = HR.read_events

    def read_events(path=None):
        if HR.journal_path(path) == HR.LIVE_JOURNAL:
            live_reads.append(path)
            return []
        return real_read_events(path)

    def cfg_with_gemini():
        cfg = load_cfg()
        cfg["codex_lane"] = dict(cfg.get("codex_lane", {}), enabled=True, gemini=True)
        return cfg

    # Count the live calls on the old harness without performing them.
    with (mock.patch.object(CL, "read_advice", return_value={"state": "LINE"}) as advice,
          mock.patch.object(CL, "read_notice", return_value=None) as notice,
          mock.patch.object(WR, "gemini_account", side_effect=empty) as gemini,
          mock.patch.object(MW, "mods", return_value=set()) as mods,
          mock.patch.object(LD, "readiness_texts", return_value={}) as readiness,
          mock.patch.object(RL, "unit_state", return_value="active") as unit,
          mock.patch.object(LD, "load_cfg", side_effect=cfg_with_gemini) as settings,
          # the real act runs cli.py on this checkout's ledger, one process per tick: the sweep must stand in for it
          mock.patch.object(LD, "unblock_item", return_value=(1, "selftest")) as unblock,
          # the hand-off journal: each tick reads it; the live one (on the Windows drive, growing) made the check slow
          mock.patch.object(HR, "read_events", side_effect=read_events),
          tempfile.TemporaryDirectory() as tmp):
        caller_cache = os.path.join(tmp, "list_effect")
        with mock.patch.dict(os.environ, RM_LIST_EFFECT_DIR=caller_cache):
            sim, _ = S.run_regime("block", ticks=10)
        isolated_cache = not os.path.exists(caller_cache)
    for name, reader in (("Codex advice", advice), ("account notice", notice), ("Gemini sign-in", gemini),
                         ("mod inventory", mods), ("mod readiness", readiness), ("systemd unit state", unit)):
        chk(reader.call_count == 0, "sweep uses fixture readings: %s host calls = %d" % (name, reader.call_count))
    chk(unblock.call_count == 0, "sweep uses fixture readings: real unblock calls = %d" % unblock.call_count)
    chk(not live_reads, "sweep uses fixture readings: live hand-off journal reads = %d" % len(live_reads))
    chk(settings.call_count == 1, "sweep uses fixture readings: settings loads = %d (one regime)" % settings.call_count)
    chk(isolated_cache, "sweep uses fixture readings: the caller's outcome-check cache was untouched")
    chk(bool(sim.ran) and not sim.findings, "sweep uses fixture readings: simulated runs ended without findings")


def t_sweep_keeps_its_stores_in_memory():
    S = LS()
    made = []
    real = tempfile.mkdtemp

    def spy(*a, **k):
        made.append(k.get("dir"))
        return real(*a, **k)
    with tempfile.TemporaryDirectory() as mem:
        with mock.patch.object(S, "MEMORY_DIR", mem), mock.patch.object(S.tempfile, "mkdtemp", side_effect=spy):
            S.run_regime("idle", ticks=2)
            left = os.listdir(mem)
    chk(made[:1] == [mem], "sweep keeps its stores in memory: the regime's folder is made in %s (%s)" % (mem, made[:1]))
    chk(not left, "sweep keeps its stores in memory: the folder is removed after the regime (%s)" % left)
    made.clear()
    real_access = os.access
    with tempfile.TemporaryDirectory() as mem:
        def read_only_access(path, mode):
            if path == mem and mode & os.W_OK:
                return False
            return real_access(path, mode)

        def read_only_mkdtemp(*a, **k):
            if k.get("dir") == mem:
                raise PermissionError("selftest: memory directory is unwritable")
            return spy(*a, **k)

        with (mock.patch.object(S, "MEMORY_DIR", mem),
              mock.patch.object(S.os, "access", side_effect=read_only_access),
              mock.patch.object(S.tempfile, "mkdtemp", side_effect=read_only_mkdtemp)):
            S.run_regime("idle", ticks=2)
    chk(made[:1] == [None], "sweep keeps its stores in memory: with an unwritable memory folder, the temp dir (%s)"
        % made[:1])

    made.clear()
    with mock.patch.object(S, "MEMORY_DIR", os.path.join(tempfile.gettempdir(), "no-such-memory-dir")), \
            mock.patch.object(S.tempfile, "mkdtemp", side_effect=spy):
        S.run_regime("idle", ticks=2)
    chk(made[:1] == [None], "sweep keeps its stores in memory: with no memory folder, the temp dir (%s)" % made[:1])


def main():
    started, cpu_started = time.perf_counter(), time.process_time()
    for fn in (t_sweep_uses_fixture_readings, t_block_on_a_finished_ticket_found, t_chain_limit_with_no_next_step_found,
               t_load_line_hold_without_end_found, t_bundle_member_rightly_left_open_restarts_found,
               t_one_ticket_bundles_found, t_live_bundle_with_no_run_found,
               t_shipped_code_sweeps_clean, t_sweep_keeps_its_stores_in_memory):
        print("== " + fn.__name__)
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            chk(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, str(e)[:300]))
    print("     full selftest: %.2f s elapsed, %.2f s CPU" % (
        time.perf_counter() - started, time.process_time() - cpu_started))
    print("FAIL %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
