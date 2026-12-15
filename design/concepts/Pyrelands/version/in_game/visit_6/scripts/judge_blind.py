#!/usr/bin/env python3
"""Blind GPT judges for Pyrelands 0.3.0 visit 6 visual clauses: reads screenshot WSL paths directly from a run's
result JSON, copies each to a neutral lettered name in a seeded shuffle (key saved beside answer, never shown),
and runs one gpt_consult --lockdown call -> evidence/judges/<name>.txt + .key.json.
Usage: python3 judge_blind.py <kind> <name> <result_json>"""
import json, os, random, shutil, subprocess, sys

H = os.path.dirname(os.path.abspath(__file__))
VD = os.path.dirname(H)
J = os.path.join(VD, "evidence", "judges")
ROOT = os.path.normpath(os.path.join(VD, *[".."] * 6))
TMP = os.path.join(ROOT, "Transient", "pyre_v6", "judge_imgs")
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "rimflow"))
import refusal_grounds as RG  # noqa: E402  a NO stands on the bar's words or a fault a player minds

FORM = " Judge only what you see. Reply exactly in the form asked, then WHY: one or two sentences." + RG.TEXT_FORM

QUESTIONS = {
    "dome": (
        "Two captures of the same small animal in a RimWorld map. In one it has dug itself into the ground and shows only a low dome-shaped mound; in the other it stands normally. Which image shows the animal dug in as a dome? Reply: DOMED: A or B / CONFIDENCE: high|medium|low.",
        lambda shots: {
            "domed": _find(shots, "ashwallow_domed_"),
            "standing": _find(shots, "ashwallow_standing_"),
        },
    ),
    "regrow": (
        "One capture of a patch of a RimWorld map some days after a grass fire burned it. Has grass grown back over most of the patch, rather than the ground staying bare and burned? Grass counts whatever its tint: green, pale or dusted with ash. Reply: VERDICT: YES or NO / CONFIDENCE: high|medium|low.",
        lambda shots: {"only": _find(shots, "embergrass_regrows_")},
    ),
    "cinder": (
        "Four captures of the same part of a RimWorld map, each under a different weather (the order is random). Can each capture be told apart from the other three by what it shows? Reply: DISTINCT: YES or NO / ALIKE: the letters of any two that look the same, or none / NOTES: one line per image naming what you see / CONFIDENCE: high|medium|low.",
        lambda shots: {
            "ashfall": _find(shots, "sky_RM_FE_Weather_AshFall_"),
            "cinderfall": _find(shots, "sky_RM_FE_Weather_Cinderfall_"),
            "blackrain": _find(shots, "sky_RM_FE_BlackRain_"),
            "rain": _find(shots, "sky_Rain_"),
        },
    ),
    "gsua_light": (
        "Two captures of RimWorld ground after an ash fall. In one, grass still stands visible under the ash; in the other the ground holds no grass, only bare ash. Which image holds grass? Reply: GRASS: A or B / CONFIDENCE: high|medium|low.",
        lambda shots: {
            "G": _find(shots, "gsua_light_G_"),
            "B": _find(shots, "gsua_light_B_"),
        },
    ),
    "gsua_deep": (
        "Two captures of RimWorld ground after a heavy ash fall. In one, grass still stands visible under the ash; in the other the ground holds no grass, only bare ash. Which image holds grass? Reply: GRASS: A or B / CONFIDENCE: high|medium|low.",
        lambda shots: {
            "G": _find(shots, "gsua_deep_G_"),
            "B": _find(shots, "gsua_deep_B_"),
        },
    ),
    "rgd": (
        "Three captures of the same patch of grass in a RimWorld map under a roof, taken at different times (the order is random). One shows fresh living grass, one grass that is wilting, one dead grass. Name each. Reply: FRESH: A, B or C / WILTING: A, B or C / DEAD: A, B or C / CONFIDENCE: high|medium|low.",
        lambda shots: {
            "fresh": _find(shots, "rgd_roofed_"),
            "wilting": _find(shots, "rgd_wilting_"),
            "dead": _find(shots, "rgd_wither_end_"),
        },
    ),
    "swc": (
        "One capture of part of a RimWorld map under some weather. Which weather does it show? Reply: WEATHER: CHOKING SMOKE, ASH FALL, RAIN or CLEAR / CONFIDENCE: high|medium|low.",
        lambda shots: {"only": _find(shots, "swc_smoke_full_")},
    ),
}


def _find(shots, prefix):
    hits = [p for p in shots if os.path.basename(p).startswith(prefix)]
    if not hits:
        raise SystemExit("missing screenshot with prefix %r in %r" % (prefix, [os.path.basename(p) for p in shots]))
    return hits[-1]


def collect_shots(json_path):
    d = json.load(open(json_path, encoding="utf-8"))
    out = []
    for c in d.get("components", []):
        for s in c.get("screenshots") or c.get("captures") or []:
            p = s.get("wsl") or s.get("path") if isinstance(s, dict) else str(s)
            if p:
                out.append(p)
    return out


def main():
    if len(sys.argv) != 4 or sys.argv[1] not in QUESTIONS:
        sys.exit("usage: judge_blind.py <%s> <name> <result_json>" % "|".join(sorted(QUESTIONS)))
    kind, name, json_path = sys.argv[1:4]
    q, picker = QUESTIONS[kind]
    shots = collect_shots(json_path)
    imgs = picker(shots)
    os.makedirs(J, exist_ok=True)
    os.makedirs(TMP, exist_ok=True)
    keys = sorted(imgs)
    random.Random(name).shuffle(keys)
    args, key = [], {}
    for i, k in enumerate(keys):
        letter = "ABCD"[i]
        dst = os.path.join(TMP, "%s_%s.png" % (name, letter))
        shutil.copyfile(imgs[k], dst)
        args += ["-i", dst]
        key[letter] = k
    out = os.path.join(J, name + ".txt")
    prompt = ("Images in order: %s. " % ", ".join("ABCD"[:len(keys)])) + q + FORM
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "src/RimMandrake/Utils/gpt_consult.py"), "--lockdown", "--out", out]
        + args + [prompt],
        cwd=ROOT, capture_output=True, text=True, timeout=900,
    )
    json.dump({"kind": kind, "key": key, "files": {k: os.path.basename(v) for k, v in imgs.items()}, "rc": r.returncode},
              open(os.path.join(J, name + ".key.json"), "w"), indent=1)
    txt = open(out).read() if os.path.exists(out) else "(no answer) " + r.stderr[-300:]
    summary = " ".join(l.strip() for l in txt.splitlines()
                       if l.strip().startswith(("DOMED", "GRASS", "VERDICT", "DISTINCT", "ALIKE", "CONFIDENCE", "FRESH", "WILTING", "DEAD", "WEATHER")))
    print("==", name, key, "rc=%d" % r.returncode, "|", summary[:300])
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
