#!/usr/bin/env python3
"""Offline checks for the saved-range adapter and its bar routing."""
import ast
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import range_scenes as scenes

V = scenes.V
ROOT = Path(V.REPO)
sys.path.extend(str(ROOT / "src/RimMandrake" / path) for path in ("Utils", "rimflow"))
import live_plan
import range_live
import scene_range


class SettingsSession:
    defaults = dict(zip(V.SETTINGS_FIELDS, ("True", "True", "True", "1", "1", "1")))

    def __init__(self, errors=False):
        self.settings = dict(self.defaults, diggerNatureFrequency="2")
        self.calls = []
        self.errors = errors
        self.ticked = False

    def run(self, **args):
        from types import SimpleNamespace
        reply = self._look("jawa/safe_advance", ticks=args["until"])
        return SimpleNamespace(why="hit", tick_from=1, tick=reply["tickTo"])

    def _look(self, tool, **args):
        self.calls.append((tool, args))
        result = {"success": True}
        if tool == "jawa/static_call" and args["method"] == "ProofSettings":
            request = args["args"].strip()
            if request == "reset":
                self.settings = dict(self.defaults)
            elif request:
                updates = V._kv(request.replace(",", " "))
                self.settings.update({key: val.capitalize() for key, val in updates.items()})
            result["result"] = " ".join("%s=%s" % item for item in self.settings.items())
        elif tool == "jawa/mod_settings_field":
            result["fields"] = list(self.settings)
        elif tool == "jawa/drain_log":
            result["messages"] = ([{"type": "Error", "text": "planted all-off error"}]
                                  if self.ticked and self.errors else [])
        elif tool == "jawa/safe_advance":
            assert args["ticks"] == 500 and all(self.settings[k] == "False" for k in V.SETTINGS_FIELDS[:3])
            result.update(state="done", executed=500, tickTo=501)
            self.ticked = True
        else:
            raise AssertionError(f"Unexpected call {tool} {args}")
        return result


class StageSession:
    """Fixture placement only. An act or fresh-map request fails the test."""

    def __init__(self, bay):
        self.rect = bay["rect"]
        self.pawns = []

    def _look(self, tool, **args):
        out = {"success": True}
        if tool == "jawa/spawn_pawn":
            x, z, width, height = self.rect
            assert x < args["x"] < x + width - 1 and z < args["z"] < z + height - 1
            pawn = {"id": "Pawn%d" % (100 + len(self.pawns)), "name": args["kindDef"], "ok": True, "spawned": True,
                    "intelligence": "Humanlike" if args["kindDef"] == "Colonist" else "Animal"}
            self.pawns.append(pawn)
            out["pawns"] = [pawn]
        elif tool == "jawa/set_pawn_backstory":      # the fixed cast (scene_cast.fix): a known-good story, no disabled work
            out["disabledWorkTypes"] = []
        elif tool == "jawa/list_pawns":
            assert "rect" in args, "A bay cannot configure another bay's colonists"
            out["pawns"] = self.pawns
        elif tool == "jawa/list_things":
            out["things"] = [{"id": "Shovel1"}] if args.get("defName") == "RM_Shovel" else []
        elif tool == "jawa/flowworks_excavation_report":
            out["depth"] = 3
        elif tool == "jawa/pen_pin":
            out["pawns"] = [{"pawn": pid, "job": "Wait"} for pid in args["pawns"].split(",") if pid]
        elif tool not in {"jawa/map_info", "jawa/set_terrain_batch", "jawa/paint_area", "jawa/set_plants",
                          "jawa/build_batch", "jawa/spawn_batch", "jawa/set_pawn_skill", "jawa/set_work_priority",
                          "jawa/inventory_transfer", "jawa/animal_train", "jawa/flowworks_excavation_drive",
                          "jawa/pawn_need", "jawa/map_commit", "jawa/set_pawn_age"}:
            raise AssertionError(f"Unexpected staging tool {tool}")
        return out


class UtilityRangeTests(unittest.TestCase):
    def test_manifest_and_independent_observations_match_live_plan(self):
        spec = range_live.config(ROOT, "UtilityCreatures")
        plan = live_plan.parse((ROOT / "design/concepts/UtilityCreatures/version/live_plan.md").read_text())
        self.assertEqual({r["name"]: (r["bars"], r["runs"]) for r in spec["scenes"]},
                         {r["name"]: (r["bars"], r["runs"]) for r in plan["scenarios"]})
        self.assertEqual({r for row in spec["scenes"] for r in row["runs"]}, {
            "sc_command_yard", "sc_left_to_nature", "sc_whole_season", "LIVE_SETTINGS_PAGE",
            "T_SPEED_READING", "T_RATE_READING", "T_LOG_CLEAN",
        })
        tree = ast.parse(Path(V.__file__).read_text())
        functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
        dynamic = {"digger_nature.names_last_act", "feller_nature.names_last_act", "T_RATE_READING.digger_share",
                   "T_RATE_READING.feller_share", "settings.digger_nature_off", "settings.feller_nature_off"}
        for row in spec["scenes"]:
            name = row["name"]
            mapping = scenes.BARS[name]
            self.assertEqual(set(mapping), set(row["bars"]))
            self.assertEqual(len({keys[0] for keys in mapping.values()}), len(mapping))
            calls = {node.args[0].value for node in ast.walk(functions[scenes.READERS[name].__name__])
                     if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                     and node.func.attr in ("claim", "unmeasured") and isinstance(node.args[0], ast.Constant)}
            mapped = {claim for keys in mapping.values() for claim in keys}
            if name in scenes.SUPPORT_LOG:
                mapped.add(scenes.SUPPORT_LOG[name][1])
            self.assertEqual(mapped - dynamic, calls)
        import scene
        modules, _, unread = scene.scene_imports(str(Path(scenes.__file__).resolve()), str(ROOT))
        self.assertFalse(unread)
        self.assertIn(str(Path(V.__file__).resolve()), modules)
        self.assertEqual(len(range_live.input_hash(ROOT, "UtilityCreatures", spec)), 64)

    def test_real_stages_place_their_cast_without_running_the_simulation(self):
        spec = range_live.config(ROOT, "UtilityCreatures")
        for bay in scene_range.layout(spec["scenes"]):
            session = StageSession(bay)
            staged = json.loads(json.dumps(scenes.stage(session, bay)))
            self.assertEqual(staged["name"], bay["name"])
            self.assertEqual(staged["cast_nids"], [p["id"][4:] for p in session.pawns])
            if bay["name"] in scenes.STAGES:
                self.assertTrue(session.pawns)
                self.assertEqual(staged["bay_pawns"], [p["id"] for p in session.pawns])

    def test_stage_state_survives_json_and_read_never_calls_stage(self):
        spec = range_live.config(ROOT, "UtilityCreatures")
        for bay in scene_range.layout(spec["scenes"]):
            name = bay["name"]
            if name == "settings_page":
                continue
            sentinel = {"plot": bay["rect"], "specimens": ["Pawn911"]}
            session = object()
            with patch.dict(scenes.STAGES, {name: lambda _, selected: sentinel if selected is bay else None}), \
                 patch.object(V, "_call", return_value={"success": True, "pawns": []}) as call:
                saved = json.loads(json.dumps(scenes.stage(session, bay)))
            self.assertIn("jawa/map_commit", [c.args[1] for c in call.call_args_list])
            seen = {}

            def read_saved(scene, state, _mark):
                seen.update(state)
                self.assertIs(scene.session, session)
                primary = next(iter(scenes.BARS[name].values()))[0]
                scene.claim(primary, False, "planted fault")
                raise V.CouldNotAsk("bridge stopped")

            with patch.dict(scenes.READERS, {name: read_saved}), patch.object(V, "_log_mark"), \
                 patch.object(V, "_static", return_value=" ".join("%s=%s" % item for item in SettingsSession.defaults.items())), \
                 patch.dict(scenes.STAGES, {name: None}):
                result = scenes.read(session, saved)
            self.assertEqual(seen, sentinel)
            self.assertEqual(set(result), set(scenes.BARS[name]))
            self.assertTrue(any(row["value"] == "UNMEASURED" for row in result.values()))
            evidence = next(iter(result.values()))["evidence"]
            self.assertIn("planted fault", json.dumps(evidence))

    def test_command_yard_routes_tree_cut_and_pit_dig_separately(self):
        def read_yard(scene, _state, _mark):
            for claim in ("clear_trees.left_pen", "clear_trees.back_in_pen",
                          "clear_trees.wood_matches_colonist", "clear_trees.fells_every_tree",
                          "dig_pit.stands_free", "dig_pit.flat_ground_goes_one_level"):
                scene.claim(claim, True, "observed")
            scene.claim("dig_pit.spoil", False, "missing spoil")

        saved = {"name": "command_yard", "cast_nids": [], "state": {}}
        with patch.dict(scenes.READERS, {"command_yard": read_yard}):
            readings = scenes.read(SettingsSession(), saved)
        self.assertEqual(readings["clear_trees"]["value"], "PASS")
        self.assertEqual(readings["dig_pit"]["value"], "FAIL")

    def test_settings_read_uses_saved_state_and_localizes_all_off_error(self):
        session = SettingsSession(errors=True)
        saved = json.loads(json.dumps(scenes.stage(session, {"name": "settings_page"})))
        self.assertEqual(session.calls, [])
        readings = scenes.read(session, saved)
        self.assertEqual(readings["inv_mod_settings"]["value"], "PASS")
        self.assertEqual(readings["settings"]["value"], "FAIL")
        self.assertIn("planted all-off error", json.dumps(readings["settings"]))
        self.assertEqual(session.settings["diggerNatureFrequency"], "2")

    def test_legacy_clock_uses_the_open_scene_session(self):
        from types import SimpleNamespace
        class Session:
            def run(self, **args):
                self.args = args
                return SimpleNamespace(why='hit', tick_from=10, tick=130)
            def _look(self, tool, **args):
                raise AssertionError('the open scene cannot call ' + tool)
        session = Session()
        reply = scenes.RangeScene('command_yard', session).call('jawa/safe_advance', {'ticks': 120})
        self.assertEqual(session.args['until'], 120)
        self.assertEqual((reply['state'], reply['executed']), ('done', 120))

    def test_command_yard_waits_in_game(self):
        from types import SimpleNamespace
        from scene import cond as c
        class Session:
            tick=0
            end=0
            commands=0
            training=None
            rope_at=1500
            fallback=False
            no_rope=False
            no_training=False
            drop=False
            def __init__(self):self.runs=[];self.polls=[]
            def state(self):
                waiting=(self.commands==0 and self.rope_at<=self.tick<self.rope_at+50) or (self.training is not None and self.training<=self.tick<self.training+45)
                active=self.tick<self.end and not (self.drop and self.training is not None and self.tick>=self.training)
                return dict(job='Wait' if waiting else 'Dig',activeCmd=str(active),
                            pen='none',giveUp='OtherJob' if self.drop and self.training is not None and not active else 'None',pos='0,0')
            def run(self,**args):
                self.runs.append(args)
                tree,n=c.compile_until(args['until']);assert n is None
                def evaluate(node):
                    if 'all' in node:return all(evaluate(x) for x in node['all'])
                    if 'any' in node:return any(evaluate(x) for x in node['any'])
                    probe,op,want=node['cmp'];assert op=='=='
                    if probe['p']=='pawn.job':
                        assert probe['pawn']=='Animal1' and probe['f']=='def'
                        got=self.state()['job']
                    else:
                        assert probe==dict(p='value',of='thing:Animal1',path='comp<RimMandrake.UtilityCreatures.CompUtilityCreature>.HasActiveCommand')
                        got=self.state()['activeCmd']=='True'
                    return got==want
                start=self.tick
                while not evaluate(tree) and self.tick-start<args['limit']:self.tick+=1
                return SimpleNamespace(why='hit' if evaluate(tree) else 'limit',tick_from=start,tick=self.tick)
            def advance(self,b,ticks):self.polls.append(ticks);self.tick+=ticks
            def drag(self,b,nid,*cells):
                self.commands+=1;self.end=self.tick+1000
                return dict(accepted='True',targetDepth=str(self.commands))
            def call(self,b,tool,**args):
                if tool=='jawa/order':
                    if args['giver']=='Train' and not self.no_training:self.training=self.tick+30
                    elif args['giver']=='TakeToPen' and not self.no_rope:self.rope_at=self.tick+100
                    return dict(given=True)
                return {}
        for case,expected in (('natural',['PASS','PASS']),('fallback',['PASS','PASS']),
                              ('no_rope',['UNMEASURED','PASS']),('no_training',['PASS','UNMEASURED']),
                              ('drop',['PASS','FAIL'])):
            with self.subTest(case=case):
                session=Session();scene=scenes.RangeScene('command_yard',session)
                if case in ('fallback','no_rope'):session.rope_at=float('inf')
                session.no_rope=case=='no_rope';session.no_training=case=='no_training';session.drop=case=='drop'
                animal=dict(nid=1,sid='Animal1');staged=dict(cx=20,cz=20,dig=animal,handler=dict(nid=2,sid='Handler2'),
                                                          fel=animal,mv=animal,mu=animal)
                def depth(b,*cell):return session.commands-(session.tick<session.end)
                with patch.object(V,'_state',side_effect=lambda *a:session.state()),patch.object(V,'_call',side_effect=session.call), \
                     patch.object(V,'_ready'),patch.object(V,'_protect_colony'),patch.object(V,'_depth',side_effect=depth), \
                     patch.object(V,'_drag',side_effect=session.drag),patch.object(V,'_advance',side_effect=session.advance):
                    V._handler_pauses(scene,staged)
                # A longer natural wait could accept a late roper and skip the fallback.
                expected_limits = [6000, 3000, 4000] if case in ('fallback', 'no_rope') else [6000, 4000]
                self.assertEqual([run['limit'] for run in session.runs], expected_limits)
                self.assertNotIn(5,session.polls);self.assertNotIn(20,session.polls)
                self.assertIn(100,session.polls);self.assertIn(250,session.polls)
                self.assertEqual([row['verdict'] for row in scene.claims.values()],expected)
        print('command-yard scripted schedules: 2 condition runs (3 with fallback); 0 short polls; five reading cases preserved')

    def test_condition_wait_keeps_limit_and_unread_distinct(self):
        from types import SimpleNamespace
        for why in ('unknown','fault','limit','hit'):
            session=SimpleNamespace(run=lambda **kw:SimpleNamespace(why=why,tick_from=0,tick=6000))
            with patch.object(V,'_ready'),patch.object(V,'_protect_colony'),patch.object(V,'_state',return_value={'job':'Dig'}):
                yard=scenes.RangeScene('command_yard',session)
                if why in ('hit','limit'):
                    self.assertEqual(yard.wait_pawn(dict(nid=1,sid='Animal1'),'rope',6000),({'job':'Dig'},6000))
                else:
                    with self.assertRaises(V.CouldNotAsk):yard.wait_pawn(dict(nid=1,sid='Animal1'),'rope',6000)

    def test_settings_restore_failure_makes_the_scene_unread(self):
        class RestoreFailure(SettingsSession):
            def _look(self, tool, **args):
                if tool == "jawa/static_call" and "diggerNatureFrequency=2" in args.get("args", ""):
                    return {"success": True, "result": " ".join("%s=%s" % item for item in self.settings.items())}
                return super()._look(tool, **args)

        session = RestoreFailure()
        saved = scenes.stage(session, {"name": "settings_page"})
        result = scenes.read(session, saved)
        self.assertTrue(session.ticked)
        self.assertEqual({row["value"] for row in result.values()}, {"UNMEASURED"})
        self.assertIn("original UtilityCreatures settings did not restore", json.dumps(result))

    def test_reload_rearms_range_pins_and_quiet_profile_with_driver(self):
        class ReloadSession:
            id = "S_test_reload"
            contract = {"name": "test"}
            _insession = True

            def __init__(self):
                self.calls = []
                self.events = []

            def _look(self, tool, **args):
                self.calls.append((tool, args))
                if tool == "jawa/list_pawns":
                    return {"success": True, "pawns": [
                        {"id": "PawnInside", "x": 15, "z": 15},
                        {"id": "PawnOutside", "x": 80, "z": 80},
                    ]}
                if tool == "jawa/range_environment":
                    return {"success": True, "timePinned": True, "temperaturePinned": True}
                return {"success": True}

            def _fixture_sha(self, save):
                return "deadbeef", None

            def _end_hand(self, why, sid):
                self.events.append(("end_hand", why, sid))

            def _receipt(self, tag):
                return tag

            def _load(self, _d, save, _r):
                self.events.append(("load", save))

            def _settle(self, _d, save):
                self.events.append(("settle", save))

            def _arm(self, _d, _c, _r):
                self.events.append(("arm",))

        session = ReloadSession()
        scene = scenes.RangeScene("command_yard", session, rect=[10, 10, 20, 20])
        scene.reload()
        tools = [tool for tool, _ in session.calls]
        self.assertIn("jawa/range_environment", tools)
        self.assertIn("jawa/calm_profile", tools)
        env_call = [args for tool, args in session.calls if tool == "jawa/range_environment"][-1]
        self.assertEqual(env_call.get("driver"), "S_test_reload")
        self.assertEqual(env_call.get("action"), "arm")
        calm_calls = [args for tool, args in session.calls if tool == "jawa/calm_profile"]
        self.assertEqual(calm_calls[0].get("action"), "leave")
        self.assertEqual(calm_calls[0].get("driver"), "S_test_reload")
        self.assertEqual(calm_calls[-1].get("action"), "arm")
        self.assertEqual(calm_calls[-1].get("driver"), "S_test_reload")
        spec = json.loads(calm_calls[-1]["spec"])
        self.assertEqual(spec["holdNeeds"], "PawnOutside")

    def test_read_releases_only_staged_bay_pawns_from_wait(self):
        session = SettingsSession()
        orig_look = session._look
        stopped = []

        def look(tool, **args):
            if tool == "jawa/stop_job":
                stopped.append(args)
                return {"success": True, "beforeJob": "Wait", "afterJob": "Wait_Wander"}
            return orig_look(tool, **args)

        session._look = look
        saved = {"name": "settings_page", "state": {}, "cast_nids": [], "rect": [0, 0, 3, 3],
                 "bay_pawns": ["RM_UtilityFeller1", "RM_UtilityDigger2"]}
        readings = scenes.read(session, saved)
        self.assertEqual([s["pawnId"] for s in stopped], ["RM_UtilityFeller1", "RM_UtilityDigger2"])
        self.assertTrue(all(s["mode"] == "stopall" for s in stopped))
        self.assertEqual(readings["inv_mod_settings"]["value"], "PASS")


if __name__ == "__main__":
    unittest.main()
