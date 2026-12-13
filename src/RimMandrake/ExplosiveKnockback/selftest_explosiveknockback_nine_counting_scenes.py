#!/usr/bin/env python3
"""Offline selftest for RIMMANDRAKE_RULE_KNOCKBACK_EXIT_TAINTED_SCENE_RUNS_NINE_CHECKS:
the 9 ExplosiveKnockback scene-library proof scripts use no s.raw calls, run on the
settlement stage save RM_Stage_ExplosiveKnockback, declare claim_overlay in test_table.json
matching their session overlays, and produce runs that scene_verdicts.bar_refusal and
scene_verdicts.exit_veto accept (while still refusing EXPLORED and PLANTED runs)."""
import ast
import contextlib
import io
import json
import os
import runpy
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import scene as REAL_SCENE  # noqa: E402
import scene_verdicts as SV  # noqa: E402

NINE = {
    "sc_pawn_arc_carried_thing": ("scene_pawn_arc_carried_thing.py", "ek_unit_power"),
    "sc_pawn_arc_bruise_sizes": ("scene_pawn_arc_bruise_sizes.py", "ek_unit_power"),
    "sc_pawn_land_on_pawn_sizes": ("scene_pawn_land_on_pawn_sizes.py", "ek_unit_power_cap2"),
    "sc_lookup_sources": ("scene_lookup_sources.py", "ek_lookup_sources"),
    "sc_pawn_arc_sandbag_no_contact": ("scene_pawn_arc_sandbag_no_contact.py", "ek_unit_power"),
    "sc_gas_chain_pawn_on_cover": ("scene_gas_chain_pawn_on_cover.py", None),
    "sc_storeroom_mortar_rebound_legs": ("scene_storeroom_mortar_rebound_legs.py", None),
    "sc_blast_show": ("scene_blast_show.py", "ek_blast_show_clear"),
    "sc_settings_sweep_show_switches": ("scene_settings_sweep_show_switches.py", "ek_show_switches"),
}


def must(ok, msg):
    if not ok:
        raise AssertionError(msg)


def t_nine_scenes_call_no_raw():
    for check, (fname, _overlay) in NINE.items():
        path = os.path.join(HERE, "proof", fname)
        tree = ast.parse(open(path, encoding="utf-8").read(), filename=path)
        raw_calls = [
            node.lineno for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "raw"
        ]
        must(not raw_calls, "%s (%s) still calls .raw() at lines %s" % (check, fname, raw_calls))


def t_nine_scenes_use_settlement_stage():
    for check, (fname, _overlay) in NINE.items():
        path = os.path.join(HERE, "proof", fname)
        text = open(path, encoding="utf-8").read()
        must('STAGE = "RM_Stage_ExplosiveKnockback"' in text, "%s (%s) does not use RM_Stage_ExplosiveKnockback" % (check, fname))
        must('"fresh:quicktest"' not in text and "'fresh:quicktest'" not in text,
             "%s (%s) still opens fresh:quicktest (gives no map_kind)" % (check, fname))


def t_test_table_claim_overlays_match():
    tt_path = os.path.join(REPO, "design", "concepts", "ExplosiveKnockback", "version", "test_table.json")
    tt = json.load(open(tt_path, encoding="utf-8"))
    for check, (fname, want_overlay) in NINE.items():
        spec = tt["tests"][check]
        got_overlay = spec.get("claim_overlay")
        must(got_overlay == want_overlay, "%s: test_table claim_overlay=%r, want %r" % (check, got_overlay, want_overlay))
        if want_overlay is not None:
            text = open(os.path.join(HERE, "proof", fname), encoding="utf-8").read()
            must('"%s"' % want_overlay in text, "%s (%s) does not declare overlay name %r" % (check, fname, want_overlay))


def t_bar_refusal_accepts_counting_runs_and_refuses_tainted_or_explored():
    tt_path = os.path.join(REPO, "design", "concepts", "ExplosiveKnockback", "version", "test_table.json")
    tt = json.load(open(tt_path, encoding="utf-8"))
    for check, (fname, want_overlay) in NINE.items():
        spec = tt["tests"][check]
        scene_name = os.path.splitext(fname)[0]
        must(SV.ledger_scene(check, spec) == scene_name, "%s ledger_scene=%s, want %s" % (check, SV.ledger_scene(check, spec), scene_name))
        if want_overlay:
            clean = {
                "rec": "run", "run": "r1", "scene": scene_name, "claim": "c", "build": "a" * 40,
                "outcome": "SUCCESS", "receipt": "h1", "arm": "reference", "build_kind": "RELEASE",
                "map_kind": "settlement", "overlay": want_overlay + " 0123456789ab",
                "stamps": ["SAVE_DIRTY", "TUNED"], "tainted": True,
            }
        else:
            clean = {
                "rec": "run", "run": "r1", "scene": scene_name, "claim": "c", "build": "a" * 40,
                "outcome": "SUCCESS", "receipt": "h1", "arm": "reference", "build_kind": "RELEASE",
                "map_kind": "settlement", "overlay": "none", "stamps": [], "tainted": False,
            }
        ref = SV.bar_refusal(clean, spec)
        must(ref is None, "%s clean run unexpectedly refused: %s" % (check, ref))

        explored = dict(clean, stamps=sorted(set(clean["stamps"]) | {"EXPLORED"}))
        must(SV.bar_refusal(explored, spec) is not None, "%s EXPLORED run must stay refused" % check)

        planted = dict(clean, stamps=sorted(set(clean["stamps"]) | {"PLANTED foo"}))
        must(SV.bar_refusal(planted, spec) is not None, "%s PLANTED run must stay refused" % check)

        wrong_ov = dict(clean, overlay="other_overlay 0123456789ab", stamps=["SAVE_DIRTY", "TUNED"], tainted=True)
        must(SV.bar_refusal(wrong_ov, spec) is not None, "%s wrong overlay must stay refused" % check)


def _val(of, path, v=None, state="ok", tick=100):
    val = REAL_SCENE.Value("%s.%s" % (of, path), state, v, tick)
    val.of = of
    return val


def _run_scene(fname, driver, plant=None):
    """Run one proof scene end-to-end against a fake scene module. -> (checks_by_id, contract, aliases)."""
    captured = {"checks": [], "contract": None, "aliases": set()}

    class _Act:
        def __getattr__(self, verb):
            def _call(*args, **kwargs):
                bind = kwargs.get("bind")
                if bind:
                    captured["aliases"].add(bind)
                reply = driver.act(verb, *args, **kwargs) if hasattr(driver, "act") else {"success": True}
                return types.SimpleNamespace(accepted=True, observed={"reply": reply})
            return _call

    class _Session:
        def __init__(self, contract, needs):
            self.contract = contract
            self.needs = needs
            self.act = _Act()
            self.run_dir = "/fake/run"
            self.tick = 100
            captured["contract"] = contract

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def stage(self, station=None, terrain=None, things=None, cast=None):
            for group in (things, cast):
                if isinstance(group, dict):
                    captured["aliases"].update(group.keys())
            if hasattr(driver, "stage"):
                driver.stage(station=station, terrain=terrain, things=things, cast=cast)

        def focus(self, _cell):
            return None

        def read(self, of, path):
            return driver.read(self, of, path)

        def read_many(self, rect=None, path=None, reads=None):
            return driver.read_many(self, rect=rect, path=path, reads=reads)

        def run(self, until=None, limit=None, **_kw):
            step = until if isinstance(until, int) else 10
            self.tick += step
            if hasattr(driver, "on_run"):
                driver.on_run(self, until)
            result = types.SimpleNamespace(why="hit", tick=self.tick)
            if _kw.get("record") and hasattr(driver, "record_trace"):
                result.trace = driver.record_trace(_kw["record"])
            return result

        def shot(self, rect, name="shot", screen=False):
            return types.SimpleNamespace(path="/fake/%s.png" % name)

    fake = types.ModuleType("scene")
    fake.cond = REAL_SCENE.cond
    fake.contract = REAL_SCENE.contract
    fake.Fault = REAL_SCENE.Fault
    fake.Value = REAL_SCENE.Value
    fake.plant = lambda: plant
    fake.open = lambda game, contract=None, needs=None, **kw: _Session(contract, needs)

    def _judge(folder, checks=None, **_kw):
        captured["checks"] = list(checks or [])
        return "VERDICT"

    fake.judge = _judge

    old = sys.modules.get("scene")
    sys.modules["scene"] = fake
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            runpy.run_path(os.path.join(HERE, "proof", fname), run_name="__main__")
    finally:
        if old is None:
            sys.modules.pop("scene", None)
        else:
            sys.modules["scene"] = old
    by_id = {c["id"]: c["verdict"] for c in captured["checks"]}
    return by_id, captured["contract"], captured["aliases"]


def t_sandbag_no_contact_plant_binds_exposure_alias():
    """Regression: --plant no_sandbag omits bag_near, so contract.needs_record must only reference bound aliases."""
    class _Driver:
        def __init__(self):
            self.journal = []
            self.exploded = False

        def act(self, verb, *args, **kwargs):
            if verb == "explode":
                self.exploded = True
            return {"success": True}

        def read(self, s, of, path):
            if of.startswith("static:") and path == "lines":
                return _val(of, path, list(self.journal), tick=s.tick)
            if of.startswith("static:") and path == "sandbagsStopThrow":
                return _val(of, path, False, tick=s.tick)
            if path == "def.defName":
                return _val(of, path, "Human", tick=s.tick)
            if path == "thingIDNumber":
                return _val(of, path, 100 + hash(of) % 100, tick=s.tick)
            if path == "positionInt":
                return _val(of, path, "27,26", tick=s.tick)
            if path == "health.hediffSet.hediffs._size":
                return _val(of, path, 0, tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            return []

    for plant_name in (None, "no_sandbag"):
        _by_id, contract, aliases = _run_scene("scene_pawn_arc_sandbag_no_contact.py", _Driver(), plant=plant_name)
        unbound = [
            t.of for t in contract.needs_record
            if ":" not in t.of and t.of not in ("map", "game", "world") and t.of.split("[", 1)[0] not in aliases
        ]
        must(not unbound, "scene_pawn_arc_sandbag_no_contact (plant=%r): contract needs unbound alias(es) %s"
             % (plant_name, unbound))


def t_blast_show_sooted_unread_path_fails():
    """Test gap: unreadable hediffs[i].def.defName must never pass V_NO_SOOT_PAWN as absent."""
    class _Driver:
        def __init__(self, unread_hediff=False):
            self.unread_hediff = unread_hediff
            self.shake_tick = -1
            self.shake_kick = 0.0
            self.scars = {}

        def act(self, verb, *args, **kwargs):
            if verb == "damage":
                pad = kwargs.get("name", "")
                if pad != "emp_soil":
                    self.shake_tick = (self.shake_tick + 10) if self.shake_tick >= 0 else 100
                    self.shake_kick = 3.0 if pad == "anti_soil" else 1.0
                if pad == "he_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_7Wide"
                elif pad == "ied_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_10Wide"
                elif pad == "anti_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_20Wide"
                elif pad in ("he_rough", "he_tile", "fire_soil"):
                    self.scars[pad] = "RM_KnockbackBlastScorch_7Wide"
            return {"success": True}

        def read(self, s, of, path):
            if of.startswith("static:") and path == "lines":
                return _val(of, path, [], tick=s.tick)
            if of.startswith("static:") and path == "lastShakeTick":
                return _val(of, path, self.shake_tick, tick=s.tick)
            if of.startswith("static:") and path == "lastShakeKick":
                return _val(of, path, self.shake_kick, tick=s.tick)
            if path == "hitPointsInt":
                return _val(of, path, 50, tick=s.tick)
            if of == "soot_wall" and path == "PaintColorDef":
                return _val(of, path, None, tick=s.tick)
            if of == "soot_beast" and path == "health.hediffSet.hediffs._size":
                return _val(of, path, 1, tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            if reads is not None:
                if self.unread_hediff:
                    return [_val(of, p, None, state="error", tick=s.tick) for of, p in reads]
                return [_val(of, p, "Shredded", state="ok", tick=s.tick) for of, p in reads]
            # rect read for scars
            cx = rect[0] + rect[2] // 2
            cz = rect[1] + rect[3] // 2
            coords = {
                (8, 26): "he_soil", (20, 26): "he_rough", (32, 26): "he_tile", (44, 26): "he_water",
                (56, 26): "ied_soil", (8, 44): "fire_soil", (26, 44): "emp_soil", (82, 40): "anti_soil",
            }
            pad = coords.get((cx, cz))
            if pad and pad in self.scars:
                return [_val("thing:scar_" + pad, path, self.scars[pad], tick=s.tick)]
            return []

    clean, _, _ = _run_scene("scene_blast_show.py", _Driver(unread_hediff=False))
    must(clean.get("V_NO_SOOT_PAWN") == "PASS" and all(v == "PASS" for v in clean.values()),
         "scene_blast_show clean failed: %s" % clean)
    fault, _, _ = _run_scene("scene_blast_show.py", _Driver(unread_hediff=True))
    must(fault.get("V_NO_SOOT_PAWN") == "FAIL",
         "scene_blast_show planted unread hediff passed V_NO_SOOT_PAWN: %s" % fault)


def t_gas_chain_on_cover_catches_unread_hediff_and_failed_dig():
    """Test gap: unread hediff must fail V_UNHURT, and failed/shallow excavate must fail V_ON_DECK cover."""
    class _Driver:
        def __init__(self, dig_ok=True, unread_after_hediff=False):
            self.dig_ok = dig_ok
            self.unread_after_hediff = unread_after_hediff
            self.journal = []
            self.tick = 100
            self.lane_pos = {"colonist_cover": (28, 26), "colonist_control": (28, 40)}
            self.after_phase = set()

        def on_run(self, s, _until):
            self.tick = s.tick

        def act(self, verb, *args, **kwargs):
            if verb == "excavate":
                return {"success": self.dig_ok, "depth": 4 if self.dig_ok else 0}
            if verb == "vent_gas" and args and args[0] == "seed":
                at_x, at_z = kwargs["at"]
                lane = "cover" if at_z < 33 else "control"
                col = "colonist_" + lane
                cid = "Human%d" % (10 if lane == "cover" else 20)
                self.after_phase.add(col)
                self.journal.append(json.dumps({"tick": self.tick, "type": "gas_burst"}))
                self.journal.append(json.dumps({
                    "tick": self.tick, "type": "launch", "thing": cid, "gas": True,
                    "planned": 1, "cells": 1, "impact": 0, "onCover": lane == "cover",
                    "from": [28, at_z], "to": [29, at_z],
                }))
                self.journal.append(json.dumps({
                    "tick": self.tick + 10, "type": "land", "thing": cid, "at": [29, at_z],
                }))
                self.lane_pos[col] = (29, at_z)
                return {"success": True, "result": "seeded"}
            if verb == "place":
                return {"success": True, "thingsPlaced": 1}
            return {"success": True}

        def read(self, s, of, path):
            if of.startswith("static:") and path == "lines":
                return _val(of, path, list(self.journal), tick=s.tick)
            if of.startswith("static:") and path == "gasChain":
                return _val(of, path, True, tick=s.tick)
            if path == "def.defName":
                return _val(of, path, "Human", tick=s.tick)
            if path == "thingIDNumber":
                return _val(of, path, 10 if "cover" in of else 20, tick=s.tick)
            if path == "hitPointsInt":
                return _val(of, path, 160, tick=s.tick)
            if path == "positionInt":
                x, z = self.lane_pos.get(of, (28, 26))
                return _val(of, path, "%d,%d" % (x, z), tick=s.tick)
            if path == "positionInt.x":
                return _val(of, path, self.lane_pos.get(of, (28, 26))[0], tick=s.tick)
            if path == "positionInt.z":
                return _val(of, path, self.lane_pos.get(of, (28, 26))[1], tick=s.tick)
            if path == "Spawned":
                return _val(of, path, True, tick=s.tick)
            if path == "health.hediffSet.hediffs._size":
                return _val(of, path, 1 if of in self.after_phase else 0, tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            if reads is not None:
                if self.unread_after_hediff:
                    return [_val(of, p, None, state="error", tick=s.tick) for of, p in reads]
                return [_val(of, p, "Burn", state="ok", tick=s.tick) for of, p in reads]
            if rect == (28, 26, 1, 1):
                return [_val("thing:RM_PitCover_ReinforcedFrame1", path, "RM_PitCover_ReinforcedFrame", tick=s.tick)]
            return []

    clean, _, _ = _run_scene("scene_gas_chain_pawn_on_cover.py", _Driver(dig_ok=True, unread_after_hediff=False))
    must(all(v == "PASS" for v in clean.values()), "scene_gas_chain_pawn_on_cover clean failed: %s" % clean)
    bad_dig, _, _ = _run_scene("scene_gas_chain_pawn_on_cover.py", _Driver(dig_ok=False, unread_after_hediff=False))
    must(bad_dig.get("V_ON_DECK cover") == "FAIL",
         "scene_gas_chain_pawn_on_cover failed dig still passed V_ON_DECK cover: %s" % bad_dig)
    bad_hd, _, _ = _run_scene("scene_gas_chain_pawn_on_cover.py", _Driver(dig_ok=True, unread_after_hediff=True))
    must(bad_hd.get("V_UNHURT cover") == "FAIL" and bad_hd.get("V_UNHURT control") == "FAIL",
         "scene_gas_chain_pawn_on_cover unread hediff still passed V_UNHURT: %s" % bad_hd)


def t_lookup_sources_catches_missing_flame_launch():
    """Test gap: a Flame blast that requests force 0.5 but never launches must fail V_ORDER."""
    class _Driver:
        IDS = {"p_weapon": 1, "p_projectile": 2, "p_bomb": 3, "p_flame": 4}

        def __init__(self, drop_flame_launch=False):
            self.drop_flame_launch = drop_flame_launch
            self.journal = []

        def act(self, verb, *args, **kwargs):
            if verb == "tune":
                fields = args[1]
                return {"success": True, "extensionsAfter": [{"type": "RimMandrake.ExplosiveKnockback.RM_KnockbackExtension", "fields": fields}]}
            if verb == "explode":
                bx, bz = args[0]
                dam = kwargs.get("kind")
                weapon = kwargs.get("weapon")
                projectile = kwargs.get("projectile")
                lane = {24: ("weapon", "weapon", 2.5, 7), 30: ("projectile", "projectile", 1.6, 4),
                        36: ("bomb", "damageDef", 1.0, 3), 42: ("flame", "damageDef", 0.5, 1)}[bz]
                name, src, force, cells = lane
                tid = "Human%d" % self.IDS["p_" + name]
                self.journal.append(json.dumps({"tick": 100, "type": "request", "thing": tid, "source": src, "force": force}))
                if not (self.drop_flame_launch and name == "flame"):
                    self.journal.append(json.dumps({"tick": 100, "type": "launch", "thing": tid, "planned": cells}))
                return {"success": True, "damType": dam, "weapon": weapon, "projectile": projectile}
            return {"success": True}

        def read(self, s, of, path):
            if of.startswith("static:") and path == "lines":
                return _val(of, path, list(self.journal), tick=s.tick)
            if path == "def.defName":
                return _val(of, path, "Human", tick=s.tick)
            if path == "thingIDNumber":
                return _val(of, path, self.IDS[of], tick=s.tick)
            if path == "positionInt":
                return _val(of, path, "30,24", tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            return []

    clean, _, _ = _run_scene("scene_lookup_sources.py", _Driver(drop_flame_launch=False))
    must(all(v == "PASS" for v in clean.values()), "scene_lookup_sources clean failed: %s" % clean)
    fault, _, _ = _run_scene("scene_lookup_sources.py", _Driver(drop_flame_launch=True))
    must(fault.get("V_ORDER") == "FAIL",
         "scene_lookup_sources missing flame launch still passed V_ORDER: %s" % fault)


def t_arc_bruise_sizes_catches_swapped_share_and_unread_downed():
    """Test gap: thrower-share applied to standing pawn must fail V_HEDIFF; unread/gone Downed must fail V_NOT_DOWNED."""
    class _Driver:
        IDS = {
            "thrower_small": ("Human", 1), "other_small": ("Squirrel", 2),
            "thrower_large": ("Human", 3), "other_large": ("Elephant", 4),
            "thrower_colonist": ("Human", 5), "other_colonist": ("Human", 6),
            "thrower_empty": ("Human", 7),
        }

        def __init__(self, swapped_share=False, unread_downed=False):
            self.swapped_share = swapped_share
            self.unread_downed = unread_downed
            self.after = False
            self.journal = []

        def act(self, verb, *args, **kwargs):
            if verb == "explode" and not self.journal:
                self.journal = [
                    json.dumps({"tick": 100, "def": "Human", "type": "bruise", "thing": "Human1", "other": "Squirrel2",
                                "mass": 60.0, "otherMass": 12.0, "amount": 1.333, "otherAmount": 6.667}),
                    json.dumps({"tick": 100, "def": "Human", "type": "bruise", "thing": "Human3", "other": "Elephant4",
                                "mass": 60.0, "otherMass": 240.0, "amount": 6.4, "otherAmount": 1.6}),
                    json.dumps({"tick": 100, "def": "Human", "type": "bruise", "thing": "Human5", "other": "Human6",
                                "mass": 60.0, "otherMass": 60.0, "amount": 4.0, "otherAmount": 4.0}),
                    json.dumps({"tick": 100, "def": "Human", "type": "launch", "thing": "Human7", "stop": "None", "hitOther": False, "cells": 3}),
                ]
            return {"success": True}

        def on_run(self, s, _until):
            self.after = True

        def _sev(self, alias):
            if not self.after:
                return 0.0
            if self.swapped_share:
                return {"thrower_small": 1.10, "other_small": 1.32,
                        "thrower_large": 5.62, "other_large": 4.95,
                        "thrower_colonist": 4.0, "other_colonist": 4.0}.get(alias, 0.0)
            return {"thrower_small": 1.33, "other_small": 6.50,
                    "thrower_large": 6.40, "other_large": 1.60,
                    "thrower_colonist": 4.0, "other_colonist": 4.0}.get(alias, 0.0)

        def read(self, s, of, path):
            if of.startswith("static:") and path == "lines":
                return _val(of, path, list(self.journal), tick=s.tick)
            if path == "def.defName":
                return _val(of, path, self.IDS[of][0], tick=s.tick)
            if path == "thingIDNumber":
                return _val(of, path, self.IDS[of][1], tick=s.tick)
            if path == "positionInt":
                return _val(of, path, "28,26", tick=s.tick)
            if path == "Dead":
                return _val(of, path, "False", tick=s.tick)
            if path == "Downed":
                if self.unread_downed and of == "thrower_colonist":
                    return _val(of, path, None, state="gone", tick=s.tick)
                return _val(of, path, "False", tick=s.tick)
            if path == "health.hediffSet.hediffs._size":
                return _val(of, path, 1 if self._sev(of) > 0 else 0, tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            if reads is not None:
                out = []
                for of, p in reads:
                    out.append(_val(of, p, "Bruise" if p.endswith("defName") else self._sev(of), tick=s.tick))
                return out
            return []

    clean, _, _ = _run_scene("scene_pawn_arc_bruise_sizes.py", _Driver())
    must(all(v == "PASS" for v in clean.values()), "scene_pawn_arc_bruise_sizes clean failed: %s" % clean)
    swapped, _, _ = _run_scene("scene_pawn_arc_bruise_sizes.py", _Driver(swapped_share=True))
    must(swapped.get("V_HEDIFF small") == "FAIL" and swapped.get("V_HEDIFF large") == "FAIL",
         "scene_pawn_arc_bruise_sizes swapped share passed V_HEDIFF: %s" % swapped)
    gone, _, _ = _run_scene("scene_pawn_arc_bruise_sizes.py", _Driver(unread_downed=True))
    must(gone.get("V_NOT_DOWNED") == "FAIL",
         "scene_pawn_arc_bruise_sizes unread Downed passed V_NOT_DOWNED: %s" % gone)


def t_carried_thing_catches_unspawned_heavy_corpse():
    """Test gap: heavy corpse that stays carried (Spawned=False, hands=1) at pickup positionInt must fail V_HEAVY heavy."""
    class _Driver:
        def __init__(self, heavy_not_dropped=False, steel_wrong_cell=False):
            self.steel_wrong_cell = steel_wrong_cell
            self.heavy_not_dropped = heavy_not_dropped
            self.journal = []
            self.tick = 100
            self.flight_ticks = 0

        def on_run(self, s, _until):
            self.tick = s.tick

        def act(self, verb, *args, **kwargs):
            if verb == "explode":
                bx, bz = args[0]
                if bz == 26:  # light
                    self.journal += [
                        json.dumps({"tick": self.tick, "type": "launch", "thing": "Human1", "to": [31, 26], "from": [28, 26], "cells": 3}),
                        json.dumps({"tick": self.tick, "type": "carried_throw", "thing": "Steel100", "act": "thrown", "flyer": 500, "to": [33, 26], "count": 20}),
                        json.dumps({"tick": self.tick + 20, "type": "item_land", "thing": "Steel100", "to": [33, 26], "count": 20}),
                        json.dumps({"tick": self.tick + 20, "type": "land", "thing": "Human1", "at": [31, 26]}),
                    ]
                elif bz == 40:  # heavy
                    self.journal += [
                        json.dumps({"tick": self.tick, "type": "launch", "thing": "Human2", "to": [31, 40], "from": [28, 40], "cells": 3}),
                        json.dumps({"tick": self.tick, "type": "carried_throw", "thing": "Corpse_Muffalo200", "act": "dropped",
                                    "reason": "too_heavy", "mass": 144.0, "from": [28, 40], "flyer": -1}),
                        json.dumps({"tick": self.tick + 20, "type": "land", "thing": "Human2", "at": [31, 40]}),
                    ]
                else:  # empty
                    self.journal += [
                        json.dumps({"tick": self.tick, "type": "launch", "thing": "Human3", "to": [31, 54], "from": [28, 54], "cells": 3, "carried": "none"}),
                        json.dumps({"tick": self.tick + 20, "type": "land", "thing": "Human3", "at": [31, 54]}),
                    ]
            return {"success": True}

        def read(self, s, of, path):
            if of.startswith("static:") and path == "lines":
                return _val(of, path, list(self.journal), tick=s.tick)
            if of.startswith("static:") and path == "lightMassLimit":
                return _val(of, path, 75, tick=s.tick)
            if path == "def.defName":
                return _val(of, path, "Human", tick=s.tick)
            if path == "thingIDNumber":
                return _val(of, path, {"colonist_light": 1, "colonist_heavy": 2, "colonist_empty": 3}[of], tick=s.tick)
            if path == "positionInt":
                return _val(of, path, "28,26", tick=s.tick)
            if path == "positionInt.x":
                return _val(of, path, 28, tick=s.tick)
            if path == "positionInt.z":
                return _val(of, path, {"colonist_light": 26, "colonist_heavy": 40, "colonist_empty": 54}[of], tick=s.tick)
            if path == "carryTracker.innerContainer.innerList._size":
                if of == "colonist_heavy" and self.heavy_not_dropped:
                    return _val(of, path, 1, tick=s.tick)
                return _val(of, path, 0, tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            if reads is not None:
                out = []
                for of, p in reads:
                    if of == "thing:Steel100":
                        value = {"positionInt.x": 34 if self.steel_wrong_cell else 33,
                                 "positionInt.z": 26, "Spawned": "True"}[p]
                        out.append(_val(of, p, value, tick=s.tick))
                    elif of == "thing:Corpse_Muffalo200":
                        if p == "positionInt.x":
                            out.append(_val(of, p, 28, tick=s.tick))
                        elif p == "positionInt.z":
                            out.append(_val(of, p, 40, tick=s.tick))
                        elif p == "Spawned":
                            out.append(_val(of, p, "False" if self.heavy_not_dropped else "True", tick=s.tick))
                    elif p == "carriedThing":
                        out.append(_val(of, p, None, tick=s.tick))
                    elif p.endswith("carryTracker.innerContainer.innerList._size"):
                        out.append(_val(of, p, 0, tick=s.tick))
                    elif p == "innerContainer.innerList._size":
                        out.append(_val(of, p, 1, tick=s.tick))
                    elif p == "innerContainer.innerList[0].thingIDNumber":
                        out.append(_val(of, p, 100, tick=s.tick))
                    elif p == "innerContainer.innerList[0].stackCount":
                        out.append(_val(of, p, 20, tick=s.tick))
                    elif p == "groundPos.x":
                        self.flight_ticks += 1
                        if self.flight_ticks > 2:
                            out.append(_val(of, p, None, state="gone", tick=s.tick))
                        else:
                            out.append(_val(of, p, 31.0, tick=s.tick))
                    elif p == "groundPos.z":
                        out.append(_val(of, p, 26.0, tick=s.tick))
                    elif p == "startVec.x":
                        out.append(_val(of, p, 28.0, tick=s.tick))
                    elif p == "startVec.z":
                        out.append(_val(of, p, 26.0, tick=s.tick))
                    elif p == "destCell.x":
                        out.append(_val(of, p, 31, tick=s.tick))
                    elif p == "destCell.z":
                        out.append(_val(of, p, 26, tick=s.tick))
                    elif p == "ticksFlying":
                        out.append(_val(of, p, 10, tick=s.tick))
                    elif p == "ticksFlightTime":
                        out.append(_val(of, p, 20, tick=s.tick))
                    else:
                        out.append(_val(of, p, 0, tick=s.tick))
                return out
            if path == "def.defName":
                if rect[1] < 30:
                    return [_val("thing:Steel100", path, "Steel", tick=s.tick),
                            _val("thing:RM_PawnFlyer_Knockback9", path, "RM_PawnFlyer_Knockback", tick=s.tick)]
                if rect[1] < 45:
                    return [_val("thing:Corpse_Muffalo200", path, "Corpse_Muffalo", tick=s.tick)]
                return []
            if path == "stackCount":
                if rect[1] < 30:
                    return [_val("thing:Steel100", path, 20, tick=s.tick)]
                return [_val("thing:Corpse_Muffalo200", path, 1, tick=s.tick)]
            return []

    clean, _, _ = _run_scene("scene_pawn_arc_carried_thing.py", _Driver(heavy_not_dropped=False))
    must(all(v == "PASS" for v in clean.values()), "scene_pawn_arc_carried_thing clean failed: %s" % clean)
    fault, _, _ = _run_scene("scene_pawn_arc_carried_thing.py", _Driver(heavy_not_dropped=True))
    must(fault.get("V_HEAVY heavy") == "FAIL",
         "scene_pawn_arc_carried_thing unspawned/carried corpse still passed V_HEAVY heavy: %s" % fault)

    misplaced, _, _ = _run_scene("scene_pawn_arc_carried_thing.py", _Driver(steel_wrong_cell=True))
    must(misplaced.get("V_STACK_LAND light") == "FAIL",
         "misplaced Steel passed V_STACK_LAND despite the stale item_land cell: %s" % misplaced)


def t_land_on_pawn_sizes_catches_unread_walker_and_unread_downed():
    """Test gap: unreadable walker hediffs (with no corpse) must fail V_HEDIFF/V_SMALL; unread Downed must fail V_NOT_DOWNED."""
    class _Driver:
        IDS = {
            "thrower_small": ("Human", 1), "walker_small": ("Squirrel", 2),
            "thrower_large": ("Human", 3), "walker_large": ("Muffalo", 4),
            "thrower_colonist": ("Human", 5), "walker_colonist": ("Human", 6),
            "thrower_empty": ("Human", 7),
        }

        def __init__(self, unread_large_walker=False, unread_small_no_corpse=False, small_corpse_kill=False, unread_downed=False, missing_small_hit=None):
            self.missing_small_hit = missing_small_hit
            self.unread_large_walker = unread_large_walker
            self.unread_small_no_corpse = unread_small_no_corpse
            self.small_corpse_kill = small_corpse_kill
            self.unread_downed = unread_downed
            self.after = False
            self.journal = []

        def act(self, verb, *args, **kwargs):
            if verb == "explode" and not self.journal:
                self.journal = [
                    json.dumps({"tick": 102, "type": "launch", "thing": "Human1", "to": [30, 26]}),
                    json.dumps({"tick": 120, "type": "land_on_pawn", "thing": "Human1", "pawnId": 2, "pawn": "Squirrel2",
                                "mass": 60.0, "otherMass": 12.0, "amount": 1.333, "otherAmount": 6.667}),
                    json.dumps({"tick": 102, "type": "launch", "thing": "Human3", "to": [30, 36]}),
                    json.dumps({"tick": 120, "type": "land_on_pawn", "thing": "Human3", "pawnId": 4, "pawn": "Muffalo4",
                                "mass": 60.0, "otherMass": 144.0, "amount": 5.647, "otherAmount": 2.353}),
                    json.dumps({"tick": 102, "type": "launch", "thing": "Human5", "to": [30, 46]}),
                    json.dumps({"tick": 120, "type": "land_on_pawn", "thing": "Human5", "pawnId": 6, "pawn": "Human6",
                                "mass": 60.0, "otherMass": 60.0, "amount": 4.0, "otherAmount": 4.0}),
                    json.dumps({"tick": 102, "type": "launch", "thing": "Human7", "to": [30, 56]}),
                ]
                if self.missing_small_hit:
                    del self.journal[1]
                    self.journal.append(json.dumps({"type": "land", "tick": 120, "thing": "Human1", "at": [30, 26]}))
            if verb == "job" and args[0] == "walker_small" and self.missing_small_hit == "rejected":
                return {"success": False, "accepted": False}
            return {"success": True}

        def record_trace(self, tracks):
            with open(trace, "w", encoding="utf-8") as stream:
                for track in tracks:
                    if track.of == "walker_small":
                        z = 27 if self.missing_small_hit == "rejected" else 26
                        for tick, phase, cell_z in ((119, "end_of_tick", z), (120, "end_of_tick", z),
                                                    (342, "last", 26)):
                            stream.write(json.dumps({"rec": "track", "name": track.name, "st": "ok",
                                                     "tick": tick, "phase": phase,
                                                     "v": 30 if track.path == "positionInt.x" else cell_z}) + "\n")
            return trace

        def on_run(self, s, until):
            if isinstance(until, int) and until >= 200:
                self.after = True

        def _sev(self, alias):
            if not self.after:
                return 0.0
            return {"thrower_small": 1.33, "walker_small": 6.50,
                    "thrower_large": 5.64, "walker_large": 2.35,
                    "thrower_colonist": 4.0, "walker_colonist": 4.0}.get(alias, 0.0)

        def read(self, s, of, path):
            if of.startswith("static:") and path == "lines":
                return _val(of, path, list(self.journal), tick=s.tick)
            if path == "def.defName":
                return _val(of, path, self.IDS[of][0], tick=s.tick)
            if path == "thingIDNumber":
                return _val(of, path, self.IDS[of][1], tick=s.tick)
            if path == "positionInt":
                return _val(of, path, "30,26", tick=s.tick)
            if path == "Dead":
                return _val(of, path, "False", tick=s.tick)
            if path == "Downed":
                if self.unread_downed and of == "walker_colonist":
                    return _val(of, path, None, state="gone", tick=s.tick)
                return _val(of, path, "False", tick=s.tick)
            if path == "health.hediffSet.hediffs._size":
                if self.after and self.unread_large_walker and of == "walker_large":
                    return _val(of, path, None, state="error", tick=s.tick)
                if self.after and (self.unread_small_no_corpse or self.small_corpse_kill) and of == "walker_small":
                    return _val(of, path, None, state="gone" if self.small_corpse_kill else "error", tick=s.tick)
                return _val(of, path, 1 if self._sev(of) > 0 else 0, tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            if reads is not None:
                return [_val(of, p, "Bruise" if p.endswith("defName") else self._sev(of), tick=s.tick) for of, p in reads]
            if self.small_corpse_kill and rect is not None and rect[1] <= 26 < rect[1] + rect[3]:
                return [_val("thing:Corpse_Squirrel2", path, "Corpse_Squirrel", tick=s.tick)]
            return []

    with tempfile.TemporaryDirectory() as tmp:
        trace = os.path.join(tmp, "landing.jsonl")
        clean, _, _ = _run_scene("scene_pawn_land_on_pawn_sizes.py", _Driver())
        must(all(v == "PASS" for v in clean.values()), "scene_pawn_land_on_pawn_sizes clean failed: %s" % clean)
        killed_ok, _, _ = _run_scene("scene_pawn_land_on_pawn_sizes.py", _Driver(small_corpse_kill=True))
        must(all(v == "PASS" for v in killed_ok.values()),
             "scene_pawn_land_on_pawn_sizes real squirrel corpse kill failed: %s" % killed_ok)
        bad_large, _, _ = _run_scene("scene_pawn_land_on_pawn_sizes.py", _Driver(unread_large_walker=True))
        must(bad_large.get("V_HEDIFF large") == "FAIL",
             "scene_pawn_land_on_pawn_sizes unread large walker passed V_HEDIFF large: %s" % bad_large)
        bad_small, _, _ = _run_scene("scene_pawn_land_on_pawn_sizes.py", _Driver(unread_small_no_corpse=True))
        must(bad_small.get("V_HEDIFF small") == "FAIL" and bad_small.get("V_SMALL") == "FAIL",
             "scene_pawn_land_on_pawn_sizes unread small walker with no corpse passed: %s" % bad_small)
        bad_downed, _, _ = _run_scene("scene_pawn_land_on_pawn_sizes.py", _Driver(unread_downed=True))
        must(bad_downed.get("V_NOT_DOWNED") == "FAIL",
             "scene_pawn_land_on_pawn_sizes unread Downed passed V_NOT_DOWNED: %s" % bad_downed)

        missed, _, _ = _run_scene("scene_pawn_land_on_pawn_sizes.py", _Driver(missing_small_hit="rejected"))
        must(missed.get("V_LAND_REC small") == "INVALID", "missed landing opportunity was judged: %s" % missed)
        occupied, _, _ = _run_scene("scene_pawn_land_on_pawn_sizes.py", _Driver(missing_small_hit="occupied"))
        must(occupied.get("V_LAND_REC small") == "FAIL", "missing hit on occupied landing cell was excused: %s" % occupied)


def t_blast_show_steps_past_matching_prior_shake_tick():
    """Live bug: when a prior scene on the same stage save left static lastShakeTick == opening tick, blast_show must
    step 1 tick before firing so a real shake changes lastShakeTick, while a suppressed shake still fails V_SHAKE."""
    class _Driver:
        def __init__(self, suppress_ied_shake=False):
            self.suppress_ied_shake = suppress_ied_shake
            self.shake_tick = 100
            self.shake_kick = 0.2
            self.scars = {}
            self.cur_tick = 100

        def on_run(self, s, _until):
            self.cur_tick = s.tick

        def act(self, verb, *args, **kwargs):
            if verb == "damage":
                pad = kwargs.get("name", "")
                if pad != "emp_soil" and not (self.suppress_ied_shake and pad == "ied_soil"):
                    self.shake_tick = self.cur_tick
                    self.shake_kick = 0.78 if pad == "anti_soil" else 0.15
                if pad == "he_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_7Wide"
                elif pad == "ied_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_10Wide"
                elif pad == "anti_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_20Wide"
                elif pad in ("he_rough", "he_tile", "fire_soil"):
                    self.scars[pad] = "RM_KnockbackBlastScorch_7Wide"
            return {"success": True}

        def read(self, s, of, path):
            self.cur_tick = s.tick
            if of.startswith("static:") and path == "lines":
                return _val(of, path, [], tick=s.tick)
            if of.startswith("static:") and path == "lastShakeTick":
                return _val(of, path, self.shake_tick, tick=s.tick)
            if of.startswith("static:") and path == "lastShakeKick":
                return _val(of, path, self.shake_kick, tick=s.tick)
            if path == "hitPointsInt":
                return _val(of, path, 50, tick=s.tick)
            if of == "soot_wall" and path == "PaintColorDef":
                return _val(of, path, None, tick=s.tick)
            if of == "soot_beast" and path == "health.hediffSet.hediffs._size":
                return _val(of, path, 0, tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            if reads is not None:
                return []
            cx = rect[0] + rect[2] // 2
            cz = rect[1] + rect[3] // 2
            coords = {
                (8, 26): "he_soil", (20, 26): "he_rough", (32, 26): "he_tile", (44, 26): "he_water",
                (56, 26): "ied_soil", (8, 44): "fire_soil", (26, 44): "emp_soil", (82, 40): "anti_soil",
            }
            pad = coords.get((cx, cz))
            if pad and pad in self.scars:
                return [_val("thing:scar_" + pad, path, self.scars[pad], tick=s.tick)]
            return []

    ok_rows, _, _ = _run_scene("scene_blast_show.py", _Driver(suppress_ied_shake=False))
    must(ok_rows.get("V_SHAKE ied_soil") == "PASS" and all(v == "PASS" for v in ok_rows.values()),
         "scene_blast_show did not step past matching prior lastShakeTick: %s" % ok_rows)
    no_shake, _, _ = _run_scene("scene_blast_show.py", _Driver(suppress_ied_shake=True))
    must(no_shake.get("V_SHAKE ied_soil") == "FAIL",
         "scene_blast_show suppressed ied shake still passed V_SHAKE ied_soil: %s" % no_shake)


def t_arc_bruise_sizes_counts_blunt_crack_on_standing_elephant():
    """Live bug: standing Elephant at x=9 (outside Bomb RADIUS=2.9) can take Blunt's solid-part Crack hediff on a tusk
    or bone; V_HEDIFF large must count Crack on the standing pawn, while still failing when no Blunt injury lands."""
    class _Driver:
        def __init__(self, elephant_hit=True):
            self.elephant_hit = elephant_hit
            self.journal = []
            self.after = False

        def on_run(self, s, _until):
            self.after = True

        def act(self, verb, *args, **kwargs):
            if verb == "explode":
                self.journal = [
                    json.dumps({"tick": 100, "type": "bruise", "def": "Human", "thing": "Human1", "other": "Squirrel2",
                                "mass": 70.0, "otherMass": 12.0, "amount": 1.3, "otherAmount": 6.7}),
                    json.dumps({"tick": 100, "type": "bruise", "def": "Human", "thing": "Human3", "other": "Elephant4",
                                "mass": 70.0, "otherMass": 240.0, "amount": 6.3, "otherAmount": 1.7}),
                    json.dumps({"tick": 100, "type": "bruise", "def": "Human", "thing": "Human5", "other": "Human6",
                                "mass": 70.0, "otherMass": 70.0, "amount": 4.0, "otherAmount": 4.0}),
                    json.dumps({"tick": 100, "type": "launch", "def": "Human", "thing": "Human7",
                                "stop": "Distance", "hitOther": False, "cells": 1}),
                ]
            return {"success": True}

        def _sev(self, of):
            if not self.after:
                return 0.0
            if of == "other_large":
                return 1.65 if self.elephant_hit else 0.0
            return {"thrower_small": 1.2, "other_small": 6.5, "thrower_large": 6.0,
                    "thrower_colonist": 4.0, "other_colonist": 4.0, "thrower_empty": 0.0}.get(of, 0.0)

        def read(self, s, of, path):
            if of.startswith("static:") and path == "lines":
                return _val(of, path, list(self.journal), tick=s.tick)
            if path == "def.defName":
                return _val(of, path, {"other_small": "Squirrel", "other_large": "Elephant"}.get(of, "Human"), tick=s.tick)
            if path == "thingIDNumber":
                return _val(of, path, {"thrower_small": 1, "other_small": 2, "thrower_large": 3, "other_large": 4,
                                       "thrower_colonist": 5, "other_colonist": 6, "thrower_empty": 7}[of], tick=s.tick)
            if path == "positionInt":
                return _val(of, path, "28,26", tick=s.tick)
            if path in ("Dead", "Downed"):
                return _val(of, path, "False", tick=s.tick)
            if path == "health.hediffSet.hediffs._size":
                return _val(of, path, 1 if self._sev(of) > 0 else 0, tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            if reads is not None:
                out = []
                for of, p in reads:
                    hediff = "Crack" if of == "other_large" else "Bruise"
                    out.append(_val(of, p, hediff if p.endswith("defName") else self._sev(of), tick=s.tick))
                return out
            return []

    crack_ok, _, _ = _run_scene("scene_pawn_arc_bruise_sizes.py", _Driver(elephant_hit=True))
    must(crack_ok.get("V_HEDIFF large") == "PASS" and all(v == "PASS" for v in crack_ok.values()),
         "scene_pawn_arc_bruise_sizes Elephant Blunt Crack failed V_HEDIFF large: %s" % crack_ok)
    no_hit, _, _ = _run_scene("scene_pawn_arc_bruise_sizes.py", _Driver(elephant_hit=False))
    must(no_hit.get("V_HEDIFF large") == "FAIL",
         "scene_pawn_arc_bruise_sizes unhurt Elephant passed V_HEDIFF large: %s" % no_hit)


def t_blast_show_catches_emp_shake_and_unread_shake_tick():
    """Fresh-read TEST GAP: harmless EMP shaking must fail V_NO_SHAKE emp_soil, and unread lastShakeTick must fail both
    V_SHAKE and V_NO_SHAKE instead of collapsing to False."""
    class _Driver:
        def __init__(self, emp_shakes=False, unread_shake=False):
            self.emp_shakes = emp_shakes
            self.unread_shake = unread_shake
            self.shake_tick = -1
            self.shake_kick = 0.0
            self.scars = {}
            self.cur_tick = 100

        def on_run(self, s, _until):
            self.cur_tick = s.tick

        def act(self, verb, *args, **kwargs):
            if verb == "damage":
                pad = kwargs.get("name", "")
                if pad != "emp_soil" or self.emp_shakes:
                    self.shake_tick = self.cur_tick
                    self.shake_kick = 0.78 if pad == "anti_soil" else 0.15
                if pad == "he_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_7Wide"
                elif pad == "ied_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_10Wide"
                elif pad == "anti_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_20Wide"
                elif pad in ("he_rough", "he_tile", "fire_soil"):
                    self.scars[pad] = "RM_KnockbackBlastScorch_7Wide"
            return {"success": True}

        def read(self, s, of, path):
            self.cur_tick = s.tick
            if of.startswith("static:") and path == "lines":
                return _val(of, path, [], tick=s.tick)
            if of.startswith("static:") and path == "lastShakeTick":
                if self.unread_shake:
                    return _val(of, path, None, state="error", tick=s.tick)
                return _val(of, path, self.shake_tick, tick=s.tick)
            if of.startswith("static:") and path == "lastShakeKick":
                return _val(of, path, self.shake_kick, tick=s.tick)
            if path == "hitPointsInt":
                return _val(of, path, 50, tick=s.tick)
            if of == "soot_wall" and path == "PaintColorDef":
                return _val(of, path, None, tick=s.tick)
            if of == "soot_beast" and path == "health.hediffSet.hediffs._size":
                return _val(of, path, 0, tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            if reads is not None:
                return []
            cx = rect[0] + rect[2] // 2
            cz = rect[1] + rect[3] // 2
            coords = {
                (8, 26): "he_soil", (20, 26): "he_rough", (32, 26): "he_tile", (44, 26): "he_water",
                (56, 26): "ied_soil", (8, 44): "fire_soil", (26, 44): "emp_soil", (82, 40): "anti_soil",
            }
            pad = coords.get((cx, cz))
            if pad and pad in self.scars:
                return [_val("thing:scar_" + pad, path, self.scars[pad], tick=s.tick)]
            return []

    clean, _, _ = _run_scene("scene_blast_show.py", _Driver())
    must(clean.get("V_NO_SHAKE emp_soil") == "PASS" and all(v == "PASS" for v in clean.values()),
         "scene_blast_show clean missing V_NO_SHAKE emp_soil: %s" % clean)
    emp_bad, _, _ = _run_scene("scene_blast_show.py", _Driver(emp_shakes=True))
    must(emp_bad.get("V_NO_SHAKE emp_soil") == "FAIL",
         "scene_blast_show EMP shake passed V_NO_SHAKE emp_soil: %s" % emp_bad)
    unread, _, _ = _run_scene("scene_blast_show.py", _Driver(unread_shake=True))
    must(unread.get("V_NO_SHAKE emp_soil") == "FAIL" and unread.get("V_SHAKE ied_soil") == "FAIL",
         "scene_blast_show unread lastShakeTick passed shake checks: %s" % unread)


def t_arc_bruise_sizes_catches_duplicate_bruise_record():
    """Fresh-read TEST GAP: two 'bruise' records for the same thrower must fail V_BRUISE_REC."""
    class _Driver:
        def __init__(self, duplicate_large=False):
            self.duplicate_large = duplicate_large
            self.journal = []
            self.after = False

        def on_run(self, s, _until):
            self.after = True

        def act(self, verb, *args, **kwargs):
            if verb == "explode":
                self.journal = [
                    json.dumps({"tick": 100, "type": "bruise", "def": "Human", "thing": "Human1", "other": "Squirrel2",
                                "mass": 70.0, "otherMass": 12.0, "amount": 1.3, "otherAmount": 6.7}),
                    json.dumps({"tick": 100, "type": "bruise", "def": "Human", "thing": "Human3", "other": "Elephant4",
                                "mass": 70.0, "otherMass": 240.0, "amount": 6.3, "otherAmount": 1.7}),
                    json.dumps({"tick": 100, "type": "bruise", "def": "Human", "thing": "Human5", "other": "Human6",
                                "mass": 70.0, "otherMass": 70.0, "amount": 4.0, "otherAmount": 4.0}),
                    json.dumps({"tick": 100, "type": "launch", "def": "Human", "thing": "Human7",
                                "stop": "Distance", "hitOther": False, "cells": 1}),
                ]
                if self.duplicate_large:
                    self.journal.append(json.dumps({"tick": 101, "type": "bruise", "def": "Human", "thing": "Human3",
                                                    "other": "Elephant4", "mass": 70.0, "otherMass": 240.0,
                                                    "amount": 6.3, "otherAmount": 1.7}))
            return {"success": True}

        def _sev(self, of):
            if not self.after:
                return 0.0
            return {"thrower_small": 1.2, "other_small": 6.5, "thrower_large": 6.0, "other_large": 1.65,
                    "thrower_colonist": 4.0, "other_colonist": 4.0, "thrower_empty": 0.0}.get(of, 0.0)

        def read(self, s, of, path):
            if of.startswith("static:") and path == "lines":
                return _val(of, path, list(self.journal), tick=s.tick)
            if path == "def.defName":
                return _val(of, path, {"other_small": "Squirrel", "other_large": "Elephant"}.get(of, "Human"), tick=s.tick)
            if path == "thingIDNumber":
                return _val(of, path, {"thrower_small": 1, "other_small": 2, "thrower_large": 3, "other_large": 4,
                                       "thrower_colonist": 5, "other_colonist": 6, "thrower_empty": 7}[of], tick=s.tick)
            if path == "positionInt":
                return _val(of, path, "28,26", tick=s.tick)
            if path in ("Dead", "Downed"):
                return _val(of, path, "False", tick=s.tick)
            if path == "health.hediffSet.hediffs._size":
                return _val(of, path, 1 if self._sev(of) > 0 else 0, tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            if reads is not None:
                return [_val(of, p, "Bruise" if p.endswith("defName") else self._sev(of), tick=s.tick) for of, p in reads]
            return []

    dup, _, _ = _run_scene("scene_pawn_arc_bruise_sizes.py", _Driver(duplicate_large=True))
    must(dup.get("V_BRUISE_REC large") == "FAIL",
         "scene_pawn_arc_bruise_sizes duplicate bruise record passed V_BRUISE_REC large: %s" % dup)


def t_blast_show_catches_zero_kick_shake():
    """Fresh-read TEST GAP: a harmful blast that stamps lastShakeTick with kick <= 0 (or unread lastShakeKick) must
    fail V_SHAKE and V_SHAKE_SIZE instead of passing on tick movement alone."""
    class _Driver:
        def __init__(self, zero_he_kick=False, unread_he_kick=False):
            self.zero_he_kick = zero_he_kick
            self.unread_he_kick = unread_he_kick
            self.shake_tick = -1
            self.shake_kick = 0.0
            self.last_pad = None
            self.scars = {}
            self.cur_tick = 100

        def on_run(self, s, _until):
            self.cur_tick = s.tick

        def act(self, verb, *args, **kwargs):
            if verb == "damage":
                pad = kwargs.get("name", "")
                self.last_pad = pad
                if pad != "emp_soil":
                    self.shake_tick = self.cur_tick
                    if pad == "he_soil" and self.zero_he_kick:
                        self.shake_kick = 0.0
                    else:
                        self.shake_kick = 0.78 if pad == "anti_soil" else 0.15
                if pad == "he_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_7Wide"
                elif pad == "ied_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_10Wide"
                elif pad == "anti_soil":
                    self.scars[pad] = "RM_KnockbackBlastCrater_20Wide"
                elif pad in ("he_rough", "he_tile", "fire_soil"):
                    self.scars[pad] = "RM_KnockbackBlastScorch_7Wide"
            return {"success": True}

        def read(self, s, of, path):
            self.cur_tick = s.tick
            if of.startswith("static:") and path == "lines":
                return _val(of, path, [], tick=s.tick)
            if of.startswith("static:") and path == "lastShakeTick":
                return _val(of, path, self.shake_tick, tick=s.tick)
            if of.startswith("static:") and path == "lastShakeKick":
                if self.unread_he_kick and self.last_pad == "he_soil":
                    return _val(of, path, None, state="error", tick=s.tick)
                return _val(of, path, self.shake_kick, tick=s.tick)
            if path == "hitPointsInt":
                return _val(of, path, 50, tick=s.tick)
            if of == "soot_wall" and path == "PaintColorDef":
                return _val(of, path, None, tick=s.tick)
            if of == "soot_beast" and path == "health.hediffSet.hediffs._size":
                return _val(of, path, 0, tick=s.tick)
            return _val(of, path, 0, tick=s.tick)

        def read_many(self, s, rect=None, path=None, reads=None):
            if reads is not None:
                return []
            cx = rect[0] + rect[2] // 2
            cz = rect[1] + rect[3] // 2
            coords = {
                (8, 26): "he_soil", (20, 26): "he_rough", (32, 26): "he_tile", (44, 26): "he_water",
                (56, 26): "ied_soil", (8, 44): "fire_soil", (26, 44): "emp_soil", (82, 40): "anti_soil",
            }
            pad = coords.get((cx, cz))
            if pad and pad in self.scars:
                return [_val("thing:scar_" + pad, path, self.scars[pad], tick=s.tick)]
            return []

    clean, _, _ = _run_scene("scene_blast_show.py", _Driver())
    must(all(v == "PASS" for v in clean.values()),
         "scene_blast_show clean failed: %s" % clean)
    zero_kick, _, _ = _run_scene("scene_blast_show.py", _Driver(zero_he_kick=True))
    must(zero_kick.get("V_SHAKE he_soil") == "FAIL" and zero_kick.get("V_SHAKE_SIZE") == "FAIL",
         "scene_blast_show zero he_soil kick passed shake checks: %s" % zero_kick)
    unread_kick, _, _ = _run_scene("scene_blast_show.py", _Driver(unread_he_kick=True))
    must(unread_kick.get("V_SHAKE he_soil") == "FAIL" and unread_kick.get("V_SHAKE_SIZE") == "FAIL",
         "scene_blast_show unread he_soil kick passed shake checks: %s" % unread_kick)


def main():
    tests = [
        t_nine_scenes_call_no_raw,
        t_nine_scenes_use_settlement_stage,
        t_test_table_claim_overlays_match,
        t_bar_refusal_accepts_counting_runs_and_refuses_tainted_or_explored,
        t_sandbag_no_contact_plant_binds_exposure_alias,
        t_blast_show_sooted_unread_path_fails,
        t_gas_chain_on_cover_catches_unread_hediff_and_failed_dig,
        t_lookup_sources_catches_missing_flame_launch,
        t_arc_bruise_sizes_catches_swapped_share_and_unread_downed,
        t_carried_thing_catches_unspawned_heavy_corpse,
        t_land_on_pawn_sizes_catches_unread_walker_and_unread_downed,
        t_blast_show_steps_past_matching_prior_shake_tick,
        t_arc_bruise_sizes_counts_blunt_crack_on_standing_elephant,
        t_blast_show_catches_emp_shake_and_unread_shake_tick,
        t_arc_bruise_sizes_catches_duplicate_bruise_record,
        t_blast_show_catches_zero_kick_shake,
    ]
    fails = 0
    for fn in tests:
        try:
            fn()
            print("ok    " + fn.__name__)
        except Exception as e:
            fails += 1
            print("FAIL  %s: %s: %s" % (fn.__name__, type(e).__name__, e))
    print("nine counting scenes: %d of %d passed" % (len(tests) - fails, len(tests)))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
