#!/usr/bin/env python3
"""selftest_ceiling_raise.py -- the promises of design/specs/2026-11-29-ceiling-raise-free-game/boundary.md, by name.

Item RIMMANDRAKE_RAISE_SPENT_STAGE_CEILING_FREE_GAME_SAT_IDLE. On 2026-11-28 the FlowWorks Stage 6 ceiling (its release
spent) held the visit's share run for hours while ArchSmall sat free; `./pipe why FlowWorks` said so, and nothing told
the Conductor. The real tick runs here on the in-game fixture of selftest_maturation.copy_ingame (Pyrelands, visit 1
owed), with the stage's spend over the ceiling, a stand-in bridge, a temp Conductor log and a fake clock; the share
case runs the real decide_ingame on the measured FlowWorks visit 14 reading of selftest_visit_share.

Fixtures only: no real unit, game, lock, Conductor log or state.json.

    python3 src/RimMandrake/rimflow/selftest_ceiling_raise.py      exit 0: every check passes
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
ROOT = tempfile.mkdtemp(prefix="ceiling_raise_")
os.environ.update(RM_CONTROL_DB=os.path.join(ROOT, "control.db"), RM_RUN_VOIDS_FILE=os.path.join(ROOT, "voids.json"))
import selftest_maturation as SM                # noqa: E402
import selftest_maturation_dispatch as SD       # noqa: E402
import control                                  # noqa: E402
import maturation as M                          # noqa: E402
import maturation_dispatch as MD                # noqa: E402
import game_names as GN                         # noqa: E402  (game a is ArchBig on Archmagi, Steve1 on SteveDesktop)

control.init(os.environ["RM_CONTROL_DB"])
SM.isolate(ROOT)
FAILS = []
T = SD.T
HEAD = "(RAISE FIRST)"


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def raises(log):
    if not os.path.exists(log):
        return []
    with open(log, encoding="utf-8") as f:
        return [x for x in f.read().split("\n") if HEAD in x]


def tick_world():
    """The in-game fixture and its tick, as selftest_maturation_dispatch.ingame_main builds them."""
    root = os.path.join(ROOT, "tree")
    SM.copy_ingame(root)
    fake, log = os.path.join(root, "fake_dh.py"), os.path.join(root, "fake_dh.log")
    with open(fake, "w") as f:
        f.write(SD.FAKE_DH)
    open(log, "w").close()
    sd = os.path.join(root, "state")
    clog = os.path.join(root, "conductor_log.md")
    os.environ.update(MATURATION_DETACHED_HELPER=fake, FAKE_DH_LOG=log, MATURATION_CLOCK=str(SM.INGAME_CLOCK),
                      MATURATION_BRIEF_DIR=os.path.join(root, "briefs"), RM_MATURATION_DISPATCH_DIR=sd,
                      MATURATION_BRIDGE_IDLE=os.path.join(root, "no_idle.py"))
    os.environ.pop("FAKE_DH_FAIL", None)
    w = {"bridge": (True, "free (stand-in)"), "releases": [], "spent": 50 * T, "filed": []}

    def facts_for(c):
        out = {}
        for mod in c["advancing"]:
            f = M.build_facts(root, mod)
            f["live_units"], f["last_end"], f["stage_runs"], f["run_tokens"] = [], None, {}, {}
            f["box_runs"] = {M.COL["in_game"]: {"rm-detached-bench-earlier-visit-run-1": w["spent"]}}
            out[mod] = MD.add_ingame(root, mod, MD.add_blind(root, mod, f, []), [])
        return out

    fx = {"autonomy": False, "convergence": SD.no_convergence, "repair_launch": SD.REPAIRED_IN_PLACE,
          "account": lambda: (True, "test account"), "known": lambda: set(), "bridge": lambda p: w["bridge"],
          "cert_rerun": lambda mod, key: (1, "selftest: no real certificate rerun", None),
          "file": lambda item, title, why, **kw: (w["filed"].append(item) or True, "filed %s" % item),
          "releases": lambda: (list(w["releases"]), 0), "conductor_log": clog,
          "launch": lambda *a, **k: (False, "selftest: no launch", None)}
    cfg = dict(SD.load_cfg(), advancing=["Pyrelands"], ingame_enabled=True, game_instances=["a"],
               stage_ceiling_tokens=60 * T, ingame_cap_tokens=30 * T, max_live=4)

    def tick(at=0, apply=True):
        return MD.tick(root, cfg, apply, fx=dict(fx, facts=lambda: facts_for(cfg)), now=SM.INGAME_CLOCK + at, page=False)

    def reset():
        shutil.rmtree(sd, ignore_errors=True)
        if os.path.exists(clog):
            os.remove(clog)
        w.update(bridge=(True, "free (stand-in)"), releases=[], spent=50 * T)
    return w, tick, reset, clog, sd


def row(rd):
    return rd["mods"]["Pyrelands"]


def t_a_spent_ceiling_with_a_free_game_raises_once(w, tick, reset, clog, sd):
    reset()
    r1 = tick()
    one = raises(clog)
    r2 = tick(at=60)
    two = raises(clog)
    ln = one[0] if one else ""
    check(row(r1).get("decision") == "ceiling" and len(one) == 1 and "Pyrelands" in ln and GN.show("a") in ln
          and "maturation_dispatch.py release Pyrelands --stage in_game --read-tokens" in ln and "owed" in ln,
          "a-spent-ceiling-with-a-free-game-raises-once: the ceiling refuses visit 1 with game a free -> ONE line, head "
          "%s, naming the mod, the game, the owed checks and the release command (decision %s, lines %s)"
          % (HEAD, row(r1).get("decision"), one))
    check(row(r2).get("decision") == "ceiling" and len(two) == 1,
          "a-spent-ceiling-with-a-free-game-raises-once: a tick one minute on, the same key -> no second line (%d)"
          % len(two))


def t_no_free_game_no_raise(w, tick, reset, clog, sd):
    reset()
    w["bridge"] = (False, "NOT TAKEABLE  held by the selftest")
    r = tick()
    check(row(r).get("decision") == "ceiling" and not row(r).get("ceiling_raise") and not raises(clog),
          "no-free-game-no-raise: the ceiling refuses visit 1 and no game is free -> no line, no ceiling_raise (%s, %s)"
          % (row(r).get("ceiling_raise"), raises(clog)))


def t_a_release_opens_a_new_key(w, tick, reset, clog, sd):
    reset()
    tick()
    # a release that is already spent (another visit's): the record count moves, the ceiling still refuses
    w["releases"] = [{"id": "rel-1", "mod": "Pyrelands", "stage": "in_game", "read_tokens": 1, "release_tokens": 1,
                      "by": "BENCH", "why": "selftest"}]
    st = json.load(open(os.path.join(sd, "state.json")))
    st["mods"]["Pyrelands"].setdefault("releases_used", {})["rel-1"] = {"at": SM.INGAME_CLOCK, "stage": "in_game"}
    with open(os.path.join(sd, "state.json"), "w") as f:
        json.dump(st, f)
    r = tick(at=120)
    check(row(r).get("decision") == "ceiling" and len(raises(clog)) == 2,
          "a-release-opens-a-new-key: after a release record for the mod and stage, the spent ceiling raises one new "
          "line (%d lines, decision %s)" % (len(raises(clog)), row(r).get("decision")))


def t_a_dry_tick_writes_nothing(w, tick, reset, clog, sd):
    reset()
    r = tick(apply=False)
    st = os.path.join(sd, "state.json")
    kept = os.path.exists(st) and json.load(open(st)).get("ceiling_raised")
    check(row(r).get("decision") == "ceiling" and not raises(clog) and not kept,
          "a-dry-tick-writes-nothing: a dry tick on the spent ceiling writes no line and keeps no key (%s, %s)"
          % (raises(clog), kept))


def t_the_share_path_raises_too():
    import selftest_visit_share as VS
    c = VS.cfg(stage_ceiling_tokens=60 * T, ingame_cap_tokens=30 * T)
    f = VS.facts(box_runs={M.COL["in_game"]: {VS.DRIVER: 50 * T}})
    go, r, _ = VS.decide(f=f, c=c)
    cr = r.get("ceiling_raise") or {}
    check(go is False and "the stage ceiling" in (r.get("share_why") or "") and cr.get("game") == "b"
          and cr.get("stage") == "in_game" and cr.get("checks") and "release FlowWorks --stage in_game" in
          (cr.get("release") or ""),
          "the-share-path-raises-too: the ceiling refuses visit 14's share with ArchSmall free -> ceiling_raise names "
          "ArchSmall, the share's checks and the release command (go %s, share_why %s, raise %s)"
          % (go, r.get("share_why"), cr))
    go2, r2, _ = VS.decide(f=f, c=c, bridge=lambda p, game="a": (False, "held (stand-in)"))
    check(not r2.get("ceiling_raise"), "the-share-path-raises-too: with no free game the share row carries no "
                                       "ceiling_raise (%s)" % r2.get("ceiling_raise"))


def main():
    try:
        w, tick, reset, clog, sd = tick_world()
        for t in (t_a_spent_ceiling_with_a_free_game_raises_once, t_no_free_game_no_raise, t_a_release_opens_a_new_key,
                  t_a_dry_tick_writes_nothing):
            try:
                t(w, tick, reset, clog, sd)
            except Exception as e:      # noqa: BLE001  a raise is a FAIL by name, never a crash of the file
                check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
        try:
            t_the_share_path_raises_too()
        except Exception as e:      # noqa: BLE001
            check(False, "t_the_share_path_raises_too raised %s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(ROOT, ignore_errors=True)
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
