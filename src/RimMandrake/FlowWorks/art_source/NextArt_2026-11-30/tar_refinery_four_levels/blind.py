#!/usr/bin/env python3
"""The blind check of the tar refinery's four levels, by a judge that drew no picture.

Item RIMMANDRAKE_REDRAW_TAR_REFINERY_FOUR_LEVELS_EACH_READS_LOUDLY, section verify. Codex $imagegen drew the pictures; the
judge is Opus through the art evaluation pipeline's own call (src/RimMandrake/Utils/art_eval/runner.py call_claude:
claude -p, Read tool only), started in a folder that holds only what that question needs.

    blind.py levels <view> <round> [<Level>...]  each picture ALONE, at the game's size (64 px a cell), on plain ground,
                                                 under a random name, in a mixed order: one call per picture. The judge
                                                 names the level and answers "could this pass for the pristine machine?"
                                                 -> judge/blind_<view>_r<round>.json
    blind.py machine <view> <round>              the four levels of one facing side by side, unlabelled, in a mixed
                                                 order: "is this one machine in four states?"
                                                 -> judge/machine_<view>_r<round>.json
    blind.py rotation <Level> <round>            the four facings of one level beside the story table: is each large
                                                 wound, fix and patch where the part map puts it?
                                                 -> judge/rotation_<Level>_r<round>.json
"""
from __future__ import annotations

import json
import random
import secrets
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import draw4 as D  # noqa: E402
import story as S  # noqa: E402

REPO = D.C.REPO
sys.path.insert(0, str(REPO / "src/RimMandrake/Utils/art_eval"))
import runner  # noqa: E402

LEVELS = ["Wrecked", "Kludged", "Repaired", "Pristine"]
GROUND = (96, 84, 66)        # plain soil-brown ground, the same under every picture
GAME = round(1024 * 64 / 170)  # the 1024 canvas is drawn at 170 px a cell; the game shows 64 px a cell
SCRATCH = Path("/mnt/d/ClaudeWork/rimmandrake/blind_tar_refinery_four_levels")

DEFS = """The four levels of this machine (the owner's words for three of them):
- Pristine: newly built, as it left the factory: clean paint, bright steel, every part present and whole.
- Wrecked: "The device is ancient, scavenged, abused, and has clearly survived a devastating attack. Rusted, corroded,
  missing key parts, and utterly non-operational. It is a broken memory of what it once was, holding only enough of its
  original shape to inspire visions of what it could once have been."
- Kludged: "The wrong hoses, pipes, plates, cables, computers, and other technology have been brought to bear to force the
  old machine back to life. It's wrong... very much wrong... flames and smoke leak out of yet-unrepaired holes. Hoses leak,
  conveyor belts remain half-jammed and nonfunctional. But some functionality has returned enough to value the machine."
- Repaired: "It's not what it was, but it's resurrection is complete. Wrong-colored metal patches seal over the old damage
  more-or-less competently. Insides are again inside, though clumsy extensions of once elegant shapes bulge out to contain
  the messy repairs that remain within. It reads immediately wrong still: 'This is a device that was mended by those who do
  not understand it fully.' Like a computer with a clamp still holding the case closed.\""""


def picture(level: str, view: str) -> Path:
    if level == "Pristine":
        return D.media(D.OLD_PICS / f"TarRefinery_Pristine_{view}.png")
    return D.FIN / f"TarRefinery_{level}_{view}.png"


def game_size(level: str, view: str) -> Image.Image:
    """The picture at the game's size on plain ground, cropped to the machine with a margin."""
    im = Image.open(picture(level, view)).convert("RGBA").resize((GAME, GAME), Image.LANCZOS)
    a = np.asarray(im)[..., 3]
    ys, xs = np.nonzero(a > 24)
    m = 12
    box = (max(0, xs.min() - m), max(0, ys.min() - m), min(GAME, xs.max() + m), min(GAME, ys.max() + m))
    bg = Image.new("RGBA", im.size, GROUND + (255,))
    bg.alpha_composite(im)
    return bg.crop(box).convert("RGB")


def last_json(text: str) -> dict | None:
    """The LAST whole JSON object in a reply. A judge can write an answer, see its own slip and write a corrected one
    (machine east, round 1); the span from the first brace to the last is then no JSON at all."""
    dec, found, i = json.JSONDecoder(), None, 0
    while (i := text.find("{", i)) >= 0:
        try:
            obj, end = dec.raw_decode(text, i)
        except ValueError:
            i += 1
            continue
        if isinstance(obj, dict):
            found = obj
        i = end
    return found


def ask(prompt: str, cwd: Path) -> dict:
    text, meta = runner.call_claude(prompt, cwd, "opus", timeout=2400)
    (cwd / "reply.txt").write_text(text + "\n\n" + json.dumps(meta, indent=1, default=str) + "\n")
    v = last_json(text)
    if v is None:              # a reply that is not JSON is never read as a verdict
        return {"error": "NOT JSON", "reply": text[:1500], "meta": meta}
    v["_model"] = meta.get("models_reported") or meta.get("model_requested")
    v["_seconds"] = meta.get("seconds")
    return v


def one_level(level: str, view: str, rnd: str) -> dict:
    token = secrets.token_hex(4)
    cwd = SCRATCH / f"{view}_r{rnd}_{token}"
    cwd.mkdir(parents=True)
    p = cwd / f"machine_{token}.png"
    game_size(level, view).save(p)
    q = f"""You are a fresh art judge for a RimWorld mod. You made none of these pictures. Read the one picture
{p} with the Read tool. It is a tar refinery building (2 x 4 cells), drawn at the game's own size (64 px a cell) from
the game's building camera, on plain ground. You see it alone: there is nothing to compare it with.

{DEFS}

Answer three questions about this picture alone:
1. Which of the four levels is it? Name one.
2. Could this picture pass for the Pristine machine? yes or no.
3. Does it have a flaw that would stop it in a game: a broken or unreadable picture, a wrong camera, a part floating or
   disconnected, text or a frame in the picture? Polish (what you would merely like better) is not a flaw.

Answer with ONE JSON object and nothing else:
{{"level": "Wrecked|Kludged|Repaired|Pristine", "could_pass_for_pristine": "yes|no", "confidence": "high|medium|low",
"seen": "what in the picture decided it, in one or two sentences", "flaws": ["..."], "polish": ["..."]}}"""
    v = ask(q, cwd)
    return {"token": token, "truth": level, **v,
            "named_right": v.get("level") == level,
            "pass_ok": level == "Pristine" or str(v.get("could_pass_for_pristine", "")).lower() == "no"}


def levels(view: str, rnd: str, only: list[str]) -> None:
    todo = only or LEVELS
    random.shuffle(todo)
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda lv: one_level(lv, view, rnd), todo))
    out = HERE / "judge" / f"blind_{view}_r{rnd}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"view": view, "round": rnd, "order_asked": todo, "answers": res}, indent=1) + "\n")
    for r in res:
        print(f"{r['truth']:9s} -> named {r.get('level')!s:9s} pass-for-pristine {r.get('could_pass_for_pristine')} "
              f"named_right={r['named_right']} pass_ok={r['pass_ok']} flaws={r.get('flaws')}")


def machine(view: str, rnd: str) -> None:
    order = LEVELS[:]
    random.shuffle(order)
    cwd = SCRATCH / f"machine_{view}_r{rnd}_{secrets.token_hex(3)}"
    cwd.mkdir(parents=True)
    tiles = [game_size(lv, view) for lv in order]
    h = max(t.height for t in tiles)
    W = sum(t.width for t in tiles) + 20 * (len(tiles) + 1)
    sheet = Image.new("RGB", (W, h + 40), GROUND)
    x = 20
    for t in tiles:
        sheet.paste(t, (x, 20 + h - t.height))
        x += t.width + 20
    p = cwd / "four.png"
    sheet.save(p)
    q = f"""You are a fresh art judge for a RimWorld mod. You made none of these pictures. Read the picture {p} with the
Read tool. It shows four pictures side by side (A, B, C, D from left to right), at the game's own size (64 px a cell),
from the same camera. They are meant to be ONE tar refinery building (2 x 4 cells) in four states of ruin and repair.

{DEFS}

Answer:
1. Is this one machine in four states? Same parts in the same places, same camera, same footprint: YES, NO or PARTLY,
   and what you saw.
2. Which picture is which level? Map A, B, C, D to Wrecked, Kludged, Repaired, Pristine.
3. Any flaw that would stop a picture in a game (broken, unreadable, wrong camera, a part floating)? Polish is not a flaw.

Answer with ONE JSON object and nothing else:
{{"one_machine": "YES|NO|PARTLY", "seen": "...", "map": {{"A": "", "B": "", "C": "", "D": ""}}, "flaws": ["..."],
"polish": ["..."]}}"""
    v = ask(q, cwd)
    truth = dict(zip("ABCD", order))
    v["_truth"] = truth
    v["_map_right"] = v.get("map") == truth
    out = HERE / "judge" / f"machine_{view}_r{rnd}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(v, indent=1) + "\n")
    shutil.copy(p, HERE / "judge" / f"machine_{view}_r{rnd}.png")
    print(json.dumps(v, indent=1))


def rotation(level: str, rnd: str) -> None:
    cwd = SCRATCH / f"rotation_{level}_r{rnd}_{secrets.token_hex(3)}"
    cwd.mkdir(parents=True)
    paths = []
    for v in S.VIEWS:
        im = Image.open(picture(level, v)).convert("RGBA")
        bg = Image.new("RGBA", im.size, GROUND + (255,))
        bg.alpha_composite(im)
        p = cwd / f"{level}_{v}.png"
        bg.convert("RGB").save(p)
        paths.append(p)
    table = (HERE / "story_table.md").read_text()
    forms = "\n".join(f"- {s['site']} ({s['where']}): {s[level]}" for s in S.SITES)
    q = f"""You are a fresh art judge for a RimWorld mod. You made none of these pictures. Read these four pictures with
the Read tool: {', '.join(str(p) for p in paths)}. They are ONE tar refinery building (footprint 2 x 4 cells) at the
{level} level, in its four facings, from the game's building camera (orthographic, about 35 degrees above the horizon).

Facings follow RimWorld rotation: south = its front; east = turned to face east, so the camera sees the machine's LEFT end
(the end on the left of the south picture: the black feed tank); north = its back, left and right ends swapped;
west = turned to face west, the camera sees its RIGHT end (the timber tank frame and the chimney).

The places on the machine, and what each place carries at this level:
{forms}

Where each place shows in each facing (full, partial at an edge, or hidden), from the machine's 3D part map:
{table}

Answer:
1. Is each large wound, fix and patch in the place that the table gives it, in each facing that shows that place, and on
   the right side of the machine for that facing? Name every disagreement.
2. Are the four pictures one machine (same parts, same places, same look of each wound/fix/patch)? YES, NO or PARTLY.
3. Any flaw that would stop a picture in a game? Polish is not a flaw.

Answer with ONE JSON object and nothing else:
{{"rotation": "SENSIBLE|MOSTLY|NOT_SENSIBLE", "disagreements": [{{"site": "", "facing": "", "seen": "",
"severity": "flaw|polish"}}], "one_machine": "YES|NO|PARTLY", "seen": "...", "flaws": ["..."], "polish": ["..."]}}"""
    v = ask(q, cwd)
    out = HERE / "judge" / f"rotation_{level}_r{rnd}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(v, indent=1) + "\n")
    print(json.dumps(v, indent=1))


def main(argv):
    if not argv:
        print(__doc__)
        return
    if argv[0] == "levels":
        levels(argv[1], argv[2], argv[3:])
    elif argv[0] == "machine":
        machine(argv[1], argv[2])
    elif argv[0] == "rotation":
        rotation(argv[1], argv[2])
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
