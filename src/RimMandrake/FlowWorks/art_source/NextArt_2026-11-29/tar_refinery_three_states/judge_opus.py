#!/usr/bin/env python3
"""The judge of the set: Opus through the art evaluation pipeline's own call (art_eval/runner.py call_claude: claude -p,
Read tool only), a model that drew none of these pictures (Codex $imagegen drew them). It answers the brief's two questions
against design/RimMandrake/art_judge_brief.md and the machine template of skills/rimworld-art-evaluation.

The pipeline's machine route holds a machine without an in-game assembled capture (HOLD_INPUT); nothing here is installed,
so this run asks the judge the item's two questions directly, with the same model and call.

    judge_opus.py   -> judge/verdict.json
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
sys.path.insert(0, str(REPO / "src/RimMandrake/Utils/art_eval"))
import runner  # noqa: E402

OWNER = ("For desalination and detox works, I see Kludged and Repaired, but I don't see a wrecked version of it to compare, "
         "need all of them together to evaluate. They really should look like the same machine in different states of "
         "destruction & strange patched repairs, not totally different machines. I think you should generate these by "
         "starting with a pristine one, then degrade it to the different levels of \"repair\" from original->desired level "
         "while keeping everything else the same. You'll need to figure out how to make the patches/wounds you add "
         "rotationally sensible. That's tricky. Same with Pumping Station and Tar Refinery. ... The Tar Refinery should "
         "almost certainly be around 2x4.")

ASK = f"""You are a fresh art judge for RimMandrake, a RimWorld mod project. You drew none of these pictures.

Read these files with the Read tool, all of them:
- {REPO}/design/RimMandrake/art_judge_brief.md (the house rules; FlowWorks has no Star Wars setting, so its canon section does not apply)
- {REPO}/skills/rimworld-art-evaluation/references/templates/machine.md (the machine template)
- {HERE}/wound_table.md (the wound table: for each state and wound site, where the site shows in each facing)
- {HERE}/wound_map.json (the wound sites, each with its place on the machine and its form in each state)
- the matrix {HERE}/judge/matrix.png (rows Pristine, Repaired, Kludged, Wrecked; columns south, east, north, west)
- each of the 16 pictures at full size: {HERE}/pictures/TarRefinery_<State>_<facing>.png for State in Pristine, Repaired,
  Kludged, Wrecked and facing in south, east, north, west.

The machine: a tar refinery, footprint 2 x 4 cells, for RimWorld's building camera (orthographic, about 35 degrees above the
horizon). Facings follow RimWorld rotation: south = its front; east = turned to face east, so the camera sees the machine's
LEFT end (the end on the left of the south picture) and the front is on the right of the picture; north = its back, left
and right ends swapped; west = turned to face west, the camera sees its RIGHT end and the front is on the left. So a wound
on the machine's right flank shows in full in the WEST picture, at the right edge of the south picture, at the left edge of
the north picture, and not at all in the east picture.

The owner's words (verbatim): "{OWNER}"

Answer two questions.
Q1. Is each state the same machine as the pristine one? Same parts in the same places, same proportions and camera, only the
    state's wounds and patches added. Answer per state (Repaired, Kludged, Wrecked), with what you saw.
Q2. Is each wound and patch in a sensible place in each facing? For each state and wound site, check each facing against
    the wound table and against the geometry: present where the table lists it, absent where it hides it, and on the
    right side of the machine for that facing. Name every disagreement you see.
Also list any flaw from the art judge brief that would stop a picture (a broken or unreadable picture, a wrong camera, a
part floating or disconnected). Polish (what you would merely like better) goes in notes and is not a flaw.

Answer with ONE JSON object and nothing else:
{{"q1": {{"Repaired": {{"same_machine": "YES|NO|PARTLY", "seen": "..."}}, "Kludged": {{...}}, "Wrecked": {{...}}}},
"q2": {{"verdict": "SENSIBLE|NOT_SENSIBLE|MOSTLY", "disagreements": [{{"state": "", "site": "", "facing": "", "seen": "",
"severity": "flaw|polish"}}]}},
"flaws": [{{"picture": "", "rule": "", "seen": ""}}], "notes": "...", "method_works": "YES|NO|PARTLY", "why": "..."}}"""


def main():
    (HERE / "judge").mkdir(exist_ok=True)
    import shutil
    shutil.copy("/mnt/d/ClaudeWork/rimmandrake/showings/flowworks_art_sheets_20261129/pick_redraw/"
                "flowworks_tar_refinery_one_machine_three_states.png", HERE / "judge" / "matrix.png")
    text, meta = runner.call_claude(ASK, HERE / "judge", "opus", timeout=2400)
    (HERE / "judge" / "raw_reply.txt").write_text(text + "\n\n" + json.dumps(meta, indent=1, default=str) + "\n")
    s = text[text.find("{"): text.rfind("}") + 1]
    try:
        v = json.loads(s)
    except Exception as e:     # a reply that is not JSON is kept as text, never read as a verdict
        print("NOT JSON:", e, text[:2000])
        return 1
    v["model"] = meta.get("model") or meta.get("model_requested")
    (HERE / "judge" / "verdict.json").write_text(json.dumps(v, indent=1) + "\n")
    print(json.dumps(v, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
