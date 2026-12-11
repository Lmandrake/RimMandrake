#!/usr/bin/env python3
"""sc_burn_line_walks' visual clause: "a judge shown [the hourly captures] and the whole-map day-end captures confirms a
natural grass fire that moves, not a flood over the whole map and not a fire that stands still". A fresh GPT judge
(gpt_consult --lockdown, no tools) gets the captures of one run in time order and the question; nothing of the driver's
reading. -> evidence/judges/<name>.txt + .key.json.
python3 judge_burnline.py <name> <screenshots dir> <capture file>...   (hourly captures first, then the day ends)"""
import json, os, shutil, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); VD = os.path.dirname(H); J = os.path.join(VD, "evidence", "judges")
ROOT = os.path.normpath(os.path.join(VD, *[".."] * 6))
TMP = os.path.join(ROOT, "Transient", "pyre_v1", "judge_imgs")
Q = ("These captures come from one RimWorld map, in time order: first close views of a grass fire, one per game hour, "
     "then whole-map views at the end of each of the following game days. Judge only what you see. Does it show a natural "
     "grass fire that moves across the ground and leaves a burned trail behind it, rather than (a) a flood that covers the "
     "whole map, or (b) a fire that stands in one place? Reply exactly: VERDICT: YES or NO / FLOOD: YES or NO / "
     "STANDS STILL: YES or NO / CONFIDENCE: high|medium|low, then WHY: one or two sentences.")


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
