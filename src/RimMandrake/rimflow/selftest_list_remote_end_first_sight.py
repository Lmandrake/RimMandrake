#!/usr/bin/env python3
"""selftest_list_remote_end_first_sight: the promise a-remote-run-is-classed-by-its-hosts-end-at-first-sight of
design/specs/2026-11-23-list-dispatch/boundary.md. A lane run on another host (SteveDesktop) is classed by the end its
host reported, on the Workshop tick that first sees that end. Found by trial C
(design/specs/2026-11-29-one-week-of-mods/trial_c_result.md): `_runs` classed the record it read before
`detached_helper.live_status` copied the host's end into a new record, so a success read UNCLASSED and the attempt was
voided for good (the 23-run fault of 2026-11-22..29, after its repair in failure_class). Offline: a temp state folder,
the host's reading stood in for run_host.remote_status; no ssh, unit or real record."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="list_remote_end_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "_dispatcher")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(TMP, "_list")
os.environ["RM_UNDER_SELFTEST"] = "1"
import detached_helper as DH     # noqa: E402
import list_dispatch as LD       # noqa: E402
import run_host                  # noqa: E402

ITEM, NOW = "RIMMANDRAKE_SELFTEST_REMOTE_LANE_ITEM", 1797000000.0


def plant(unit, host_rec):
    """A lane run on SteveDesktop whose record here still reads running; its host says it ended (host_rec)."""
    run_host.remote_status = lambda rec, runner=None, now=None: (host_rec["status"], dict(host_rec))
    DH.write_record({"unit": unit, "status": "running", "item": ITEM, "host": "stevedesktop", "seat": "BENCH",
                     "at": NOW - 3600, "next_act_owner": LD.FAMILY})


def first_sight(unit, cache, attempt=None):
    run, _ = LD._runs({ITEM}, NOW, 600, cache=cache)
    if attempt is None:
        attempt = {"unit": unit, "at": NOW - 3600, "kind": "work"}
    LD.void_by_system([attempt], run.get(ITEM) or {}, NOW)
    return run.get(ITEM) or {}, attempt


def t_a_remote_run_is_classed_by_its_hosts_end_at_first_sight():
    """A host end of success: the first tick that sees it records the run ended, not system, and voids no attempt;
    with the record cache and without it."""
    got = []
    for i, cache in enumerate((None, {})):
        unit = "rm-detached-bench-selftest-remote-ok-%d" % i
        plant(unit, {"unit": unit, "status": "finished", "result": "success", "ended": NOW - 30, "rc": 0})
        run, att = first_sight(unit, cache)
        got.append((unit in run.get("ended", []), (run.get("system") or {}).get(unit), att.get("void")))
    return all(e and s is None and v is None for e, s, v in got), got


def t_a_remote_run_killed_on_its_host_stays_a_system_end():
    """Stays green: a host end that is a kill (no result of the agent's own) is still a system end that voids the
    attempt, at first sight."""
    got = []
    for i, cache in enumerate((None, {})):
        unit = "rm-detached-bench-selftest-remote-killed-%d" % i
        plant(unit, {"unit": unit, "status": "finished", "result": "killed: no result JSON", "ended": NOW - 30})
        run, att = first_sight(unit, cache)
        got.append((unit in run.get("ended", []), (run.get("system") or {}).get(unit) or "", att.get("void")))
    return all(ended and cause.startswith("KILLED") and void == cause for ended, cause, void in got), got




def t_a_remote_contradiction_is_not_cached_as_an_end():
    got = []
    for i, cache in enumerate((None, {})):
        unit = "rm-detached-bench-selftest-remote-delayed-%d" % i
        plant(unit, {"status": "running"})
        rec = dict(DH.read_record(unit), status="dead", host_end={"status": "running"})
        DH.write_record(rec)
        pending, att = first_sight(unit, cache)
        if unit not in pending.get("live", []) or unit in pending.get("ended", []) or att.get("void") is not None:
            return False, (unit, pending, att)
        # The second sight uses the cache that held the first reading.
        run_host.remote_status = lambda *a, **k: ("finished", {"status": "finished", "result": "success",
                                                            "tokens": 123, "token_unit": "weighted_v2"})
        run, att = first_sight(unit, cache, att)
        got.append((unit in run.get("ended", []), att.get("void"), DH.read_record(unit).get("tokens")))
    return all(ended and void is None and tokens == 123 for ended, void, tokens in got), got


def main():
    fails = 0
    tests = [t_a_remote_contradiction_is_not_cached_as_an_end,
             t_a_remote_run_is_classed_by_its_hosts_end_at_first_sight,
             t_a_remote_run_killed_on_its_host_stays_a_system_end]
    for t in tests:
        try:
            ok, got = t()
        except Exception as e:  # noqa: BLE001
            ok, got = False, "%s: %s" % (type(e).__name__, e)
        print("%s  %s%s" % ("PASS" if ok else "FAIL", t.__name__, "" if ok else "  got: %s" % (got,)))
        fails += 0 if ok else 1
    print("%d of %d passed" % (len(tests) - fails, len(tests)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
