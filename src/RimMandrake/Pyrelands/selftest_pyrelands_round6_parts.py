#!/usr/bin/env python3
"""T_ROUND6_PARTS (RIMMANDRAKE_BUILD_PYRELANDS_ROUND_SIX_PARTS_AFTER_THE_TEN): the scenes still in the test table that the round-6 gap fixes
owe parts to have them in validation.py (and firehawk_rewards_live.py).

Static, offline, in the shape of selftest_pyrelands_ten_scenes_parts. Per scene: its entry point is a registered
@suite.chain; an existing chain's body calls its `_r6_<chain>(t)` parts helper; the parts (helper bodies, or a new
chain's own body plus its `_r6_<chain>_*` helpers) make the reads the item's table row names. A read no bridge tool can
make is recorded `_unmeasured(...)`, never invented. The pure helpers the parts decide with are exercised on worked
inputs. The live halves are each scene's `live_command`; this test does not run them.

  python3 <this file>     exit 0 = every check PASS, 1 = any FAIL
"""
import contextlib
import importlib.util
import os
import re
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
VALIDATION = os.path.join(HERE, "validation.py")
REWARDS = os.path.join(HERE, "firehawk_rewards_live.py")
NAME = "selftest_pyrelands_round6_parts"
sys.path.insert(0, HERE)
import selftest_pyrelands_ten_scenes_parts as TEN  # noqa: E402 - the same block reader

# (scene, chain, new chain?, strings the parts must hold)
SCENES = (
    ("sc_furnace_hide_bank", "furnace_hide_bank", True,
     ("Tundra", "IceSheet", "RM_FurnaceBeast", "ButcherSpot", "ButcherCorpseFlesh", "DoBillsButcherFlesh",
      "RM_FurnaceHide", "RM_FurnaceHideBank", "CompHeatPusher", "CompRefuelable", "CompPowerTrader", "costList",
      "jawa/cell_temperature", "outdoorTemp", "R6_BANK_HOURS", "R6_BANK_MARGIN", "R6_BANK_CEILING",
      "_ten_control_map(", "_ten_control_map_drop(")),
    ("sc_walk", "walk_season", False,
     ("pyrelandsEnabled", "ProbeBurnHistory", "_ash(", "ProbeSleep", "fireOnCell", "RM_FurnaceBeast", "PYRE_WALK")),
    ("sc_scorchfruit", "scorchfruit_fire_born", False,
     ("scorchFruitEnabled", "FRUIT_PLANT", "_fire(")),
    # sc_ash_ground and sc_furnace_giant left the test table (in-game visit 2, polish.md); their parts left their chains
    # with them (RIMMANDRAKE_DROP_OFF_TABLE_SCENE_ROWS_WITH_THEIR_TABLE, selftest_chain_rows_left_table.py)
    ("sc_roof_withers", "roof_withers", True,
     ("RoofConstructed", "jawa/get_roof_batch", "RM_FE_Plant_EmberGrass", "hitPoints", "RM_WithersUnderRoof",
      "jawa/inspect_string", "R6_WITHER_HOURS", "R6_WITHER_GONE_BY", "pyrelandsEnabled", "_ten_gate_on(", "Fire",
      "lockWeather=True", "_unmeasured(")),
    ("sc_herd_thirst", "herd_thirst", True,
     ("RM_Thirst", "RM_ThirstGrassWateredExtension", "MapComponent_PyrelandsHerdThirst", "RM_Ullai", "Muffalo",
      "herds_of(", "R6_THIRST_RATIO", "R6_DRINK_CELLS", "arrival_overlaps(", "RM_Dehydration", "_vitals(",
      "_r6_incidents(", "PyrelandsMechanicsGate", "_unmeasured(")),
    ("sc_no_rain", "no_ordinary_rain", False,
     # RIMMANDRAKE_BUILD_PYRE_CONTROLS_NO_BRIDGE_TOOL_CAN_RUN: the Rain lock is weather_set's, the decider's roll is read,
     # and the control is the same site with the mechanics off (no vanilla control map)
     ("jawa/weather_set", "lockWeather", "jawa/weather_roll_next", "jawa/storyteller_swap", "GameCondition_ForceWeather",
      "jawa/weather_get", "Rain", "pyrelandsEnabled", "_unmeasured(")),
    ("sc_heat_dome", "heat_dome", False,
     ("bodyGraphic", "domeTexPath", "domeArt", "ppc=", "Burn", "DOME_HOLD_TICKS")),
    ("sc_burn_line_walks", "burn_line", False,
     # Conductor's call 2 (2026-12-11, RIMMANDRAKE_WATCH_PYRE_BURN_THREE_HOURS_AGAINST_THE_MODEL): the fire clock's Burn
     # watched R6_FRONT_HOURS against pyre_burn_rain_sim; the run on a fake bridge is selftest_pyrelands_burn_watch.py
     ("ForceFrontForTest", "ProbeScheduledFront", "R6_FRONT_HOURS", "_ten_hour(", "ppc=", "burn_line_walking",
      "rimworld/save_game", "watch_reads(", "watch_verdict(", "model_watch", "jawa/map_comp_read", "windStrength",
      "burnLineEnabled", "_r6_guard(", "_extinguish(t)")),
    ("sc_burn_compounds", "fresh_burn_bonus", False,
     ("_r6_guard(", "_r6_incidents(", "RM_FE_BlackRain", "freshBurnBonusEnabled", "R6_COMPOUND_DAYS", "_probe(",
      "RoofConstructed")),
    ("sc_grass_regreens", "embergrass_regrow", False,
     ("grass_census", "mutationsBefore", "plantDensity", "R6_CENSUS_MUTATORS", "_unmeasured(")),
)
REWARD_PARTS = (
    ("sc_firehawk_rewards letter words", "_r6_letter_words", ("rimworld/list_letters", "LabelShortCap",
                                                              "RM_FireHawkEmberFromPlant", "RM_FireHawkEmberFromBurn")),
    ("sc_firehawk_rewards trophy worth", "_r6_trophy_worth", ("MarketValue", "Beauty", "RM_FireHawk", "statBases")),
)


def load_validation():
    """validation.py with modcheck stubbed: enough to call its pure helpers."""
    mc = types.ModuleType("modcheck")

    class Suite(object):
        def __init__(self, name):
            self.chains = {}

        def chain(self, name):
            def deco(fn):
                self.chains[name] = fn
                return fn
            return deco

    class ExpectationFailed(Exception):
        pass

    mc.Suite, mc.Component, mc.ExpectationFailed = Suite, object, ExpectationFailed
    sys.modules.setdefault("modcheck", mc)
    spec = importlib.util.spec_from_file_location("pyre_validation_r6", VALIDATION)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pure_checks():
    out = []
    try:
        V = load_validation()
    except Exception as ex:   # noqa: BLE001 - a crash is a FAIL
        return [("validation.py imports with modcheck stubbed (%r)" % ex, False)]
    try:
        ok = (V.herds_of([("a", "RM_Ullai", 0, 0), ("b", "RM_Ullai", 5, 0), ("c", "RM_Ullai", 40, 0),
                          ("d", "RSW_Nuna", 1, 0)], 10)
              == [["a", "b"], ["c"], ["d"]])
        out.append(("herds_of groups same-kind animals within 10 cells", ok))
        out.append(("arrival_overlaps: two herds in one hour overlap",
                    V.arrival_overlaps({"h1": [3, 9], "h2": [9]}) == [9]))
        out.append(("arrival_overlaps: apart is no overlap", V.arrival_overlaps({"h1": [3], "h2": [4]}) == []))
        out.append(("arrival_overlaps: no arrival at all reads None", V.arrival_overlaps({"h1": [], "h2": []}) is None))
        # visit 2 (2026-11-21): the control muffalo died by game hour 5 on the 50 C site; a 72 h SUM of falls compared the
        # ullai's three days with the muffalo's few hours. The rate per live hour is the measure.
        live = [[0.80, 0.80], [0.745, 0.745], [None, None], [None, None]]          # muffalo: one live hour, then gone
        slow = [[0.2697, 0.2698], [0.2685, 0.2686], [0.2673, 0.2674], [0.2662, 0.2663]]  # ullai: 0.0012 an hour
        r = V.thirst_fall_rates({"Muffalo": live, "RM_Ullai": slow})
        out.append(("thirst_fall_rates: a control that dies early is judged on its live hours",
                    r["Muffalo"] is not None and r["RM_Ullai"] < V.R6_THIRST_RATIO * r["Muffalo"]))
        r = V.thirst_fall_rates({"Muffalo": slow, "RM_Ullai": live})
        out.append(("thirst_fall_rates: ullai falling as fast as the control is over the ratio",
                    r["RM_Ullai"] > V.R6_THIRST_RATIO * r["Muffalo"]))
        r = V.thirst_fall_rates({"Muffalo": [[None], [None]], "RM_Ullai": slow})
        out.append(("thirst_fall_rates: a control with no live hour reads None", r["Muffalo"] is None))
        r = V.thirst_fall_rates({"Muffalo": [[0.5, 0.4], [0.6, 0.3]], "RM_Ullai": slow})
        out.append(("thirst_fall_rates: a drink (a rise) is not a fall", abs(r["Muffalo"] - 0.05) < 1e-9))
        # visit 2: herds_of links natives transitively, days after the stagger; two staggered herds read as one "far
        # apart" herd. The spawned ullai herd, read just after the stagger, is the measure.
        out.append(("one_herd_level: four ullai on one level pass", V.one_herd_level([0.4371, 0.4372, 0.4370, 0.4371])[0] is True))
        out.append(("one_herd_level: two levels in one herd fail", V.one_herd_level([0.84, 0.7275, 0.7275, 0.84])[0] is False))
        out.append(("one_herd_level: an unstaggered herd (FlowWorks' 0.8 start) fails",
                    V.one_herd_level([0.8, 0.8, 0.8, 0.8])[0] is False))
        out.append(("one_herd_level: an unreadable animal is None", V.one_herd_level([0.5, None])[0] is None))
        walk = [{"hour": h, "fires": 5, "cx": 10 + h, "cz": 10} for h in range(24)]
        out.append(("front_walks: a moving centroid walks", V.front_walks(walk)[0] is True))
        still = [{"hour": h, "fires": 5, "cx": 10, "cz": 10} for h in range(24)]
        out.append(("front_walks: a still centroid does not", V.front_walks(still)[0] is False))
        gap = walk[:5] + [{"hour": 5, "fires": 0, "cx": None, "cz": None}] + walk[6:]
        out.append(("front_walks: an hour with no fire does not", V.front_walks(gap)[0] is False))
        out.append(("front_walks: no reads is not judged", V.front_walks([])[0] is None))
        cells = {(x, z): ("RM_FE_Ground_DeepAsh" if x < 8 else "WaterShallow") for x in range(10) for z in range(10)}
        cells[(0, 0)] = "Granite_Rough"
        fert = {"RM_FE_Ground_DeepAsh": 0.7, "WaterShallow": 0.0, "Granite_Rough": 0.0}
        out.append(("open_ground_outside: fertile land only", V.open_ground_outside(cells, fert, (), 18) == 79))
        out.append(("open_ground_outside: a pad's square is left out (as CountBurnedOutside does)",
                    V.open_ground_outside(cells, fert, ((2, 2),), 1) == 70))
        out.append(("open_ground_outside: a terrain with no fertility read is not ground", V.open_ground_outside(cells, {}, (), 18) == 0))
    except Exception as ex:   # noqa: BLE001
        out.append(("pure helpers crashed: %r" % ex, False))
    return out


CS_ROWS = os.path.join(HERE, "..", "bridgetools", "JawaBench.BridgeTools", "JawaBenchTerrainTools.cs")


def list_things_row_keys():
    """The field names of one jawa/list_things row, read from the bridge's own ThingListRow (the shape the live reader gets)."""
    text = open(CS_ROWS, encoding="utf-8").read()
    m = re.search(r"static object ThingListRow\(Thing thing, IntVec3 pos\)(.*?)\n        \}", text, re.S)
    if not m:
        return None
    return re.findall(r"^\s*(\w+)\s*=", m.group(1).split("new", 1)[1], re.M)


def bridge_fire_row(keys, i, x, z):
    """A Fire row with exactly the bridge's keys."""
    vals = {"id": "Fire%d" % (9000 + i), "def": "Fire", "label": "Fire", "x": x, "z": z, "spawned": True, "rot": 0,
            "stackCount": 1, "hitPoints": -1, "maxHitPoints": -1}
    return dict((k, vals.get(k)) for k in keys)


def blind_reader(rows):
    """PLANTED FAULT: the reader as visit 2 ran it: a dict `position` first, so a row with x and z and no position read
    (None, None) and was dropped."""
    out = []
    for f in rows:
        if f.get("parent"):
            continue
        p = f.get("position") or {}
        x, z = (p.get("x"), p.get("z")) if isinstance(p, dict) else (f.get("x"), f.get("z"))
        if x is not None and z is not None:
            out.append((int(x), int(z)))
    return out


def fire_reader_checks():
    """RIMMANDRAKE_REORDER_PYRE_BURN_WALK_BEFORE_ITS_FRONT_DIES: visit 2's walk read 0 fires at all 24 hours, 2 of 2 runs,
    while burn_line_present had just counted 12 through the same tool. The reader looked for `position`; the bridge's row
    has x and z. Here the reader meets rows in the bridge's own shape, and the walk runs on a front it must find."""
    out = []
    try:
        V = load_validation()
        keys = list_things_row_keys()
        out.append(("bridge row: ThingListRow carries x and z, no position or parent (%s)" % keys,
                    bool(keys) and "x" in keys and "z" in keys and "position" not in keys and "parent" not in keys))
        rows = [bridge_fire_row(keys or ["x", "z"], i, 40 + i, 12) for i in range(12)]
        cells, unplaced = V.fire_cells(rows)
        out.append(("fire_cells: 12 bridge rows read as 12 cells", cells == [(40 + i, 12) for i in range(12)] and not unplaced))
        out.append(("PLANTED FAULT the position-first reader reads 0 of the same 12", blind_reader(rows) == []))
        out.append(("fire_cells: a dict or list position is read too",
                    V.fire_cells([{"position": {"x": 3, "z": 4}}, {"position": [5, 0, 6]}])[0] == [(3, 4), (5, 6)]))
        out.append(("fire_cells: no rows is an empty read", V.fire_cells([]) == ([], [])))
        out.append(("fire_cells: an attached fire (parent) is not the burn line",
                    V.fire_cells([{"x": 1, "z": 1, "parent": "Ullai12"}]) == ([], [])))
        c, bad = V.fire_cells([{"id": "Fire1", "def": "Fire"}, {"x": 2, "z": 3}])
        out.append(("fire_cells: a row with no cell is returned as unplaced, never dropped", c == [(2, 3)] and len(bad) == 1))
    except Exception as ex:   # noqa: BLE001 - a crash is a FAIL
        out.append(("fire reader checks crashed: %r" % ex, False))
    # the walk on the real reader (the front found, a front out, rows with no cell, the planted position-first reader)
    # moved with the watch to selftest_pyrelands_burn_watch.py (Conductor's call 2)
    return out


def checks(text, rewards):
    out = []
    for scene, chain, new, strings in SCENES:
        body = TEN.chain_body(text, chain)
        out.append(("%s: chain %s registered" % (scene, chain), body is not None))
        helper = "_r6_" + chain
        if new:
            parts = (body or "") + "\n" + TEN.func_bodies(text, helper)
        else:
            out.append(("%s: %s calls %s(t)" % (scene, chain, helper), bool(body) and (helper + "(t)") in body))
            parts = TEN.func_bodies(text, helper)
        parts += "\n" + TEN.func_bodies(text, "_r6")   # shared _r6 helpers and constants named in the parts
        parts += "\n" + "\n".join(ln for ln in text.split("\n") if ln.startswith("R6_"))
        missing = [s for s in strings if s not in parts]
        out.append(("%s: parts make the owed reads%s" % (scene, (" (missing %s)" % ", ".join(missing)) if missing else ""),
                    not missing))
    for what, fn, strings in REWARD_PARTS:
        m = re.search(r"^    def %s\(" % fn, rewards, re.M)
        body = rewards[m.start():m.start() + 4000] if m else ""
        missing = [s for s in strings if s not in body]
        out.append(("%s: %s in firehawk_rewards_live.py%s" % (what, fn, (" (missing %s)" % ", ".join(missing))
                                                               if missing else ""), bool(m) and not missing))
        out.append(("%s: %s is called" % (what, fn), (fn + "(t") in rewards.replace(" def %s(t" % fn, "")))
    return out


def roof_withers_reads():
    """The registered chain must reach the roof and ember-grass reads."""
    V = load_validation()
    calls = []

    class Trial:
        session = None

        def clear_area(self, **kw):
            pass

        def bridge_call(self, tool, **kw):
            calls.append((tool, kw))
            return {"success": True}

    # Use the declaration path to send reads to the fake without grading plant growth.
    V._on_site = V._extinguish = V._independent = lambda t: None
    V._tear_down = V._set = V._ten_roster_set = V._wait = lambda t, *args: None
    V._ten_gate_on = V._ten_roster_on = lambda t: None
    V._plants = lambda t, *args: None
    V._comp = lambda t, name: contextlib.nullcontext()
    V.suite.chains["roof_withers"](Trial())
    return [
        ("roof_withers executes the roof read", any(tool == "jawa/get_roof_batch" for tool, _ in calls)),
        ("roof_withers executes the ember-grass read",
         any(tool == "jawa/list_things" and args.get("defName") == "RM_FE_Plant_EmberGrass"
             for tool, args in calls)),
    ]


def dry_roll_checks():
    """The share's hand-back is the worst case (visit 1 of 0.3.0, burn_line_f1): the decider's own roll, rolled again while it
    lands on rain, until a dry sky; all rain after R6_DRY_ROLL_TRIES is UNMEASURED, never a pass on a wet sky."""
    out = []
    try:
        V = load_validation()
    except Exception as ex:   # noqa: BLE001 - a crash is a FAIL
        return [("validation.py imports for the dry roll (%r)" % ex, False)]

    class T(object):
        upstream_failed = False

        def __init__(self, seq):
            self.seq, self.rolls, self.notes = list(seq), 0, []

        def bridge_call(self, tool, **kw):
            if tool == "jawa/storyteller_swap":
                return {"success": True, "after": {"storytellerDef": V.R6_WEATHER_STORYTELLER[0]}}
            if tool == "jawa/weather_roll_next":
                w = self.seq[min(self.rolls, len(self.seq) - 1)]
                self.rolls += 1
                return {"success": True, "after": {"weather": w, "curWeatherAge": 0}}
            return {"success": True}

    saved = (V._live, V._note, V._unmeasured, V._wait)
    try:
        V._live = lambda t: True
        V._wait = lambda t, n, fast=None: None
        V._note = lambda t, what, rec=None: t.notes.append(rec)

        def unm(t, why):
            raise RuntimeError("UNMEASURED " + why)
        V._unmeasured = unm
        t = T(["RM_FE_BlackRain", "RM_FE_BlackRain", "RM_FE_Weather_Cinderfall"])
        rec = V._r6_natural_weather(t)
        out.append(("dry roll: two black rains rolled again, the cinderfall handed back",
                    t.rolls == 3 and rec["rolled"][-1] == "RM_FE_Weather_Cinderfall"))
        t = T(["RM_FE_Weather_AshDrift"])
        rec = V._r6_natural_weather(t)
        out.append(("dry roll: a dry first roll is kept, one roll", t.rolls == 1 and rec["rolled"] == ["RM_FE_Weather_AshDrift"]))
        t = T(["RM_FE_BlackRain"])
        try:
            V._r6_natural_weather(t)
            out.append(("dry roll: all rain reads UNMEASURED", False))
        except RuntimeError as ex:
            out.append(("dry roll: all rain reads UNMEASURED after %d rolls" % t.rolls,
                        "UNMEASURED" in str(ex) and t.rolls == V.R6_DRY_ROLL_TRIES))
    except Exception as ex:   # noqa: BLE001 - a crash is a FAIL
        out.append(("dry roll checks crashed: %r" % ex, False))
    finally:
        V._live, V._note, V._unmeasured, V._wait = saved
    return out


def chunk_checks():
    """The burn scene steps the clock in R6_BURN_CHUNK_TICKS chunks on both of the trial's paths (visit 1 of 0.3.0: a 2,000-
    tick chunk at ~40 ticks/s under 4,000 fires ran past the bridge server's 60 s), and puts both back after."""
    try:
        V = load_validation()

        class W(object):
            chunk = 600

        class T(object):
            watch = W()

            def wait_ticks(self, n, _chunk=2000):
                return (n, _chunk)
        t = T()
        with V._r6_small_chunks(t):
            inside, watch_in = t.wait_ticks(60000), t.watch.chunk
        after = t.wait_ticks(60000)
        return [("burn chunks: the trial's wait and the watch step %d ticks inside the scene" % V.R6_BURN_CHUNK_TICKS,
                 inside == (60000, V.R6_BURN_CHUNK_TICKS) and watch_in == V.R6_BURN_CHUNK_TICKS),
                ("burn chunks: both put back after the scene", after == (60000, 2000) and t.watch.chunk == 600),
                ("burn chunks: the trial's call cap n/300 + 20 covers a day in these chunks",
                 (60000 // 300 + 20) * V.R6_BURN_CHUNK_TICKS >= 60000)]
    except Exception as ex:   # noqa: BLE001 - a crash is a FAIL
        return [("burn chunk checks crashed: %r" % ex, False)]


def burn_letter_checks():
    """The burn scene's shield resumes past the mod's own Burn letter riding with a wild animal's harm (burn_line_g5), and
    still stops on any other letter."""
    try:
        V = load_validation()
        sys.path.insert(0, os.path.join(HERE, "..", "Utils", "modcheck"))
        import clockgate as cg
        exp = [(V.BURN_WILDLIFE, V.burn_wildlife_harm)]
        harm = {"kind": "downed", "severity": "threat", "subjectId": 68774, "critical": False, "declared": False}
        own = {"kind": "letter", "severity": "threat", "subjectId": -1, "subject": V.BURN_LETTER_LABEL, "critical": False}
        other = {"kind": "letter", "severity": "threat", "subjectId": -1, "subject": "Raid", "critical": False}
        r1 = {"state": "stopped", "stopBy": harm, "triggers": [harm, own]}
        r2 = {"state": "stopped", "stopBy": harm, "triggers": [harm, own, other]}
        r3 = {"state": "stopped", "stopBy": own, "triggers": [own]}
        return [("burn letter: the Burn's own letter is read from the keyed file", V.BURN_LETTER_LABEL == "The burn is coming"),
                ("burn letter: a wild downing with the Burn's letter resumes", cg.expected_stop_label(r1, exp) == V.BURN_WILDLIFE),
                ("burn letter: another letter still stops", cg.expected_stop_label(r2, exp) is None),
                ("burn letter: the letter alone resumes, its repair ok", cg.expected_stop_label(r3, exp) == V.BURN_WILDLIFE
                 and V._burn_wildlife_check(None, r3).get("ok") is True)]
    except Exception as ex:   # noqa: BLE001 - a crash is a FAIL
        return [("burn letter checks crashed: %r" % ex, False)]


def main():
    text = open(VALIDATION, encoding="utf-8").read()
    rewards = open(REWARDS, encoding="utf-8").read()
    res = (checks(text, rewards) + pure_checks() + fire_reader_checks() + roof_withers_reads()
           + dry_roll_checks() + chunk_checks() + burn_letter_checks())
    for what, ok in res:
        print("%s %s" % ("PASS" if ok else "FAIL", what))
    bad = sum(1 for _, ok in res if not ok)
    print("%s: %d of %d checks failed" % (NAME, bad, len(res)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
