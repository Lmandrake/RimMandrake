#!/usr/bin/env python3
"""Offline hook-scope selftest for Explosive Knockback (bar only_explosions_throw, test T_ONLY_EXPLOSIONS_STATIC).

Only explosions throw: the one Harmony patch that queues a throw is on the explosion's damage step
(DamageWorker.ExplosionDamageThing); the only other queue sites are the gas-clump burst (GasBurst), reached only from a gas
ignition, the external directed-throw API (ThrowDirected, bound by reflection by Windswept, never called from our own code),
and the air wave (0.4.0): RM_WhooshState.Release, fed only by a started explosion (RM_Patch_Explosion_WhooshSource on
Explosion.StartExplosion) and by fuel, spill, flash or gas cells that light (WHOOSH_COMPAT_CALLERS in RM_KnockbackCompat).
No melee, bullet, projectile-impact or generic damage method is patched to queue a throw. Static read of
Source/*.cs (the release sources; proof files RM_KnockbackProof*.cs are skipped, they are not in the release DLL). Planted
faults are run on copies and must go red.

    python3 src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_hook_scope.py
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "Source")
QUEUE_TARGET = ("DamageWorker", "ExplosionDamageThing")
WHOOSH_EXPLOSION_TARGET = ("Explosion", "StartExplosion")
BANNED_TYPES = re.compile(r"Verb_Melee|Verb_Shoot|Bullet|Projectile|DamageWorker_AddInjury|DamageWorker_Blunt|DamageWorker_Cut|"
                          r"DamageWorker_Stab|Pawn_HealthTracker|MeleeAttack", re.I)
WHOOSH_COMPAT_CALLERS = {"VentGasIgnitePostfix", "LiquidIgnitePostfix", "SheetLightPostfix", "OnIgnitionFlash"}
GAS_CALLERS = {"VentGasIgnitePostfix"}   # the Cauldron vent-gas ignition postfix (RM_KnockbackCompat)
MANUAL_METHOD_RE = r'AccessTools\.Method\(\s*(?:typeof\((\w+)\)|"([^":]+):(\w+)"|(\w+))(?:\s*,\s*(?:"(\w+)"|nameof\([\w.]*?(\w+)\)))?'


def read_sources(files=None):
    files = files or [f for f in glob.glob(os.path.join(SRC, "*.cs"))
                      if not os.path.basename(f).startswith("RM_KnockbackProof")]
    return {os.path.basename(f): open(f, encoding="utf-8", errors="replace").read() for f in files}


def classes(text):
    """(attribute block, class name, body) for every top-level class, by brace matching."""
    out = []
    for m in re.finditer(r"((?:\s*\[[^\]]*\]\s*)*)\s*(?:public|internal)\s+(?:static\s+|sealed\s+|partial\s+)*class\s+(\w+)[^{]*\{", text):
        i, depth = m.end(), 1
        while depth and i < len(text):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        out.append((m.group(1), m.group(2), text[m.end():i]))
    return out


def methods_calling(body, needle):
    """Names of methods in a class body whose own text contains needle."""
    names = []
    for m in re.finditer(r"(?:public|private|internal|protected)\s+(?:static\s+)?[\w<>\[\],. ]+\s+(\w+)\s*\([^)]*\)\s*\{", body):
        i, depth = m.end(), 1
        while depth and i < len(body):
            depth += {"{": 1, "}": -1}.get(body[i], 0)
            i += 1
        if needle in body[m.end():i]:
            names.append(m.group(1))
    return names


def judge(srcs):
    """Return a list of faults (empty = pass)."""
    faults, queue_classes, burst_callers, directed_callers, note_whoosh_callers, explosion_patch = [], [], set(), set(), set(), False
    for fname, text in srcs.items():
        for attrs, name, body in classes(text):
            target = re.search(r"HarmonyPatch\(typeof\((\w+)\),\s*(?:\"(\w+)\"|nameof\([\w.]*?(\w+)\))", attrs)
            ttype, tmeth = (target.group(1), target.group(2) or target.group(3)) if target else (None, None)
            if ttype and BANNED_TYPES.search(ttype):
                faults.append("%s: %s patches %s.%s, a melee/bullet/damage step" % (fname, name, ttype, tmeth))
            if (ttype, tmeth) == QUEUE_TARGET:
                explosion_patch = True
            enq = methods_calling(body, "new KnockbackRequest")
            if enq:
                queue_classes.append((fname, name, ttype, tmeth, enq))
            if "Whoosh.Note(" in body:
                wn = methods_calling(body, "Whoosh.Note(")
                if name == "RM_Patch_Explosion_WhooshSource":
                    if (ttype, tmeth) != WHOOSH_EXPLOSION_TARGET:
                        faults.append("%s: %s feeds the air wave from %s.%s instead of %s.%s"
                                      % (fname, name, ttype, tmeth, WHOOSH_EXPLOSION_TARGET[0], WHOOSH_EXPLOSION_TARGET[1]))
                elif name == "RM_KnockbackCompat":
                    bad = [mth for mth in wn if mth not in (WHOOSH_COMPAT_CALLERS | {"NoteWhoosh"})]
                    if not wn or bad:
                        faults.append("%s: %s.%s feeds the air wave; only lit fuel/spill/flash/gas hooks may"
                                      % (fname, name, ",".join(bad) or "?"))
                else:
                    faults.append("%s: %s feeds the air wave; only an explosion or a lit cell may" % (fname, name))
            note_whoosh_callers |= {(fname, name, mth) for mth in methods_calling(body, "NoteWhoosh(")}
            burst_callers |= {(fname, name, mth) for mth in methods_calling(body, "GasBurst(")}
            directed_callers |= {(fname, name, mth) for mth in methods_calling(body, "ThrowDirected(")}
        for dm in re.finditer(r"\.Patch\(\s*" + MANUAL_METHOD_RE, text):
            mt = dm.group(1) or dm.group(2) or dm.group(4)
            mm = dm.group(3) or dm.group(5) or dm.group(6) or "?"
            if mt and BANNED_TYPES.search(mt):
                faults.append("%s: manual Patch of %s.%s, a melee/bullet/damage step" % (fname, mt, mm))
        for m in re.finditer(r"\.Patch\(\s*(\w+)", text):  # manual Harmony.Patch(original, ...): name the original's lookup
            if m.group(1) == "AccessTools":
                continue
            for dm in re.finditer(r"\b%s\s*=\s*[^;]*%s" % (re.escape(m.group(1)), MANUAL_METHOD_RE), text):
                mt = dm.group(1) or dm.group(2) or dm.group(4)
                mm = dm.group(3) or dm.group(5) or dm.group(6) or "?"
                if mt and BANNED_TYPES.search(mt):
                    faults.append("%s: manual Patch of %s.%s, a melee/bullet/damage step" % (fname, mt, mm))
    for fname, name, ttype, tmeth, enq in queue_classes:
        if (ttype, tmeth) == QUEUE_TARGET:
            continue
        if name == "RM_MapComponent_Knockback" and set(enq) <= {"GasBurst", "ThrowDirected"}:
            continue
        if name == "RM_WhooshState" and set(enq) <= {"Release"}:
            continue
        faults.append("%s: %s queues a throw from %s but is not the explosion damage-step patch (target %s.%s)"
                      % (fname, name, ",".join(enq), ttype, tmeth))
    for fname, name, mth in note_whoosh_callers:
        if mth != "NoteWhoosh" and not (name == "RM_KnockbackCompat" and mth in WHOOSH_COMPAT_CALLERS):
            faults.append("%s: %s.%s calls NoteWhoosh; only lit fuel/spill/flash/gas hooks may" % (fname, name, mth))
    for fname, name, mth in burst_callers:
        if mth not in GAS_CALLERS and mth != "GasBurst":
            faults.append("%s: %s.%s calls GasBurst; only a gas ignition may" % (fname, name, mth))
    for fname, name, mth in directed_callers:
        if mth != "ThrowDirected":
            faults.append("%s: %s.%s calls ThrowDirected; only external callers may" % (fname, name, mth))
    if not explosion_patch:
        faults.append("no patch on DamageWorker.ExplosionDamageThing: the explosion hook is gone")
    if not queue_classes:
        faults.append("no throw is queued anywhere: the reader is blind")
    return faults


def main():
    srcs = read_sources()
    faults = judge(srcs)
    for f in faults:
        print("FAIL", f)
    # planted faults: each must go red
    patch = "RM_Patch_DamageWorker_ExplosionKnockback.cs"
    compat = "RM_KnockbackCompat.cs"
    whoosh = "RM_KnockbackWhooshGame.cs"
    mutants = {
        "hook moved to the generic injury step": (patch, '[HarmonyPatch(typeof(DamageWorker), "ExplosionDamageThing")]',
                                                  '[HarmonyPatch(typeof(DamageWorker_AddInjury), "Apply")]'),
        "a bullet impact patch that queues a throw": (patch, "namespace RimMandrake.ExplosiveKnockback\n{",
            "namespace RimMandrake.ExplosiveKnockback\n{\n    [HarmonyPatch(typeof(Bullet), \"Impact\")]\n    public static class RM_Patch_Bullet_Throw\n"
            "    {\n        public static void Postfix(Bullet __instance)\n        {\n            comp.Enqueue(new KnockbackRequest { });\n        }\n    }\n"),
        "a melee verb calling the gas burst": (patch, "namespace RimMandrake.ExplosiveKnockback\n{",
            "namespace RimMandrake.ExplosiveKnockback\n{\n    public static class RM_MeleeShove\n    {\n        public static void Hit(Map m)\n"
            "        {\n            RM_MapComponent_Knockback.GasBurst(m, IntVec3.Zero, null, \"melee\");\n        }\n    }\n"),
        "a melee verb feeding the air wave": (patch, "namespace RimMandrake.ExplosiveKnockback\n{",
            "namespace RimMandrake.ExplosiveKnockback\n{\n    public static class RM_MeleeGust\n    {\n        public static void Hit(Map m)\n"
            "        {\n            m.GetComponent<RM_MapComponent_Knockback>().Whoosh.Note(IntVec3.Zero, 9f, 0f, KbWhooshKind.Fuel);\n        }\n    }\n"),
        "a manual typeof(Bullet) patch feeding the air wave in RM_KnockbackCompat": (compat, "InitWhooshSources();",
            "InitWhooshSources();\n                var orig = AccessTools.Method(typeof(Bullet), \"Impact\");\n"
            "                new Harmony(\"x\").Patch(orig, postfix: new HarmonyMethod(typeof(RM_KnockbackCompat), nameof(SheetLightPostfix)));"),
        "an inline manual AccessTools.Method(typeof(DamageWorker_AddInjury), Apply) patch": (compat, "InitWhooshSources();",
            "InitWhooshSources();\n                new Harmony(\"x\").Patch(AccessTools.Method(typeof(DamageWorker_AddInjury), \"Apply\"), "
            "postfix: new HarmonyMethod(typeof(RM_KnockbackCompat), nameof(SheetLightPostfix)));"),
        "an unauthorized Whoosh.Note caller in RM_KnockbackCompat": (compat, "public static void SheetLightPostfix",
            "public static void BulletWhooshPostfix(Map map, IntVec3 c)\n        {\n"
            "            map?.GetComponent<RM_MapComponent_Knockback>()?.Whoosh.Note(c, 1f, 0f, KbWhooshKind.Liquid);\n        }\n\n"
            "        public static void SheetLightPostfix"),
        "an unauthorized NoteWhoosh caller in RM_KnockbackCompat": (compat, "public static void SheetLightPostfix",
            "public static void MeleeWhooshPostfix(Map map, IntVec3 c)\n        {\n"
            "            NoteWhoosh(map, c, 1f, KbWhooshKind.Liquid);\n        }\n\n"
            "        public static void SheetLightPostfix"),
        "air wave explosion source repointed to Thing.TakeDamage": (whoosh, "[HarmonyPatch(typeof(Explosion), nameof(Explosion.StartExplosion))]",
            '[HarmonyPatch(typeof(Thing), "TakeDamage")]'),
        "TakeDamage patch queuing a throw via local KnockbackRequest variable": (patch,
            "dinfo.SetAmount(before * RM_Patch_DamageWorker_ExplosionKnockback.spareFactor);",
            "dinfo.SetAmount(before * RM_Patch_DamageWorker_ExplosionKnockback.spareFactor);\n"
            "            var req = new KnockbackRequest { }; __instance.Map.GetComponent<RM_MapComponent_Knockback>().Enqueue(req);"),
        "a partial class bullet patch": (patch, "namespace RimMandrake.ExplosiveKnockback\n{",
            "namespace RimMandrake.ExplosiveKnockback\n{\n    [HarmonyPatch(typeof(Bullet), \"Impact\")]\n    public static partial class RM_Patch_Bullet_Partial\n"
            "    {\n        public static void Postfix(Bullet __instance) { }\n    }\n"),
    }
    missed = 0
    for label, (f, old, new) in mutants.items():
        if old not in srcs.get(f, ""):
            print("FAIL planted fault '%s' could not be planted (anchor gone)" % label)
            missed += 1
            continue
        m = dict(srcs)
        m[f] = m[f].replace(old, new, 1)
        if not judge(m):
            print("FAIL planted fault NOT CAUGHT:", label)
            missed += 1
    ok = not faults and not missed
    print("explosive knockback hook scope: %s (%d faults, %d/%d planted faults caught)"
          % ("PASS" if ok else "FAIL", len(faults), len(mutants) - missed, len(mutants)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
