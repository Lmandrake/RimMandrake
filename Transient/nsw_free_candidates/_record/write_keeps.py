"""Write one delegated KEEP record per judged-PASS redraw: infrastructure/state/delegated/<date>/<def>__<set>__nsw_redraw.json.
Usage: write_keeps.py <date>. The final blind verdict of each picture set is named in FINAL (set -> verdict file, line prefix);
the verdict files are judge/verdict_*.md beside this file. Reads install_plan.tsv (def, mod, rel, candidate) beside this file."""
import hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
FINAL = {"RM_Krizzak": ("a", "RM_Krizzak:"), "Knocker": ("c", "RM_Knocker:"), "Skerrith": ("a", "RM_Skerrith:"),
         "RM_DossVariant": ("a", "RM_Doss:"), "RM_Duumma": ("a", "RM_Duumma:"), "RM_Grimewing": ("a", "RM_Grimewing:"),
         "RM_Harrok": ("a", "RM_Harrok:"), "RM_Huldu": ("a", "RM_Huldu:"), "RM_Noohm": ("a", "RM_Noohm:"),
         "RM_Pallbearer": ("a", "RM_Pallbearer:"), "Dessicated_RSW_TaozinGrub": ("c", "RSW_TaozinGrub:"),
         "RSW_TaozinGrub": ("b", "RSW_TaozinGrub (RSW_TaozinGrub):"), "EopieB": ("b", "EopieB "), "EopieD": ("b", "EopieD "),
         "Falumpaset": ("b", "Falumpaset "), "FalumpasetC": ("b", "FalumpasetC "), "GutkurrVariant": ("c", "RSW_Gutkurr:"),
         "HrumphVariant": ("b", "HrumphVariant "), "JamelVariant": ("b", "JamelVariant "), "WoolamanderYoung": ("d", "RSW_Woolamander:")}
date = sys.argv[1]
out = REPO / "infrastructure/state/delegated" / date; out.mkdir(parents=True, exist_ok=True)
for row in (HERE / "install_plan.tsv").read_text().splitlines():
    d, mod, rel, cand = row.split("\t"); name = Path(rel).name.removesuffix("_north.png")
    h, pre = FINAL[name]
    lines = [l for l in (HERE / "judge" / f"verdict_{h}.md").read_text().splitlines() if l.startswith(pre)]
    if len(lines) != 1 or " PASS." not in lines[0]:
        sys.exit(f"{name}: final verdict line not one PASS: {lines}")
    sha = hashlib.sha256((REPO / cand).read_bytes()).hexdigest()
    rec = {"judge": "rm-judge (Opus), fresh, did not make the art; blind to the maker's reasoning",
           "brief": "design/RimMandrake/art_judge_brief.md", "subject": f"{d}__{name}__nsw_redraw",
           "question": "does the new rear read as the same individual as its south and east, from the same low camera, whole, sharp, on one feet row, at one size on turning",
           "verdicts": [{"picture_sha256": sha, "facing": "north", "verdict": "KEEP",
                         "change": "rear view redrawn with an image model from [south, east], fitted to the south's height and feet row",
                         "judge_verdict": {"verdict": "PASS", "text": f"verdict_{h}.md: {lines[0]}"}}],
           "item": "RIMMANDRAKE_REDRAW_NARROW_BACK_VIEWS_OF_UNKEPT_CREATURES",
           "bundle": "WB-cause-RIMMANDRAKE-WIDEN-BACK-VIEWS-DRAWN-NARROWER-THAN-FRONT-20261204-143157"}
    p = out / f"{d}__{name}__nsw_redraw.json"; p.write_text(json.dumps(rec, indent=2) + "\n"); print("KEEP", p.relative_to(REPO))
