#!/usr/bin/env python3
"""builder_wishes.py: the pictures that the HanSolo builders wish for, taken to the painters and brought back.

A builder writes `outbox/art_wanted.json` beside its art_wanted.md: a list of wishes, most seen first. The idle feeder
(idle_fill.py) files them when its own lists are empty. `deliver` has each finished picture judged by picture_judge.py (never
the painter), asks again for a refused one with the judge's words, and puts one letter with the pictures in the run's inbox.
Page: design/specs/2026-12-28-builder-wishes/boundary.md.

    builder_wishes.py check FILE            read one list; name each fault of form (for a builder, before it ends)
    builder_wishes.py list                  every wish of every run and its state
    builder_wishes.py feed --cap N [--dry-run]
    builder_wishes.py deliver               judge what is drawn; one letter for each run whose drawings are all back

ONE WISH
    {"id": "water_tank", "thing": "the town's water tank", "kind": "building", "cells": 2,
     "draw": "a tall riveted water tank on three legs, with a brass tap low on its front"}
  id         small letters, digits and _ ; a new drawing of the same thing takes a new id
  thing      what it is, in a few words
  draw       what the picture shows. Say what is there, never what is not there
  kind       thing (default: lies or stands on the ground) | building | animal | plant | ground (tiles) | strip (joins left to
             right) | icon
  cells      the longer side in the game, in cells (not for ground or icon)
  facings    optional: some of south, east, north
  change_of  optional: a picture to change (path from the run folder, or a full path; {facing} allowed); `draw` then says only
             the change
  outline    optional, with change_of: "new" when the change gives the thing another outline (a heap of the one bottle, a
             slimmer tree). Without it the painter is told to keep the outline, and the check refuses a drawing that does not
  def        optional: the defName (brings the canon pictures of a Star Wars creature). A plant is drawn from the description of its
             def, so a plant's def must be found: here, or as a name or a texture path in `put`. "none": it has no def yet
  put        optional: where the file belongs in the mod; the letter repeats it
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
UTILS = HERE.parent
for _p in (str(HERE), str(UTILS), str(UTILS / "art"), str(UTILS.parent / "rimflow")):
    if _p not in sys.path:
        sys.path.append(_p)
import state_dir  # noqa: E402
import time_budget  # noqa: E402

LIST, MD = "art_wanted.json", "art_wanted.md"
PREFIX = "wish_"
ITEM = "RIMMANDRAKE_FEED_THE_IDLE_PAINTERS_FROM_THE_BUILDERS_ART"
STATES = ("pending", "active", "done", "failed")
VERDICTS = "builder_wishes.json"
FACINGS = ("south", "east", "north")
FIELDS = {"id", "thing", "draw", "kind", "cells", "facings", "change_of", "def", "put", "outline"}
JUDGES_AT_ONCE = 4
FILED_RE = re.compile(r"^(\d+) job\(s\) filed\b", re.M)
ALONE = "The object alone on a fully transparent background, whole and centred with a small empty margin on every side."
KINDS = {       # how each kind stands in the picture; the wording is that of the 1500 wishes drawn on 2026-12-25
    "thing": "It lies on the ground and is seen from high above at a steep angle, soft light from the upper front, matte painterly "
             "shading, crisp readable silhouette. " + ALONE,
    "building": "Seen from the game's one building camera, about 35 degrees above the horizon: the top face is lit and fully "
                "visible above the front face, soft light from the upper front, every lamp dark and unlit, matte painterly "
                "shading, crisp readable silhouette. " + ALONE,
    "animal": "Matte painterly shading, real anatomy, crisp readable silhouette, a body value clearly apart from the ground. " + ALONE,
    "plant": "A plant standing upright, seen a little from above, its foot at the bottom of the picture, matte painterly shading, "
             "crisp readable silhouette. " + ALONE,
    "ground": "Ground texture for a RimWorld-style floor: fully opaque, fills the whole square, tiles seamlessly in both "
              "directions, detail spread evenly with every part of the square alike, even flat light, muted, matte, painterly.",
    "strip": "A strip that runs from the left edge of the picture to the right edge at the same height on both sides, so that "
             "copies side by side join into one line. Seen from above, matte painterly shading, on a fully transparent background.",
    "icon": "One simple bold shape, readable at 24 pixels, centred, on a fully transparent background. Where its words ask for a flat shape, "
            "every part of it is one even colour with clean hard edges, like a cut paper shape."}
CHANGE = ("Edit the attached picture. Keep the same object, silhouette, size, place in the frame, camera, colours and painted "
          "style exactly as they are, and change only this: ")

CHANGE_OUTLINE = ("Edit the attached picture. Keep its camera, light, colours and painted style. Its outline changes as the next "
                  "words say, and the new subject fills the frame as the old one did: ")


# ------------------------------------------------------------------ the lists
def hansolo() -> Path:
    return Path(os.path.expanduser(os.environ.get("HANSOLO_HOME") or "~/hansolo"))


def rounds() -> int:
    import control_settings
    return int(control_settings.setting("testing.art_eval.regen_rounds_before_escalate"))


def faults(w, run_dir: Path) -> list[str]:
    """What is wrong with the form of one wish, each fault in words that say the repair."""
    if not isinstance(w, dict):
        return ["a wish is an object {...}, not %s" % type(w).__name__]
    out = []
    for k in ("id", "thing", "draw"):
        value = w.get(k)
        if value is None or isinstance(value, str) and not value.strip():
            out.append("%s is missing" % k)
        elif not isinstance(value, str):
            out.append("%s %r: use text" % (k, value))
    name = w.get("id")
    if isinstance(name, str) and name.strip() and (not re.fullmatch(r"[a-z0-9_]+", name) or re.search(r"_r\d+$", name)):
        out.append("id %r: use small letters, digits and _, with no _r2 at its end" % w["id"])
    kind = w.get("kind", "thing")
    if not isinstance(kind, str) or kind not in KINDS:
        out.append("kind %r: use one of %s" % (kind, ", ".join(KINDS)))
    if w.get("cells") is None:
        if kind not in ("ground", "icon") and not w.get("change_of"):
            out.append("cells is missing: the longer side in the game, in cells")
    elif isinstance(w["cells"], bool) or not isinstance(w["cells"], (int, float)) or w["cells"] <= 0:
        out.append("cells %r: use a number above 0" % (w["cells"],))
    turned = w.get("facings") or []
    if not isinstance(turned, list) or any(f not in FACINGS for f in turned):
        out.append("facings %r: use a list of %s" % (turned, ", ".join(FACINGS)))
        turned = []
    if w.get("outline") not in (None, "new") or w.get("outline") and not w.get("change_of"):
        out.append("outline %r: use \"new\", and only with change_of" % (w["outline"],))
    out += ["unknown field %r: the fields are %s" % (k, ", ".join(sorted(FIELDS))) for k in sorted(set(w) - FIELDS)]
    if w.get("change_of"):
        out += ["change_of: no picture at %s" % p for p in (_changed(w, run_dir, f) for f in turned or [None]) if not p.is_file()]
    return out


def _changed(w, run_dir: Path, facing) -> Path:
    return run_dir / str(w["change_of"]).replace("{facing}", facing or "")


def read(path: Path) -> tuple[list[dict], list[str]]:
    """-> (the good wishes of one list, its faults). The file lies in <run>/outbox/."""
    run_dir = path.parent.parent
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError("the file is one list [...] of wishes")
    except (OSError, ValueError) as e:
        return [], ["%s: %s" % (run_dir.name, e)]
    good, bad, seen = [], [], set()
    for n, w in enumerate(data, 1):
        why = faults(w, run_dir)
        name = w.get("id") if isinstance(w, dict) else None
        if not why and name in seen:
            why = ["id %r stands twice" % name]
        if why:
            bad.append("%s wish %s: %s" % (run_dir.name, name or "number %d" % n, "; ".join(why)))
        else:
            seen.add(name)
            good.append(w)
    return good, bad


def lists() -> dict:
    """-> {wishes: [(run folder, its place in the list, wish)], broken: [...], without_json: [run, ...], lists: n}"""
    root = hansolo() / "runs"
    if not root.is_dir():
        raise RuntimeError("no HanSolo runs at %s (HANSOLO_HOME says where)" % root)
    out = dict(wishes=[], broken=[], without_json=[], lists=0)
    for box in sorted(root.glob("*/outbox")):
        if (box / LIST).is_file():
            good, bad = read(box / LIST)
            out["lists"] += 1
            out["broken"] += bad
            out["wishes"] += [(box.parent, n, w) for n, w in enumerate(good)]
        elif (box / MD).is_file():
            out["without_json"].append(box.parent.name)
    return out


# ------------------------------------------------------------------ the text of a plant
def _worlds(run_dir: Path):
    """The defs of the run's own mod, then those of this repository (art/subject.World), each read once."""
    import subject
    for root in (run_dir / "mod", None):
        if root not in _WORLDS:
            _WORLDS[root] = subject.World(src_root=root) if root is None or root.is_dir() else None
        if _WORLDS[root]:
            yield _WORLDS[root]


_WORLDS: dict = {}


def plant_def(run_dir: Path, w: dict) -> str | None:
    """The defName of a wished plant: its `def`, a name in `put`, or the plant that draws the texture that `put` names."""
    put = str(w.get("put") or "")
    names = [w["def"]] if w.get("def") else re.findall(r"\b(?:RM|RSW|RUT)_\w+", put)
    tex = re.sub(r"(_\w)?\.png$", "", put.split("Textures/", 1)[-1])
    for world in _worlds(run_dir):
        for n in names:
            if world.plant_text(n) is not None:
                return n
        if "/" in tex and not w.get("def"):
            for n, texs in world.tex_by_def.items():
                if world.plant_text(n) is not None and any(re.sub(r"_\w$", "", t) == tex or t == tex.rsplit("/", 1)[0] for t in texs):
                    return n
    return None


def plant_says(run_dir: Path, w: dict) -> str | None:
    """What the def of a wished plant says it is; None: no plant, or no def with a text. The text pass (HanSolo) rewrites a
    description to fit the picture in the game, so the words before its first rewrite are the plant: the maulith's text had
    become the lump that a wrong picture showed, and the wish asked for the lump again."""
    name = plant_def(run_dir, w) if w.get("kind") == "plant" else None
    if not name:
        return None
    try:
        told = json.loads((run_dir / "outbox" / "text_pass.json").read_text(encoding="utf-8")).get("changed") or []
    except (OSError, ValueError, AttributeError):
        told = []
    first = [c.get("was") for c in told if str(c.get("where") or "").endswith(" %s.description" % name) and c.get("was")]
    return first[0] if first else next(filter(None, (x.plant_text(name) for x in _worlds(run_dir))), None)


def nameless(run_dir: Path, w: dict) -> list[str]:
    """The fault of a plant that nobody can look up. Told by `check`, and by `feed` for a wish that is not drawn yet."""
    if w.get("kind") != "plant" or w.get("def") == "none" or plant_says(run_dir, w):
        return []
    return ["%s wish %s: no plant with a description is found for it: give its defName in `def` (\"none\" when it has no def yet)" % (
        run_dir.name, w["id"])]


# ------------------------------------------------------------------ a wish as drawing jobs
def base(run_dir: Path, w: dict, n: int = 1) -> str:
    mod = re.sub(r"[^a-z0-9]", "", run_dir.name.split("-")[0].lower())
    return "%s%s_%s%s" % (PREFIX, mod, w["id"], "" if n == 1 else "_r%d" % n)


def job_ids(run_dir: Path, w: dict, n: int = 1) -> list[str]:
    b = base(run_dir, w, n)
    return ["%s_%s" % (b, f) for f in w.get("facings") or []] or [b]


def rows(run_dir: Path, w: dict, place: int, n: int = 1, said: str = "") -> list[dict]:
    """The fill_queue rows of round n of a wish; `said` is what the judge asked for after the round before."""
    import common
    kind, cells = w.get("kind", "thing"), w.get("cells") or (8 if w.get("kind") == "ground" else 1)
    side = 1024 if kind == "ground" else common.canvas_for_cells(cells)
    row = dict(id=base(run_dir, w, n), rimflow_item_id=ITEM, canvas_w=side, canvas_h=side // 2 if kind == "strip" else side,
               drawsize=cells, priority=min(40 + place, 90), biome_neutral=True,
               background="opaque" if kind == "ground" else "transparent")
    text = plant_says(run_dir, w)
    if text:
        row["plant_text"] = text
    row.update({"target_def": w["def"]} if w.get("def") and w["def"] != "none" else
               {"no_subject": "HanSolo wish of %s: %s" % (run_dir.name.split("-")[0], w["thing"])})
    draw = w["draw"].strip().rstrip(".") + "." + (" " + said.strip() if said else "")
    if not w.get("change_of"):
        lead = ("A seamless square terrain texture seen straight down from above: " if kind == "ground" else
                "A single game interface icon: " if kind == "icon" else "Painted sprite for a RimWorld-style game: ")
        return [dict(row, prompt="%s%s %s" % (lead, draw, KINDS[kind]), facings=w.get("facings") or [])]
    from PIL import Image
    out = []
    for f, job in zip(w.get("facings") or [None], job_ids(run_dir, w, n)):
        old = _changed(w, run_dir, f)
        with Image.open(old) as im:
            wide, high = im.size
        need = common.canvas_for_cells(w["cells"]) if w.get("cells") else 256
        grow = max(1, -(-need // max(wide, high)))  # the picture's own shape, at the whole multiple that its size in the game needs
        out.append(dict(row, id=job, canvas_w=wide * grow, canvas_h=high * grow, reference=str(old),
                        drawsize=w.get("cells") or max(wide, high) * grow / 128,
                        **({"outline": "new", "prompt": CHANGE_OUTLINE + draw} if w.get("outline") else {"prompt": CHANGE + draw})))
    return out


def on_queue(root: Path) -> dict:
    """{job id: state} of every wish on the queue, of any round."""
    return {n[:-5]: st for st in STATES for n in os.listdir(root / st)
            if n.startswith(PREFIX) and n.endswith(".json") and not n.endswith(".manifest.json")}


def last_round(run_dir: Path, w: dict, ids: dict) -> int:
    """The newest round of a wish that the queue holds; 0: it was never filed."""
    n = 0
    while any(j in ids for j in job_ids(run_dir, w, n + 1)):
        n += 1
    return n


def file_rows(root: Path, new: list[dict], dry: bool) -> tuple[int, int, str]:
    """-> (rc, jobs filed, what fill_queue.py said). fill_queue is the one writer of pending/."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", prefix="wishes_", delete=False) as fh:
        json.dump(new, fh)
    try:
        r = subprocess.run([sys.executable, str(HERE / "fill_queue.py"), "--input", fh.name] + (["--dry-run"] if dry else []),
                           env=dict(os.environ, ARTPIPE_STATE_DIR=str(root), ARTPIPE_STATE=str(root)), capture_output=True,
                           text=True, timeout=time_budget.CALL_S)
    finally:
        os.unlink(fh.name)
    m = FILED_RE.search(r.stdout)
    return r.returncode, int(m.group(1)) if m and not dry else 0, (r.stdout + r.stderr).strip()


def feed(root: Path, cap: int, dry: bool) -> dict:
    """File open wishes, at most `cap` drawings: the first wish of every run, then the second of every run, and so on."""
    seen, ids = lists(), on_queue(root)
    todo = [(n, d, w) for d, n, w in seen["wishes"] if not last_round(d, w, ids)]
    unnamed = {(d, w["id"]): nameless(d, w) for _, d, w in todo}
    seen["broken"] += sum(unnamed.values(), [])
    todo = [x for x in todo if not unnamed[x[1], x[2]["id"]]]
    todo.sort(key=lambda x: (x[0], x[1].name))
    new, count, taken = [], 0, set()
    for n, d, w in todo:
        jobs = job_ids(d, w)
        if count + len(jobs) > cap:
            break
        if jobs[0] not in taken:            # two runs of one mod can hold the same wish
            taken.update(jobs)
            count += len(jobs)
            new += rows(d, w, n)
    res = dict(filed=0, owed=len({j for _, d, w in todo for j in job_ids(d, w)}), rc=0, lists=seen["lists"],
               broken=seen["broken"], without_json=seen["without_json"])
    if new:
        res["rc"], res["filed"], said = file_rows(root, new, dry)
        res["owed"] -= res["filed"]
        if res["rc"]:
            res["said"] = said[-1500:]
    res["says"] = "%d drawing(s) filed, %d still owed" % (res["filed"], res["owed"]) if todo else \
        "no open wish in %d list(s)" % seen["lists"]
    return res


# ------------------------------------------------------------------ judged and delivered
RULES = """You judge a new game picture that you did not make, for a RimWorld-style game seen from above. The sheet shows each view
large, then beside a human at 64 and at 32 pixels a cell (32 is how the player mostly sees it). A ground is shown as four copies
laid together. A picture marked BEFORE is the old one that was to be changed.

It was asked for as: %s

PASS it when a player would see the thing that was asked for and nothing looks broken. REDO it only for one of these:
- it does not show what was asked, or a named part of it is missing (for a plant: what its own text says it looks like);
- at 32 pixels a cell it is mud: no clear shape, or a body that sinks into the ground;
- a backdrop, a drop shadow, a halo, scenery, letters, a character of a real script, or a part
  cut off by the picture's edge (a strip and a ground do meet the edge);
- a drawn black outline, or a toy or cartoon look (an interface icon may be bold and flat);
- views that differ in size, colours or parts; a north view that shows a face; a south view that is a tilted side view;
- on a ground: a seam, a line or one mark that shows as a grid when four copies lie together;
- on a changed picture: anything changed that was not asked for, or the change does not show.
A wish of your own that none of these lines names is no reason for REDO.
Answer with verdict, why (one sentence on what you saw), and fix (for REDO: one or two sentences that say what the next drawing
shows, as a state that is there, never as something to leave out; else empty)."""
ANSWER = {"type": "object", "required": ["verdict", "why", "fix"], "additionalProperties": False, "properties": {
    "verdict": {"enum": ["PASS", "REDO"]}, "why": {"type": "string"}, "fix": {"type": "string"}}}


def ask_judge(sheet: Path, asked: str) -> dict:
    """-> {verdict, why, fix, judge}. Raises RuntimeError when no judge gave a verdict."""
    import picture_judge
    a = picture_judge.ask(RULES % asked, [sheet], name="builder's wish", schema=ANSWER)
    m = re.search(r"\{.*\}", a, re.S)
    got = json.loads(m.group(0)) if m else {}
    if got.get("verdict") not in ("PASS", "REDO"):
        raise RuntimeError("the judge gave no verdict: %s" % str(a)[:300])
    return dict({k: str(got.get(k) or "") for k in ("verdict", "why", "fix")}, judge="%s %s" % (a.provider, a.model))


def picture(root: Path, job: str) -> Path:
    return root / "_artsrc" / job / (job + ".png")


def finished(w: dict) -> str | None:
    """The file beside a drawing that the run gets in its place; None: the drawing itself."""
    return "tile.png" if w.get("kind") == "ground" else "placed.png" if w.get("change_of") else None


def is_drawn(root: Path, w: dict, job: str, state: str | None) -> bool:
    """The queue refuses a changed picture for a few pixels of drift from the old one; `put_back` mends that, and the judge looks."""
    if state != "failed" or not w.get("change_of") or not picture(root, job).is_file():
        return state == "done"
    try:
        told = json.loads((root / "failed" / (job + ".manifest.json")).read_text())
    except (OSError, ValueError):
        return False
    return told.get("worker_status") == "worker_reported_ok_but_invalid"


def put_back(new, old):
    """The changed picture with its subject where the old one's lay. One that has another shape or size was meant so: as drawn."""
    a, b = new.getbbox(), old.getbbox()
    if not a or not b:
        return new
    g = new.width / old.width
    b = [round(v * g) for v in b]
    wide, high = (b[2] - b[0]) / (a[2] - a[0]), (b[3] - b[1]) / (a[3] - a[1])
    # The painter draws a small subject up to a third too small (three rounds of one suit, 2026-12-28); nobody drew one much too big.
    if abs(wide / high - 1) > 0.2 or not 0.75 < wide < 1.5:
        return new
    from PIL import Image
    out = Image.new("RGBA", new.size, (0, 0, 0, 0))
    out.paste(new.crop(a).resize((b[2] - b[0], b[3] - b[1]), Image.LANCZOS), (b[0], b[1]))
    return out


def make_ground_repeat(p: Path) -> Path:
    """The run kit's seamless_tile.py makes the drawn ground repeat; -> the finished file beside the drawing."""
    out = p.with_name("tile.png")
    r = subprocess.run([sys.executable, str(hansolo() / "harness/run_tools/seamless_tile.py"), str(p), str(out)],
                       capture_output=True, text=True, timeout=time_budget.CALL_S)
    if r.returncode not in (0, 1, 3) or not out.is_file():             # 1 and 3 are its words on a seam: the judge looks
        raise RuntimeError("seamless_tile.py rc=%d: %s" % (r.returncode, (r.stderr or r.stdout).strip()[-300:]))
    return out


def sheet(root: Path, run_dir: Path, w: dict, pics: dict, out: Path) -> Path:
    from PIL import Image, ImageDraw
    sand, big = (150, 128, 98), 460
    panels = []
    for name, p in pics.items():
        im = Image.open(p).convert("RGBA")
        if w.get("kind") == "ground":
            four = Image.new("RGBA", (im.width * 2, im.height * 2))
            for x in (0, 1):
                for y in (0, 1):
                    four.paste(im, (x * im.width, y * im.height))
            im = four.resize((big * 2, big * 2))
            panels.append((name + ", four copies", im, None))
            continue
        if w.get("change_of"):
            old = Image.open(_changed(w, run_dir, name if name in FACINGS else None)).convert("RGBA")
            old.thumbnail((big, big))
            panels.append(("BEFORE " + name, old, None))
        k = big / max(im.size)
        panels.append((name, im.resize((max(1, round(im.width * k)), max(1, round(im.height * k)))), im))
    tall, wide = max(p[1].height for p in panels) + 24, max(max(p[1].width for p in panels), big)
    cells = float(w.get("cells") or 1)
    small = 0 if w.get("kind") in ("ground", "icon") else int(max(cells, 2) * 64) + 24
    board = Image.new("RGB", (len(panels) * (wide + 12), tall + small), sand)
    d = ImageDraw.Draw(board)
    for i, (name, im, own) in enumerate(panels):
        x = i * (wide + 12)
        d.text((x + 4, 4), name, fill=(0, 0, 0))
        board.paste(im, (x, 20), im)
        if not small or own is None:
            continue
        for ppc in (64, 32):
            import scale_panel
            man, mesh, up = scale_panel.human_sprite(ppc)
            board.paste(man, (x, tall + small - man.height - 4), man)
            k = cells * ppc / max(own.size)
            s = own.resize((max(1, round(own.width * k)), max(1, round(own.height * k))), Image.LANCZOS)
            board.paste(s, (x + mesh, tall + small - s.height - 4), s)
            x += mesh + s.width + 16
    board.save(out)
    return out


def _judge(root: Path, run_dir: Path, w: dict, jobs: list[str], judge) -> dict:
    names, text = w.get("facings") or [w["thing"]], plant_says(run_dir, w)
    pics = {n: picture(root, j) for n, j in zip(names, jobs)}
    if w.get("kind") == "ground":
        pics = {n: make_ground_repeat(p) for n, p in pics.items()}
    elif w.get("change_of"):
        from PIL import Image
        for n, p in pics.items():
            old = Image.open(_changed(w, run_dir, n if n in FACINGS else None)).convert("RGBA")
            new = Image.open(p).convert("RGBA")
            (new if w.get("outline") else put_back(new, old)).save(p.with_name("placed.png"))
        pics = {n: p.with_name("placed.png") for n, p in pics.items()}
    with tempfile.TemporaryDirectory(prefix="wish_sheet_") as t:
        return judge(sheet(root, run_dir, w, pics, Path(t) / "sheet.png"),
                     "%s. %s%s%s" % (w["thing"], "Only this was to change: " if w.get("change_of") else "", w["draw"],
                                     " The plant's own text in the game: \"%s\"" % text if text else ""))


def _why_failed(root: Path, jobs: list[str]) -> str:
    for j in jobs:
        try:
            m = json.loads((root / "failed" / (j + ".manifest.json")).read_text())
            return "the drawing failed: %s" % str(m.get("note") or m.get("worker_status") or "no cause in its record")[:300]
        except (OSError, ValueError):
            continue
    return "the drawing failed with no record of the cause"


def deliver(root: Path, judge=None) -> dict:
    """Judge each finished drawing, ask again for a refused one, and send a run its letter when none of its drawings is still out."""
    judge, limit = judge or ask_judge, rounds()
    res = dict(passed=0, refused=0, asked_again=0, unjudged=[], letters=[], rc=0)
    (root / "_idle_fill").mkdir(exist_ok=True)
    with (root / "_idle_fill" / ".wishes.lock").open("w") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return dict(res, says="another deliver runs now")
        book_at = root / VERDICTS
        book = json.loads(book_at.read_text()) if book_at.is_file() else {}

        def keep():
            tmp = book_at.with_suffix(".tmp")
            tmp.write_text(json.dumps(book, indent=1, sort_keys=True))
            tmp.replace(book_at)

        ids, ready, seen = on_queue(root), [], set()
        wishes = lists()["wishes"]
        for d, n, w in wishes:
            r = last_round(d, w, ids)
            if not r:
                continue
            b, at = base(d, w, r), [ids.get(j) for j in job_ids(d, w, r)]
            if b in book or b in seen or any(s in ("pending", "active") for s in at):
                continue
            seen.add(b)
            if all(is_drawn(root, w, j, s) for j, s in zip(job_ids(d, w, r), at)):
                ready.append((d, n, w, r))
            else:
                book[b] = dict(verdict="REDO", why=_why_failed(root, job_ids(d, w, r)), fix="", judge="the art queue")
        with ThreadPoolExecutor(JUDGES_AT_ONCE) as pool:
            asked = [(base(d, w, r), pool.submit(_judge, root, d, w, job_ids(d, w, r), judge)) for d, n, w, r in ready]
            for b, f in asked:
                try:
                    book[b] = dict(f.result(), at=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
                    keep()
                except Exception as e:  # noqa: BLE001 - no verdict: the next call asks again
                    res["unjudged"].append(b)
                    print("NOT JUDGED %s: %s: %s" % (b, type(e).__name__, str(e)[:300]), file=sys.stderr)
        keep()
        res["passed"] = sum(1 for b, _ in asked if book.get(b, {}).get("verdict") == "PASS")
        again = {}
        for d, n, w in wishes:
            r = last_round(d, w, ids)
            v = book.get(base(d, w, r)) if r else None
            if v and v["verdict"] == "REDO" and r < limit:
                again[base(d, w, r + 1)] = rows(d, w, n, r + 1, v["fix"])
        if again:
            res["rc"], res["asked_again"], said = file_rows(root, [x for rs in again.values() for x in rs], False)
            if res["rc"]:
                print(said[-1500:], file=sys.stderr)
            ids = on_queue(root)
        for d in sorted({d for d, _, _ in wishes}):
            ended = []
            for run, _, w in wishes:
                if run == d:
                    r = last_round(d, w, ids)
                    ended.append((w, base(d, w, r), r))
            if all(r and b in book and (book[b]["verdict"] == "PASS" or r >= limit) for _, b, r in ended):
                new = [e for e in ended if d.name not in book[e[1]].get("sent", [])]
                if new:
                    res["letters"].append(str(letter(root, d, new, book)))
                    res["refused"] += sum(book[b]["verdict"] == "REDO" for _, b, _ in new)
                    for _, b, _ in new:
                        book[b].setdefault("sent", []).append(d.name)
                    keep()
    res["says"] = "%(passed)d passed, %(asked_again)d drawing(s) asked for again, %(refused)d given up" % res
    return res


def letter(root: Path, run_dir: Path, ended: list, book: dict) -> Path:
    """The passed pictures and one page about them in the run's inbox. The page is written last: it says that all is there."""
    from PIL import Image
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "_wished_pictures"
    box = run_dir / "inbox" / stamp
    lines, refused, listed = [], [], []
    for w, b, r in ended:
        v = book[b]
        if v["verdict"] != "PASS":
            refused.append("- `%s` (%s): refused %d time(s). Last reason: %s" % (w["id"], w["thing"], r, v["why"]))
            continue
        box.mkdir(parents=True, exist_ok=True)
        for f, j in zip(w.get("facings") or [None], job_ids(run_dir, w, r)):
            src = picture(root, j)
            src = src.with_name(finished(w)) if finished(w) else src
            name = w["id"] + ("_" + f if f else "") + ".png"
            shutil.copyfile(src, box / name)
            with Image.open(src) as im:
                size = "%d x %d" % im.size
            put = str(w.get("put") or "").replace("{facing}", f or "")
            lines.append("| `%s` | %s | %s px%s | %s | %s |" % (
                name, w["thing"], size, ", %g cells" % w["cells"] if w.get("cells") else "",
                f or ("repeats both ways" if w.get("kind") == "ground" else "one view"), "`%s`" % put if put else "yours to choose"))
            listed.append(dict(file=name, wish=w, art_job=j, why=v["why"], judge=v["judge"]))
    text = ["# %d picture(s) that this run wished for in `outbox/%s`" % (len(lines), LIST), "",
            "From the painters. A second judge, not the painter, passed each one large and at 32 pixels a cell beside a human. No game "
            "has shown them, and nothing in the mod was changed: install each one, keep what it replaces, and look at it in the game."]
    if lines:
        (box / "list.json").write_text(json.dumps(listed, indent=1))
        text += ["", "The files lie in `inbox/%s/`." % stamp, "", "| file | what | size | view | place |", "|---|---|---|---|---|", *lines]
    if refused:
        text += ["", "Not here, because the judge refused every drawing. Ask again with a new id and other words:", "", *refused]
    page = run_dir / "inbox" / (stamp + ".md")
    page.write_text("\n".join(text) + "\n")
    return page


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").add_argument("file", type=Path)
    sub.add_parser("list")
    sub.add_parser("deliver")
    f = sub.add_parser("feed")
    f.add_argument("--cap", type=int, required=True)
    f.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        good, bad = read(a.file.resolve())
        bad += sum((nameless(a.file.resolve().parent.parent, w) for w in good), [])
        print("\n".join(bad + ["%d wish(es) can be drawn, %d fault(s)" % (len(good), len(bad))]))
        return 1 if bad else 0
    root = state_dir.require(state_dir.STATE_ROOT)
    if a.cmd == "list":
        seen, ids = lists(), on_queue(root)
        book = json.loads((root / VERDICTS).read_text()) if (root / VERDICTS).is_file() else {}
        for d, _, w in seen["wishes"]:
            r = last_round(d, w, ids)
            v = book.get(base(d, w, r), {}) if r else {}
            print("%-9s %s %s" % (v.get("verdict") or ("drawing" if r else "open"), base(d, w, max(r, 1)), w["thing"]))
        print("\n".join(["BROKEN " + b for b in seen["broken"]] + ["no json: " + r for r in seen["without_json"]]))
        return 0
    res = feed(root, a.cap, a.dry_run) if a.cmd == "feed" else deliver(root)
    print(json.dumps(res))
    return res["rc"]


if __name__ == "__main__":
    sys.exit(main())
