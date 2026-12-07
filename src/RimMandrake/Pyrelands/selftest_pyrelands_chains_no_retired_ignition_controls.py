#!/usr/bin/env python3
"""Acceptance selftest for RIMMANDRAKE_PURGE_PYRE_CHAINS_OF_CONTROLS_IGNITION_TOOK.

Pyrelands 0.3.0 handed wind-carried fire, Fire pace, fire sense, and the firefoam sprayer
to Ignition 0.2.0. This test verifies that Pyrelands live chains and test_table.json drive
Ignition's live controls rather than the retired Pyrelands names:

  1. Retired names absent: windCarriesFireEnabled and "RM_PyreStepAwayFromFire" do not appear
     in validation.py, fire_catches_live.py, or wind_burn_live.py; firePacePercent,
     SetWindForTest, and ProbeWind do not appear in fire_catches_live.py or wind_burn_live.py.
  2. Real C# symbols verified: every RM_PyrelandsSettings and RM_IgnitionSettings field named
     by the updated chains exists in Source/RM_PyrelandsMod.cs or Ignition/Source/RM_IgnitionSettings.cs,
     and TEN_STEP_JOB matches Ignition's RM_IgnitionStepAwayFromFire JobDef.
  3. Moved sprayer checks removed from Pyrelands' test table: sc_firefoam_sprayer,
     T_FIREFOAM_SCENE, and P_firefoam_aim are absent from test_table.json and test_table.md,
     and no testq block in test_table.json schedules firefoam_sprayer.
  4. Runtime simulation of validation.py's fire_sense chain on a strict fake bridge that
     refuses unknown settings fields (checked against the real C# sources) and models
     Ignition's RM_IgnitionStepAwayFromFire / meal-before-fire-duty toggles: all 5 components
     PASS on the real build, planted faults FAIL, and _restore restores both Pyrelands and
     Ignition settings.

Run: python3 src/RimMandrake/Pyrelands/selftest_pyrelands_chains_no_retired_ignition_controls.py
Exit 0 = PASS, 1 = FAIL.
"""
from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import re
import sys
import types
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
IGNITION = REPO / "src" / "RimMandrake" / "Ignition"
PYRE_VERSION = REPO / "design" / "concepts" / "Pyrelands" / "version"

VALIDATION_PY = HERE / "validation.py"
FIRE_CATCHES_PY = HERE / "fire_catches_live.py"
WIND_BURN_PY = HERE / "wind_burn_live.py"
TEST_TABLE_JSON = PYRE_VERSION / "test_table.json"
TEST_TABLE_MD = PYRE_VERSION / "test_table.md"
PYRE_MOD_CS = HERE / "Source" / "RM_PyrelandsMod.cs"
IGN_SETTINGS_CS = IGNITION / "Source" / "RM_IgnitionSettings.cs"
IGN_JOBS_XML = IGNITION / "Defs" / "JobDefs" / "RM_Ignition_Jobs.xml"

FAILS: list[str] = []
TOTAL = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global TOTAL
    TOTAL += 1
    if not ok:
        FAILS.append(f"{name}: {detail}" if detail else name)
        print(f"FAIL  {name}" + (f" -- {detail}" if detail else ""))
    else:
        print(f"PASS  {name}")


def parse_public_static_fields(cs_path: Path) -> set[str]:
    text = cs_path.read_text(encoding="utf-8-sig", errors="replace")
    return set(re.findall(r"\bpublic\s+static\s+(?:bool|float|int|string)\s+(\w+)\s*=", text))


def parse_job_defs(xml_path: Path) -> set[str]:
    root = ET.parse(xml_path).getroot()
    return {(el.text or "").strip() for el in root.findall(".//JobDef/defName") if el.text}


def load_validation():
    mc = types.ModuleType("modcheck")

    class Suite:
        def __init__(self, name):
            self.name = name
            self.chains = {}

        def chain(self, name):
            def deco(fn):
                self.chains[name] = fn
                return fn
            return deco

    class ExpectationFailed(Exception):
        pass

    mc.Suite = Suite
    mc.Component = object
    mc.ExpectationFailed = ExpectationFailed
    sys.modules["modcheck"] = mc
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    spec = importlib.util.spec_from_file_location("pyre_validation_ign_purge", str(VALIDATION_PY))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_fire_sense_fake(V, pyre_fields: set[str], ign_fields: set[str], *,
                        ignore_fire_sense_off: bool = False,
                        env_override: dict[str, str] | None = None):
    """Run validation.py's fire_sense chain against a strict fake bridge."""
    pyre_state = {f: True for f in pyre_fields}
    ign_state = {f: True for f in ign_fields}
    roster_on = True
    pawns: dict[str, dict] = {}
    pawn_seq = [0]
    fires_lit = [False]
    verdicts: dict[str, str] = {}
    whys: dict[str, str] = {}

    def _bool(v) -> bool:
        return str(v).strip().lower() == "true"

    def _settings_get(type_name: str, field: str):
        if type_name == V.SETTINGS:
            if field not in pyre_state:
                return {"success": False, "error": f"No public field {field} on {type_name}"}
            return {"success": True, "value": str(pyre_state[field])}
        if type_name == getattr(V, "IGNITION_SETTINGS", "RimMandrake.Ignition.RM_IgnitionSettings"):
            if field not in ign_state:
                return {"success": False, "error": f"No public field {field} on {type_name}"}
            return {"success": True, "value": str(ign_state[field])}
        return {"success": False, "error": f"Unknown settings type {type_name}"}

    def _settings_set(type_name: str, field: str, value, key=None):
        nonlocal roster_on
        if type_name == V.ROSTER_TYPE and field == "enabled" and key == V.ROSTER_KEY:
            roster_on = _bool(value)
            return {"success": True}
        if type_name == V.SETTINGS:
            if field not in pyre_state:
                return {"success": False, "error": f"No public field {field} on {type_name}"}
            pyre_state[field] = _bool(value)
            return {"success": True}
        if type_name == getattr(V, "IGNITION_SETTINGS", "RimMandrake.Ignition.RM_IgnitionSettings"):
            if field not in ign_state:
                return {"success": False, "error": f"No public field {field} on {type_name}"}
            ign_state[field] = _bool(value)
            return {"success": True}
        return {"success": False, "error": f"Unknown settings type {type_name}"}

    class Session:
        def call(self, tool, **kw):
            if tool == "jawa/mod_settings_field":
                if kw.get("action") == "get":
                    return _settings_get(kw["typeName"], kw["field"])
                if kw.get("action") == "set":
                    return _settings_set(kw["typeName"], kw["field"], kw["value"], kw.get("key"))
            return {"success": True}

    class T:
        session = Session()
        upstream_failed = False
        anchor = (100, 100)

        def clear_area(self, size=24):
            return {"success": True}

        def set_setting(self, type_name, values):
            for f, v in values.items():
                r = _settings_set(type_name, f, v)
                if not r.get("success"):
                    raise V.ExpectationFailed(r.get("error", "set_setting failed"))

        def bridge_call(self, tool, **kw):
            if tool == "jawa/map_info":
                return {"success": True, "mapBiome": "RM_Pyrelands"}
            if tool == "jawa/static_call":
                ty, meth = kw.get("type"), kw.get("method")
                if ty == V.TEN_GATE and meth == "get_On":
                    return {"success": True, "result": "True" if pyre_state["pyrelandsEnabled"] else "False"}
                if ty == V.ROSTER_TYPE and meth == "Enabled":
                    return {"success": True, "result": "True" if roster_on else "False"}
                return {"success": False, "error": f"unknown static_call {ty}.{meth}"}
            if tool == "jawa/mod_settings_field":
                return self.session.call(tool, **kw)
            if tool == "jawa/set_work_priority":
                pawns[kw["pawnId"]]["firefighter"] = kw["priority"]
                return {"success": True}
            if tool == "jawa/pawn_need":
                pawns[kw["pawn"]]["food"] = kw["level"]
                return {"success": True}
            if tool == "jawa/map_fire":
                fires_lit[0] = kw.get("action") == "start"
                return {"success": True, "firesStarted": 9 if fires_lit[0] else 0}
            return {"success": True}

    @contextlib.contextmanager
    def comp(t, name, **kw):
        try:
            yield t
            verdicts[name] = "PASS"
        except V._Unmeasured as ex:
            verdicts[name] = "UNMEASURED"
            whys[name] = str(ex)
        except V.ExpectationFailed as ex:
            verdicts[name] = "FAIL"
            whys[name] = str(ex)
        t.upstream_failed = False

    @contextlib.contextmanager
    def noop_ctx(t):
        yield

    def spawn_colonist(t, x, z):
        pawn_seq[0] += 1
        pid = f"Colonist{pawn_seq[0]}"
        pawns[pid] = {"x": x, "z": z, "firefighter": 1, "food": 0.9, "stepped": False, "ate": False}
        return pid

    def job_of(t, pid):
        p = pawns[pid]
        if p["firefighter"] == 0 and fires_lit[0]:
            sense_active = True if ignore_fire_sense_off else ign_state["fireSenseEnabled"]
            if sense_active and not p["stepped"]:
                p["stepped"] = True
                p["x"] += 4  # step clear past SafeClear (3)
                return "RM_IgnitionStepAwayFromFire"
            return "Wait_Wander"
        if p["firefighter"] > 0 and fires_lit[0]:
            if ign_state["mealBeforeFireDutyEnabled"] and p["food"] <= 0.12 and not p["ate"]:
                p["ate"] = True
                p["food"] = 0.85
                return "Ingest"
            return "BeatFire"
        return "Wait_Wander"

    def pawn_row(t, pid, **kw):
        p = pawns[pid]
        return {"id": pid, "x": p["x"], "z": p["z"]}

    def need(t, pid, what):
        return pawns[pid]["food"] if what == "Food" else 1.0

    def lit_plot(t, rect):
        fires_lit[0] = True
        return {"success": True}

    def extinguish(t):
        fires_lit[0] = False

    stubs = {
        "_pad": lambda t, p: None,
        "_comp": comp,
        "_independent": lambda t: None,
        "_live": lambda t: True,
        "_note": lambda t, label, data: None,
        "_wait": lambda t, n, fast=None: None,
        "_unfed": noop_ctx,
        "_spawn_colonist": spawn_colonist,
        "_ten_lit_plot": lit_plot,
        "_extinguish": extinguish,
        "_job_of": job_of,
        "_pawn_row": pawn_row,
        "_need": need,
        "_teardown": lambda **kw: (lambda fn: fn),
    }
    saved = {k: getattr(V, k) for k in stubs}
    saved_env = {}
    env_override = env_override or {}
    for k, v in env_override.items():
        saved_env[k] = os.environ.get(k)
        os.environ[k] = v
    V._PRIOR.clear()
    if hasattr(V, "_PRIOR_IGNITION"):
        V._PRIOR_IGNITION.clear()
    t_obj = T()
    try:
        for k, v in stubs.items():
            setattr(V, k, v)
        V.fire_sense(t_obj)
        restore_bad = V._restore(t_obj)
    finally:
        for k, v in saved.items():
            setattr(V, k, v)
        for k, old in saved_env.items():
            if old is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = old
    return verdicts, whys, pyre_state, ign_state, restore_bad


def main() -> int:
    val_text = VALIDATION_PY.read_text(encoding="utf-8")
    fcr_text = FIRE_CATCHES_PY.read_text(encoding="utf-8")
    wbl_text = WIND_BURN_PY.read_text(encoding="utf-8")

    pyre_fields = parse_public_static_fields(PYRE_MOD_CS)
    ign_fields = parse_public_static_fields(IGN_SETTINGS_CS)
    ign_jobs = parse_job_defs(IGN_JOBS_XML)

    # 1. Retired controls absent (matches ticket acceptance grep + related retired fire controls)
    for label, text in (("validation.py", val_text), ("fire_catches_live.py", fcr_text), ("wind_burn_live.py", wbl_text)):
        m = re.findall(r'windCarriesFireEnabled|"RM_PyreStepAwayFromFire"', text)
        check(f"{label}: zero matches for windCarriesFireEnabled or \"RM_PyreStepAwayFromFire\"",
              not m, f"found {len(m)} match(es): {m[:5]}")

    for label, text in (("fire_catches_live.py", fcr_text), ("wind_burn_live.py", wbl_text)):
        m = re.findall(r"\b(?:firePacePercent|SetWindForTest|ProbeWind)\b", text)
        check(f"{label}: zero matches for retired firePacePercent / SetWindForTest / ProbeWind",
              not m, f"found {len(m)} match(es): {m[:5]}")

    # 2. Live chains use real C# settings/job/wind controls from Ignition / Pyrelands
    check("Ignition defines RM_IgnitionStepAwayFromFire JobDef",
          "RM_IgnitionStepAwayFromFire" in ign_jobs, f"jobs={sorted(ign_jobs)}")
    for needed in ("movingFireEnabled", "windEnabled", "firePace", "fireSenseEnabled", "mealBeforeFireDutyEnabled"):
        check(f"RM_IgnitionSettings defines {needed}", needed in ign_fields, f"missing from {IGN_SETTINGS_CS.name}")

    V = load_validation()
    check("validation.py TEN_STEP_JOB is RM_IgnitionStepAwayFromFire",
          getattr(V, "TEN_STEP_JOB", None) == "RM_IgnitionStepAwayFromFire",
          f"got {getattr(V, 'TEN_STEP_JOB', None)!r}")
    check("validation.py exposes IGNITION_SETTINGS and _set_ignition",
          getattr(V, "IGNITION_SETTINGS", None) == "RimMandrake.Ignition.RM_IgnitionSettings"
          and callable(getattr(V, "_set_ignition", None)),
          f"IGNITION_SETTINGS={getattr(V, 'IGNITION_SETTINGS', None)!r}")

    # Load fire_catches_live and wind_burn_live to check their settings dictionaries against real C# fields
    spec_fcr = importlib.util.spec_from_file_location("fcr_check", str(FIRE_CATCHES_PY))
    FCR = importlib.util.module_from_spec(spec_fcr)
    spec_fcr.loader.exec_module(FCR)
    bad_fcr_pyre = set(FCR.HOLD_OFF) - pyre_fields
    check("fire_catches_live.HOLD_OFF contains only real RM_PyrelandsSettings fields",
          not bad_fcr_pyre, f"unknown fields: {sorted(bad_fcr_pyre)}")
    check("fire_catches_live.py drives PyrelandsFireFront.SetFrontWindForTest and RM_IgnitionSettings",
          "PyrelandsFireFront" in fcr_text and "SetFrontWindForTest" in fcr_text
          and "_set_ignition" in fcr_text and '"firePace"' in fcr_text,
          "missing SetFrontWindForTest / _set_ignition / firePace wiring")

    sys.modules.setdefault("rimbridge_client", types.SimpleNamespace(RimBridge=None, resolve_endpoint=None))
    sys.modules.setdefault("scene_snapshot", types.SimpleNamespace(scene_snapshot=None))
    spec_wbl = importlib.util.spec_from_file_location("wbl_check", str(WIND_BURN_PY))
    WBL = importlib.util.module_from_spec(spec_wbl)
    spec_wbl.loader.exec_module(WBL)
    bad_wbl_pyre = set(WBL.SET) - pyre_fields
    check("wind_burn_live.SET contains only real RM_PyrelandsSettings fields",
          not bad_wbl_pyre, f"unknown fields: {sorted(bad_wbl_pyre)}")
    ign_set = getattr(WBL, "IGN_SET", None)
    check("wind_burn_live.IGN_SET contains only real RM_IgnitionSettings fields (incl. movingFireEnabled & firePace)",
          isinstance(ign_set, dict) and {"windEnabled", "movingFireEnabled", "firePace"} <= set(ign_set)
          and not (set(ign_set) - ign_fields),
          f"IGN_SET={ign_set!r}")
    check("wind_burn_live.py drives PyrelandsFireFront.SetFrontWindForTest",
          "PyrelandsFireFront" in wbl_text and "SetFrontWindForTest" in wbl_text,
          "missing SetFrontWindForTest wiring")

    # 3. Moved sprayer checks removed from Pyrelands test_table.json & test_table.md
    tt = json.loads(TEST_TABLE_JSON.read_text(encoding="utf-8"))
    tt_md = TEST_TABLE_MD.read_text(encoding="utf-8")
    tests = tt.get("tests") or {}
    for retired_test in ("sc_firefoam_sprayer", "T_FIREFOAM_SCENE", "P_firefoam_aim"):
        check(f"test_table.json drops moved sprayer test {retired_test}",
              retired_test not in tests, "still present in test_table.json tests")
        check(f"test_table.md drops moved sprayer test {retired_test}",
              retired_test not in tt_md, "still present in test_table.md")
    sprayer_testq = [
        tid for tid, info in tests.items()
        if isinstance(info, dict) and info.get("testq")
        and ("firefoam_sprayer" in json.dumps(info["testq"]) or "firefoam_aim" in str(info.get("file", "")))
    ]
    check("test_table.json has no testq block scheduling firefoam_sprayer or firefoam_aim",
          not sprayer_testq, f"found: {sprayer_testq}")

    sc_fs = tests.get("sc_fire_sense") or {}
    check("test_table.json sc_fire_sense observes names RM_IgnitionStepAwayFromFire (not RM_PyreStepAwayFromFire)",
          "RM_IgnitionStepAwayFromFire" in str(sc_fs.get("observes", ""))
          and "RM_PyreStepAwayFromFire" not in str(sc_fs.get("observes", "")),
          f"observes={sc_fs.get('observes')!r}")

    # 4. Runtime verification of validation.py fire_sense chain on strict fake bridge
    want_comps = (
        "fire_sense_gate_on",
        "fire_sense_steps_away",
        "fire_sense_hungry_eats_first",
        "fire_sense_gate_off_control",
        "fire_sense_roster_toggle_off",
    )
    verdicts, whys, p_state, i_state, restore_bad = run_fire_sense_fake(V, pyre_fields, ign_fields)
    check("fire_sense on real Ignition-backed fake bridge: all 5 components PASS",
          all(verdicts.get(c) == "PASS" for c in want_comps),
          f"verdicts={verdicts}, whys={whys}")
    check("fire_sense restore leaves all Pyrelands and Ignition settings True with 0 restore errors",
          not restore_bad and p_state["pyrelandsEnabled"] is True
          and i_state["fireSenseEnabled"] is True and i_state["mealBeforeFireDutyEnabled"] is True,
          f"restore_bad={restore_bad}, pyre={p_state['pyrelandsEnabled']}, ign_fs={i_state['fireSenseEnabled']}")

    # Planted faults must FAIL their target rows
    v_ign, w_ign, _, _, _ = run_fire_sense_fake(V, pyre_fields, ign_fields, ignore_fire_sense_off=True)
    check("planted fault: ignoring RM_IgnitionSettings.fireSenseEnabled=False FAILS fire_sense_gate_off_control",
          v_ign.get("fire_sense_gate_off_control") == "FAIL",
          f"verdicts={v_ign}, whys={w_ign}")

    v_eat, w_eat, _, _, _ = run_fire_sense_fake(
        V, pyre_fields, ign_fields, env_override={V.PLANT_EAT_FIRST_ENV: "1"}
    )
    check("planted fault: PLANT_EAT_FIRST_ENV=1 FAILS fire_sense_hungry_eats_first via mealBeforeFireDutyEnabled",
          v_eat.get("fire_sense_hungry_eats_first") == "FAIL",
          f"verdicts={v_eat}, whys={w_eat}")

    v_ros, w_ros, _, _, _ = run_fire_sense_fake(
        V, pyre_fields, ign_fields, env_override={V.PLANT_ROSTER_GATES_ENV: "1"}
    )
    check("planted fault: PLANT_ROSTER_GATES_ENV=1 FAILS fire_sense_roster_toggle_off",
          v_ros.get("fire_sense_roster_toggle_off") == "FAIL",
          f"verdicts={v_ros}, whys={w_ros}")

    print(f"\nselftest_pyrelands_chains_no_retired_ignition_controls: {TOTAL - len(FAILS)}/{TOTAL} passed, {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
