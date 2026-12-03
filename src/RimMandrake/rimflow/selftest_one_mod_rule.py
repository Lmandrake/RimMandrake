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


def main():
    for t in (t_a_mod_off_the_advancing_list_gets_no_tick_launch,
              t_a_single_mod_heading_is_game_work,
              t_a_homeless_non_game_ticket_is_not_held_by_intake,
              t_list_home_offer_applies_the_one_mod_rule,
              t_hand_doors_and_continuations_read_the_advancing_list):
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
