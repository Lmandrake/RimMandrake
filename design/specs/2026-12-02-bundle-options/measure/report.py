"""The figures of evaluation.md from the files that runs.py and sess.py wrote, in the current folder.

Inputs: runs.json (Archmagi, runs.py), runs_steve.json (SteveDesktop, runs.py run there), sess_A.json and sess_S.json
(sess.py on each machine). Writes all.json (both machines' runs) for bundles.py and arrivals.py.
Each printed figure is MEASURED from those records, except the lines marked MODEL (the carry model of evaluation.md)."""
import datetime
import json
import os
import statistics as st

iso = lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
q = lambda a, p: sorted(a)[min(len(a) - 1, int(p * len(a)))]

a = json.load(open("runs.json"))
s = json.load(open("runs_steve.json")) if os.path.exists("runs_steve.json") else {"rows": []}
for r in a["rows"]:
    r["host"] = "Archmagi"
for r in s["rows"]:
    r["host"] = "SteveDesktop"
R = a["rows"] + s["rows"]
B = a["bundles"]                     # the Conductor log on Archmagi holds the ENDED lines of both machines
json.dump(dict(rows=R, bundles=B), open("all.json", "w"))
S = json.load(open("sess_A.json"))
if os.path.exists("sess_S.json"):
    S.update(json.load(open("sess_S.json")))
print("run records: %d (Archmagi %d, SteveDesktop %d); transcripts read: %d" % (len(R), len(a["rows"]), len(s["rows"]), len(S)))

# The kind of each art run, read by hand from its bundle state file (infrastructure/bundles/WB-art-*.md).
KIND = {"SWBestiary-20261202-204542": "mixed, with redraws", "Stillsand-20261202-204652": "mixed, with redraws",
        "WeepingStones-20261202-213455": "redraw try + 1 install", "TerminalBiomes-20261202-213646": "redraw try",
        "UtinniPatches-20261202-220458": "mechanical, judged (12 pictures)", "FeverWood-20261202-220544": "mechanical",
        "LeaningScrub-20261202-223603": "redraw", "Contagion-20261202-223703": "no work",
        "Cuisine-20261202-223806": "redraw", "WeepingStones-20261202-223832": "install",
        "FeverWood-20261202-223946": "install", "SleepingIce-20261202-225505": "redraw",
        "FeverWood-20261202-231108": "redraw (enlarge)", "Graffiti-20261202-232427": "no work",
        "TheRot-20261203-003804": "split cuts + judge", "TileFeatures-20261203-003913": "redraw",
        "TerminalBiomes-20261203-005048": "install", "WeepingStones-20261203-014200": "redraw",
        "TheRot-20261203-022607": "install",
        "SWBestiary-20261203-024402": "install, 3 tickets"}
art = sorted([r for r in R if (r["bundle"] or "").startswith("WB-art") and r["tokens"] and r["unit"] in S],
             key=lambda r: r["at"])
print("\nART RUNS (finished): kind | weighted M | minutes | msgs | ctx at first touch | peak ctx | growth after touch "
      "| msgs after touch | pictures read")
for r in art:
    x = S[r["unit"]]
    tc = x.get("touch_ctx") or x["start_ctx"]
    print("%-14s %-34s %5.2f %4.0f %4d %7s %7d %7d %4d %3d" % (
        r["bundle"][11:25], KIND.get(r["bundle"][11:], "?"), r["tokens"] / 1e6, (r["ended"] - r["at"]) / 60,
        x["msgs"], x.get("touch_ctx"), x["peak_ctx"], x["peak_ctx"] - tc, x["msgs"] - (x.get("touch_msg") or 0),
        x["images"]))
print("art runs %d, total %.2fM, median %.2fM" % (len(art), sum(r["tokens"] for r in art) / 1e6,
                                                   st.median(r["tokens"] for r in art) / 1e6))
tw = [S[r["unit"]]["touch_w"] for r in art if S[r["unit"]].get("touch_w")]
tm = [(iso(S[r["unit"]]["touch_ts"]) - r["at"]) / 60 for r in art if S[r["unit"]].get("touch_ts")]
st0 = [iso(S[r["unit"]]["t0"]) - r["at"] for r in art]
print("before the first touch: median %.3fM (p10 %.3f, p90 %.3f); median %.1f min from launch; "
      "launch to session start median %.0f s" % (st.median(tw) / 1e6, q(tw, .1) / 1e6, q(tw, .9) / 1e6,
                                                 st.median(tm), st.median(st0)))

ss = [S[r["unit"]] for r in R if r["unit"] in S and r.get("tokens")]
pk = [x["peak_ctx"] for x in ss]
print("\nALL finished runs with a transcript: %d; peak context p50 %d, p90 %d, p99 %d, max %d; compacted: %d" % (
    len(ss), q(pk, .5), q(pk, .9), q(pk, .99), max(pk), sum(1 for x in ss if x["compacts"] > 0)))
print("start context p10 %d, p50 %d, p90 %d" % tuple(q([x["start_ctx"] for x in ss], p) for p in (.1, .5, .9)))

F = 0.20e6
print("\nMODEL: carry of one carried token = 0.05 weighted per message (Opus 5.5 cache read 0.20 / input 4.00 $/MTok)")
for name, g, m in (("install", 35e3, 25), ("mechanical", 50e3, 40), ("redraw", 135e3, 100)):
    lim = F / (0.05 * m)
    print("MODEL %-10s growth %3.0fk, %3d msgs: the carried context that costs F=0.20M is %3.0fk, so the n-th ticket "
          "of this kind pays while n-1 < %.1f" % (name, g / 1e3, m, lim / 1e3, lim / g))
