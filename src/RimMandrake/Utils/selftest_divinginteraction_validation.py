#!/usr/bin/env python3
"""Offline regression selftest for DivingInteraction toggle_gates, ChillDrownedAurora gating,
and Patch_ChillFireBan Harmony Finalizer counter-balance guards.

    python3 src/RimMandrake/Utils/selftest_divinginteraction_validation.py

Checks:
  1. validation.py's toggle_gates chain passes every toggle component on the real DivingInteraction tree
     (catches RM_MapComponent_ChillDrownedAurora.LightIntensity missing masterEnabled/&& beside
     chillDrownedAuroraEnabled).
  2. Planting a missing chillDrownedAuroraEnabled gate in Patch_ChillDrownedAurora.cs (0 sites) while
     RM_MapComponent_ChillDrownedAurora.cs still has 2 sites MUST fail toggle_gates's
     chill_drowned_aurora_gates_glow component (catches summing sites across files instead of requiring
     >= 1 gate in each file).
  3. Every Harmony counter patch in Patch_ChillFireBan.cs that increments and decrements
     RM_ChillFireGate.insideBurningFire or RM_ChillFireGate.admittingFire uses `out bool __state` in
     Prefix and guards the decrement in Finalizer(bool __state) with `if (__state)` (catches
     Patch_Fire_TickInterval.Finalizer unconditionally decrementing insideBurningFire when an earlier
     mod's Prefix skips Patch_Fire_TickInterval.Prefix).
"""
import contextlib
import importlib.util
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(os.path.dirname(HERE))            # .../src
MOD = os.path.join(SRC, "RimMandrake", "DivingInteraction")

for p in (HERE, os.path.join(HERE, "modcheck")):
    if p not in sys.path:
        sys.path.insert(0, p)


class _OfflineRunner:
    """Minimal offline harness for running a modcheck chain's component blocks without a live game."""

    def __init__(self):
        self.session = None
        self.upstream_failed = False
        self.results = {}

    def clear_area(self, **_kw):
        pass

    def screenshot(self, **_kw):
        pass

    @contextlib.contextmanager
    def component(self, name, **_kw):
        try:
            yield
        except Exception as e:
            self.results[name] = ("FAIL", str(e))
        else:
            self.results[name] = ("PASS", "")


def _load_validation(mod_dir, module_name):
    path = os.path.join(mod_dir, "validation.py")
    spec = importlib.util.spec_from_file_location(module_name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_toggle_gates(mod_dir, module_name):
    v = _load_validation(mod_dir, module_name)
    runner = _OfflineRunner()
    v.toggle_gates(runner)
    return runner.results


def _strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def _extract_class_body(code, cls_name):
    m = re.search(r"\bpublic\s+static\s+class\s+%s\b[^{]*\{" % re.escape(cls_name), code)
    if not m:
        return None
    i = m.end()
    depth = 1
    while depth and i < len(code):
        depth += (code[i] == "{") - (code[i] == "}")
        i += 1
    return code[m.end():i - 1]


def check_fireban_finalizer_guards(source_text):
    """Every patch class incrementing/decrementing insideBurningFire or admittingFire must guard
    its Finalizer decrement with `out bool __state` / `if (__state)` so an earlier mod's Prefix
    returning false cannot drive the counter negative."""
    code = _strip_comments(source_text)
    fails = []
    for m in re.finditer(r"\bpublic\s+static\s+class\s+(Patch_\w+)\b", code):
        cls = m.group(1)
        body = _extract_class_body(code, cls) or ""
        counters = [c for c in ("insideBurningFire", "admittingFire") if ("RM_ChillFireGate." + c + "++") in body or ("RM_ChillFireGate." + c + "--") in body]
        if not counters:
            continue
        if not re.search(r"\bPrefix\s*\([^)]*\bout\s+bool\s+__state\b", body):
            fails.append("%s: Prefix lacks `out bool __state` guard for %s" % (cls, "/".join(counters)))
        fin = re.search(r"\bFinalizer\s*\(([^)]*)\)\s*\{(.*?)\n\s*\}", body, re.S)
        if not fin:
            fails.append("%s: missing Finalizer for %s" % (cls, "/".join(counters)))
            continue
        params, fbody = fin.group(1), fin.group(2)
        if not re.search(r"\bbool\s+__state\b", params):
            fails.append("%s: Finalizer lacks `bool __state` parameter" % cls)
        if not re.search(r"\bif\s*\(\s*__state\s*\)", fbody):
            fails.append("%s: Finalizer decrements %s without `if (__state)`" % (cls, "/".join(counters)))
    return fails


def _stage_mod(tmp):
    mod = os.path.join(tmp, "DivingInteraction")
    os.makedirs(mod)
    shutil.copyfile(os.path.join(MOD, "validation.py"), os.path.join(mod, "validation.py"))
    shutil.copytree(os.path.join(MOD, "Source"), os.path.join(mod, "Source"))
    return mod


def main():
    failures = 0

    # 1. Real tree: every non-UNMEASURED component in toggle_gates must PASS.
    res = _run_toggle_gates(MOD, "di_val_real")
    bad_real = {k: v for k, v in res.items() if k != "live_floor_content_and_animal_count" and v[0] != "PASS"}
    if bad_real:
        print("FAIL real toggle_gates: %r" % bad_real)
        failures += 1
    else:
        print("ok   real toggle_gates: all %d offline components PASS" % (len(res) - 1))

    # 2. Planted fault (TEST GAP guard): removing chillDrownedAuroraEnabled from
    #    Patch_ChillDrownedAurora.cs while RM_MapComponent_ChillDrownedAurora.cs keeps 2 sites
    #    MUST fail chill_drowned_aurora_gates_glow.
    with tempfile.TemporaryDirectory() as tmp:
        staged = _stage_mod(tmp)
        patch_path = os.path.join(staged, "Source", "Patch_ChillDrownedAurora.cs")
        txt = open(patch_path, encoding="utf-8").read()
        old = "if (!RM_DivingSettings.masterEnabled || !RM_DivingSettings.chillDrownedAuroraEnabled)"
        if old not in txt:
            print("FAIL planted setup: anchor missing in Patch_ChillDrownedAurora.cs")
            failures += 1
        else:
            open(patch_path, "w", encoding="utf-8").write(txt.replace(old, "if (!RM_DivingSettings.masterEnabled)", 1))
            planted_res = _run_toggle_gates(staged, "di_val_planted_aurora")
            status, detail = planted_res.get("chill_drowned_aurora_gates_glow", ("MISSING", ""))
            if status != "FAIL" or "Patch_ChillDrownedAurora.cs" not in detail:
                print("FAIL planted missing gate in Patch_ChillDrownedAurora.cs was not caught: %r" % ((status, detail),))
                failures += 1
            else:
                print("ok   planted missing gate in Patch_ChillDrownedAurora.cs -> FAIL (%s)" % detail)

    # 3. Real Patch_ChillFireBan.cs: all counter patches guard Finalizer with __state.
    fb_path = os.path.join(MOD, "Source", "Patch_ChillFireBan.cs")
    fb_text = open(fb_path, encoding="utf-8").read()
    fb_fails = check_fireban_finalizer_guards(fb_text)
    if fb_fails:
        print("FAIL real Patch_ChillFireBan.cs: %s" % "; ".join(fb_fails))
        failures += 1
    else:
        print("ok   real Patch_ChillFireBan.cs: all counter patches guard Finalizer with __state")

    # 3b. Mutant check: stripping __state from Patch_Fire_TickInterval must be caught.
    mutated = re.sub(
        r"public static bool Prefix\(Fire __instance,\s*out bool __state\)",
        "public static bool Prefix(Fire __instance)",
        fb_text,
        count=1,
    )
    if mutated == fb_text:
        if not fb_fails:
            print("FAIL mutant setup: could not strip out bool __state from Patch_Fire_TickInterval.Prefix")
            failures += 1
    else:
        mut_fails = check_fireban_finalizer_guards(mutated)
        if not mut_fails:
            print("FAIL mutant unguarded Patch_Fire_TickInterval passed check_fireban_finalizer_guards")
            failures += 1
        else:
            print("ok   mutant unguarded Patch_Fire_TickInterval -> FAIL (%s)" % mut_fails[0])

    print("selftest_divinginteraction_validation: %s" % ("PASS" if failures == 0 else "FAIL"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
