#!/usr/bin/env python3
"""Add `classed` (and class) to this visit's own UNRESOLVED rows once their cause is read, and `mod_fix` to a later PASS row
that a sitting's mod fix stands behind: python3 classify.py (each change is made once; a row already classed is left)."""
import json, os
VD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); rp = os.path.join(VD, "rows.jsonl")
CV = "python3 design/concepts/Pyrelands/version/in_game/visit_1/scripts/check_verdict.py"
BY1 = "rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1796905958"
BY2 = "rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1796925080"
WHY = ("the smoke weather declared too thin for Ignition's lung rule: about 0.013 of smoke at head height, under the 0.05 "
       "line where lungs clear; fixed in 57744f672020 (1.0 every 9 cells), the same check PASS on the fixed build")
ASH = ("Ignition's Breathing.ReadGear read breath protection only for a pawn with apparel, so no animal, burrowed or not, was "
       "shielded from fire smoke, and RM_Burrowed declared none; fixed in 1870276283, c05f905e72, 3173039dc2 (Ignition reads "
       "ToxicEnvironmentResistance for every pawn and RM_SmokeProtectionExtension on health conditions; RM_Burrowed declares "
       "1.0), burrow_green2 PASS")
SCORCH = ("Ignition's MarkBurned vanished every non-tree plant on a spent cell, so the pods the fire grew were consumed as the "
          "burn ended (burn timelines: 27-40 pods born, 0 left; no fire off the pad); fixed in ef09a9b4ad and baa256ee4a, "
          "scorch_green2 PASS")
WIND = ("the check's line limit models the retired Pyrelands carry while Ignition drives 0.3.0's spread, and its bar "
        "fire_walks_with_wind moved to Ignition 0.2.0 at the 0.3.0 lock; the check left the table (b7b2be95dd, polish.md)")
CLASS = {("sc_smoke_weather_chokes", "swc_r3"): ("MOD FAILURE", "MOD", WHY, BY1),
         ("sc_one_ash_one_smoke_harm", "oneash_r2"): ("MOD FAILURE", "MOD", WHY, BY1),
         ("sc_ashwallow", "burrow_r2"): ("MOD FAILURE", "MOD", ASH, BY2),
         ("sc_ashwallow", "burrow_r3"): ("MOD FAILURE", "MOD", ASH, BY2),
         ("sc_scorchfruit", "scorch_r2"): ("MOD FAILURE", "MOD", SCORCH, BY2),
         ("sc_fire_walks_with_wind", "wind_r2"): ("APPARATUS FAULT", "HARNESS", WIND, BY2),
         ("sc_fire_walks_with_wind", None): ("APPARATUS FAULT", "HARNESS", WIND, BY2)}
MODFIX = {("sc_smoke_weather_chokes", "swc_w"): {"commit": "57744f672020", "unit": BY1,
              "red": {"cmd": CV + " swc_r3 smoke_weather_chokes --skip smoke_sky_reads_as_smoke smoke_mask_helps", "rc": 1, "on": "03f6cb6577b"},
              "green": {"cmd": CV + " swc_w smoke_weather_chokes --skip smoke_sky_reads_as_smoke", "rc": 0, "on": "baa256ee4ae2"}},
          ("sc_one_ash_one_smoke_harm", "oneash_w"): {"commit": "57744f672020", "unit": BY1,
              "red": {"cmd": CV + " oneash_r2 one_ash_one_smoke_harm", "rc": 1, "on": "03f6cb6577b"},
              "green": {"cmd": CV + " oneash_w one_ash_one_smoke_harm", "rc": 0, "on": "baa256ee4ae2"}}}
rows = [json.loads(l) for l in open(rp) if l.strip()]
n = m = 0
for r in rows:
    k = (r.get("test"), r.get("run"))
    if k in CLASS and r.get("outcome") == "UNRESOLVED" and not r.get("classed"):
        o, c, why, by = CLASS[k]
        r["classed"] = {"outcome": o, "why": why, "by": by}
        r["class"] = c; n += 1
    if k in MODFIX and r.get("verdict") == "PASS" and not r.get("mod_fix"):
        r["mod_fix"] = MODFIX[k]; m += 1
open(rp, "w").write("".join(json.dumps(r) + "\n" for r in rows))
print("classed", n, "mod_fix added", m)
