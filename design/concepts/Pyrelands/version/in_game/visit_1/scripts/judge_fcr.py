#!/usr/bin/env python3
"""sc_fire_catches_and_runs' visual clause (rebuilt 0.3.0 check): "a judge shown the captures confirms a grass fire that
has become a downwind front". Ported from judge_burnline.py; only the question differs. A fresh GPT judge
(gpt_consult --lockdown, no tools) gets the captures of one run in time order and the question; nothing of the driver's
reading. -> evidence/judges/<name>.txt + .key.json.
python3 judge_fcr.py <name> <captures dir> <capture file>...   (in hour order)"""
import json, os, shutil, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); VD = os.path.dirname(H); J = os.path.join(VD, "evidence", "judges")
ROOT = os.path.normpath(os.path.join(VD, *[".."] * 6))
TMP = os.path.join(ROOT, "Transient", "pyre_v1", "judge_imgs")
Q = ("These captures come from one RimWorld map, in time order, each labelled by its file order only: the first one game "
     "hour after a single spark was lit in standing grass, then every two game hours; the last is taken when the fire's "
     "leading edge reaches the far side of the map. Judge only what you see. Does it show that the spark took hold and became a fire front that runs "
     "mostly one way across the grass (as a wind-driven grass fire does), with a burned trail behind it, rather than (a) a "
     "spark that guttered out, or (b) a fire that only spreads evenly in a ring around where it started? Reply exactly: "
     "VERDICT: YES or NO / TOOK HOLD: YES or NO / RUNS ONE WAY: YES or NO / BURNED TRAIL: YES or NO / "
     "CONFIDENCE: high|medium|low, then WHY: one or two sentences.")


def main(name, src, files):
    os.makedirs(J, exist_ok=True); os.makedirs(TMP, exist_ok=True)
    args, key = [], {}
    for i, f in enumerate(files):
        dst = os.path.join(TMP, "%s_%02d.png" % (name, i + 1))
        shutil.copyfile(os.path.join(src, f), dst)
        args += ["-i", dst]; key[i + 1] = f
    out = os.path.join(J, name + ".txt")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "src/RimMandrake/Utils/gpt_consult.py"), "--lockdown", "--out", out]
                       + args + ["Images 1 to %d in order. " % len(files) + Q], cwd=ROOT, capture_output=True, text=True,
                       timeout=900)
    json.dump({"key": key, "rc": r.returncode, "question": Q}, open(os.path.join(J, name + ".key.json"), "w"), indent=1)
    txt = open(out).read() if os.path.exists(out) else "(no answer) " + r.stderr[-300:]
    print("==", name, "rc", r.returncode, "|", " ".join(l.strip() for l in txt.splitlines() if l.strip())[:600])


main(sys.argv[1], sys.argv[2], sys.argv[3:])
