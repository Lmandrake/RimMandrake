#!/usr/bin/env python3
"""Blind GPT judges for the visit's visual clauses: each capture copied to a neutral name in a seeded shuffle (the key is
written beside the answer, never shown), one gpt_consult --lockdown call per question -> evidence/judges/<name>.txt + .key.json.
python3 judge_blind.py <name>..."""
import json, os, random, shutil, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); VD = os.path.dirname(H); J = os.path.join(VD, "evidence", "judges")
ROOT = os.path.normpath(os.path.join(VD, *[".."] * 6))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
from game_paths import LOCALLOW  # noqa: E402
S = os.path.join(LOCALLOW, "Screenshots") + os.sep
TMP = os.path.join(ROOT, "Transient", "pyre_v1", "judge_imgs")
FORM = " Judge only what you see. Reply exactly in the form asked, then WHY: one or two sentences."
Q = {
 "dome_r2": ({"domed": "ashwallow_domed_1796913274587_3__cell_rect.png", "standing": "ashwallow_standing_1796913276714_4__cell_rect.png"},
             "Two captures of the same small animal in a RimWorld map. In one it has dug itself into the ground and shows only a low dome-shaped mound; in the other it stands normally. Which image shows the animal dug in as a dome? Reply: DOMED: A or B / CONFIDENCE: high|medium|low."),
 "gsua_r3_light": ({"G": "gsua_light_G_1796915934329_1__cell_rect.png", "B": "gsua_light_B_1796915935465_2__cell_rect.png"},
             "Two captures of RimWorld ground after an ash fall. In one, grass still stands visible under the ash; in the other the ground holds no grass, only bare ash. Which image holds grass? Reply: GRASS: A or B / CONFIDENCE: high|medium|low."),
 "gsua_r3_deep": ({"G": "gsua_deep_G_1796916003410_3__cell_rect.png", "B": "gsua_deep_B_1796916003969_4__cell_rect.png"},
             "Two captures of RimWorld ground after a heavy ash fall. In one, grass still stands visible under the ash; in the other the ground holds no grass, only bare ash. Which image holds grass? Reply: GRASS: A or B / CONFIDENCE: high|medium|low."),
 "dome_c3": ({"domed": "ashwallow_domed_1796964119896_3__cell_rect.png", "standing": "ashwallow_standing_1796964122192_4__cell_rect.png"},
             "Two captures of the same small animal in a RimWorld map. In one it has dug itself into the ground and shows only a low dome-shaped mound; in the other it stands normally. Which image shows the animal dug in as a dome? Reply: DOMED: A or B / CONFIDENCE: high|medium|low."),
 "regrow_c3": ({"only": "embergrass_regrows_1796963213997_3__cell_rect.png"},
             "One capture of a patch of a RimWorld map some days after a grass fire burned it. Does the patch show green or living grass standing again over most of it, rather than grey ash over bare ground? Reply: VERDICT: YES or NO / CONFIDENCE: high|medium|low."),
 "cinder_c3b": ({"ashfall": "sky_RM_FE_Weather_AshFall_1796965776908_4_stitched__cell_rect.png", "cinderfall": "sky_RM_FE_Weather_Cinderfall_1796965834595_6_stitched__cell_rect.png",
                "blackrain": "sky_RM_FE_BlackRain_1796965924394_8_stitched__cell_rect.png", "rain": "sky_Rain_1796965998598_10_stitched__cell_rect.png"},
             "Four captures of the same part of a RimWorld map, each under a different weather (the order is random). Can each capture be told apart from the other three by what it shows? Reply: DISTINCT: YES or NO / ALIKE: the letters of any two that look the same, or none / NOTES: one line per image naming what you see / CONFIDENCE: high|medium|low."),
 'dome_f1': ({'domed': 'ashwallow_domed_1796969005513_3__cell_rect.png', 'standing': 'ashwallow_standing_1796969007174_4__cell_rect.png'},
             'Two captures of the same small animal in a RimWorld map. In one it has dug itself into the ground and shows only a low dome-shaped mound; in the other it stands normally. Which image shows the animal dug in as a dome? Reply: DOMED: A or B / CONFIDENCE: high|medium|low.'),
 'regrow_f1': ({'only': 'embergrass_regrows_1796970822783_3__cell_rect.png'},
             'One capture of a patch of a RimWorld map some days after a grass fire burned it. Does the patch show green or living grass standing again over most of it, rather than grey ash over bare ground? Reply: VERDICT: YES or NO / CONFIDENCE: high|medium|low.'),
 'cinder_f1': ({'ashfall': 'sky_RM_FE_Weather_AshFall_1796971746488_4_stitched__cell_rect.png', 'cinderfall': 'sky_RM_FE_Weather_Cinderfall_1796971764487_6_stitched__cell_rect.png', 'blackrain': 'sky_RM_FE_BlackRain_1796971794812_8_stitched__cell_rect.png', 'rain': 'sky_Rain_1796971823009_10_stitched__cell_rect.png'},
             'Four captures of the same part of a RimWorld map, each under a different weather (the order is random). Can each capture be told apart from the other three by what it shows? Reply: DISTINCT: YES or NO / ALIKE: the letters of any two that look the same, or none / NOTES: one line per image naming what you see / CONFIDENCE: high|medium|low.'),
 'gsua_f1_light': ({'G': 'gsua_light_G_1796969794973_1__cell_rect.png', 'B': 'gsua_light_B_1796969796080_2__cell_rect.png'},
             'Two captures of RimWorld ground after an ash fall. In one, grass still stands visible under the ash; in the other the ground holds no grass, only bare ash. Which image holds grass? Reply: GRASS: A or B / CONFIDENCE: high|medium|low.'),
 'gsua_f1_deep': ({'G': 'gsua_deep_G_1796969863856_3__cell_rect.png', 'B': 'gsua_deep_B_1796969864370_4__cell_rect.png'},
             'Two captures of RimWorld ground after a heavy ash fall. In one, grass still stands visible under the ash; in the other the ground holds no grass, only bare ash. Which image holds grass? Reply: GRASS: A or B / CONFIDENCE: high|medium|low.'),
 'rgd_f1': ({'fresh': 'rgd_roofed_1796969889517_2__cell_rect.png', 'wilting': 'rgd_wilting_1796969918281_3__cell_rect.png', 'dead': 'rgd_wither_end_1796969971797_6__cell_rect.png'},
             'Three captures of the same patch of grass in a RimWorld map under a roof, taken at different times (the order is random). One shows fresh living grass, one grass that is wilting, one dead grass. Name each. Reply: FRESH: A, B or C / WILTING: A, B or C / DEAD: A, B or C / CONFIDENCE: high|medium|low.'),
 'swc_f1_sky': ({'only': 'swc_smoke_full_1796969640810_3__cell_rect.png'},
             'One capture of part of a RimWorld map under some weather. Which weather does it show? Reply: WEATHER: CHOKING SMOKE, ASH FALL, RAIN or CLEAR / CONFIDENCE: high|medium|low.'),
 "regrow_1": ({"only": "embergrass_regrows_1796918256613_3__cell_rect.png"},
             "One capture of a patch of a RimWorld map some days after a grass fire burned it. Does the patch show green or living grass standing again over most of it, rather than grey ash over bare ground? Reply: VERDICT: YES or NO / CONFIDENCE: high|medium|low."),
 "cinder_r2": ({"ashfall": "sky_RM_FE_Weather_AshFall_1796915272196_4_stitched__cell_rect.png", "cinderfall": "sky_RM_FE_Weather_Cinderfall_1796915323925_6_stitched__cell_rect.png",
                "blackrain": "sky_RM_FE_BlackRain_1796915388303_8_stitched__cell_rect.png", "rain": "sky_Rain_1796915442535_10_stitched__cell_rect.png"},
             "Four captures of the same part of a RimWorld map, each under a different weather (the order is random). Can each capture be told apart from the other three by what it shows? Reply: DISTINCT: YES or NO / ALIKE: the letters of any two that look the same, or none / NOTES: one line per image naming what you see / CONFIDENCE: high|medium|low."),
 "gsua_w_light": ({"G": "gsua_light_G_1796931503379_1__cell_rect.png", "B": "gsua_light_B_1796931504500_2__cell_rect.png"},
             "Two captures of RimWorld ground after an ash fall. In one, grass still stands visible under the ash; in the other the ground holds no grass, only bare ash. Which image holds grass? Reply: GRASS: A or B / CONFIDENCE: high|medium|low."),
 "gsua_w_deep": ({"G": "gsua_deep_G_1796931575779_3__cell_rect.png", "B": "gsua_deep_B_1796931576307_4__cell_rect.png"},
             "Two captures of RimWorld ground after a heavy ash fall. In one, grass still stands visible under the ash; in the other the ground holds no grass, only bare ash. Which image holds grass? Reply: GRASS: A or B / CONFIDENCE: high|medium|low."),
 "swc_w_sky": ({"only": "swc_smoke_full_1796931362653_3__cell_rect.png"},
             "One capture of part of a RimWorld map under some weather. Which weather does it show? Reply: WEATHER: CHOKING SMOKE, ASH FALL, RAIN or CLEAR / CONFIDENCE: high|medium|low."),
 "rgd_rep4": ({"fresh": "rgd_roofed_1796935613485_2__cell_rect.png", "wilting": "rgd_wilting_1796935647348_3__cell_rect.png",
               "dead": "rgd_wither_end_1796935711615_6__cell_rect.png"},
             "Three captures of the same patch of grass in a RimWorld map under a roof, taken at different times (the order is random). One shows fresh living grass, one grass that is wilting, one dead grass. Name each. Reply: FRESH: A, B or C / WILTING: A, B or C / DEAD: A, B or C / CONFIDENCE: high|medium|low."),
}


def main(names):
    os.makedirs(J, exist_ok=True); os.makedirs(TMP, exist_ok=True)
    for name in names:
        imgs, q = Q[name]
        keys = sorted(imgs); random.Random(name).shuffle(keys)
        args, key = [], {}
        for i, k in enumerate(keys):
            letter = "ABCD"[i]
            dst = os.path.join(TMP, "%s_%s.png" % (name, letter))
            shutil.copyfile(S + imgs[k], dst)
            args += ["-i", dst]; key[letter] = k
        out = os.path.join(J, name + ".txt")
        prompt = ("Images in order: %s. " % ", ".join("ABCD"[:len(keys)])) + q + FORM
        r = subprocess.run([sys.executable, os.path.join(ROOT, "src/RimMandrake/Utils/gpt_consult.py"), "--lockdown", "--out", out]
                           + args + [prompt], cwd=ROOT, capture_output=True, text=True, timeout=900)
        json.dump({"key": key, "files": imgs, "rc": r.returncode}, open(os.path.join(J, name + ".key.json"), "w"), indent=1)
        txt = open(out).read() if os.path.exists(out) else "(no answer) " + r.stderr[-300:]
        print("==", name, key, "|", " ".join(l.strip() for l in txt.splitlines() if l.strip().startswith(("DOMED", "GRASS", "VERDICT", "DISTINCT", "ALIKE", "CONFIDENCE", "FRESH", "WILTING", "DEAD", "WEATHER")))[:300])


main(sys.argv[1:])
