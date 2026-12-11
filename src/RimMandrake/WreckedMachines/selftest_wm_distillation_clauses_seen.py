#!/usr/bin/env python3
"""Regression test (blind round of WreckedMachines 0.1.0, bar inv_distillation_module, refusal keyed
T_DISTILLATION_LOADS:rate_per_grade / refuses_tar_oil_fuel_slime / tinted_vanilla_and_unused_sprites): T_DISTILLATION_LOADS
goes red when a clause of its bar breaks.

    python3 src/RimMandrake/WreckedMachines/selftest_wm_distillation_clauses_seen.py

The danger it guards: the blind judge planted each fault below into the shipped files, and T_DISTILLATION_LOADS stayed green
(rc 0) on commit 9afc6745f194. That check is the only one that can decide these clauses of the bar offline, and no later card
decides them. So a module that distils as fast at Kludged as at Refurbished, or that takes tar, would have shipped unseen.

How: copy the files that T_DISTILLATION_LOADS reads (its own file, the WreckedMachines Patches, Defs and distillation sprites,
and FlowWorks' About, Defs, Patches and Source) into a temporary tree with the same layout. Then run the copied check once
untouched (it must be green) and once for each planted fault (it must be red). The repo is never edited.

Exit 0: the control is green and every plant is red. Red is the check's own FAIL line with rc 1; a crash is not red.
Exit 1: a plant stayed green or crashed the check, or the control is not green.
Exit 2: COULD NOT LOOK (a file to copy is missing). That is never a verdict on the check.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RM = os.path.dirname(HERE)
CHECK = "selftest_wm_distillation_loads.py"
PATCH = os.path.join("WreckedMachines", "Patches", "WreckedMachines_DistillationModule.xml")
REGISTRY = os.path.join("FlowWorks", "Defs", "LiquidTypes", "LiquidDefs", "RM_LiquidDefRegistry.xml")
SPRITES = os.path.join("WreckedMachines", "Textures", "WreckedMachines", "Modules", "Distillation")
COPY = [os.path.join("WreckedMachines", CHECK), os.path.join("WreckedMachines", "Patches"), os.path.join("WreckedMachines", "Defs"),
        SPRITES, os.path.join("FlowWorks", "About"), os.path.join("FlowWorks", "Defs"), os.path.join("FlowWorks", "Patches"),
        os.path.join("FlowWorks", "Source")]
KLUDGED_RATE = "<inputLitresPerDay>24000</inputLitresPerDay>\n              <tierRate>0.5</tierRate>"


def _after(text, anchor, old, new):
    """Replace the first `old` that follows `anchor` (so a plant hits the level it names)."""
    at = text.index(anchor)
    j = text.index(old, at)
    return text[:j] + new + text[j + len(old):]


def _distillable(defname):
    def plant(text):
        return _after(text, "<defName>%s</defName>" % defname, "<defName>%s</defName>" % defname,
                      "<defName>%s</defName>\n    <distillable>true</distillable>" % defname)
    return plant


# (id, the clause it breaks, the file it edits relative to the copied src/RimMandrake, the edit; None = delete the file)
PLANTS = (
    ("kludged_rate_equal", "rate per grade", PATCH,
     lambda t: t.replace(KLUDGED_RATE, "<inputLitresPerDay>48000</inputLitresPerDay>\n              <tierRate>1</tierRate>", 1)),
    ("kludged_rate_above", "rate per grade", PATCH,
     lambda t: t.replace(KLUDGED_RATE, "<inputLitresPerDay>96000</inputLitresPerDay>\n              <tierRate>1</tierRate>", 1)),
    ("tar_distillable", "refuses tar", REGISTRY, _distillable("RM_Liquid_Tar")),
    ("chemfuel_distillable", "refuses fuel", REGISTRY, _distillable("RM_Liquid_Chemfuel")),
    ("propane_distillable", "refuses fuel", REGISTRY, _distillable("RM_Liquid_Propane")),
    ("slime_distillable", "refuses slime", REGISTRY, _distillable("RM_Liquid_SlimeGreen")),
    ("kludged_untinted", "tinted vanilla pictures", PATCH,
     lambda t: _after(t, "<defName>RM_WM_Distillation_Kludged</defName>", "<color>(170,150,130)</color>", "")),
    ("wrecked_untinted", "tinted vanilla pictures", PATCH,
     lambda t: _after(t, "<defName>RM_WM_Distillation_Wrecked</defName>", "<color>(110,95,85)</color>", "")),
    ("kludged_uses_mod_sprite", "three sprites sit unused", PATCH,
     lambda t: _after(t, "<defName>RM_WM_Distillation_Kludged</defName>",
                      "<texPath>Things/Building/Power/ChemfuelPoweredGenerator</texPath>",
                      "<texPath>WreckedMachines/Modules/Distillation/Kludged/RM_WM_Distillation</texPath>")),
    ("sprite_missing", "three sprites sit in the Textures folder", os.path.join(SPRITES, "Repaired", "RM_WM_Distillation.png"), None),
)


def run_check(root):
    p = subprocess.run([sys.executable, "-I", os.path.join(root, "WreckedMachines", CHECK)], capture_output=True, text=True,
                       timeout=300)
    last = [ln for ln in p.stdout.splitlines() if ln.startswith("T_DISTILLATION_LOADS")]
    return p.returncode, (last[-1] if last else (p.stdout + p.stderr).strip()[-200:])


def main():
    missing = [c for c in COPY if not os.path.exists(os.path.join(RM, c))]
    if missing:
        print("selftest_wm_distillation_clauses_seen: COULD NOT LOOK: missing %s" % missing)
        return 2
    tmp = tempfile.mkdtemp(prefix="wm_distill_seen_")
    root = os.path.join(tmp, "src", "RimMandrake")
    try:
        for c in COPY:
            src, dst = os.path.join(RM, c), os.path.join(root, c)
            if os.path.isdir(src):
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns("obj", "bin", "__pycache__"))
            else:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
        bad = []
        rc, last = run_check(root)
        print("control                  rc=%d %s" % (rc, last))
        if rc != 0 or not last.startswith("T_DISTILLATION_LOADS: PASS"):
            bad.append("control: T_DISTILLATION_LOADS is not green on the untouched files (rc %d, %r)" % (rc, last))
        for pid, clause, rel, edit in PLANTS:
            path = os.path.join(root, rel)
            with open(path, "rb") as f:
                original = f.read()
            if edit is None:
                os.remove(path)
            else:
                text = original.decode("utf-8")
                planted = edit(text)
                if planted == text:
                    bad.append("%s: the plant no longer applies (the file moved); update the plant" % pid)
                    continue
                with open(path, "w", encoding="utf-8") as f:
                    f.write(planted)
            try:
                rc, last = run_check(root)
            finally:
                with open(path, "wb") as f:
                    f.write(original)
            print("%-24s rc=%d %s  [%s]" % (pid, rc, last, clause))
            # red is the check's own FAIL verdict; a crash also exits 1 but decides nothing
            if rc != 1 or not last.startswith("T_DISTILLATION_LOADS: FAIL"):
                bad.append("%s (%s): T_DISTILLATION_LOADS gave rc %d and %r, want rc 1 and its FAIL line" % (pid, clause, rc, last))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for b in bad:
        print("FAIL " + b)
    print("selftest_wm_distillation_clauses_seen: %s (%d plants, %d problems)" % ("FAIL" if bad else "PASS", len(PLANTS), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
