#!/usr/bin/env python3
"""selftest_one_mod_rule.py: the one-mod rule of his ruling of 9:28 AM PST 2026-12-02 holds every mod that is not on the
advancing list, with the owner holds and the per-mod OFF switches lifted. Page:
design/specs/2026-12-02-noon-holds-off/boundary.md (each test is named for a promise). Item
RIMMANDRAKE_REHEARSE_NOON_HOLDS_OFF_ONLY_IGNITION_STARTS.

The cases are the real shapes that the noon rehearsal on a copy of the control store found (runbook.md section 3):
the Maturation tick would start a LeaningScrub builder, a DirectSun autolock, and steward runs on concepts that `widen`
discovered, and the ticket lane would admit the LeaningScrub scene ticket whose only mod evidence is its title heading.

    python3 src/RimMandrake/rimflow/selftest_one_mod_rule.py       exit 0 when every check prints PASS
"""
import contextlib
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))

import selftest_maturation_autonomy as SMA  # noqa: E402  the fixture world of the real tick (fake launchers)

FAILS = []


def ok(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


@contextlib.contextmanager
def _tick_env():
    import control as C
    tmp = tempfile.mkdtemp(prefix="one_mod_rule_")
    saved = {k: os.environ.get(k) for k in ("RM_OWNER_HOLD_FILE", "RM_MATURATION_DISPATCH_DIR",
                                            "MATURATION_BRIEF_DIR", "RM_CONTROL_DB", "RM_CONTROL_SNAPSHOT_NO_AUTO")}
    try:
        root = os.path.join(tmp, "root")
        db = os.path.join(tmp, "control.db")
        C.init(db)
        with open(os.path.join(tmp, "mod_owner_hold.json"), "w") as f:     # no owner hold: the holds are lifted at noon
            json.dump({"holds": []}, f)
        os.environ["RM_CONTROL_DB"] = db
        os.environ["RM_CONTROL_SNAPSHOT_NO_AUTO"] = "1"
        os.environ["RM_OWNER_HOLD_FILE"] = os.path.join(tmp, "mod_owner_hold.json")
        os.makedirs(os.path.join(root, "design", "concepts"))
        os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(tmp, "state")
        os.environ["MATURATION_BRIEF_DIR"] = os.path.join(tmp, "briefs")
        os.makedirs(os.environ["RM_MATURATION_DISPATCH_DIR"])
        yield root, db
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


def t_a_mod_off_the_advancing_list_gets_no_tick_launch():
    """The noon rehearsal (copy of rev 509, code a18135b65e8): with mod_pipeline.advancing = ["Ignition"] and the holds
    and OFF switches lifted, the dry tick read `would_launch` for a LeaningScrub builder, a DirectSun autolock, and
    FeverWood, GelatinousSlime and Stillsand steward runs: widen appends each discovered concept to the advancing list."""
    with _tick_env() as (root, _db):
        bars = ["b%d" % i for i in range(6)]
        # a builder owed on a discovered mod that waits, and a steward owed (a hand step) on another
        SMA.fresh_state()
        w = SMA.World({"LeaningScrub": SMA.offline("LeaningScrub", "build", refused=bars),
                       "Ignition": SMA.offline("Ignition", "build", refused=bars)},
                      found=["LeaningScrub", "Ignition"])
        rd, g = SMA.run(w, ["Ignition"], root)
        stage = [x for x in w.launched if x[0] == "stage"]
        ok(not any(x[1] == "LeaningScrub" for x in stage),
           "a builder owed on LeaningScrub (discovered, not on the list): no launch (launched %s)" % stage)
        ok(g("LeaningScrub").get("decision") == "not_advancing" and g("LeaningScrub").get("klass") == "held",
           "its row reads not_advancing, class held (read %s/%s)" % (g("LeaningScrub").get("decision"),
                                                                     g("LeaningScrub").get("klass")))
        ok("advancing" in str(g("LeaningScrub").get("why")) and "pipe set mod_pipeline.advancing" in
           str(g("LeaningScrub").get("why")), "its why names the advancing list and the command that adds the mod (%s)"
           % str(g("LeaningScrub").get("why"))[:160])
        ok(any(x[1] == "Ignition" for x in stage) and g("Ignition").get("decision") in ("launched", "launch"),
           "Ignition, on the list, launches its builder as before (read %s; launched %s)" % (
               g("Ignition").get("decision"), stage))
        SMA.fresh_state()
        w = SMA.World({"Stillsand": SMA.offline("Stillsand", "hand step", hand=["walk_bars_confirmed"])},
                      found=["Stillsand"])
        rd, g = SMA.run(w, ["Ignition"], root)
        ok(not w.launched and g("Stillsand").get("decision") == "not_advancing",
           "a steward owed on Stillsand (discovered, not on the list): no brief launched, row not_advancing (read %s; "
           "launched %s)" % (g("Stillsand").get("decision"), w.launched))
        rd, g = SMA.run(w, ["Ignition", "Stillsand"], root, now=SMA.CLOCK + 60)
        ok(any(x[0] == "brief" for x in w.launched),
           "the same steward launches once Stillsand is on the advancing list (launched %s)" % w.launched)
        # DirectSun shape: autolock owed on a discovered concept off the advancing list
        SMA.fresh_state()
        w = SMA.World({"DirectSun": {"mod": "DirectSun", "stage": "designer", "live_units": []}},
                      dstate={"DirectSun": {"status": "locked", "stage": 5, "history": []}},
                      locked=False, found=["DirectSun"])
        rd, g = SMA.run(w, ["Ignition"], root)
        ok(not w.autolocked and g("DirectSun").get("decision") == "not_advancing",
           "DirectSun autolock (discovered, not on the list): no autolock, row not_advancing (read %s; locks %s)"
           % (g("DirectSun").get("decision"), w.autolocked))
        rd, g = SMA.run(w, ["Ignition", "DirectSun"], root, now=SMA.CLOCK + 60)
        ok(w.autolocked == ["DirectSun"],
           "DirectSun autolocks once on the advancing list (locks %s)" % w.autolocked)
        # Slot-stealing guard: at max_live=1, a non-advancing mod in ingame_queue owing a build must not steal the slot
        # from Ignition owing a steward (or build)
        SMA.fresh_state()
        st_path = os.path.join(os.environ["RM_MATURATION_DISPATCH_DIR"], "state.json")
        with open(st_path, "w", encoding="utf-8") as f:
            json.dump({"mods": {}, "ingame_queue": {"LeaningScrub": SMA.CLOCK - 300}}, f)
        w = SMA.World({"LeaningScrub": SMA.offline("LeaningScrub", "build", refused=bars),
                       "Ignition": SMA.offline("Ignition", "hand step", hand=["walk_bars_confirmed"])},
                      found=["LeaningScrub", "Ignition"])
        rd, g = SMA.run(w, ["Ignition"], root, cfg=dict(SMA.CFG, max_live=1))
        ok(any(x[0] == "brief" for x in w.launched) and g("LeaningScrub").get("decision") == "not_advancing"
           and g("Ignition").get("decision") in ("launched", "steward"),
           "max_live=1 with LeaningScrub in ingame_queue: Ignition gets its slot, LeaningScrub reads not_advancing "
           "(Ignition=%s, LeaningScrub=%s, launched=%s)" % (
               g("Ignition").get("decision"), g("LeaningScrub").get("decision"), w.launched))
        # a row that starts nothing is not changed: a passed version rests
        SMA.fresh_state()
        w = SMA.World({"Pyrelands": {"mod": "Pyrelands", "stage": "passed", "version": "0.3.0", "live_units": []}},
                      found=["Pyrelands"])
        rd, g = SMA.run(w, ["Ignition"], root)
        ok(g("Pyrelands").get("klass") == "rested" and not w.launched,
           "a passed version off the list still reads rested (read %s)" % g("Pyrelands").get("klass"))


def _game(item, advancing=("Ignition",), mods=("LeaningScrub", "GelatinousSlime", "FlowWorks", "Ignition")):
    import list_dispatch as LD
    import mod_work
    mw = mod_work.of(item, set(mods), item.get("prose", ""))
    return LD.game_work(item["id"], LD.work_of(_Obj(item), mw), list(advancing)), mw


class _Obj(object):
    def __init__(self, d):
        self.__dict__.update(d)


def t_a_single_mod_heading_is_game_work():
    """The real ticket RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS (no home; its check is the shared
    acceptance script with the mod as its argument): on the copy it was admitted by `work_router.py send --dry-run`
    and placed on SteveDesktop by `work_router.py plan` once the LeaningScrub hold was lifted."""
    scene = {"id": "RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS", "home": None, "kind": "task",
             "title": "LeaningScrub (held, locked): replace sc_colony_walk and floor_persistence (table.md section 3). "
                      "Starts when the hold lifts",
             "effect": "cmd:python3 src/RimMandrake/rimflow/acceptance/oversized_scenes_accept.py LeaningScrub"}
    (game, why), mw = _game(scene)
    ok(game and "LeaningScrub" in why, "the LeaningScrub scene ticket is LeaningScrub's game work (read %s: %s)"
       % (game, why))
    ok(mw.get("mod") is None, "the heading does not make it the Maturation Pipeline's ticket (mod %r)" % mw.get("mod"))
    (game, why), _ = _game(dict(scene, home={"home": "unplaced"}))
    ok(game, "an unplaced home reads the same (read %s: %s)" % (game, why))
    (game, why), _ = _game(scene, advancing=("Ignition", "LeaningScrub"))
    ok(not game, "once LeaningScrub is on the advancing list it is not held (read %s: %s)" % (game, why))
    for title in ("When the hold on GelatinousSlime lifts: repair the art router",
                  "GelatinousSlime: script scenes with LeaningScrub",
                  "Repair the tool that refused creature art as FlowWorks"):
        (game, why), _ = _game(dict(scene, title=title, effect="cmd:python3 src/RimMandrake/rimflow/selftest_x.py"))
        ok(not game, "a title that only mentions a mod stays eligible: %r (read %s: %s)" % (title, game, why))
    (game, why), _ = _game(dict(scene, home={"home": "pipeline:list-dispatch"}))
    ok(not game, "a pipeline home is never game work (read %s: %s)" % (game, why))


def main():
    for t in (t_a_mod_off_the_advancing_list_gets_no_tick_launch,
              t_a_single_mod_heading_is_game_work):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a crash is a failure of that test, said by name
            import traceback
            traceback.print_exc()
            ok(False, "%s crashed: %s: %s" % (t.__name__, type(e).__name__, e))
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
