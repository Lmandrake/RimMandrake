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
import selftest_maturation as _SM  # noqa: E402  # the ledger and run records of its own: no live state (item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)
_SM.own_world(tempfile.mkdtemp(prefix="one_mod_rule_world_"))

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


def _game(item, advancing=("Ignition",), mods=("LeaningScrub", "GelatinousSlime", "FlowWorks", "WreckedMachines", "Ignition")):
    import list_dispatch as LD
    import mod_work
    mw = mod_work.of(item, set(mods), item.get("prose", ""))
    return LD.game_work(item["id"], LD.work_of(_Obj(item), mw), list(advancing)), mw


class _Obj(object):
    def __init__(self, d):
        self.__dict__.update(d)


def t_a_single_mod_heading_is_game_work():
    """The real ticket RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS (no home; its check is the shared
    acceptance script with the mod as its argument) and RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN
    (spaced CamelCase heading 'Wrecked Machines:')."""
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
    # Spaced CamelCase heading: real ticket RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN
    smelter = {"id": "RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN", "home": None, "kind": "task",
               "title": "Wrecked Machines: a kind C hunt on the Refurbished smelter that held 'Smelt metal from slag: "
                        "100%' for 56000 ticks with no output and a clean log",
               "effect": None}
    (game, why), _ = _game(smelter)
    ok(game and "WreckedMachines" in why,
       "spaced CamelCase heading 'Wrecked Machines:' is WreckedMachines's game work (read %s: %s)" % (game, why))
    for title in ("When the hold on GelatinousSlime lifts: repair the art router",
                  "GelatinousSlime: script scenes with LeaningScrub",
                  "Wrecked Machines: script scenes with Leaning Scrub",
                  "Repair the tool that refused creature art as FlowWorks"):
        (game, why), _ = _game(dict(scene, title=title, effect="cmd:python3 src/RimMandrake/rimflow/selftest_x.py"))
        ok(not game, "a title that only mentions a mod stays eligible: %r (read %s: %s)" % (title, game, why))
    (game, why), _ = _game(dict(scene, home={"home": "pipeline:list-dispatch"}))
    ok(not game, "a pipeline home is never game work (read %s: %s)" % (game, why))
    # Real ticket RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE: home fix:GimmeSomeSlack
    fix_item = {"id": "RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE",
                "home": {"home": "fix:GimmeSomeSlack", "group": "passed-correction", "flag": "LOOKS CURRENT"},
                "kind": "fix", "title": "First use of the mixed-mod rule", "effect": "cmd:true"}
    (game, why), mw = _game(fix_item)
    ok(game and "GimmeSomeSlack" in why and mw.get("mod") is None,
       "fix:GimmeSomeSlack is held while GimmeSomeSlack is not advancing (read %s: %s; mod=%r)"
       % (game, why, mw.get("mod")))
    (game, why), _ = _game(fix_item, advancing=("Ignition", "GimmeSomeSlack"))
    ok(not game, "fix:GimmeSomeSlack passes once GimmeSomeSlack is on the advancing list (read %s: %s)" % (game, why))


def t_a_homeless_non_game_ticket_is_not_held_by_intake():
    """The MISS of the noon rehearsal: homeless pipeline tickets with no check were parked forever by intake_pause
    ('assign the ticket its home or wait for the pause to lift'). Under the one-mod rule, a homeless ticket that is
    not game work is not held; a homeless game-work ticket stays held."""
    from unittest.mock import patch
    import list_dispatch as LD
    import mod_work
    mods = {"GimmeSomeSlack", "WreckedMachines", "LeaningScrub", "Ignition"}
    pause = {"on": True, "reason": "His ruling of 9:28 AM PST 2026-12-02: only Ignition advances",
             "advancing_mods": ["Ignition"]}

    def held(d):
        item = dict({"home": None, "effect": None, "live": None}, **d)
        mw = mod_work.of(item, mods, "")
        w = LD.work_of(_Obj(item), mw, intake=True)
        with patch.object(LD, "_game_pause_setting", return_value=pause):
            gp_why, gp_cnl = LD._game_paused(item["id"], w)
        in_why = LD.intake_pause(item["id"], w, pause)
        return gp_why, gp_cnl, in_why

    for d in (
        {"id": "RIMMANDRAKE_READ_FOUR_SLENDER_COMMITS_NO_READ_ON_RECORD", "kind": "review",
         "title": "One fresh read each of four slender commits that changed pipeline code"},
        {"id": "RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS", "kind": "task",
         "title": "Workstream Gates: the filing gate reads new work tickets only and has no three-theories clause"},
        {"id": "RIMMANDRAKE_WRITE_STORE_ACTS_PAGE_WHERE_DIGEST_SAYS_IT_IS", "kind": "task",
         "title": "The digest names an owner store-acts file that is not where the run wrote it"},
    ):
        gp_why, gp_cnl, in_why = held(d)
        ok(gp_why is None and gp_cnl is None and in_why is None,
           "homeless pipeline ticket %s is not held by intake or game pause (read %r / %r / %r)"
           % (d["id"], gp_why, gp_cnl, in_why))

    # Homeless game-work tickets stay held (by path or by heading)
    gp_why, _, in_why = held({"id": "RIMMANDRAKE_READ_FIX_E5A78912E6_WITH_FRESH_EYES", "kind": "review",
                              "title": "Fresh read of a fix: src/RimMandrake/GimmeSomeSlack/Source/Aerial/AerialMath.cs"})
    ok(gp_why and "GimmeSomeSlack" in gp_why and in_why and "GimmeSomeSlack" in in_why,
       "homeless ticket naming a waiting mod's files is held (read %r / %r)" % (gp_why, in_why))
    gp_why, _, in_why = held({"id": "RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN", "kind": "task",
                              "title": "Wrecked Machines: a kind C hunt on the Refurbished smelter"})
    ok(gp_why and "WreckedMachines" in gp_why and in_why and "WreckedMachines" in in_why,
       "homeless ticket with spaced single-mod heading is held (read %r / %r)" % (gp_why, in_why))


def t_list_home_offer_applies_the_one_mod_rule():
    """list_home.offer keeps game: homes and non-advancing heading tickets out of `offer` while the game work pause
    is on, and keeps art, pipeline work and advancing mods offered."""
    import list_home as LH
    import mod_work
    mods = {"LeaningScrub", "Ignition", "FlowWorks", "GimmeSomeSlack"}
    pause = {"on": True, "reason": "His ruling of 9:28 AM PST 2026-12-02: only Ignition advances",
             "advancing_mods": ["Ignition"]}

    def mk(iid, title, home=None, effect=None):
        return _Obj({"id": iid, "state": "proposed", "title": title, "home": home, "effect": effect,
                     "kind": "task", "provider": None, "live": None, "live_broken": None,
                     "blocked": None, "wait_until": None, "waits_on": [], "history": []})

    path_review = "RIMMANDRAKE_READ_FIX_E5A78912E6_WITH_FRESH_EYES"
    items = {
        path_review: mk(
            path_review, "Fresh read of a fix: src/RimMandrake/GimmeSomeSlack/Source/Aerial/AerialMath.cs",
            effect="cmd:python3 src/RimMandrake/rimflow/selftest_start_check.py"),
        "DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME": mk(
            "DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME", "Migrate donor mutators",
            home={"home": "game:mutators", "group": "content", "flag": "LOOKS CURRENT"}),
        "RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS": mk(
            "RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS",
            "LeaningScrub (held, locked): replace sc_colony_walk"),
        "RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART": mk(
            "RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART", "Install approved smelter art",
            home={"home": "game:art", "group": "art", "flag": "LOOKS CURRENT"}),
        "RIMMANDRAKE_FIX_PIPELINE_THING": mk(
            "RIMMANDRAKE_FIX_PIPELINE_THING", "Fix pipeline list_home offer",
            home={"home": "pipeline:list-home", "group": "pipe", "flag": "LOOKS CURRENT"}),
        "RIMMANDRAKE_IGNITION_SCENE": mk(
            "RIMMANDRAKE_IGNITION_SCENE", "Ignition: verify burn scene"),
    }
    o = LH.offer(items, list(items), mods, reading=lambda it: mod_work.of(it, mods, ""), now=SMA.CLOCK,
                 game_pause=pause)
    ok("DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME" not in o["offer"]
       and "DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME" in o["parked"],
       "game: home is kept out of offer and parked (%s)" % (o["offer"],))
    ok("RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS" not in o["offer"]
       and "RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS" in o["parked"],
       "LeaningScrub heading ticket is kept out of offer and parked (%s)" % (o["offer"],))
    ok("RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART" in o["offer"],
       "art ticket stays offered (%s)" % (o["offer"],))
    ok("RIMMANDRAKE_FIX_PIPELINE_THING" in o["offer"],
       "pipeline ticket stays offered (%s)" % (o["offer"],))
    ok("RIMMANDRAKE_IGNITION_SCENE" in o["offer"],
       "advancing mod (Ignition) stays offered (%s)" % (o["offer"],))
    ok(path_review in o["parked"] and path_review not in o["offer"],
       "homeless list ticket naming a waiting mod's file is parked (%s)" % o["parked"].get(path_review))
    # Unreadable pause keeps non-exempt tickets in blind, never offered
    o_bad = LH.offer(items, list(items), mods, reading=lambda it: mod_work.of(it, mods, ""), now=SMA.CLOCK,
                     game_pause={"could_not_look": "store unreadable"})
    ok("DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME" in o_bad["blind"]
       and "RIMMANDRAKE_FIX_PIPELINE_THING" in o_bad["offer"]
       and "RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART" in o_bad["offer"],
       "unreadable pause blinds non-exempt tickets while pipeline and art stay offered (offer=%s blind=%s)"
       % (o_bad["offer"], list(o_bad["blind"])))


def t_a_homeless_child_reads_its_parents_home():
    """A ticket with no home and no mod evidence of its own (no path inside a mod, no heading) is read by the home of
    its nearest homed ancestor (caused_by), as model.replay links it (`parent_home`): the game work pause, the owner
    hold and list_home.offer see it before the lane offers it. Real shapes of 2026-12-03:
    RIMMANDRAKE_STAGE_WRECKED_MACHINES_FIRST_LOOK_ONLY_ONE_BUILD_EVER_PLAYED (parent home mod:WreckedMachines) and
    RIMMANDRAKE_COUNT_CANOPY_ON_HELD_FEVER_WOOD_AND_CONTAGION (parent home game:direct-sun). Item
    RIMMANDRAKE_SEE_MOD_WORK_WITHOUT_MOD_HOME_BEFORE_LANE_OFFERS_IT."""
    from unittest.mock import patch
    import list_dispatch as LD
    import list_home as LH
    import model as LM
    import mod_work
    mods = {"WreckedMachines", "Ignition", "FeverWood"}
    pause = {"on": True, "reason": "His ruling of 9:28 AM PST 2026-12-02: only Ignition advances",
             "advancing_mods": ["Ignition"]}
    look = {"id": "RIMMANDRAKE_STAGE_WRECKED_MACHINES_FIRST_LOOK_ONLY_ONE_BUILD_EVER_PLAYED", "home": None,
            "kind": "owed", "effect": None, "live": None,
            "title": "The Designer's turn 1 of Wrecked Machines offers a look at the running mod",
            "parent_home": {"id": "RIMMANDRAKE_ADMIT_WRECKED_MACHINES_FABLE_GENERIC_FIRST",
                            "home": "mod:WreckedMachines", "group": "version-and-design"}}
    (game, why), mw = _game(look, mods=mods)
    ok(game and "WreckedMachines" in why and "RIMMANDRAKE_ADMIT_WRECKED_MACHINES_FABLE_GENERIC_FIRST" in why,
       "a homeless child of a mod:WreckedMachines parent is WreckedMachines's game work, naming the parent (read %s: %s)"
       % (game, why))
    ok(mw.get("mod") is None, "the parent's home does not make it the Maturation Pipeline's ticket (mod %r)"
       % mw.get("mod"))
    (game, why), _ = _game(look, mods=mods, advancing=("Ignition", "WreckedMachines"))
    ok(not game, "once WreckedMachines advances the child is not held (read %s: %s)" % (game, why))
    (game, why), _ = _game(dict(look, home={"home": "pipeline:list-home", "group": "pipe", "flag": "LOOKS CURRENT"}),
                           mods=mods)
    ok(not game, "its own home outranks the parent's (read %s: %s)" % (game, why))
    (game, why), _ = _game(dict(look, parent_home=dict(look["parent_home"], group="art")), mods=mods)
    ok(not game, "an art parent's home is not inherited: art runs on its own schedule (read %s: %s)" % (game, why))
    (game, why), _ = _game(dict(look, parent_home={"id": "P", "home": "pipeline:list-home"}), mods=mods)
    ok(not game, "a pipeline parent leaves the child list work (read %s: %s)" % (game, why))
    canopy = dict(look, id="RIMMANDRAKE_COUNT_CANOPY_ON_HELD_FEVER_WOOD_AND_CONTAGION",
                  title="Canopy census of the Fever Wood and the Contagion",
                  parent_home={"id": "TREE_SHADE_SELFTEST_PROVE_FOREST_IS_SHADE", "home": "game:direct-sun"})
    (game, why), _ = _game(canopy, mods=mods)
    ok(game and "game:direct-sun" in why, "a homeless child of a game: parent is game work (read %s: %s)" % (game, why))
    # The owner hold sees it before the offer (held_work reads mod_work.hold_reading)
    with patch.object(LD, "_held", side_effect=lambda m: ("HELD BY OWNER: %s" % m) if m == "WreckedMachines" else None):
        held = LD.held_work(_Obj(look), mods, None)
    ok(held and "WreckedMachines" in held, "the owner hold on the parent's mod holds the child (read %r)" % (held,))
    # list_home.offer parks it
    base = {"state": "proposed", "provider": None, "live_broken": None, "blocked": None, "wait_until": None,
            "waits_on": [], "history": []}
    items = {d["id"]: _Obj(dict(base, **d)) for d in (look, canopy)}
    o = LH.offer(items, list(items), mods, reading=lambda it: mod_work.of(it, mods, ""), now=SMA.CLOCK,
                 game_pause=pause)
    ok(not o["offer"] and set(o["parked"]) == set(items), "offer parks both homeless children (offer=%s parked=%s)"
       % (o["offer"], sorted(o["parked"])))
    # model.replay links the nearest homed ancestor (a grandchild through a homeless child), and no loop hangs it
    stamp = {"seat": "BENCH", "ts": "2026-12-03T20:00:00Z"}
    events = [
        dict(stamp, event="file", id=iid, title="Fixture ticket", kind="task", caused_by=cause, **{"for": "BENCH"})
        for iid, cause in (("PARENT_A", None), ("CHILD_B", "PARENT_A"), ("GRANDCHILD_C", "CHILD_B"),
                           ("LOOP_X", "LOOP_Y"), ("LOOP_Y", "LOOP_X"))
    ]
    events.append(dict(stamp, event="home", id="PARENT_A", home="mod:WreckedMachines", group="g",
                       flag="LOOKS CURRENT"))
    w = LM.replay(events, strict=True)
    grandchild = "GRANDCHILD_C"
    offer = LH.offer(w.items, [grandchild], mods, reading=lambda it: mod_work.of(it, mods, ""),
                     now=SMA.CLOCK, game_pause=pause)
    why = offer["parked"].get(grandchild, "")
    ok(grandchild not in offer["offer"] and "PARENT_A" in why and "mod:WreckedMachines" in why,
       "offer parks the replayed grandchild and names its ancestor and home (read %r)" % why)
    pc = getattr(w.items["GRANDCHILD_C"], "parent_home", None)
    ok(isinstance(pc, dict) and pc.get("id") == "PARENT_A" and pc.get("home") == "mod:WreckedMachines",
       "the grandchild reads the nearest homed ancestor (read %r)" % (pc,))
    ok(getattr(w.items["PARENT_A"], "parent_home", None) is None and getattr(w.items["LOOP_X"], "parent_home") is None,
       "a root and a caused_by loop read no parent home")


def t_hand_doors_and_continuations_read_the_advancing_list():
    """F4: left_open_continue, fast_add.open_fast_add and tweak.require_idle each refuse a mod not on
    mod_pipeline.advancing, naming the advancing list and `./pipe set mod_pipeline.advancing` as the path to pass.
    Art stays past the rule."""
    import control_settings as S
    import fast_add as FA
    import left_open_continue as LOC
    import tweak as TW
    with _tick_env() as (root, db):
        S.set_values({"mod_pipeline.advancing": ["Ignition"]}, "test: only Ignition advances", p=db)
        # 1. left_open_continue.gate_why
        rec_wait = {"unit": "rm-wait-1", "env": {"RM_CONTROL_MOD": "LeaningScrub", "RM_CONTROL_STAGE": "offline_build"}}
        rec_adv = {"unit": "rm-adv-1", "env": {"RM_CONTROL_MOD": "Ignition", "RM_CONTROL_STAGE": "offline_build"}}
        rec_pipe = {"unit": "rm-pipe-1", "env": {}}
        base_gates = {"paused": lambda m: None, "held": lambda m: None, "voided": lambda u: False,
                      "blocked": lambda sp: None, "stopped": lambda u: None}
        gname, gwhy = LOC.gate_why(rec_wait, "RIMMANDRAKE_WAIT_ITEM", base_gates)
        ok(gname == "not_advancing" and "LeaningScrub" in str(gwhy) and "pipe set mod_pipeline.advancing" in str(gwhy),
           "left_open_continue refuses a waiting mod with path to pass (read %r: %r)" % (gname, gwhy))
        ok(LOC.gate_why(rec_adv, "RIMMANDRAKE_ADV_ITEM", base_gates) == (None, None),
           "left_open_continue allows Ignition (read %r)" % (LOC.gate_why(rec_adv, "RIMMANDRAKE_ADV_ITEM", base_gates),))
        ok(LOC.gate_why(rec_pipe, "RIMMANDRAKE_ART_OR_PIPE_ITEM", base_gates) == (None, None),
           "left_open_continue allows non-mod/art continuations")

        # 2. fast_add.advancing_refusal / open_fast_add
        dpath = os.path.join(root, "idea.md")
        with open(dpath, "w", encoding="utf-8") as f:
            f.write("Name: RIMMANDRAKE_ADD_SPARK_FOR_ONE_MOD_TEST\n"
                    "Idea: add a spark\n"
                    "Bar: spark lights dry grass\n"
                    "Test: python3 t.py\n\n"
                    "One spark comp that lights dry grass when a flame lands nearby.\n")
        for mod in ("LeaningScrub", "Ignition"):
            vdir = os.path.join(root, "design", "concepts", mod, "version")
            os.makedirs(vdir, exist_ok=True)
            with open(os.path.join(vdir, "VERSION.json"), "w", encoding="utf-8") as f:
                json.dump({"version": "0.1.0", "state": "locked:test"}, f)
            with open(os.path.join(vdir, "stage_record.json"), "w", encoding="utf-8") as f:
                json.dump({"stage": "offline_build", "version": "0.1.0"}, f)
        ref_msg = None
        try:
            FA.open_fast_add(root, "LeaningScrub", said="try it", design_path=dpath, dry=True, holds={})
        except FA.Refused as e:
            ref_msg = str(e)
        ok(ref_msg and "LeaningScrub" in ref_msg and "pipe set mod_pipeline.advancing" in ref_msg,
           "fast_add.open_fast_add refuses a waiting mod with path to pass (read %r)" % (ref_msg,))
        res = FA.open_fast_add(root, "Ignition", said="try it", design_path=dpath, dry=True, holds={})
        ok(bool(res and res.get("id")), "fast_add.open_fast_add allows Ignition dry-run (read %r)" % (res and res.get("id"),))

        # 3. tweak.require_idle (control_read) — refuses waiting mod, allows Ignition, allows art_only on waiting mod
        tw_ref = None
        try:
            TW.require_idle(root, "LeaningScrub", "passed", db=db)
        except TW.Refused as e:
            tw_ref = str(e)
        ok(tw_ref and "LeaningScrub" in tw_ref and "pipe set mod_pipeline.advancing" in tw_ref,
           "tweak.require_idle refuses a waiting mod with path to pass (read %r)" % (tw_ref,))
        TW.require_idle(root, "Ignition", "passed", db=db)
        ok(True, "tweak.require_idle allows Ignition")
        TW.require_idle(root, "LeaningScrub", "passed", db=db, art_only=True)
        ok(True, "tweak.require_idle allows art-only tweak on a waiting mod (art stays past the rule)")


class _FakeRun(object):
    """A systemd-run stand-in: records each call; a refused launch never reaches it."""
    def __init__(self):
        self.calls = []

    def __call__(self, argv, **kw):
        self.calls.append(argv)
        raise AssertionError("a launch the one read refuses reached systemd-run: %r" % (argv,))


def t_the_control_read_refuses_game_work_of_a_waiting_mod():
    """The one reader (control.blocking_run, read by admit, the start check and blocked): with the owner holds and
    the OFF switches lifted, game work of a mod not on mod_pipeline.advancing is refused, naming the list and its path
    to pass. The blind read's doors: judge_beside's card_look read, work_bundle.mod_gate (`./pipe bundle mod:<Mod>`),
    and a detached launch whose spec names the mod. Art, design text, the Designer and pipeline work pass."""
    import control as C
    import control_settings as S
    import work_bundle as WB
    with _tick_env() as (root, db):
        fresh = os.path.join(root, "fresh_control.db")   # a store with no mod_pipeline.advancing row
        C.init(fresh, seed_settings=False)
        bare = C.blocked({"family": "card_look", "mod": "LeaningScrub"}, p=fresh)
        ok(bare and "could not look at the advancing list" in bare,
           "a store whose advancing list cannot be read refuses the game work, named (read %r)" % (bare,))
        S.set_values({"mod_pipeline.advancing": ["Ignition"]}, "test: only Ignition advances", p=db)
        why = C.blocked({"family": "card_look", "mod": "LeaningScrub", "stage": "blind_challenge", "game": None}, p=db)
        ok(why and "LeaningScrub" in why and "pipe set mod_pipeline.advancing" in why,
           "judge_beside's card_look read refuses a waiting mod, with its path to pass (read %r)" % (why,))
        ok(C.blocked({"family": "card_look", "mod": "Ignition"}, p=db) is None,
           "a card look of Ignition (on the list) passes")
        gate = WB.mod_gate("LeaningScrub")
        ok(gate and "LeaningScrub" in gate and "not on the advancing list" in gate,
           "work_bundle.mod_gate (./pipe bundle mod:LeaningScrub) refuses a waiting mod (read %r)" % (gate,))
        ok(WB.mod_gate("Ignition") is None, "work_bundle.mod_gate passes Ignition (read %r)" % (WB.mod_gate("Ignition"),))
        for label, spec in (("art work", {"family": "detached", "mod": "LeaningScrub", "work": "art"}),
                            ("design text", {"family": "detached", "mod": "LeaningScrub", "work": "design"}),
                            ("pipeline work", {"family": "detached", "mod": "LeaningScrub", "work": "pipeline"}),
                            ("the Designer", {"family": "role", "role": "Designer", "mod": "LeaningScrub"}),
                            ("a designer cleanse", {"family": "designer_cleanse", "mods": ["LeaningScrub"]}),
                            ("a selftest probe", {"family": "probe", "mod": "LeaningScrub"}),
                            ("a run that names no mod", {"family": "detached", "item": "RIMMANDRAKE_X"}),
                            ("RM_CONTROL_MOD=none", {"family": "detached", "mod": "none"})):
            got = C.blocked(spec, p=db)
            ok(got is None, "%s passes the one-mod rule (read %r)" % (label, got))
        fleet = C.blocked({"family": "detached", "mods": ["Ignition", "WreckedMachines"]}, p=db)
        ok(fleet and "WreckedMachines" in fleet, "a run over several mods waits while one of them waits (read %r)" % fleet)
        spec = {"family": "detached", "unit": "rm-detached-bench-waiting-1", "item": "RIMMANDRAKE_WAITING_ITEM",
                "mod": "LeaningScrub", "stage": "offline_build"}
        adm = C.admit(spec, p=db)
        ok(not adm["ok"] and "LeaningScrub" in str(adm["why"]), "admit refuses it (read %r)" % (adm.get("why"),))
        S.set_values({"mod_pipeline.advancing": ["Ignition", "LeaningScrub"]}, "fixture: allow admission", p=db)
        pending = C.admit(dict(spec, unit="rm-detached-bench-start-check-1"), p=db)
        ok(pending["ok"], "admit LeaningScrub while it advances (read %r)" % pending)
        if pending["ok"]:
            S.set_values({"mod_pipeline.advancing": ["Ignition"]}, "fixture: remove before start", p=db)
            rc, why = C.condition(pending["run"], p=db)
            ok(rc == 1 and "LeaningScrub" in why and "pipe set mod_pipeline.advancing" in why,
               "the start check refuses LeaningScrub after removal (read %s: %s)" % (rc, why))
        fake = _FakeRun()
        r = C.launch_unit(["--user", "--", "true"], dict(spec, unit="rm-detached-bench-waiting-2"), runner=fake, p=db)
        ok(getattr(r, "refused", False) and not fake.calls,
           "launch_unit refuses it before systemd-run (refused %r, calls %d)" % (getattr(r, "refused", None),
                                                                                  len(fake.calls)))


def t_a_resumed_run_of_a_waiting_mod_meets_the_one_read():
    """stop_resume.resume relaunches a run that a fleet stop killed through detached_helper.launch, whose control spec
    (detached_helper.control_spec) carries the run's mod from its record (RM_CONTROL_MOD, or the game_mods a hand launch
    recorded), so the one read refuses the resume of a waiting mod's run and admits Ignition's."""
    import control as C
    import control_settings as S
    import detached_helper as DH
    import stop_resume as SR
    with _tick_env() as (root, db):
        S.set_values({"mod_pipeline.advancing": ["Ignition"]}, "test: only Ignition advances", p=db)
        got = {}

        def launch_fn(*a, **kw):
            got.update(kw)
            return 2, "REFUSED: test"
        rec = {"unit": "rm-detached-bench-leaningscrub-1", "item": "RIMMANDRAKE_WAITING_ITEM", "seat": "BENCH",
               "model": "opus", "env": {"RM_CONTROL_MOD": "LeaningScrub", "RM_CONTROL_STAGE": "offline_build"},
               "game_mods": ["LeaningScrub"]}
        state = os.path.join(root, "dh_state")
        os.makedirs(os.path.join(state, "runs"), exist_ok=True)
        saved = os.environ.get("RM_DETACHED_STATE")
        os.environ["RM_DETACHED_STATE"] = state
        try:
            SR.resume(dict(rec), {"stop": {"ts": 0, "kind": "fleet"}, "why": "test"}, 1.0, state, root, None, launch_fn,
                      os.path.join(root, "say.log"))
        finally:
            if saved is None:
                os.environ.pop("RM_DETACHED_STATE", None)
            else:
                os.environ["RM_DETACHED_STATE"] = saved
        ok((got.get("env") or {}).get("RM_CONTROL_MOD") == "LeaningScrub"
           and (got.get("extra") or {}).get("game_mods") == ["LeaningScrub"],
           "the resume carries the run's mod and its recorded game_mods (env %r, extra %r)" % (got.get("env"),
                                                                                             got.get("extra")))
        for label, r in (("RM_CONTROL_MOD", {"env": {"RM_CONTROL_MOD": "LeaningScrub"}}),
                         ("game_mods of a hand launch", {"env": {}, "game_mods": ["LeaningScrub"]})):
            spec = DH.control_spec(r, "rm-detached-bench-x-1", "RIMMANDRAKE_WAITING_ITEM", "opus", "BENCH")
            why = C.blocked(spec, p=db)
            ok(why and "LeaningScrub" in why, "the relaunch spec from %s is refused (read %r)" % (label, why))
        spec = DH.control_spec({"env": {"RM_CONTROL_MOD": "Ignition"}}, "rm-detached-bench-x-2", "RIMMANDRAKE_IGN",
                               "opus", "BENCH")
        ok(C.blocked(spec, p=db) is None, "Ignition's relaunch passes")
        spec = DH.control_spec({"env": {"RM_CONTROL_MOD": "LeaningScrub", "RM_CONTROL_WORK": "art"}},
                               "rm-detached-bench-x-3", "RIMMANDRAKE_ART", "opus", "BENCH")
        ok(C.blocked(spec, p=db) is None and spec.get("work") == "art",
           "a run that says its work is art (RM_CONTROL_WORK=art) passes (spec %r)" % (spec,))
        got.clear()
        art = {"unit": "rm-detached-bench-leaningscrub-art-1", "item": "RIMMANDRAKE_ART_ITEM", "seat": "BENCH",
               "model": "opus", "env": {"RM_CONTROL_MOD": "LeaningScrub", "RM_CONTROL_WORK": "art"}}
        os.environ["RM_DETACHED_STATE"] = state
        try:
            SR.resume(dict(art), {"stop": {"ts": 0, "kind": "fleet"}, "why": "test"}, 1.0, state, root, None, launch_fn,
                      os.path.join(root, "say.log"))
        finally:
            if saved is None:
                os.environ.pop("RM_DETACHED_STATE", None)
            else:
                os.environ["RM_DETACHED_STATE"] = saved
        spec = DH.control_spec({"env": got.get("env") or {}, **(got.get("extra") or {})}, "rm-detached-bench-x-4",
                               "RIMMANDRAKE_ART_ITEM", "opus", "BENCH")
        ok(C.blocked(spec, p=db) is None and spec.get("work") == "art",
           "the resume of a waiting mod's art run forwards RM_CONTROL_WORK, so its relaunch passes (env %r, spec %r)"
           % (got.get("env"), spec))


def t_a_hand_launch_carries_its_ticket_mods_to_the_one_read():
    """A hand launch (no --by-program) that names neither its mod nor its kind of work records the mods whose game
    work its ticket is (list_dispatch.work_mods: a mod: home, the mods whose files it names, a homeless title heading,
    a fix:<Mod> home) as game_mods, so the one read decides it. Art, pipeline: homes, Ops items and a launch that names
    RM_CONTROL_MOD or RM_CONTROL_WORK record none."""
    from unittest.mock import patch
    import detached_helper as DH
    import mod_work

    def item(iid, title, home=None, effect="cmd:true"):
        return _Obj({"id": iid, "state": "proposed", "title": title, "home": home, "effect": effect, "kind": "task",
                     "provider": None, "live": None, "live_broken": None})
    items = {
        "RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS": item(
            "RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS",
            "LeaningScrub (held, locked): replace sc_colony_walk"),
        "RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE": item(
            "RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE", "First use of the mixed-mod rule",
            home={"home": "fix:GimmeSomeSlack", "group": "passed-correction"}),
        "RIMMANDRAKE_HOMED_MOD_TICKET": item("RIMMANDRAKE_HOMED_MOD_TICKET", "repair a bar",
                                             home={"home": "mod:WreckedMachines", "group": "mod"}),
        "RIMMANDRAKE_ART_TICKET": item("RIMMANDRAKE_ART_TICKET", "install smelter art",
                                       home={"home": "mod:WreckedMachines", "group": "art"}),
        "RIMMANDRAKE_PIPE_TICKET": item("RIMMANDRAKE_PIPE_TICKET", "repair the lane",
                                        home={"home": "pipeline:list-dispatch", "group": "pipeline"}),
    }
    mods = {"LeaningScrub", "GimmeSomeSlack", "WreckedMachines", "Ignition"}

    class A(object):
        by_program = None

        def __init__(self, iid):
            self.item = iid
    cases = (("RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS", {}, ["LeaningScrub"]),
             ("RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE", {}, ["GimmeSomeSlack"]),
             ("RIMMANDRAKE_HOMED_MOD_TICKET", {}, ["WreckedMachines"]),
             ("RIMMANDRAKE_ART_TICKET", {}, []),
             ("RIMMANDRAKE_PIPE_TICKET", {}, []),
             ("RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS", {"RM_CONTROL_WORK": "pipeline"}, []),
             ("RIMMANDRAKE_HOMED_MOD_TICKET", {"RM_CONTROL_MOD": "WreckedMachines"}, []))
    for iid, env, want in cases:
        why, extra = DH.hand_game_mods(A(iid), env, reader=lambda: items, modset=mods, prose=lambda i: "")
        ok(why is None and (extra.get("game_mods") or []) == want,
           "hand launch of %s (env %r) records game_mods %r (read %r, %r)" % (iid, env, want, why, extra))
    prose_only = item("RIMMANDRAKE_PROSE_ONLY_TICKET", "repair a bar")
    with patch.object(mod_work, "prose_of", return_value=(None, "PermissionError: read denied")):
        why, extra = DH.hand_game_mods(A(prose_only.id), {}, reader=lambda: {prose_only.id: prose_only}, modset=mods)
    ok(why and prose_only.id in why and "PermissionError" in why
       and "--env RM_CONTROL_MOD=<Mod>" in why and "--env RM_CONTROL_WORK=" in why and not extra,
       "unreadable ticket prose refuses the hand launch and names both ways to pass (read %r, %r)" % (why, extra))
    prog = A("RIMMANDRAKE_HOMED_MOD_TICKET")
    prog.by_program = "list_dispatch"
    ok(DH.hand_game_mods(prog, {}, reader=lambda: items, modset=mods, prose=lambda i: "") == (None, {}),
       "a program's launch records nothing here (its program decided)")


def t_a_test_job_of_a_waiting_mod_is_not_queued_or_started():
    """testq: every queueing door (submit, the fault-window rerun, the filler: hold_refusal) and the admission of a job
    already pending re-read the one-mod rule; pipeline_admit.live_mod reads a mod that is not on the advancing list as
    not live (no fallback to every discovered concept). Ops jobs and --proofs jobs pass."""
    sys.path.insert(0, os.path.join(HERE, "..", "Utils", "testq"))
    from unittest.mock import patch
    import control_settings as S
    import pipeline_admit as PA
    import testq as T
    with _tick_env() as (root, db):
        S.set_values({"mod_pipeline.advancing": ["Ignition"]}, "test: only Ignition advances", p=db)
        for mod in ("LeaningScrub", "Ignition"):
            d = os.path.join(root, "design", "concepts", mod)
            os.makedirs(os.path.join(d, "version"), exist_ok=True)
            with open(os.path.join(d, "stage.json"), "w") as f:
                json.dump({"stage": "offline_build"}, f)
        saved = {k: os.environ.get(k) for k in ("RM_CONTROL_CONCEPTS", "RM_TESTQ_ADVANCING_DB")}
        os.environ["RM_CONTROL_CONCEPTS"] = os.path.join(root, "design", "concepts")
        os.environ["RM_TESTQ_ADVANCING_DB"] = db
        try:
            live, why = PA.live_mod("LeaningScrub")
            ok(not live and "advancing" in str(why), "live_mod: a waiting mod is not live (read %r, %r)" % (live, why))
            ok(PA.live_mod("Ignition") == (True, None), "live_mod: Ignition is live (read %r)" % (PA.live_mod("Ignition"),))

            def job(mod, by="BENCH", sel=None):
                return {"id": "job-%s" % mod, "mod": mod, "selector": sel or {"chains": ["c1"]}, "requested_by": by,
                        "lane": "stevedesktop", "purpose": "fix"}
            r = T.hold_refusal(job("LeaningScrub"))
            ok(r and "LeaningScrub" in r.get("text", "") and "pipe set mod_pipeline.advancing" in r.get("text", ""),
               "testq submit's door refuses a waiting mod's job, with its path to pass (read %r)" % (r,))
            ok(T.hold_refusal(job("Ignition")) is None, "testq submit admits Ignition's job")
            ok(T.hold_refusal(job("LeaningScrub", by=PA.OPS_REQUESTERS[0])) is None, "an Ops job passes")
            ok(T.hold_refusal(job("LeaningScrub", sel={"proofs": ["p1"]})) is None, "a --proofs job passes")
            with patch.object(PA, "_omr", side_effect=ImportError("one_mod_rule unavailable")) as load:
                r = PA.advancing_refusal(job("LeaningScrub"), p=db)
            ok(load.call_count == 1 and r and r.get("clause") == PA.ADVANCING_CLAUSE
               and "could not look" in r["text"] and "one_mod_rule unavailable" in r["text"]
               and "pipe set mod_pipeline.advancing" in r["text"],
               "a failed one-mod reader load returns a refusal without a second import (read %r)" % (r,))
            # The live door reads the pause from the control store (no RM_GAME_PAUSE_FILE), in a process whose sys.path is
            # testq's own: that read must answer, not fail on a rimflow import (2026-12-11 on Archmagi it read "could not
            # look ... No module named 'control_snapshot'", so every ticket job was refused and the filler was blind).
            import subprocess
            S.set_values({"ticket_lane.game_work_pause.on": False}, "test: the pause is off", p=db)
            env = dict(os.environ)
            env.pop("RM_GAME_PAUSE_FILE", None)
            env.pop("PYTHONPATH", None)
            code = ("import sys; sys.path[:] = [p for p in sys.path if 'rimflow' not in p]; "
                    "import pipeline_admit as PA; print(repr(PA.game_pause_text_for('LeaningScrub')))")
            tq = os.path.join(HERE, "..", "Utils", "testq")
            pr = subprocess.run([sys.executable, "-c", code], cwd=tq, env=env, capture_output=True, text=True, timeout=300)
            got = (pr.stdout or "").strip().splitlines()[-1:] or [pr.stderr[-300:]]
            ok(pr.returncode == 0 and got[0] == "None",
               "the live door reads the game work pause from the control store (read %r)" % (got[0],))
            # A ticket's own test (--for-item) follows the ticket lane's answer for that ticket: while the game work pause
            # is off the lane admits the ticket's game work, so its test job is not held by the one-mod rule; while the
            # pause is on (or cannot be read) the rule still refuses it. A job that carries no ticket stays bound.
            pfile = os.path.join(root, "list_dispatch.json")
            saved_pause = os.environ.get("RM_GAME_PAUSE_FILE")
            os.environ["RM_GAME_PAUSE_FILE"] = pfile
            try:
                def ticket_job(mod):
                    return dict(job(mod), item="RIMMANDRAKE_PROVE_SOMETHING_ON_ITS_OWN_MAP")
                for on, want in ((False, None), (True, "refused")):
                    with open(pfile, "w") as f:
                        json.dump({"game_work_pause": {"on": on, "reason": "test", "advancing_mods": ["Ignition"]}}, f)
                    r = T.hold_refusal(ticket_job("LeaningScrub"))
                    ok((r is None) if want is None else bool(r and "pipe set mod_pipeline.advancing" in r.get("text", "")),
                       "a ticket's test job of a waiting mod is %s while the game work pause is %s (read %r)"
                       % ("admitted" if want is None else "refused", "on" if on else "off", r))
                    ok(bool(T.pending_refusals([ticket_job("LeaningScrub")])) == bool(want),
                       "admission of a pending ticket job agrees with its door (pause %s)" % ("on" if on else "off"))
                with open(pfile, "w") as f:
                    json.dump({"game_work_pause": {"on": False, "reason": "test", "advancing_mods": ["Ignition"]}}, f)
                r = T.hold_refusal(job("LeaningScrub"))
                ok(r and "pipe set mod_pipeline.advancing" in r.get("text", ""),
                   "a job with no ticket is still refused while the pause is off (read %r)" % (r,))
                with open(pfile, "w") as f:
                    f.write("{not json")
                r = T.hold_refusal(ticket_job("LeaningScrub"))
                ok(r and "pipe set mod_pipeline.advancing" in r.get("text", ""),
                   "an unreadable pause refuses a ticket's job: could not look is never 'the pause is off' (read %r)" % (r,))
            finally:
                if saved_pause is None:
                    os.environ.pop("RM_GAME_PAUSE_FILE", None)
                else:
                    os.environ["RM_GAME_PAUSE_FILE"] = saved_pause
            # An idle filler must stop at its own one-mod gate before it can pick a job.
            with patch.multiple(T, QHOME=os.path.join(root, "testq"), switch_applies=lambda: False,
                                pause_text_for=lambda mod: None, steve_running=lambda: [],
                                steve_lanes=lambda: [T.STEVE]):
                plan = T.fill_plan("LeaningScrub", n=1, cap=0, now=SMA.CLOCK)
            ok(plan["verdict"] == "held" and "LeaningScrub" in plan["text"]
               and "pipe set mod_pipeline.advancing" in plan["text"],
               "testq filler refuses LeaningScrub before picking a job (read %r)" % (plan,))
            pend = [job("LeaningScrub"), job("Ignition")]
            waits = T.pending_refusals(pend)
            ok(set(waits) == {"job-LeaningScrub"} and "LeaningScrub" in waits["job-LeaningScrub"],
               "admission re-reads a pending job: the waiting mod's job waits, Ignition's goes (read %r)" % (waits,))
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def t_the_gemini_worker_refuses_game_work_of_a_waiting_mod():
    """gemini_worker.refusal_reason (marked, unmarked and whole-job selection) refuses the game work of a mod that is
    not on the advancing list by the ticket lane's own reading (list_dispatch.work_mods): a fix:<Mod> home, a ticket that
    names the files of two waiting mods, a spaced CamelCase heading. Pipeline work and Ignition's work pass."""
    import gemini_worker as GW
    mods = {"LeaningScrub", "GimmeSomeSlack", "WreckedMachines", "FlowWorks", "Ignition"}

    def item(iid, title, home=None, effect="cmd:python3 src/RimMandrake/rimflow/selftest_x.py"):
        return _Obj({"id": iid, "state": "proposed", "title": title, "home": home, "effect": effect, "kind": "task",
                     "needs": "offline", "target": "", "provider": None, "live": None, "live_broken": None})
    cases = (
        (item("RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE", "First use of the mixed-mod rule",
              home={"home": "fix:GimmeSomeSlack", "group": "passed-correction"}), "GimmeSomeSlack"),
        (item("RIMMANDRAKE_ALIGN_TWO_MODS_PATHS", "Align src/RimMandrake/FlowWorks/Defs/A.xml with "
              "src/RimMandrake/WreckedMachines/Defs/B.xml"), "FlowWorks"),
        (item("RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN",
              "Wrecked Machines: a kind C hunt on the Refurbished smelter", effect="cmd:true"), "WreckedMachines"),
    )
    for it, mod in cases:
        why = GW.refusal_reason(it, prose="", held_mods=(), advancing_mods=["Ignition"], modset=mods)
        ok(why and mod in why and "advancing" in why, "gemini refuses %s (read %r)" % (it.id, why))
    pipe = item("RIMMANDRAKE_REPAIR_THE_LANE", "repair the lane's selftest",
                home={"home": "pipeline:list-dispatch", "group": "pipeline"})
    ok(GW.refusal_reason(pipe, prose="", held_mods=(), advancing_mods=["Ignition"], modset=mods) is None,
       "gemini takes pipeline work")
    ign = item("RIMMANDRAKE_FIX_IGNITION", "Ignition: repair the ember drift test")
    ok(GW.refusal_reason(ign, prose="", held_mods=(), advancing_mods=["Ignition"], modset=mods) is None,
       "gemini takes Ignition's work")


def t_a_heading_mods_stop_holds_a_title_that_mentions_another():
    """The real ticket RIMMANDRAKE_SHOW_UTILITYCREATURES_SCENE_REPAIRS_BOTH_WAYS_LIVE (no home, heading
    'UtilityCreatures:', the title also names FlowWorks) was launched by the ticket lane on 2026-12-08 while
    `pipe off UtilityCreatures` stood: heading_mod reads a title that names two mods as no mod, so held_work saw no mod.
    The hold reading takes the heading's mod whatever else the title mentions; game_work keeps its reading."""
    from unittest.mock import patch
    import list_dispatch as LD
    import mod_work
    mods = {"UtilityCreatures", "FlowWorks", "Ignition"}
    title = ("UtilityCreatures: show the blind-cycle-1 scene repairs (load mid-command, re-drag the given-up pit, "
             "per-cell FlowWorks reads) FAIL on a plant and PASS on the build at the scenes' first live run")
    item = {"id": "RIMMANDRAKE_SHOW_UTILITYCREATURES_SCENE_REPAIRS_BOTH_WAYS_LIVE", "home": None, "kind": "task",
            "effect": None, "live": None, "parent_home": None, "title": title}
    r = mod_work.hold_reading(item, mods, None)
    ok(r["names"] == ["UtilityCreatures"] and r["mod"] is None,
       "the hold reading of a 'UtilityCreatures:' title that mentions FlowWorks names UtilityCreatures only (read %r)"
       % (r,))
    with patch.object(LD, "_held", side_effect=lambda m: ("OFF: %s" % m) if m == "UtilityCreatures" else None):
        held = LD.held_work(_Obj(item), mods, None)
    ok(held and "UtilityCreatures" in held, "a stop on the heading's mod holds the ticket (read %r)" % (held,))
    with patch.object(LD, "_held", side_effect=lambda m: ("OFF: %s" % m) if m == "FlowWorks" else None):
        held = LD.held_work(_Obj(item), mods, None)
    ok(held is None, "a stop on a mod that the title only mentions does not hold it (read %r)" % (held,))
    for t in ("When the hold on UtilityCreatures lifts: repair the art router",
              "Repair the tool that refused creature art as FlowWorks"):
        r = mod_work.hold_reading(dict(item, title=t), mods, None)
        ok(r["names"] == [], "a title with no mod heading names no mod for the hold (%r read %r)" % (t, r))
    r = mod_work.hold_reading(dict(item, title="Wrecked Machines: script scenes with FlowWorks"),
                              mods | {"WreckedMachines"}, None)
    ok(r["names"] == ["WreckedMachines"], "a spaced CamelCase heading reads the same (read %r)" % (r,))


def t_a_heading_that_opens_with_a_mod_holds_it():
    """The real ticket RIMMANDRAKE_REDRAW_FLOWWORKS_WALK_LOOK_ART_FAULTS_WITH_CODEX (no home, no prose, heading
    'FlowWorks walk_look arrival 4:') was launched by the Workshop dispatcher on 2026-12-16 while `pipe off FlowWorks`
    stood: heading_head read only a heading that is the mod's name whole, and a word with an underscore ended the
    heading, so the hold reading named no mod. A heading whose first word is a mod's name (or its spaced form) holds
    the ticket under that mod."""
    from unittest.mock import patch
    import list_dispatch as LD
    import mod_work
    mods = {"FlowWorks", "Pyrelands", "PyrelandsMechanics", "WreckedMachines", "UtilityCreatures"}
    title = ("FlowWorks walk_look arrival 4: Codex art redraws and owner picks (works facings, fountains, pipes, "
             "pours, bridges, drawbridge winch)")
    item = {"id": "RIMMANDRAKE_REDRAW_FLOWWORKS_WALK_LOOK_ART_FAULTS_WITH_CODEX", "home": None, "kind": "task",
            "effect": None, "live": None, "parent_home": None, "title": title}
    r = mod_work.hold_reading(item, mods, None)
    ok(r["names"] == ["FlowWorks"], "a 'FlowWorks walk_look arrival 4:' heading names FlowWorks (read %r)" % (r,))
    with patch.object(LD, "_held", side_effect=lambda m: ("OFF: %s" % m) if m == "FlowWorks" else None):
        held = LD.held_work(_Obj(item), mods, None)
    ok(held and "FlowWorks" in held, "a stop on FlowWorks holds it (read %r)" % (held,))
    for t, want in (("PyrelandsMechanics tribe camp: art", ["PyrelandsMechanics"]),
                    ("Pyrelands sun-heat map: rows", ["Pyrelands"]),
                    ("Wrecked Machines smelter stall: hunt", ["WreckedMachines"]),
                    ("FlowWorks walk_look arrival 4 redraw pass: art", ["FlowWorks"]),
                    ("FlowWorks walk_look arrival 4 redraw pass extra: art", []),
                    ("When the hold on UtilityCreatures lifts: repair the art router", []),
                    ("FlowWorksX notes: none", []),
                    ("Repair the tool that refused creature art as FlowWorks", [])):
        r = mod_work.hold_reading(dict(item, title=t), mods, None)
        ok(r["names"] == want, "the heading of %r names %r (read %r)" % (t, want, r))
    pipe = dict(item, home={"home": "pipeline:list-dispatch"})
    r = mod_work.hold_reading(pipe, mods, None)
    ok(r["names"] == [], "a pipeline home does not read its title heading as a mod hold (read %r)" % (r,))
    with patch.object(LD, "_held", side_effect=lambda m: ("OFF: %s" % m) if m == "FlowWorks" else None):
        held = LD.held_work(_Obj(pipe), mods, None)
    ok(held is None, "a stop on FlowWorks does not hold a pipeline-homed ticket (read %r)" % (held,))


def t_a_reopened_items_prose_in_closed_holds_it():
    """The real ticket RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY closed (its prose moved to items/closed/), the
    tip check reopened it (`rimflow live --result broken`), and its prose stayed in items/closed/. prose_of read only
    items/<ID>.md, so the hold reading saw no path, named no mod, and the Workshop dispatcher launched it on 2026-12-10
    while `pipe off ColdStorage` stood. The prose of a reopened item is read where it is, live path first."""
    from unittest.mock import patch
    import list_dispatch as LD
    import mod_work
    mods = {"ColdStorage", "FlowWorks"}
    iid = "RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY"
    item = {"id": iid, "home": None, "kind": "task", "effect": "cmd:python3 src/RimMandrake/rimflow/list_shape.py holds " + iid,
            "live": None, "parent_home": None,
            "title": "Build Cold Storage's twelve acceptance scenes on the scene library and take the C# probe out of the DLL"}
    d = tempfile.mkdtemp(prefix="one_mod_rule_items_")
    try:
        os.makedirs(os.path.join(d, "closed"))
        with open(os.path.join(d, "closed", iid + ".md"), "w", encoding="utf-8") as f:
            f.write("The scenes of `design/concepts/ColdStorage/scenes.json` name entry points\n"
                    "`src/RimStarWars/ColdStorage/coldstorage_scenes.py::scene_<id>` on `src/RimMandrake/Utils/scene.py`.\n")
        r = mod_work.hold_reading(item, mods, d)
        ok(r["names"] == ["ColdStorage"], "the hold reading of a reopened item reads its prose in items/closed/ (read %r)" % (r,))
        with patch.object(LD, "_held", side_effect=lambda m: ("OFF: %s" % m) if m == "ColdStorage" else None):
            held = LD.held_work(_Obj(item), mods, d)
        ok(held and "ColdStorage" in held, "a stop on the mod its closed-folder prose names holds it (read %r)" % (held,))
        with open(os.path.join(d, iid + ".md"), "w", encoding="utf-8") as f:
            f.write("Repair `src/RimMandrake/rimflow/list_dispatch.py` alone.\n")
        r = mod_work.hold_reading(item, mods, d)
        ok(r["names"] == [], "the live prose wins over the closed copy (read %r)" % (r,))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    for t in (t_a_mod_off_the_advancing_list_gets_no_tick_launch,
              t_a_reopened_items_prose_in_closed_holds_it,
              t_a_heading_mods_stop_holds_a_title_that_mentions_another,
              t_a_heading_that_opens_with_a_mod_holds_it,
              t_a_single_mod_heading_is_game_work,
              t_a_homeless_non_game_ticket_is_not_held_by_intake,
              t_list_home_offer_applies_the_one_mod_rule,
              t_a_homeless_child_reads_its_parents_home,
              t_hand_doors_and_continuations_read_the_advancing_list,
              t_the_control_read_refuses_game_work_of_a_waiting_mod,
              t_a_resumed_run_of_a_waiting_mod_meets_the_one_read,
              t_a_hand_launch_carries_its_ticket_mods_to_the_one_read,
              t_a_test_job_of_a_waiting_mod_is_not_queued_or_started,
              t_the_gemini_worker_refuses_game_work_of_a_waiting_mod):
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
