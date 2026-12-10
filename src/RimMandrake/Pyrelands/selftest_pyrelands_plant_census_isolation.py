#!/usr/bin/env python3
"""selftest_pyrelands_plant_census_isolation.py -- acceptance test for HARNESS_REPAIR_CAUSE_CD195767.

Sighting: testq J20261210T131902Z-e8967f.a1 (stevedesktop, Pyrelands chains=plant_census, runner 5d9980065d).
Two staging faults in plant_census (src/RimMandrake/Pyrelands/validation.py):
  1. wild_plant_allowlist_day waited TEN_DAY (60000 ticks) with wildPlantAllowlistEnabled=True without
     calling _isolate(t) (ISOLATION_OFF: burnLineEnabled, fireHawkSpreadEnabled, fireClockEnabled,
     burrowOnFireEnabled, furnaceThermalEnabled), without _extinguish(t), without _wildlife_shield(t),
     and without @_teardown(fire=True) on plant_census. Unisolated fire mechanics lit a wildfire across
     the 54,544-plant grass carpet (2,255 active Fire things, 29,350 Filth_Ash, 8 RM_Ullai killed by
     RM_SmokeInhalation), slowing ticks from 4.4 ms to 32.9-43.1 ms (RM_IgnitionMapComponent 631-1305 ms
     every 60 ticks) so a 2000-tick jawa/safe_advance chunk took 69 s and tripped RimBridgeServer's
     60000 ms operation timeout.
  2. plant_distribution_correct called _things(t, host, limit=1) without allow_truncated=True, turning
     the 1-plant probe-host lookup into UNMEASURED truncated (limit=1, countMatched=12684).

python3 src/RimMandrake/Pyrelands/selftest_pyrelands_plant_census_isolation.py   exit 0 PASS, 1 FAIL.
"""
import contextlib
import importlib.util
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
VALIDATION = os.path.join(ROOT, "src", "RimMandrake", "Pyrelands", "validation.py")

FAILS = []


def check(name, ok, detail=""):
    if ok:
        print("  PASS  %s" % name)
    else:
        print("  FAIL  %s%s" % (name, " :: %s" % (detail,) if detail else ""))
        FAILS.append((name, detail))


def _load_validation(mod_name="pyre_val_plant_census_iso"):
    utils = os.path.join(ROOT, "src", "RimMandrake", "Utils")
    modcheck_dir = os.path.join(utils, "modcheck")
    for p in (utils, modcheck_dir):
        if p not in sys.path:
            sys.path.insert(0, p)
    spec = importlib.util.spec_from_file_location(mod_name, VALIDATION)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _FakeComp(object):
    def __init__(self, name, shows=None):
        self.name = name
        self.shows = shows or []
        self.verdict = "PASS"
        self.detail = ""
        self.surprises = None
        self.notes = []


class _FakeSession(object):
    def __init__(self, handler, settings):
        self.handler = handler
        self.settings = settings
        self.calls = []

    def call(self, tool, **kw):
        self.calls.append((tool, dict(kw)))
        if tool == "jawa/mod_settings_field":
            action = kw.get("action")
            field = kw.get("field")
            if action == "get":
                return {"success": True, "value": self.settings.get(field, True)}
            if action == "set":
                raw = kw.get("value")
                val = raw if isinstance(raw, bool) else str(raw).lower() == "true"
                self.settings[field] = val
                return {"success": True, "value": val}
        return self.handler(tool, kw)


class _FakeRunner(object):
    def __init__(self, handler, settings):
        self.session = _FakeSession(handler, settings)
        self.components = []
        self.upstream_failed = False
        self.upstream_reason = ""
        self.watch = None
        self.anchor = (0, 0)
        self.findings = []

    def bridge_call(self, tool, **kw):
        if self.upstream_failed:
            return None
        return self.session.call(tool, **kw)

    def set_setting(self, type_name, values):
        for k, val in values.items():
            self.session.call("jawa/mod_settings_field", typeName=type_name, action="set", field=k, value=str(val))

    def screenshot(self, rect=None):
        pass

    def _record(self, label, payload=None):
        if self.components:
            self.components[-1].notes.append((label, payload))

    def _on_finding(self, comp):
        self.findings.append(comp)

    @contextlib.contextmanager
    def component(self, name, shows=None, toggle=None, beyond_toggle=False):
        c = _FakeComp(name, shows)
        self.components.append(c)
        try:
            yield c
        except Exception as exc:
            msg = str(exc)
            if msg.startswith("UNMEASURED:") or exc.__class__.__name__ == "_Unmeasured":
                c.verdict = "UNMEASURED"
            else:
                c.verdict = "FAIL"
            c.detail = msg
            self.upstream_failed = True


def _make_handler(settings, state, foreign_after_wait=False, foreign_gen=False):
    def handle(tool, kw):
        if tool == "jawa/map_info":
            return {"success": True, "mapId": 1, "mapBiome": "RM_Pyrelands", "sizeX": 250, "sizeZ": 250,
                    "loadedMaps": [{"id": 1, "biome": "RM_Pyrelands"}]}
        if tool == "jawa/static_call" and kw.get("method") == "CountBurnedOutside":
            return {"success": True, "result": "75"}
        if tool == "jawa/get_defs":
            return {
                "success": True,
                "defs": [{
                    "defName": "RM_Pyrelands",
                    "found": True,
                    "fields": {
                        "wildPlants": [
                            {"plant": "RM_FE_Plant_EmberGrass", "commonality": 9.0},
                            {"plant": "RM_FE_Plant_Quickgrass", "commonality": 3.8},
                        ],
                        "plantDensity": 16.0,
                    },
                }],
            }
        if tool == "jawa/list_things":
            group = kw.get("group")
            dn = kw.get("defName")
            if group == "Plant":
                per = {"RM_FE_Plant_EmberGrass": 41860 + state["probe_added"], "RM_FE_Plant_Quickgrass": 12684}
                if foreign_gen:
                    per["Plant_Grass"] = 5
                if foreign_after_wait and state["waited"]:
                    per["Plant_Grass"] = 3
                return {"success": True, "things": [], "perDef": per, "scanned": 54544,
                        "countMatched": sum(per.values()), "isCompleteList": False}
            if dn == "RM_FE_Plant_ScorchFruit":
                return {"success": True, "things": [], "countMatched": 0, "scanned": 57271, "isCompleteList": True}
            if dn == "RM_FE_Plant_Quickgrass":
                return {
                    "success": True,
                    "things": [{"id": "RM_FE_Plant_Quickgrass20272", "def": "RM_FE_Plant_Quickgrass", "x": 157, "z": 74}],
                    "countMatched": 12684,
                    "truncated": 12683,
                    "scanned": 57271,
                    "isCompleteList": False,
                }
            return {"success": True, "things": [], "countMatched": 0, "scanned": 100, "isCompleteList": True}
        if tool == "jawa/set_plants":
            ops = kw.get("ops") or ""
            if ops.startswith("CLEAR:"):
                state["probe_added"] = 0
            else:
                state["probe_added"] = 1
            return {"success": True, "planted": 1, "rejected": 0}
        if tool == "jawa/list_pawns":
            pawns = ([{"id": "H%d" % i, "kindDef": "RM_FireHawk", "faction": None, "intelligence": "Animal", "dead": False}
                      for i in range(2)]
                     + [{"id": "A%d" % i, "kindDef": "RM_Ashwallow", "faction": None, "intelligence": "Animal", "dead": False}
                        for i in range(8)])
            return {"success": True, "pawns": pawns, "truncated": False}
        if tool == "jawa/map_fire":
            if kw.get("action") == "extinguish":
                state["extinguish_calls"].append(("after_wait" if state["waited"] else "before_wait", dict(kw)))
            return {"success": True}
        return {"success": True}
    return handle


def _run_plant_census(v, foreign_after_wait=False, foreign_gen=False, wait_raises=False):
    import clockgate
    settings = {f: True for f in v.ISOLATION_OFF}
    settings["wildPlantAllowlistEnabled"] = False
    state = {"probe_added": 0, "waited": False, "extinguish_calls": [], "wait_snapshot": None}
    t = _FakeRunner(_make_handler(settings, state, foreign_after_wait=foreign_after_wait, foreign_gen=foreign_gen), settings)

    def fake_wait(runner, ticks, fast=None):
        state["wait_snapshot"] = {
            "ticks": ticks,
            "settings": dict(settings),
            "extinguish_before": [e for e in state["extinguish_calls"] if e[0] == "before_wait"],
            "wildlife_shield": any(item[0] == v.BURN_WILDLIFE for item in clockgate.EXPECTED),
        }
        if wait_raises:
            raise RuntimeError("injected_wait_abort")
        state["waited"] = True

    orig_wait = v._wait
    orig_prior = dict(v._PRIOR)
    orig_prior_ig = dict(v._PRIOR_IGNITION)
    orig_gen = dict(v._GEN)
    v._PRIOR.clear()
    v._PRIOR_IGNITION.clear()
    v._GEN.clear()
    v._GEN["site_map"] = 1
    v._GEN["size"] = (250, 250)
    raised = None
    try:
        v._wait = fake_wait
        try:
            v.plant_census(t)
        except Exception as exc:
            raised = exc
    finally:
        v._wait = orig_wait
        v._PRIOR.clear()
        v._PRIOR.update(orig_prior)
        v._PRIOR_IGNITION.clear()
        v._PRIOR_IGNITION.update(orig_prior_ig)
        v._GEN.clear()
        v._GEN.update(orig_gen)
    return t, settings, state, raised


def test_plant_census_isolation_and_probe_host():
    v = _load_validation("pyre_val_pc_1")
    t, settings, state, raised = _run_plant_census(v)
    by_name = {c.name: c for c in t.components}
    check("plant_census runs cleanly without raising", raised is None, repr(raised))
    pdc = by_name.get("plant_distribution_correct")
    check("plant_distribution_correct PASSES when limit=1 probe host list is truncated (countMatched=12684)",
          pdc is not None and pdc.verdict == "PASS",
          (pdc.verdict, pdc.detail) if pdc else "missing")
    fc = by_name.get("firecast_counts")
    check("firecast_counts PASSES", fc is not None and fc.verdict == "PASS",
          (fc.verdict, fc.detail) if fc else "missing")
    wpad = by_name.get("wild_plant_allowlist_day")
    check("wild_plant_allowlist_day PASSES", wpad is not None and wpad.verdict == "PASS",
          (wpad.verdict, wpad.detail) if wpad else "missing")

    snap = state["wait_snapshot"]
    check("wild_plant_allowlist_day reached TEN_DAY wait", snap is not None and snap["ticks"] == v.TEN_DAY, snap)
    if snap is not None:
        still_on = [f for f in v.ISOLATION_OFF if snap["settings"].get(f) is not False]
        check("wild_plant_allowlist_day isolates every ISOLATION_OFF fire/creature mechanic before TEN_DAY wait",
              not still_on, "still on during wait: %r" % (still_on,))
        check("wild_plant_allowlist_day keeps wildPlantAllowlistEnabled=True during TEN_DAY wait",
              snap["settings"].get("wildPlantAllowlistEnabled") is True, snap["settings"])
        check("wild_plant_allowlist_day extinguishes the map before TEN_DAY wait",
              len(snap["extinguish_before"]) >= 1, state["extinguish_calls"])
        check("wild_plant_allowlist_day shields wild-animal fights during TEN_DAY wait",
              snap["wildlife_shield"] is True, snap)

    expected_restored = {f: True for f in v.ISOLATION_OFF}
    expected_restored["wildPlantAllowlistEnabled"] = False
    not_restored = {f: settings[f] for f, want in expected_restored.items() if settings[f] is not want}
    check("plant_census teardown restores every flipped setting after the chain",
          not not_restored, "unrestored: %r" % (not_restored,))
    ext_after = [e for e in state["extinguish_calls"] if e[0] == "after_wait"]
    check("plant_census teardown extinguishes fires after the chain",
          len(ext_after) >= 1, state["extinguish_calls"])


def test_controls_and_teardown_on_abort():
    v = _load_validation("pyre_val_pc_2")
    # 1. STAYS GREEN (detector): foreign plant spawned during the isolated day still reads FAIL.
    t_f, _, _, _ = _run_plant_census(v, foreign_after_wait=True)
    wpad = {c.name: c for c in t_f.components}.get("wild_plant_allowlist_day")
    check("wild_plant_allowlist_day still FAILS when a foreign plant spawns during the day",
          wpad is not None and wpad.verdict == "FAIL" and "Plant_Grass" in wpad.detail,
          (wpad.verdict, wpad.detail) if wpad else "missing")

    # 2. STAYS GREEN (detector): foreign plant on fresh map still causes plant_distribution_correct to FAIL.
    t_g, _, _, _ = _run_plant_census(v, foreign_gen=True)
    pdc = {c.name: c for c in t_g.components}.get("plant_distribution_correct")
    check("plant_distribution_correct still FAILS when a foreign plant is on the fresh site",
          pdc is not None and pdc.verdict == "FAIL" and "Plant_Grass" in pdc.detail,
          (pdc.verdict, pdc.detail) if pdc else "missing")

    # 3. STAYS GREEN (strict truncation guard): _things without allow_truncated=True still aborts on truncation.
    t_s = _FakeRunner(lambda tool, kw: {
        "success": True, "things": [{"id": "F1"}], "countMatched": 900, "isCompleteList": False
    }, {})
    strict_aborted = False
    try:
        v._things(t_s, "RM_FE_Plant_ScorchFruit", limit=500)
    except (v.ExpectationFailed, v._Unmeasured):
        strict_aborted = True
    check("_things(allow_truncated=False) still aborts on truncated listing", strict_aborted)

    # 4. Teardown still restores settings and extinguishes even when _wait raises mid-chain.
    _, settings_ab, state_ab, _ = _run_plant_census(v, wait_raises=True)
    expected_restored_ab = {f: True for f in v.ISOLATION_OFF}
    expected_restored_ab["wildPlantAllowlistEnabled"] = False
    not_restored_ab = {f: settings_ab[f] for f, want in expected_restored_ab.items()
                       if settings_ab[f] is not want}
    check("plant_census teardown restores settings even when _wait aborts mid-day",
          not not_restored_ab, "unrestored after abort: %r" % (not_restored_ab,))
    abort_snap = state_ab["wait_snapshot"]
    check("plant_census reached the injected mid-day abort", abort_snap is not None)
    if abort_snap is not None:
        check("plant_census teardown extinguishes even when _wait aborts mid-day",
              len(state_ab["extinguish_calls"]) > len(abort_snap["extinguish_before"]),
              state_ab["extinguish_calls"])


def main():
    test_plant_census_isolation_and_probe_host()
    test_controls_and_teardown_on_abort()
    if FAILS:
        print("FAIL (%d failed)" % len(FAILS))
        return 1
    print("PASS (all plant_census isolation and probe-host checks hold)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
