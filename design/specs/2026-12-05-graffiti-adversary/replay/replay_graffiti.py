#!/usr/bin/env python3
"""Replay Graffiti's planned re-key (read_keys_plan.md) through the real rerun_relation.py.

For each planted fix (a one-line code change in one member, the DLL's .srchash line updated as a rebuild in the same
commit would), commit it in a throwaway clone and ask the real Relation which of the 31 live checks it touches.
Two row forms: A = Ignition's form (file validation.py, entry = check, scenario, reads names scenes/<scenario>.py);
B = the scene module as the check's file (file scenes/<scenario>.py, entry = check).
Usage: replay_graffiti.py <repo with rimflow> <throwaway clone>
"""
import hashlib
import json
import os
import re
import subprocess
import sys

REPO, CLONE = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(REPO, "src/RimMandrake/rimflow"))
import rerun_relation as RR  # noqa: E402

MOD = "src/RimMandrake/Graffiti"
PLAN = os.path.join(REPO, "design/concepts/Graffiti/version/read_keys_plan.md")


def git(*a, cwd=CLONE):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def plan_rows():
    rows = {}
    for ln in open(PLAN, encoding="utf-8"):
        if not ln.startswith("| dn_"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        scen, _mod, chk, cs, defs = cells[:5]
        chk = chk.strip("`")
        parts = [p.strip("`") for p in cs.split("<br>")]
        defs = [d.strip().strip("`") for d in defs.split(",") if d.strip()]
        rows[chk] = {"scenario": scen, "parts": parts, "defs": defs}
    return rows


VARIANT = os.environ.get("VARIANT", "reads_types")


def strip_type(p):
    f, _, names = p.partition("::")
    n = names.split(",")
    return p if len(n) < 2 else f + "::" + ",".join(n[1:])


def tests(form):
    out = {}
    for chk, r in plan_rows().items():
        scen_file = "%s/scenes/%s.py" % (MOD, r["scenario"])
        parts = [strip_type(p) for p in r["parts"]] if "notypes" in VARIANT else r["parts"]
        cs = ["%s/%s" % (MOD, p) for p in parts]
        dd = ["%s/%s" % (MOD, d) for d in r["defs"]]
        reads = (cs + dd) if VARIANT.startswith("reads") else dd
        if form == "A":
            spec = {"kind": "live_minimal", "file": MOD + "/validation.py", "entry": chk, "scenario": r["scenario"],
                    "reads": [MOD + "/validation.py", scen_file] + reads}
        else:
            spec = {"kind": "live_minimal", "file": scen_file, "entry": chk, "scenario": r["scenario"],
                    "reads": [MOD + "/validation.py", scen_file] + reads}
        if VARIANT.startswith("ex"):
            spec["exercises"] = cs
        out[chk] = spec
    return out


def srchash_update(paths):
    sh = "%s/Assemblies/RimMandrakeGraffiti.dll.srchash" % MOD
    p = os.path.join(CLONE, sh)
    lines = open(p, encoding="utf-8").read().splitlines()
    for f in paths:
        rel = os.path.relpath(f, MOD + "/Source").replace("\\", "/")
        h = hashlib.sha256(open(os.path.join(CLONE, f), "rb").read()).hexdigest()
        lines = [("%s %s" % (h, rel)) if (" " in l and not l.startswith("#") and l.split(" ", 1)[1] == rel) else l
                 for l in lines]
    open(p, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    return sh


def plant(base, name, path, anchor_re, insert, rebuild=True):
    """-> sha of a commit on base that inserts `insert` on the line after the first line matching anchor_re."""
    git("checkout", "-q", "--detach", base)
    p = os.path.join(CLONE, path)
    lines = open(p, encoding="utf-8").read().split("\n")
    i = next(i for i, l in enumerate(lines) if re.search(anchor_re, l))
    # step to the method's opening brace
    j = i
    while "{" not in lines[j]:
        j += 1
    lines.insert(j + 1, insert)
    open(p, "w", encoding="utf-8", newline="").write("\n".join(lines))
    files = [path]
    if rebuild:
        files.append(srchash_update([path]))
    git("commit", "-q", "-m", "plant " + name, "--", *files)
    return git("rev-parse", "HEAD")


PLANTS = [
    # (name, file, anchor, inserted line) : the bundle's own named fixes (bundle_0_1_0.md steps 3 to 5) and past faults
    ("sigil_mats_main_thread (step 5)", MOD + "/Source/Filth_Mark.cs", r"void RebuildSigilMats\(", "            if (sigilMatsBuilt && false) return;"),
    ("answer_giver_allowed_area (step 5)", MOD + "/Source/JobDrivers_AnswerMark.cs", r"override Job TryGiveJob\(", "            if (pawn == null) return null;"),
    ("scoffs_at_enemy_line (step 5)", MOD + "/Source/Kernel/RM_GraffitiKernel.cs", r"static RM_Reaction ReactionOf\(", "            int __probe = 0;"),
    ("message_counter_reset (step 3)", MOD + "/Source/GraffitiSocial.cs", r"internal static void Notify_WentOver\(", "            int __probe = 0;"),
    ("ideo_guard_exposedata (step 4 live fix)", MOD + "/Source/Filth_Mark.cs", r"public override void ExposeData\(", "            int __probe = 0;"),
    ("sooner_return_flip (step 3)", MOD + "/Source/RaiderPressure.cs", r"private void FireReturn\(", "            int __probe = 0;"),
    ("pressure_points_kernel", MOD + "/Source/Kernel/RM_GraffitiKernel.cs", r"static float PressurePoints\(", "            int __probe = 0;"),
    ("breach_near_pick", MOD + "/Source/BreachBiasHook.cs", r"static Building FindEligibleBuildingNear\(", "            int __probe = 0;"),
    ("mark_beauty_kernel (past fault 730f011e)", MOD + "/Source/Kernel/RM_GraffitiKernel.cs", r"static float MarkBeauty\(", "            int __probe = 0;"),
    ("weather_fade_kernel", MOD + "/Source/Kernel/RM_GraffitiKernel.cs", r"static float WeatherFade\(", "            int __probe = 0;"),
]


def main():
    base = git("rev-parse", "HEAD")
    out = {"base": base, "plants": []}
    for name, path, anc, ins in PLANTS:
        for rebuild in (True,):
            sha = plant(base, name, path, anc, ins, rebuild)
            rec = {"plant": name, "file": path, "rebuild_in_same_commit": rebuild, "sha": sha}
            for form in ("A", "B"):
                T = tests(form)
                rel = RR.Relation(CLONE, "Graffiti", T, new=sha, old_tests={base: T})
                got = {t: rel.touches(t, base) for t in T}
                touched = sorted(t for t, v in got.items() if v[0] == "touched")
                unread = sorted(t for t, v in got.items() if v[0] == "unreadable")
                scen = sorted({T[t]["scenario"] for t in touched + unread})
                rec[form] = {"touched": len(touched), "unreadable": len(unread), "of": len(T),
                             "scenarios": scen, "touched_ids": touched, "unreadable_ids": unread,
                             "why_sample": {t: got[t][1][:200] for t in (touched + unread)[:3]}}
            out["plants"].append(rec)
            print("%-42s rebuild=%-5s A: %2d+%2du/%d scen %d | B: %2d+%2du scen %d" % (
                name, rebuild, rec["A"]["touched"], rec["A"]["unreadable"], rec["A"]["of"], len(rec["A"]["scenarios"]),
                rec["B"]["touched"], rec["B"]["unreadable"], len(rec["B"]["scenarios"])), flush=True)
    git("checkout", "-q", "--detach", base)
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "replay_out_%s.json" % VARIANT), "w"), indent=1)


if __name__ == "__main__":
    main()
