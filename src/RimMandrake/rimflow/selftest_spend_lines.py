#!/usr/bin/env python3
"""selftest_spend_lines.py - a version's stage spend lines are set at its lock from finished versions' measured weighted
tokens per new-or-changed bar (spend_lines.py; item RIMMANDRAKE_SIZE_BUILDER_STOP_FROM_MEASURED_TOKENS_PER_BAR; page
design/specs/2026-12-03-spend-line-at-lock/boundary.md).

Fixtures only: a temp concepts tree, a temp control store, git tags stood in (maturation._tag_show).

  python3 selftest_spend_lines.py [--only name,name]     # ALL PASS and exit 0, else each FAIL and exit 1
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
_T = tempfile.mkdtemp(prefix="spend_lines_")
os.environ["RM_CONTROL_DB"] = os.path.join(_T, "control.db")
os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(_T, "voids.jsonl")

import control as C                  # noqa: E402
import maturation as M               # noqa: E402
import maturation_dispatch as MD     # noqa: E402
import pipeline_control as PC        # noqa: E402
import spend_lines as SL             # noqa: E402

C.init(os.environ["RM_CONTROL_DB"])
NOW = 1_796_300_000.0
CFG = {"stage_ceiling_tokens": 250_000_000, "cap_tokens": 37_500_000, "blind_cap_tokens": 25_000_000,
       "ingame_cap_tokens": 25_000_000}
FAILS = []


def ok(cond, line):
    print(("PASS  " if cond else "FAIL  ") + line)
    if not cond:
        FAILS.append(line)
    return cond


def bars(n, p="B"):
    return ["%s%d" % (p, i) for i in range(1, n + 1)]


def write(root, mod, name, obj):
    p = os.path.join(root, "design", "concepts", mod, "version", name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(obj) if not isinstance(obj, str) else obj)


def row(stage, tokens, unit):
    return {"stages": [stage], "tokens": tokens, "token_unit": "weighted_v2", "unit": unit, "at": "2026-11-20T10:00:00Z"}


def finished(root, mod, n, spend, version="0.1.0", stage="passed"):
    """A finished first version: n bars, its own spend rows."""
    ids = bars(n)
    write(root, mod, "stage_record.json", {"mod": mod, "version": version, "stage": stage, "spend": spend,
                                           "seeded": {"at": "2026-11-19T00:00:00Z"}})
    write(root, mod, "locked_bars.json", {"mod": mod, "version": version, "ids": ids})
    write(root, mod, "test_table.json", {"mod": mod, "version": version, "bars": [{"id": i} for i in ids], "tests": {}})


def locked(root, mod, n, stage="preflight", version="0.1.0"):
    write(root, mod, "stage_record.json", {"mod": mod, "version": version, "stage": stage, "spend": [],
                                           "seeded": {"at": "2026-12-03T00:00:00Z"}})
    write(root, mod, "locked_bars.json", {"mod": mod, "version": version, "ids": bars(n, "N")})
    write(root, mod, "VERSION.json", {"mod": mod, "version": version, "state": "locked"})


def acts(scope_mod):
    c = C.read()
    try:
        return [dict(r) for r in c.execute("SELECT * FROM acts WHERE scope LIKE ?", ("mod:%s/%%" % scope_mod,))]
    finally:
        c.close()


def t_a_newly_locked_version_reads_its_line_from_the_finished_record():
    """The item's acceptance: a newly locked pilot version with 18 bars and one finished version on record reads a
    spend line from that record, not stage_ceiling_tokens."""
    root = tempfile.mkdtemp(prefix="sl_accept_", dir=_T)
    finished(root, "Done", 10, [row("offline_build", 30_000_000, "u1"), row("in_game", 50_000_000, "u2")])
    locked(root, "Fresh", 18, version="0.2.0")
    C.set_limit("Fresh", PC.SPEND_RES["blind_challenge"], 75_000_000, "the previous version's spend line",
                idem="spendline:Fresh@0.1.0:blind_challenge", now=NOW - 5)
    st = {"mods": {"Fresh": {SL.STATE_KEY: {"version": "0.1.0"}}}}
    said = MD.size_spend_lines(root, dict(CFG, advancing=["Fresh"]), st, NOW)     # the tick's step
    _spent, line = MD.stage_spend(CFG, "Fresh", "offline_build", 0)
    _s2, ig = MD.stage_spend(CFG, "Fresh", "in_game", 0)
    _s3, blind = MD.stage_spend(CFG, "Fresh", "blind_challenge", 0)
    why = " ".join(a["why"] for a in acts("Fresh"))
    return ok(line == 108_000_000 and ig == 180_000_000 and blind == CFG["stage_ceiling_tokens"]
              and "Done 0.1.0" in why and "18 every locked bar" in why,
              "a-newly-locked-version-reads-its-line-from-the-finished-record: 3.0M a bar x 18 x 2 = 108M at the "
              "offline build, 5.0M x 18 x 2 = 180M in game, the ceiling at the unmeasured blind stage (line=%s; "
              "in_game=%s; blind=%s; said=%s)" % (line, ig, blind, said))


def t_the_line_is_set_once_per_version():
    root = tempfile.mkdtemp(prefix="sl_once_", dir=_T)
    finished(root, "Done", 10, [row("offline_build", 30_000_000, "u1")])
    locked(root, "Once", 18)
    st = {"mods": {}}
    SL.set_at_lock(root, CFG, st, ["Once"], NOW)
    n1 = len(acts("Once"))
    again = SL.set_at_lock(root, CFG, st, ["Once"], NOW + 60)
    n2 = len(acts("Once"))
    st2 = {"mods": {}}         # a lost state.json: the store's idem key writes no second act
    SL.set_at_lock(root, CFG, st2, ["Once"], NOW + 120)
    n3 = len(acts("Once"))
    return ok(n1 == 1 and n2 == 1 and n3 == 1 and again == {},
              "the-line-is-set-once-per-version: one act, none on the next tick, none with the state lost (%d, %d, %d)"
              % (n1, n2, n3))


def t_a_version_past_the_lock_is_not_sized():
    root = tempfile.mkdtemp(prefix="sl_inflight_", dir=_T)
    finished(root, "Done", 10, [row("offline_build", 30_000_000, "u1")])
    locked(root, "Busy", 18, stage="offline_build")
    said = SL.set_at_lock(root, CFG, {"mods": {}}, ["Busy"], NOW)
    _s, line = MD.stage_spend(CFG, "Busy", "offline_build", 0)
    return ok(said == {} and line == CFG["stage_ceiling_tokens"] and not acts("Busy"),
              "a-version-past-the-lock-is-not-sized: a version already at its offline build keeps its line (%s, %s)"
              % (said, line))


def t_no_finished_version_leaves_the_ceiling():
    root = tempfile.mkdtemp(prefix="sl_none_", dir=_T)
    finished(root, "Walking", 10, [row("offline_build", 30_000_000, "u1")], stage="in_game")
    locked(root, "Alone", 18)
    said = SL.set_at_lock(root, CFG, {"mods": {}}, ["Alone"], NOW)
    _s, line = MD.stage_spend(CFG, "Alone", "offline_build", 0)
    return ok(line == CFG["stage_ceiling_tokens"] and not acts("Alone")
              and all("no finished version" in x for x in said["Alone"]),
              "no-finished-version-leaves-the-ceiling: an unfinished version measures nothing (%s)" % said)


def t_an_unlocked_version_waits_for_its_bars():
    """A next version at the Designer still holds the previous version's locked bars: no line until its own lock."""
    root = tempfile.mkdtemp(prefix="sl_unlocked_", dir=_T)
    finished(root, "Done", 10, [row("offline_build", 30_000_000, "u1")])
    locked(root, "Opening", 18, stage="designer", version="0.2.0")
    write(root, "Opening", "VERSION.json", {"mod": "Opening", "version": "0.2.0", "state": "draft"})
    st = {"mods": {}}
    first = SL.set_at_lock(root, CFG, st, ["Opening"], NOW)
    write(root, "Opening", "VERSION.json", {"mod": "Opening", "version": "0.2.0", "state": "locked"})
    later = SL.set_at_lock(root, CFG, st, ["Opening"], NOW + 60)
    _s, line = MD.stage_spend(CFG, "Opening", "offline_build", 0)
    return ok("not locked" in str(first.get("Opening")) and later.get("Opening") and line == 108_000_000,
              "an-unlocked-version-waits-for-its-bars: no line while draft, its line on the tick after the lock "
              "(%s; %s; %s)" % (first, later, line))


def t_the_floor_and_the_ceiling_bound_the_line():
    rt = {"offline_build": {"rate": 100_000.0, "mod": "A", "version": "0.1.0", "tokens": 1_000_000, "bars": 10, "n": 1},
          "in_game": {"rate": 50_000_000.0, "mod": "B", "version": "0.1.0", "tokens": 500_000_000, "bars": 10, "n": 1}}
    x = SL.lines(CFG, rt, 18, CFG["stage_ceiling_tokens"])
    high_cap = dict(CFG, cap_tokens=150_000_000)
    capped_floor = SL.lines(high_cap, rt, 18, high_cap["stage_ceiling_tokens"])["offline_build"]
    ok(capped_floor["line"] == 250_000_000 and "set by the stage ceiling" in capped_floor["why"],
       "the-floor-and-the-ceiling-bound-the-line: the 250M ceiling bounds a 300M floor (%s)" % capped_floor)
    return ok(x["offline_build"]["line"] == 75_000_000 and "floor" in x["offline_build"]["why"]
              and x["in_game"]["line"] == 250_000_000 and "ceiling" in x["in_game"]["why"],
              "the-floor-and-the-ceiling-bound-the-line: two run caps under, the stage ceiling over (%s)"
              % {k: v["line"] for k, v in x.items()})


def t_the_rate_counts_new_or_changed_bars_and_skips_joined_rows():
    root = tempfile.mkdtemp(prefix="sl_rate_", dir=_T)
    finished(root, "Next", 50, [row("offline_build", 9_000_000, "u1"),
                                {"stages": ["blind_challenge", "in_game"], "tokens": 40_000_000,
                                 "token_unit": "weighted_v2", "unit": "u2", "at": "2026-11-20T10:00:00Z"}],
             version="0.2.0")
    rec = M.load(root, "Next")
    rec["seeded"]["from_version"] = "0.1.0"
    write(root, "Next", "stage_record.json", rec)
    old = M._tag_show
    prev_tt = {"bars": [{"id": i} for i in bars(41)], "tests": {}}
    M._tag_show = lambda rev, path: json.dumps(prev_tt)      # the 0.1.0 pass tag: bars B1..B41
    try:
        vs, skipped = SL.finished_versions(root)
    finally:
        M._tag_show = old
    rt = SL.rates(vs)
    off = rt.get("offline_build") or {}
    return ok(off.get("bars") == 9 and off.get("rate") == 1_000_000.0 and "in_game" not in rt
              and "blind_challenge" not in rt,
              "the-rate-counts-new-or-changed-bars-and-skips-joined-rows: 9M for the 9 bars new since 0.1.0 is 1.0M a "
              "bar; a joined blind+in-game row gives no rate (%s; skipped %s)" % (rt, skipped))


def t_a_later_conductor_limit_stands_over_the_line():
    """A later `pipe limit` is the line; a line standing at the lock (the previous version's, or a Conductor's) is
    replaced and named in the act."""
    root = tempfile.mkdtemp(prefix="sl_hand_", dir=_T)
    finished(root, "Done", 10, [row("offline_build", 30_000_000, "u1")])
    locked(root, "Handed", 18)
    C.set_limit("Handed", PC.SPEND_RES["offline_build"], 75_000_000, "a line typed before the lock", now=NOW - 5)
    SL.set_at_lock(root, CFG, {"mods": {}}, ["Handed"], NOW)
    at_lock = MD.stage_spend(CFG, "Handed", "offline_build", 0)[1]
    named = any("replaces the mod's line of 75.0M" in a["why"] for a in acts("Handed"))
    C.set_limit("Handed", PC.SPEND_RES["offline_build"], 140_000_000, "the Conductor's line", now=NOW + 5)
    _s, line = MD.stage_spend(CFG, "Handed", "offline_build", 0)
    return ok(at_lock == 108_000_000 and named and line == 140_000_000,
              "a-later-conductor-limit-stands-over-the-line: the lock replaces a 75M line and names it, a later "
              "pipe limit stands (at_lock=%s; named=%s; later=%s)" % (at_lock, named, line))




def main(argv=None):
    tests = [t_a_newly_locked_version_reads_its_line_from_the_finished_record,
             t_the_line_is_set_once_per_version,
             t_a_version_past_the_lock_is_not_sized,
             t_no_finished_version_leaves_the_ceiling,
             t_an_unlocked_version_waits_for_its_bars,
             t_the_floor_and_the_ceiling_bound_the_line,
             t_the_rate_counts_new_or_changed_bars_and_skips_joined_rows,
             t_a_later_conductor_limit_stands_over_the_line]   # named here: boundary_check reads which tests main() runs
    argv = sys.argv[1:] if argv is None else argv
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    names = {t.__name__ for t in tests}
    if only and only - names:
        print("FAIL: unknown test(s): %s" % ", ".join(sorted(only - names)))
        return 1
    for t in tests:
        if only is None or t.__name__ in only:
            t()
    print("ALL PASS" if not FAILS else "FAILED: %d" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
