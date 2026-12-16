"""UtilityCreatures bays for the shared saved range."""
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Utils"))
import split_read as SR  # noqa: E402

# LibraryDriver loads scene files by path. Other mods also have a validation.py.
_VALIDATION = importlib.util.spec_from_file_location("validation", Path(__file__).with_name("validation.py"))
V = importlib.util.module_from_spec(_VALIDATION)
_VALIDATION.loader.exec_module(V)


# Each bar has a distinct primary observation. Related controls can be required
# by more than one bar. The support checks retain their separate measurements.
BARS = {
    "command_yard": {
        "inv_two_new_species": ("two_beasts.defs_load", "two_beasts.one_home_biome"),
        "two_beasts": ("two_beasts.tame", "two_beasts.defs_load"),
        "inv_training_directs": ("trained_command.species_columns", "trained_command.column_after_obedience"),
        "trained_command": ("trained_command.gizmo_rule", "trained_command.unlocked_after_training"),
        "inv_drag_command_one_area": ("clear_trees.drag_takes_trees_only", "dig_pit.drag_accepted"),
        "inv_cutter_ordered_cut": ("clear_trees.leaves_non_trees", "clear_trees.fells_every_tree"),
        "clear_trees": ("clear_trees.left_pen", "clear_trees.back_in_pen", "clear_trees.wood_matches_colonist",
                        "clear_trees.fells_every_tree"),
        "inv_digger_ordered_pit": ("dig_pit.mixed_area_flattens_to_deepest", "dig_pit.flat_ground_goes_one_level",
                                  "dig_pit.flat_at_cap_refused"),
        "dig_pit": ("dig_pit.spoil", "dig_pit.stands_free", "dig_pit.flat_ground_goes_one_level"),
        "inv_exceptional_at_task": ("inv_exceptional_at_task.fell_half", "inv_exceptional_at_task.dig_half"),
        "inv_refuse_at_click": ("refused_at_drag.bare_ground", "refused_at_drag.mixed_soil_tile"),
        "refused_at_drag": ("refused_at_drag.nothing_stored", "refused_at_drag.mixed_not_dug",
                            "refused_at_drag.untrained", "refused_at_drag.bare_ground",
                            "refused_at_drag.mixed_soil_tile"),
        "inv_interrupted_dropped": ("given_up.hunger_drops", "given_up.no_return"),
        "given_up": ("given_up.second_drag_finishes", "given_up.load_keeps_command",
                     "given_up.loaded_clearing_finishes", "given_up.hunger_drops", "given_up.no_return"),
    },
    "left_to_nature": {
        "inv_digger_own_digging": ("inv_digger_own_digging.pits_outside_home",),
        "digger_nature": ("digger_nature.mines_rock", "digger_nature.acts", "digger_nature.names_last_act",
                          "T_RATE_READING.digger_share", "settings.digger_nature_off"),
        "inv_digger_backfills": ("inv_digger_backfills.raise_with_spoil", "inv_digger_backfills.bare_never_raised"),
        "inv_cutter_own_behaviour": ("feller_nature.fells_in_and_out_of_home",),
        "feller_nature": ("feller_nature.acts", "feller_nature.names_last_act",
                          "T_RATE_READING.feller_share", "settings.feller_nature_off"),
        "inv_feller_replants": ("inv_feller_replants.kinds_and_soil", "inv_feller_replants.wild_pen_third_kind_only"),
        "inv_pen_contains_habit": ("pen_holds.wild_only_inside",),
        "pen_holds": ("pen_holds.tiled_change_nothing", "digger_nature.acts", "feller_nature.acts",
                      "pen_holds.wild_only_inside"),
    },
    "whole_season": {"whole_utility": (
        "whole_utility.order1_finishes", "whole_utility.order1_pen_out_and_back",
        "whole_utility.natures_before_load", "whole_utility.load_keeps_pit",
        "whole_utility.order2_finishes", "whole_utility.order2_pen_out_and_back",
        "whole_utility.natures_after_load", "whole_utility.given_up_second_drag",
        "whole_utility.every_change_named", "T_LOG_CLEAN.whole_season",
    )},
    "settings_page": {
        "inv_mod_settings": ("settings.page_fields", "settings.all_off_set"),
        "settings": ("settings.shipped_defaults", "settings.all_off_clean_log", "settings.defaults_restored"),
    },
}

SPLIT_READ = ("claim by claim: a read that raises keeps the claims it recorded before the error; only the bars still "
              "owed a claim read UNMEASURED, naming the error")

SUPPORT_LOG = {
    "command_yard": ("given_up", "T_LOG_CLEAN.command_yard"),
    "left_to_nature": ("pen_holds", "T_LOG_CLEAN.left_to_nature"),
}


class RangeScene(V.Scene):
    def __init__(self, name, session, rect=None):
        self.session = session
        self.rect = rect
        super().__init__(name, self)

    def call(self, tool, args):
        if tool == "jawa/safe_advance":
            ticks = int(args["ticks"])
            result = self.session.run(until=ticks, limit=ticks + 60, speed="Normal")
            if result.why != "hit" or result.tick - result.tick_from != ticks:
                raise V.CouldNotAsk("range scene clock stopped: %s" % result)
            return {"success": True, "state": "done", "executed": ticks, "tickTo": result.tick}
        if tool == "jawa/mod_settings_field" and args.get("action") in ("set", "revert"):
            args = dict(args, driver=self.session.id)
        result = self.session._look(tool, **args)
        if tool == "jawa/drain_log" and (not isinstance(result, dict) or not isinstance(result.get("messages"), list)):
            raise V.CouldNotAsk("drain_log did not return the error census")
        return result

    def wait_pawn(self, animal, mode, limit):
        """Wait only for the short handler window; long command work retains protective advances."""
        from scene import cond as c
        active = c.value('thing:' + animal['sid'],
                         'comp<RimMandrake.UtilityCreatures.CompUtilityCreature>.HasActiveCommand')
        waiting = c.pawn(animal['sid']).job_def == 'Wait'
        conditions = {'rope': waiting & (active == False),
                      'pause_or_end': waiting | (active == False)}
        V._ready(self, *V.READY)
        V._protect_colony(self)
        result = self.session.run(until=conditions[mode], limit=limit, speed='Normal')
        if result.why not in ('hit', 'limit'):
            raise V.CouldNotAsk('range condition clock stopped: %s' % result)
        return V._state(self, animal['nid']), result.tick - result.tick_from

    def reload(self):
        # This is the scene's mid-command save/load act on the same range.
        save = "RM_Range_UtilityCreatures_" + self.name + "_mid_command"
        V._call(self, "jawa/calm_profile", action="leave", driver=self.session.id)
        V._call(self, "rimworld/save_game", saveName=save)
        digest, why = self.session._fixture_sha(save)
        if not digest:
            raise V.CouldNotAsk("mid-command range save unreadable: %s" % why)
        try:
            if self.session._insession:
                self.session._end_hand("close", self.session.id)
                self.session._insession = False
            self.session._load({"did": []}, save, self.session._receipt("range.scene.reload"))
            self.session._settle({"did": []}, save)
            self.session._arm({"did": []}, self.session.contract, self.session._receipt("range.scene.rearm"))
        except Exception as exc:
            raise V.CouldNotAsk("mid-command range load failed: %s" % exc) from exc
        pins = V._call(self, "jawa/range_environment", action="arm", driver=self.session.id, time=True, temperature=True)
        if pins.get("timePinned") is not True or pins.get("temperaturePinned") is not True:
            raise V.CouldNotAsk("range pins did not re-arm after the scene's reload")
        pawns = V._call(self, "jawa/list_pawns", limit=10000).get("pawns")
        if not isinstance(pawns, list):
            raise V.CouldNotAsk("cast needs census unread after reload")
        held = pawns
        if self.rect and len(self.rect) == 4:
            x, z, w, h = self.rect
            if any(not isinstance(p.get("x"), (int, float)) or not isinstance(p.get("z"), (int, float)) for p in pawns):
                raise V.CouldNotAsk("cast position unread while releasing the active bay needs after reload")
            held = [p for p in pawns if not (x < p["x"] < x + w - 1 and z < p["z"] < z + h - 1)]
        spec = dict(profile="standard", version=1, clear=False, weather="Clear",
                    holdNeeds=",".join(str(p["id"]) for p in held))
        calm = V._call(self, "jawa/calm_profile", action="arm", driver=self.session.id, spec=json.dumps(spec))
        if calm.get("success") is not True:
            raise V.CouldNotAsk("calm profile did not re-arm after the scene's reload")


STAGES = {
    "command_yard": V._stage_command_yard,
    "left_to_nature": V._stage_left_to_nature,
    "whole_season": V._stage_whole_season,
}

READERS = {
    "command_yard": V._read_command_yard,
    "left_to_nature": V._read_left_to_nature,
    "whole_season": V._read_whole_season,
    "settings_page": V._read_settings_page,
}


def stage(session, bay):
    name = bay["name"]
    scene = RangeScene(name, session, rect=bay.get("rect"))
    V.CAST_NIDS.clear()
    try:
        state = STAGES[name](scene, bay) if name in STAGES else {}
        bay_pawns = []
        if name in STAGES:
            rect = ",".join(map(str, bay["rect"]))
            pawns = V._call(scene, "jawa/list_pawns", rect=rect, limit=200).get("pawns") or []
            bay_pawns = [p["id"] for p in pawns if isinstance(p, dict) and p.get("id")]
            if bay_pawns:
                pinned = V._call(scene, "jawa/pen_pin", pawns=",".join(bay_pawns),
                                 includeHumanlike=True, restore=False, ticks=600000)
                waiting = {row.get("pawn") for row in pinned.get("pawns") or [] if row.get("job") == "Wait"}
                if waiting != set(bay_pawns):
                    raise V.CouldNotAsk("bay cast did not take Wait: expected %s, waiting %s" % (bay_pawns, sorted(waiting)))
            V._call(scene, "jawa/map_commit")
        return {"name": name, "state": state, "cast_nids": sorted(V.CAST_NIDS),
                "rect": bay.get("rect"), "bay_pawns": bay_pawns}
    finally:
        V.CAST_NIDS.clear()


def _reading(claims, selectors, reason):
    missing = {"verdict": "UNMEASURED", "evidence": reason}
    observed = {selector: claims.get(selector, missing) for selector in selectors}
    values = {row["verdict"] for row in observed.values()}
    value = "UNMEASURED" if "UNMEASURED" in values else "FAIL" if "FAIL" in values else "PASS"
    return {"value": value, "evidence": observed}


def read(session, staged):
    name = staged["name"]
    scene = RangeScene(name, session, rect=staged.get("rect"))
    V.CAST_NIDS.clear()
    V.CAST_NIDS.update(staged["cast_nids"])
    V.READY.clear()
    V.STOPS_PASSED.clear()
    V.LOG_NOISE_SEEN.clear()
    V._SINCE_PROTECT[0] = V._SINCE_READY[0] = 0
    reason, error = "required observation missing", None
    try:
        mark = V._log_mark(scene)
        prior = V._kv(V._static(scene, "ProofSettings"))
        if not all(field in prior for field in V.SETTINGS_FIELDS):
            raise V.CouldNotAsk("UtilityCreatures settings snapshot is incomplete: %s" % prior)
        try:
            V._settings_reset(scene, None)
            for pid in staged.get("bay_pawns") or ():
                V._call(scene, "jawa/stop_job", pawnId=pid, mode="stopall")
            READERS[name](scene, staged["state"], mark)
        finally:
            try:
                restored = V._kv(V._static(scene, "ProofSettings",
                                          ",".join("%s=%s" % (field, prior[field]) for field in V.SETTINGS_FIELDS)))
                if restored != prior:
                    raise V.CouldNotAsk("original UtilityCreatures settings did not restore: %s" % restored)
            except V.CouldNotAsk:
                scene.claims.clear()
                raise
    except V.CouldNotAsk as exc:
        reason = str(exc)
    except Exception as exc:
        if SR.stops(exc):
            raise
        # SPLIT_READ: the claims recorded before the error stand; the bars still owed one read UNMEASURED with it
        error = dict(step=name, why="%s: %s" % (type(exc).__name__, exc))
        reason = "unread: the scene's read raised %s after %d claim(s)" % (error["why"], len(scene.claims))
    finally:
        V.READY.clear()
        V.CAST_NIDS.clear()
    readings = {bar: _reading(scene.claims, selectors, reason) for bar, selectors in BARS[name].items()}
    if name in SUPPORT_LOG:
        bar, check = SUPPORT_LOG[name]
        support = _reading(scene.claims, (check,), reason)
        readings[bar]["evidence"][check] = support["evidence"][check]
        if support["value"] == "UNMEASURED":
            readings[bar]["value"] = "UNMEASURED"
    if error is not None:
        for reading in readings.values():
            if reading["value"] == "UNMEASURED":
                reading["evidence"]["read_error"] = error
    return readings
