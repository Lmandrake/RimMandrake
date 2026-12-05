#!/usr/bin/env python3
"""Experiment C (adversary.md): replay the kept readings of each dn_turn_north run of 2026-12-04 made on a build WITH
the smoke fault (before 7621b0cb, 8:50 PM PST) through the scenes' real decide() as it stands now. Could a row see
the fault that his early look named at 5:42 AM PST?

  python3 exp_c_replay_smoke.py <repo root> <scene_runs folder>
Reads files only. No game."""
import collections
import importlib
import json
import os
import sys

ROOT, RUNS = os.path.abspath(sys.argv[1]), sys.argv[2]
for p in ("src/RimMandrake/Utils", "src/RimMandrake/Ignition", "src/RimMandrake/Ignition/scenes"):
    sys.path.insert(0, os.path.join(ROOT, p))


def val(r):
    return r.get("v") if isinstance(r, dict) and "v" in r else r


def main():
    mods = {n: importlib.import_module("sc_" + n) for n in ("plumes", "whole_fire", "ash")}
    for d in sorted(os.listdir(RUNS)):
        if "dn_turn_north" not in d or not "20261204T07" <= d[:11] <= "20261204T18":
            continue
        try:
            with open(os.path.join(RUNS, d, "readings.json"), encoding="utf-8") as f:
                rd = json.load(f)
        except (OSError, ValueError) as e:
            print("%s COULD NOT LOOK: %s" % (d[9:15], type(e).__name__))
            continue
        line = [d[9:15]]
        for n, m in mods.items():
            mem = (rd.get("members") or {}).get("sc_" + n)
            if not mem:
                line.append("%s: not in this run" % n)
                continue
            rows = m.decide(mem["readings"])
            line.append("%s %s" % (n, dict(collections.Counter(x["verdict"] for x in rows))))
            if n == "whole_fire":
                new = [x["verdict"] for x in rows if x["id"].endswith("plume_carries_P2")]
                line.append("plume_carries_P2 %s; north probes %s; east probes %s" % (
                    new[0] if new else "no such row", val(mem["readings"].get("P2.probeN")),
                    val(mem["readings"].get("P2.probeE"))))
        print(" | ".join(line))
    return 0


if __name__ == "__main__":
    sys.exit(main())
