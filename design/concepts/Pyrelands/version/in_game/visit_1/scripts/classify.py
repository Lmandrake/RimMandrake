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
BY3 = "rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1796958337"
FCR5 = ("the scene cleared wild animals only from a day-reach band, and the shipped pace burned past it: at hour 9 a gizka "
        "died of RM_SmokeInhalation and a wild fire-hawk went down at full health in the burn's smoke outside the band "
        "(GOVERNOR_STOP seq 591-592, evidence/run_fcr_c5.log), stopping safe_advance; the fire-hawk declares no smoke protection "
        "and no bar claims it; scene repaired in b15e667749 (wild animals cleared to the map's east edge): fcr_c6..c8 ran to "
        "their end")
BY4 = "rm-detached-bench-rimmandrake-drive-pyrelands-in-game-visi-1796976024"
FCR_F2 = ("judge noise on a state PASS: the same six frames (f2_h01..h10, the manifest's captures) given again to two fresh "
          "judges both read YES (judges/fcr_f2_rep1.txt high, fcr_f2_rep2.txt medium: 'advances predominantly rightward ... "
          "asymmetric rather than an evenly expanding ring'); the driver's own look at the hour-6 frame shows an arrowhead "
          "front running east with the black trail behind it. The single NO is the judge's, not the fire's; the run is no valid "
          "opportunity either way, so one more run on the build decides the scene's 2 of 3")
CLASS = {("sc_smoke_weather_chokes", "swc_r3"): ("MOD FAILURE", "MOD", WHY, BY1),
         ("sc_one_ash_one_smoke_harm", "oneash_r2"): ("MOD FAILURE", "MOD", WHY, BY1),
         ("sc_ashwallow", "burrow_r2"): ("MOD FAILURE", "MOD", ASH, BY2),
         ("sc_ashwallow", "burrow_r3"): ("MOD FAILURE", "MOD", ASH, BY2),
         ("sc_scorchfruit", "scorch_r2"): ("MOD FAILURE", "MOD", SCORCH, BY2),
         ("sc_fire_walks_with_wind", "wind_r2"): ("APPARATUS FAULT", "HARNESS", WIND, BY2),
         ("sc_fire_walks_with_wind", None): ("APPARATUS FAULT", "HARNESS", WIND, BY2),
         ("sc_fire_catches_and_runs", "fcr_c5"): ("APPARATUS FAULT", "SITE", FCR5, BY3),
         ("sc_fire_catches_and_runs", "fcr_f2"): ("APPARATUS FAULT", "HARNESS", FCR_F2, BY4)}
MODFIX = {("sc_smoke_weather_chokes", "swc_w"): {"commit": "57744f672020", "unit": BY1,
              "red": {"cmd": CV + " swc_r3 smoke_weather_chokes --skip smoke_sky_reads_as_smoke smoke_mask_helps", "rc": 1, "on": "03f6cb6577b"},
              "green": {"cmd": CV + " swc_w smoke_weather_chokes --skip smoke_sky_reads_as_smoke", "rc": 0, "on": "baa256ee4ae2"}},
          ("sc_one_ash_one_smoke_harm", "oneash_w"): {"commit": "57744f672020", "unit": BY1,
              "red": {"cmd": CV + " oneash_r2 one_ash_one_smoke_harm", "rc": 1, "on": "03f6cb6577b"},
              "green": {"cmd": CV + " oneash_w one_ash_one_smoke_harm", "rc": 0, "on": "baa256ee4ae2"}}}
# a written row's fields set again once (its spec entry carries the same): fcr_c8's repair readings name their evidence for
# the repaired_check look's room, and repair_commit is the one sha the look's commit starts with
HAWK = "the toggle-off half's staged wild fire-hawk took RM_FireHawkCarryEmber, then Flee and never carried: vanilla JobGiver_AnimalFlee -> FleeUtility.FleeLargeFireJob(pawn, 60, 10, 24) with the chain's earlier pads burning 66+ fires (experiments letter_exp_east, letter_exp_on, letter_exp_diag, letter_exp_job, 2026-12-10); a mod fault against bar firehawk_lights_ahead, fixed in b12c073d0d (Patch_FireHawkHoldsTheBlaze), sc_firehawk_amid_blaze red then green"
_HAWK_CL = {"outcome": "UNRESOLVED", "class": "MOD", "classed": {"outcome": "MOD FAILURE", "why": HAWK, "by": BY3}}
AMEND = {("sc_firehawk_rewards", "letter_c3"): _HAWK_CL, ("sc_firehawk_rewards", "letter_c3b"): _HAWK_CL,
("sc_fire_catches_and_runs", "fcr_c8"): {"repair_commit": "969a5bbb06", "repair.red.evidence": 'design/concepts/Pyrelands/version/in_game/visit_1/evidence/pv1_fcr_c6_plant.json;design/concepts/Pyrelands/version/in_game/visit_1/evidence/run_fcr_c6_plant.log;design/concepts/Pyrelands/version/in_game/visit_1/evidence/fcr_manifests/fcr_c6_plant.json',
                                                  "repair.green.evidence": 'design/concepts/Pyrelands/version/in_game/visit_1/evidence/pv1_fcr_c8.json;design/concepts/Pyrelands/version/in_game/visit_1/evidence/run_fcr_c8.log;design/concepts/Pyrelands/version/in_game/visit_1/evidence/fcr_manifests/fcr_c8.json;design/concepts/Pyrelands/version/in_game/visit_1/evidence/judges/fcr_c8.txt'}}
rows = [json.loads(l) for l in open(rp) if l.strip()]
# an in-sitting mod fix stands behind a check's newest PASS row too: the fixed build's pass (continuation 3) carries the
# fix record of the row it follows, as oneash_c17 carried oneash_w's
_CARRY = {("sc_smoke_weather_chokes", "swc_f1"): "swc_w", ("sc_one_ash_one_smoke_harm", "oneash_f1"): "oneash_c17",
          ("sc_ashwallow", "burrow_f1"): "burrow_green2", ("sc_scorchfruit", "scorch_f1"): "scorch_green2"}
_src = {r.get("run"): r.get("mod_fix") for r in rows if r.get("mod_fix")}
MODFIX.update({k: _src[v] for k, v in _CARRY.items() if v in _src})
n = m = 0
for r in rows:
    k = (r.get("test"), r.get("run"))
    if k in CLASS and r.get("outcome") == "UNRESOLVED" and not r.get("classed"):
        o, c, why, by = CLASS[k]
        r["classed"] = {"outcome": o, "why": why, "by": by}
        r["class"] = c; n += 1
    if k in MODFIX and r.get("verdict") == "PASS" and not r.get("mod_fix"):
        r["mod_fix"] = MODFIX[k]; m += 1
    for key, val in AMEND.get(k, {}).items():
        *path, leaf = key.split(".")
        d = r
        for part in path:
            d = d.setdefault(part, {})
        if d.get(leaf) != val:
            d[leaf] = val; m += 1
open(rp, "w").write("".join(json.dumps(r) + "\n" for r in rows))
print("classed", n, "mod_fix added", m)
