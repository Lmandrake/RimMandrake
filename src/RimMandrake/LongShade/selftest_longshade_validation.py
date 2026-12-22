"""Selftest for LongShade/validation.py's package-gate check: it follows Biomes.compose.json, and a wrong id still fails."""
import importlib.util
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("ls_validation", os.path.join(HERE, "validation.py"))
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

FAILS = []


def check(name, ok, detail=""):
    print("%-5s %s %s" % ("ok" if ok else "FAIL", name, "" if ok else detail))
    if not ok:
        FAILS.append(name)


host = v.loaded_host_package()
check("sanity probe: host read from the compose manifest is mandrake.rm.biomes", host == "mandrake.rm.biomes", host)
check("the true gate (the host package) passes", v.gate_findings("mandrake.rm.biomes") == [])
check("planted defect: the folded member id fails", bool(v.gate_findings("mandrake.rm.longshade")))
check("planted defect: a nonexistent id fails", bool(v.gate_findings("mandrake.rm.nosuchmod")))
check("planted defect: a missing gate fails", bool(v.gate_findings(None)))
with tempfile.TemporaryDirectory() as d:
    m = json.load(open(v.COMPOSE, encoding="utf-8"))
    m["entries"] = [e for e in m["entries"] if e.get("source") != "LongShade"]
    p = os.path.join(d, "c.json")
    json.dump(m, open(p, "w"))
    check("planted defect: a manifest that no longer composes LongShade is not silently passed",
          bool(v.gate_findings("mandrake.rm.biomes", p)))
check("the shipped def passes the whole static suite on the gate", not [x for x in v.static_checks() if "RUT_JawaReturnTow" in x])

# Settings Scribe + UI control gap checks: a field listed in Group(...) inside DoWindowContents must NOT satisfy
# either the ExposeData Scribe check or the DoWindowContents control check on its own.
mod_src = open(os.path.join(HERE, "Source", "RM_LongShadeMod.cs"), encoding="utf-8").read()
fields = v.settings_fields()
check("shipped RM_LongShadeMod.cs passes _settings_wiring_problems",
      hasattr(v, "_settings_wiring_problems") and v._settings_wiring_problems(mod_src, fields) == [])
if hasattr(v, "_settings_wiring_problems"):
    no_scribe = mod_src.replace('Scribe_Values.Look(ref tollokTicksEnabled, "tollokTicksEnabled", true);', "")
    check("planted defect: deleting Scribe_Values.Look for tollokTicksEnabled fails even though Group names it",
          any("tollokTicksEnabled" in x and "Scribed" in x for x in v._settings_wiring_problems(no_scribe, fields)))
    no_ctrl = mod_src.replace('list.CheckboxLabeled("Tollok ticks in wild shade", ref tollokTicksEnabled,',
                              'list.Label("Tollok ticks in wild shade" + ')
    check("planted defect: deleting CheckboxLabeled control for tollokTicksEnabled fails even though Group names it",
          any("tollokTicksEnabled" in x and "control" in x for x in v._settings_wiring_problems(no_ctrl, fields)))

# Live suite wiring gap: midden_problems and extras_problems must be wired into suite chains (not CLI-only).
check("suite is built", v.suite is not None)
if v.suite is not None:
    chain_names = [c.name for c in v.suite._chains] if hasattr(v.suite, "_chains") else list(getattr(v.suite, "chains", []))
    # Inspect the suite's chain callables for midden_problems and extras_problems by planting a failing return value.
    import inspect
    val_src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    build_src = val_src.split("def _build_suite()", 1)[1]
    check("_build_suite() calls midden_problems()", "midden_problems()" in build_src)
    check("_build_suite() calls extras_problems()", "extras_problems()" in build_src)
    # Execute the suite's midden and extras chain functions offline with planted faults -> red, real code -> green.
    chains_by_name = dict(v.suite.chains)
    check("suite registers midden_wiring and shade_extras_wiring chains",
          "midden_wiring" in chains_by_name and "shade_extras_wiring" in chains_by_name,
          repr(sorted(chains_by_name)))
    if "midden_wiring" in chains_by_name and "shade_extras_wiring" in chains_by_name:
        class _DummyT:
            session = None
            upstream_failed = False
            def component(self, _name, **_kw):
                import contextlib
                return contextlib.nullcontext()
            def bridge_call(self, *_a, **_kw):
                return {}
        orig_m, orig_e = v.midden_problems, v.extras_problems
        try:
            # Green on real code
            chains_by_name["midden_wiring"](_DummyT())
            chains_by_name["shade_extras_wiring"](_DummyT())
            check("suite midden_wiring & shade_extras_wiring pass on real code", True)
            # Red on planted faults
            v.midden_problems = lambda: ["planted midden defect"]
            raised_m = False
            try:
                chains_by_name["midden_wiring"](_DummyT())
            except v.ExpectationFailed:
                raised_m = True
            check("planted defect: suite midden_wiring fails when midden_problems reports a fault", raised_m)
            v.extras_problems = lambda: ["planted extras defect"]
            raised_e = False
            try:
                chains_by_name["shade_extras_wiring"](_DummyT())
            except v.ExpectationFailed:
                raised_e = True
            check("planted defect: suite shade_extras_wiring fails when extras_problems reports a fault", raised_e)
        finally:
            v.midden_problems, v.extras_problems = orig_m, orig_e

print("%d FAILED" % len(FAILS) if FAILS else "all ok")
sys.exit(1 if FAILS else 0)
