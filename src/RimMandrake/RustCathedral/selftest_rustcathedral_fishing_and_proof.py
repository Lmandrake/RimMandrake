"""selftest_rustcathedral_fishing_and_proof.py -- regression checks for RM_CathedralFishing session-cache reset across
game loads and RM_RustCathedralHumProof irritation restoration on Cathedral maps. L0 (static + planted breaks).

1. RM_CathedralFishing keeps three static session-local collections (chargedFishingJobs, catchesTowardGoodwill,
   goodwillWindowAnchorTick). Across a save load or new game in the same RimWorld session, map.uniqueID and job.loadID
   restart while the static collections survive: without clearing them when Current.Game changes (and guarding
   nowTick < anchor), an earlier save or new game inherits stale counts/anchors and colliding job IDs.
2. RM_RustCathedralHumProof.ProofLadder and ProofWatched skip ProofReset() on an actual RM_RustCathedral map; without
   capturing and restoring comp.ProofIrritation via comp.ProofBandAt(...) in finally, they leave the live Cathedral map
   at the mutated proof irritation.

The check runs on the shipped source, then on in-memory copies with each break planted; every break must redden it."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FISHING_SRC = os.path.join(HERE, "Source", "Hum", "RM_CathedralFishing.cs")
PROOF_SRC = os.path.join(HERE, "Source", "Hum", "RM_RustCathedralHumProof.cs")
FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def _body(text, signature):
    """Brace-balanced body of the first method whose header contains `signature`, // comments stripped; None if absent."""
    i = text.find(signature)
    if i < 0:
        return None
    j = text.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return "\n".join(line.split("//", 1)[0] for line in text[j + 1:k].splitlines())
    return None


def _finally_body(method_body):
    if method_body is None:
        return None
    return _body(method_body, "finally")


def fishing_problems(text):
    out = []
    if not re.search(r"System\.WeakReference<\s*Game\s*>", text):
        out.append("RM_CathedralFishing does not track the active Game with System.WeakReference<Game>")
    reset = _body(text, "void ResetIfGameChanged(")
    if reset is None:
        out.append("RM_CathedralFishing lacks ResetIfGameChanged()")
    else:
        if "Current.Game" not in reset:
            out.append("ResetIfGameChanged does not inspect Current.Game")
        for col in ("chargedFishingJobs", "catchesTowardGoodwill", "goodwillWindowAnchorTick"):
            if col + ".Clear()" not in reset:
                out.append("ResetIfGameChanged does not clear " + col)

    scan = _body(text, "void ScanForFishing(")
    if scan is None:
        out.append("ScanForFishing not found")
    else:
        r_pos = scan.find("ResetIfGameChanged()")
        u_pos = scan.find("chargedFishingJobs")
        if r_pos < 0 or (u_pos >= 0 and r_pos > u_pos):
            out.append("ScanForFishing does not call ResetIfGameChanged() before reading chargedFishingJobs")

    catch = _body(text, "void NoteCatch(")
    if catch is None:
        out.append("NoteCatch not found")
    else:
        r_pos = catch.find("ResetIfGameChanged()")
        u_pos = catch.find("goodwillWindowAnchorTick")
        if r_pos < 0 or (u_pos >= 0 and r_pos > u_pos):
            out.append("NoteCatch does not call ResetIfGameChanged() before reading goodwillWindowAnchorTick")
        if not re.search(r"nowTick\s*<\s*anchor", catch):
            out.append("NoteCatch window reset does not guard against nowTick < anchor")
        if not re.search(r"nowTick\s*-\s*anchor\s*>=\s*GenDate\.TicksPerDay", catch):
            out.append("NoteCatch window reset lost nowTick - anchor >= GenDate.TicksPerDay")
    return out


def proof_problems(text):
    out = []
    for sig, label in (("string ProofLadder(", "ProofLadder"), ("string ProofWatched(", "ProofWatched")):
        body = _body(text, sig)
        if body is None:
            out.append(label + " not found")
            continue
        m = re.search(r"float\s+(\w+)\s*=\s*comp\.ProofIrritation\s*;", body)
        if not m:
            out.append(label + " does not capture comp.ProofIrritation before mutating irritation")
            continue
        var = m.group(1)
        try_pos = body.find("try")
        if try_pos >= 0 and m.start() > try_pos:
            out.append(label + " captures ProofIrritation inside try instead of before it")
        fin = _finally_body(body)
        if fin is None:
            out.append(label + " has no finally block")
            continue
        restore_pat = re.compile(r"comp\.ProofBandAt\(\s*" + re.escape(var) + r"\s*\)")
        rm = restore_pat.search(fin)
        if not rm:
            out.append(label + " finally does not restore irritation with comp.ProofBandAt(" + var + ")")
            continue
        if not re.search(r"else\s+comp\.ProofBandAt\(\s*" + re.escape(var) + r"\s*\)", fin):
            out.append(label + " finally does not pair ProofReset() with else comp.ProofBandAt(" + var + ")")
        hum_pos = fin.find("RustCathedralHumSettings.humMechanicEnabled =")
        if hum_pos >= 0 and rm.start() > hum_pos:
            out.append(label + " restores humMechanicEnabled before comp.ProofBandAt(" + var + ")")
    return out


def main():
    with open(FISHING_SRC, encoding="utf-8") as fh:
        fishing_text = fh.read()
    with open(PROOF_SRC, encoding="utf-8") as fh:
        proof_text = fh.read()

    f_ship = fishing_problems(fishing_text)
    check("shipped RM_CathedralFishing resets session caches on game change and backward ticks", not f_ship, "; ".join(f_ship))
    p_ship = proof_problems(proof_text)
    check("shipped RM_RustCathedralHumProof restores irritation on Cathedral maps", not p_ship, "; ".join(p_ship))

    fishing_breaks = [
        ("ScanForFishing drops ResetIfGameChanged",
         "\t\t\tResetIfGameChanged();\n\n\t\t\tIReadOnlyList<Pawn>",
         "\t\t\t// ResetIfGameChanged();\n\n\t\t\tIReadOnlyList<Pawn>"),
        ("NoteCatch drops ResetIfGameChanged",
         "\t\t\tResetIfGameChanged();\n\n\t\t\t// Vanilla's Notify_Fished",
         "\t\t\t// ResetIfGameChanged();\n\n\t\t\t// Vanilla's Notify_Fished"),
        ("ResetIfGameChanged drops chargedFishingJobs.Clear",
         "\t\t\tchargedFishingJobs.Clear();",
         "\t\t\t// chargedFishingJobs.Clear();"),
        ("ResetIfGameChanged drops catchesTowardGoodwill.Clear",
         "\t\t\tcatchesTowardGoodwill.Clear();",
         "\t\t\t// catchesTowardGoodwill.Clear();"),
        ("ResetIfGameChanged drops goodwillWindowAnchorTick.Clear",
         "\t\t\tgoodwillWindowAnchorTick.Clear();",
         "\t\t\t// goodwillWindowAnchorTick.Clear();"),
        ("NoteCatch drops nowTick < anchor guard",
         "|| nowTick < anchor || nowTick - anchor >= GenDate.TicksPerDay",
         "|| nowTick - anchor >= GenDate.TicksPerDay"),
    ]
    for name, old, new in fishing_breaks:
        check("planted break applies: " + name, old in fishing_text, "anchor text not found")
        if old in fishing_text:
            check("break caught: " + name, bool(fishing_problems(fishing_text.replace(old, new, 1))), "check stayed clean")

    proof_breaks = [
        ("ProofLadder drops Cathedral irritation restore",
         "if (map.Biome?.defName != def.targetBiome) comp.ProofReset();\n                else comp.ProofBandAt(beforeIrr);\n                RustCathedralHumSettings.humMechanicEnabled = was;",
         "if (map.Biome?.defName != def.targetBiome) comp.ProofReset();\n                RustCathedralHumSettings.humMechanicEnabled = was;"),
        ("ProofWatched drops Cathedral irritation restore",
         "if (map.Biome?.defName != def.targetBiome) comp.ProofReset();\n                else comp.ProofBandAt(beforeIrr);\n                RustCathedralHumSettings.humMechanicEnabled = wasHum;",
         "if (map.Biome?.defName != def.targetBiome) comp.ProofReset();\n                RustCathedralHumSettings.humMechanicEnabled = wasHum;"),
        ("ProofLadder restores humMechanicEnabled before ProofBandAt",
         "if (map.Biome?.defName != def.targetBiome) comp.ProofReset();\n                else comp.ProofBandAt(beforeIrr);\n                RustCathedralHumSettings.humMechanicEnabled = was;",
         "RustCathedralHumSettings.humMechanicEnabled = was;\n                if (map.Biome?.defName != def.targetBiome) comp.ProofReset();\n                else comp.ProofBandAt(beforeIrr);"),
    ]
    for name, old, new in proof_breaks:
        check("planted break applies: " + name, old in proof_text, "anchor text not found")
        if old in proof_text:
            check("break caught: " + name, bool(proof_problems(proof_text.replace(old, new, 1))), "check stayed clean")

    print("RESULT", "FAIL %d" % len(FAILS) if FAILS else "PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
