#!/usr/bin/env python3
"""The judge of the fountain's moving-liquid previews: GPT through gpt_consult.py, a model that made none of them.
One question per preview, at true scale: does this read as a fountain of that liquid, yes or no, and why.
RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN.

    judge_previews.py run [GROUP...] [--round N]    groups: algorithms liquids gauge_wind frozen_lit
Verdicts: infrastructure/state/delegated/2026-11-30/flowworks_fountain_jet_<group>.json (a later round keeps the
earlier under earlier_rounds).
"""
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import previews as P  # noqa: E402

REPO = P.REPO
OUTDIR = REPO / "infrastructure/state/delegated/2026-11-30"
GROUPS = {
    "algorithms": ["A_water_full", "B_water_full", "C_water_full", "A_water_full_piecesonly", "B_water_full_piecesonly",
                   "C_water_full_piecesonly"],
    "liquids": ["A_mucus_full", "B_mucus_full", "C_mucus_full", "A_tar_full", "B_tar_full", "C_tar_full"],
    "gauge_wind": ["A_water_gauge", "B_water_gauge", "C_water_gauge", "B_water_wind_light", "B_water_wind_moderate",
                   "B_water_wind_strong"],
    "frozen_lit": ["A_water_frozen", "B_water_frozen", "C_water_frozen", "B_chemfuel_lit", "B_tar_lit"],
    # round 2: the three previews with a NO, reworked once, and the four whose pictures the rework changed
    "rework": ["A_tar_full", "B_tar_full", "C_water_gauge", "C_tar_full", "B_tar_lit", "A_water_gauge", "B_water_gauge"],
}
OWNER = ('"Yes, let\'s look for highly efficient algorithms in Python first. It must read as a fountain, not a blue '
         'droplet mass." ... "Thin liquids would work as expected. Thicker liquids (mucus) would clump and splatter '
         'disgustingly. Extremely thick liquids (tar) would simply ooze out with occasional vile sputters." ... "I love '
         'that the Jet height follows the water that was taken and is a dynamic measure of the pressure/flow in your '
         'pipes." ... "I also really like that the fountain shows the wind, the freeze temperature, and the colony water '
         'pressure." ... "We must also think about chemfuel fountains and what happens when they are ignited: continual '
         'fire. ... Same for tar, only slower and smokier."')

WHAT = {
    "full": "full flow, calm, warm",
    "piecesonly": "ALGORITHM 'pieces only': every parcel of liquid is a droplet quad from the spout to the landing",
    "gauge": "the flow as a gauge over a 12 s loop: off, climbing, full height, sagging and sputtering, backed up (a "
             "burble); the five stills are the middle of each phase, in that order (0.5, 2.5, 4.8, 7.5, 10.5 s)",
    "wind_light": "light wind blowing east (to the right)", "wind_moderate": "moderate wind blowing east",
    "wind_strong": "strong wind blowing east",
    "frozen": "below freezing: the jet is an ice picture, still (nothing flows)",
    "lit": "the liquid is burning: continual fire along the streams and over the basin, with smoke",
}

ASK = """You are a fresh art judge. You made none of these pictures. FlowWorks is a RimWorld mod (top-down 3/4 camera,
painted style). It will have a decorative fountain whose moving liquid is drawn live by a small program: a pure function
of time, flow, wind, temperature, liquid and design (no particles carried from frame to frame). Near each spout the
liquid is a continuous ribbon; it breaks into pieces near the top and on the way down (ALGORITHM 'ribbon + pieces'),
unless the preview names the other algorithm. Three stone designs: A a tiered bowl, B a spout pillar with two arcs, C a
cairn spring. The liquid's one thickness number drives the look: water thin, mucus (a green-yellow slime) thicker, tar
very thick.

The owner's words (verbatim): {owner}

His bar, the ONLY question for each preview: AT TRUE SCALE, does this read as a fountain of that liquid (in that
condition), YES or NO, and why. Not "a blue droplet mass". Judge flaws that break that reading (a stream that does not
read as liquid, a shape that reads as something else, the liquid's character wrong for its thickness, a condition that
cannot be seen). Polish you would merely like is not a NO: put it in notes.

Each preview is an animation; you see four (the gauge: five) moments of it as one still image: TOP ROW the moments at the game's true
scale (64 px a cell, the closest zoom), each beside a vanilla human for scale; MIDDLE ROW the same true-scale pixels
blown up 2x (nearest), so you can see them; BOTTOM ROW the same moments at 4x for a close look. Motion itself
cannot be seen in stills: judge what the moments show, and say so if a NO would need the motion.

REFERENCE image 1 shows the three designs as painted (top: with water as the owner accepted them; bottom: dry).

The previews, in image order after the reference:
{items}

Answer with ONE JSON object and nothing else:
{{"verdicts": [{{"preview": "<name>", "reads_as_fountain": "YES|NO", "why": "<what you saw, at true scale>",
"rework": "<if NO: one line, what would make it read; else empty>", "notes": "<polish, short>"}}],
"best_algorithm": "<only for the algorithms group: ribbon or pieces, and why; else empty>"}}"""


def describe(name):
    parts = name.split("_")
    d, lq = parts[0], parts[1]
    rest = "_".join(parts[2:])
    key = rest.replace("full_", "") if rest.startswith("full_") else rest
    return f"design {d}, liquid {lq}: " + WHAT.get(key, WHAT.get(rest, rest))


def run(group, rnd):
    names = GROUPS[group]
    ref = P.OUT / "work" / "designs.png"
    imgs = [ref] + [P.OUT / "judge" / f"{n}_stills.png" for n in names]
    items = "\n".join(f"{i + 2}. preview {n}: {describe(n)}" for i, n in enumerate(names))
    q = ASK.format(owner=OWNER, items=items)
    raw = P.OUT / "work" / f"judge_raw_{group}_r{rnd}.txt"
    cmd = [sys.executable, str(REPO / "src/RimMandrake/Utils/gpt_consult.py"), q, "--out", str(raw), "--timeout", "1800"]
    for p in imgs:
        cmd += ["-i", str(p)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not raw.exists():
        return group, None, f"gpt_consult rc={r.returncode}: {r.stderr[-400:]}"
    m = re.search(r"\{.*\}", raw.read_text(), re.S)
    try:
        v = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        v = None
    if not v or "verdicts" not in v:
        return group, None, f"no JSON verdict in {raw}"
    sha = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    rec = {"judge_model": "GPT via gpt_consult.py (codex exec)", "item": "RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN",
           "round": rnd, "made_at": sha, "question": "at true scale, does this read as a fountain of that liquid, yes or no, and why",
           "given": [str(p) for p in imgs], **v}
    OUTDIR.mkdir(parents=True, exist_ok=True)
    out = OUTDIR / f"flowworks_fountain_jet_{group}.json"
    if out.exists():
        old = json.loads(out.read_text())
        rec["earlier_rounds"] = old.get("earlier_rounds", []) + [{k: old[k] for k in ("round", "made_at", "verdicts",
                                                                                         "best_algorithm") if k in old}]
    out.write_text(json.dumps(rec, indent=1) + "\n")
    return group, rec, ""


if __name__ == "__main__":
    args = sys.argv[1:]
    rnd = 1
    if "--round" in args:
        i = args.index("--round"); rnd = int(args[i + 1]); del args[i:i + 2]
    if args[:1] != ["run"]:
        print(__doc__); sys.exit(2)
    groups = args[1:] or list(GROUPS)
    with ThreadPoolExecutor(len(groups)) as ex:
        res = list(ex.map(lambda g: run(g, rnd), groups))
    bad = 0
    for g, rec, err in res:
        if rec is None:
            bad += 1
            print(f"{g}: COULD NOT LOOK: {err}")
            continue
        for x in rec["verdicts"]:
            print(f"{g} | {x.get('preview')}: {x.get('reads_as_fountain')} | {x.get('why', '')[:220]}"
                  + (f" | REWORK: {x.get('rework')}" if x.get("reads_as_fountain") == "NO" else ""))
        if rec.get("best_algorithm"):
            print(f"{g} | best algorithm: {rec['best_algorithm']}")
    sys.exit(1 if bad else 0)
