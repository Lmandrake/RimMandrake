#!/usr/bin/env python3
"""walk_look.py - a fresh judge looks at close tiles of every walk station before the walk reaches the user.

    python3 src/RimMandrake/rimflow/walk_look.py judge <capture folder> [--mod <Mod>] [--model <model>] [--passes <n>]

Page: design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md (the promises and the proof on the real tiles).
Tests: selftest_walk_look.py. Lines: RIMMANDRAKE_GIVE_NO_WALK_TO_HIM_BEFORE_A_JUDGE_LOOKED_CLOSE; the passes and the
defects: RIMMANDRAKE_ONE_WALK_LOOK_IS_THREE_JUDGING_PASSES_READ_AS.

The user, 3:05 PM PST 2026-12-13, at station 1 of the Gimme Some Slack walk: "station 1 clearly has bad ends added to
the cable that don't look right, should not have been shown to me like this. ... COME ON! You can check this stuff
easily. ... NO MORE. Go and take your own screenshots on each item RIGHT NOW, ON THIS VERY WALKTHROUGH, and capture your
own evidence and then judge it. This isn't what I'm for, ok?"

walk_stage.py captures each station in tiles of at most CAPTURE_W by CAPTURE_H cells at a measured CAPTURE_PPC
(plan(); the bridge phase takes them) and writes look_stations.json into the capture folder. `judge` cuts each capture
into crops of CROP_W by CROP_H cells shown at SHOW_PPC, puts each station's crops (in parts of at most PART_CROPS) and
its whole picture into rooms outside the repo, and judges them in `walk_look.passes` (control store) independent passes:
one cold judge (Read only) per part and pass, with the station's LOOK and TEST NOW lines. The union of the passes'
faults is grouped into defects (each with `named_by`, the number of passes that named it), together with the last
landed look's defects (`carried`: how many of them this look still names). READY only when every pass reads READY:
every station has a CLEAN verdict in every pass, every planned capture is on disk and each judge opened every crop. It
writes walk_look.json and walk_look.md beside the captures. Exit 0 READY, 1 NOT READY (defects), 2 COULD NOT LOOK. It
needs no game, no pipe switch and no judge_look_scenes.json: a pipe hold on the user's walk game does not refuse it.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

KIND = "walk_look"
GROUP_KIND = "walk_look_group"      # the reader that groups the passes' faults into defects: a judge of its own kind
# The zoom the judge sees is what decides what it finds (the proof on the real tiles of 2026-12-13, boundary page): on the
# Conductor's captures (96 px a cell, measured on ArchBig), a judge shown 7 x 5-cell crops at 96 or at 128 px a cell
# named the cut cord end of station 1 and missed the lamp plug the user saw; shown 4 x 3-cell crops at 192 px a cell, it
# named both, twice in two runs. A 4 x 3-cell crop with its border is 6 x 5 cells, 1152 x 960 px at 192: under the size
# at which the model shrinks a picture. The capture is shot at 96 (the zoom those captures reached on the game) and
# each crop is scaled up to SHOW_PPC; the capture is a whole number of crops, so no crop crosses two captures.
CAPTURE_W, CAPTURE_H = 12, 9
CAPTURE_PPC = 96
PADDING = 1
CROP_W, CROP_H = 4, 3
SHOW_PPC = 192
# budget: danger=a judge whose pictures overflow its context ends with no verdict; a crop costs about 1,500 tokens
# budget: (1152 x 960 px), so 40 crops and the whole picture stay near 64k of a 200k context; measured 2026-12-13:
# budget: station 3 of Gimme Some Slack (66 x 40 cells) is 238 crops
PART_CROPS = 40
# budget: danger=many judge processes at once exhaust the machine's memory (a judge launch died ENOMEM at 8 s,
# budget: WreckedMachines 2026-12-11, judge_beside.main); four at once ran the 2026-12-13 proof with room to spare
WORKERS = 4
# budget: danger=the passes side by side exhaust the machine's memory (ENOMEM, as above); a cold judge process held
# budget: 210 to 300 MB resident (ps of seven `claude -p` on SteveDesktop, 2026-12-14), so a judge is counted at JUDGE_MB
# budget: and the judges of a look take at most half of the free memory (pool_workers)
JUDGE_MB = 400
# budget: danger=a capture cut that fails for want of memory skips its whole station (FlowWorks look 2, ArchBig,
# budget: 2026-12-13: PIL raised ENOMEM while the judges of another look held the memory, and station 96 went unjudged);
# budget: a machine that stays out of memory must still end the look COULD NOT LOOK, so the cut is tried CUT_TRIES
# budget: times, waiting CUT_WAIT_S[i] seconds before try i+2 (about a judge's start; 72 s in all)
CUT_TRIES = 4
CUT_WAIT_S = (8, 16, 48)
_sleep = time.sleep
STATIONS_FILE = "look_stations.json"
RECORD, TABLE = "walk_look.json", "walk_look.md"
TILE_DIR = "look"
READY, NOT_READY, COULD_NOT_LOOK = "READY", "NOT READY", "COULD NOT LOOK"
# What a walk's site may hold (site_watch.judge's `declared`): the user's walk save plays with its storyteller, and
# walk_stage takes every capture paused and refuses a tick that moved, so no incident can fire between the reading and the
# pictures. Every other interferer (a hostile, asleep, dormant or fogged; a lord; a fire; a downed colonist) is SITE.
WALK_DECLARED = (
    {"kind": "storyteller", "why": "the user's walk save plays with its storyteller; the captures are taken paused"},
    {"kind": "incident", "why": "the user's walk save keeps its queue; the captures are taken paused, tick unmoved"},
)
EXIT = {READY: 0, NOT_READY: 1, COULD_NOT_LOOK: 2}


# ------------------------------------------------------------------ the captures (pure; python.exe imports these too)
def tiles(rect, w=None, h=None):
    """(x, z, w, h) -> tiles of at most w by h cells (default CAPTURE_W by CAPTURE_H), row by row from the south-west
    corner, covering every cell of the rect once."""
    tw, th = w or CAPTURE_W, h or CAPTURE_H
    x, z, rw, rh = [int(v) for v in rect]
    out = []
    for j in range(z, z + rh, th):
        for i in range(x, x + rw, tw):
            out.append((i, j, min(tw, x + rw - i), min(th, z + rh - j)))
    return out


def _clamp(rect, sx, sz):
    x, z, w, h = [int(v) for v in rect]
    x0, z0, x1, z1 = max(0, x), max(0, z), min(sx, x + w), min(sz, z + h)
    return None if x1 <= x0 or z1 <= z0 else (x0, z0, x1 - x0, z1 - z0)


def _safe(s):
    return re.sub(r"[^\w.-]+", "_", str(s))


def tile_size(fit_w=None, fit_h=None):
    """(the cells one screen shot holds, padding included; None: no bound) -> (w, h) of a tile that one shot holds with
    its PADDING: at most CAPTURE_W x CAPTURE_H, a whole number of crops where one crop fits, so no tile is stitched
    from shots taken apart (Steve2's 1280 x 720 window at 96 px a cell holds 11 x 5 cells: tiles of 8 x 3)."""
    def side(most, fit, crop):
        room = most if fit is None else min(most, int(fit) - 2 * PADDING)
        return max(1, room - room % crop if room >= crop else room)
    return side(CAPTURE_W, fit_w, CROP_W), side(CAPTURE_H, fit_h, CROP_H)


def plan(stations, sx, sz, size=None):
    """stations: [{key, mod, n, name, rect, look, test_now, overview?}] -> the look_stations document: each station with
    its captures (`tiles` of `size` (w, h) cells, default CAPTURE_W x CAPTURE_H: {name, rect, file (relative to the
    capture folder)}), its rect cut to the sx x sz map first, and its whole-station picture (`overview`, relative to the
    capture folder) when it has one."""
    tw, th = size or (CAPTURE_W, CAPTURE_H)
    out = []
    for i, s in enumerate(stations, 1):
        n = s.get("n") or i
        folder = "/".join([TILE_DIR] + ([_safe(s["mod"])] if s.get("joint") else []) + ["%02d_%s" % (int(n), _safe(s["name"]))])
        rc = _clamp(s["rect"], sx, sz)
        ts = []
        for t in tiles(rc, tw, th) if rc else []:
            name = "t%02d_x%d_z%d" % (len(ts), t[0], t[1])
            ts.append({"name": name, "rect": list(t), "file": folder + "/" + name + ".png"})     # "/": python.exe writes it
        out.append({"key": s.get("key") or s["name"], "mod": s.get("mod"), "n": n, "name": s["name"],
                    "rect": list(s["rect"]), "look": s.get("look") or "", "test_now": s.get("test_now") or "",
                    "overview": s.get("overview"), "tiles": ts, "off_map": rc is None})
    return {"capture": [tw, th], "padding": PADDING, "ppc": CAPTURE_PPC, "stations": out}


def write_stations(folder, doc):
    with open(os.path.join(folder, STATIONS_FILE), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)


def present(folder, doc):
    """-> {files, planned, missing: [(station key, capture name)]}: the count of capture pictures that exist on disk."""
    files, planned, missing = 0, 0, []
    for s in doc["stations"]:
        for t in s["tiles"]:
            planned += 1
            p = os.path.join(folder, t["file"])
            t["path"] = p
            if os.path.isfile(p) and os.path.getsize(p) > 0:
                files += 1
            else:
                missing.append((s["key"], t["name"] + (" (%s)" % t["error"] if t.get("error") else "")))
        if s.get("off_map") or not s["tiles"]:
            missing.append((s["key"], "(no tile: the rect %s is off the map)" % s["rect"]))
    return {"files": files, "planned": planned, "missing": missing}


def crops(path, rect, padding, out_dir, stem, show_ppc=None):
    """Cut one capture (`rect` x, z, w, h cells, shot with `padding` cells around it; screen-up is +z) into crops of
    CROP_W by CROP_H cells, each with up to one cell of border inside the capture, scaled to show_ppc px a cell ->
    [{name, rect, room (file name in out_dir), ppc_seen}]. Raises OSError for a picture that cannot be read."""
    from PIL import Image
    show = float(show_ppc or SHOW_PPC)
    x, z, w, h = [int(v) for v in rect]
    p = int(padding or 0)
    with Image.open(path) as im:
        im.load()
        W, H = im.size
        kx, kz = W / float(w + 2 * p), H / float(h + 2 * p)
        out = []
        for k, (cx, cz, cw, ch) in enumerate(tiles(rect, CROP_W, CROP_H)):
            x0, x1 = max(cx - 1, x - p), min(cx + cw + 1, x + w + p)
            z0, z1 = max(cz - 1, z - p), min(cz + ch + 1, z + h + p)
            box = (round((x0 - (x - p)) * kx), round(((z + h + p) - z1) * kz),
                   round((x1 - (x - p)) * kx), round(((z + h + p) - z0) * kz))
            c = im.crop(box)
            scale = show / ((kx + kz) / 2.0)
            if scale > 1.01:
                c = c.resize((max(1, round(c.width * scale)), max(1, round(c.height * scale))), Image.LANCZOS)
            name = "%s_c%02d_x%d_z%d.png" % (stem, k, cx, cz)
            c.save(os.path.join(out_dir, name))
            out.append({"name": name[:-4], "rect": [cx, cz, cw, ch], "room": name, "ppc_seen": round(kx * max(scale, 1), 1)})
    return out


def _out_of_memory(e):
    import errno
    return isinstance(e, MemoryError) or (isinstance(e, OSError) and e.errno == errno.ENOMEM)


def cut_again(path, rect, padding, out_dir, stem):
    """crops(), tried again after a wait when it fails for want of memory (OSError ENOMEM or MemoryError), up to
    CUT_TRIES tries; any other failure, or the last want of memory, is raised. A retry rewrites the same crop names."""
    for k in range(CUT_TRIES):
        try:
            return crops(path, rect, padding, out_dir, stem)
        except (OSError, MemoryError) as e:
            if not _out_of_memory(e) or k + 1 >= CUT_TRIES:
                raise
            _sleep(CUT_WAIT_S[min(k, len(CUT_WAIT_S) - 1)])


# ------------------------------------------------------------------ the judge's brief
BRIEF = """You are a fresh judge. A person will walk a RimWorld test map station by station to try a mod. That person is
the mod's owner: picky, used to polished games, and stops the walk at the first part that looks off. Before the owner
sees it, you look at pictures of one station and find what the owner would see is wrong at a glance.

Your working folder holds only pictures of this station: `whole.png` (the whole station, for where things are and how
they connect, when there is one) and close tiles of it (each 4 by 3 map cells with up to one cell of border, shown at
about 192 pixels a cell). whole.png is small: count, size and judge small parts (a lamp, a plug, a cord end, an
insulator, a wall behind a device) only on the close tiles, and name a fault on whole.png only for what no close tile
can show, such as the route of a long cord across the station. A large station is judged in parts: judge what your
pictures show. The game is paused. Read every picture with the Read tool, then answer. Use no other tool and read
nothing outside this folder.

The LOOK and TEST NOW lines say what the station is for; they are not the only thing to check. Go over every small
part in the close tiles one at a time: each end of each cord, wire and pipe; each place where one meets a building, a
switch, a plug, a lamp or another cord; each switch, plug, lamp, socket and box; each floor, mat and strip. For each
part, first say what you see in plain physical terms: its width against the cord or thing it belongs to, its angle
against that thing, its colour and texture, where its edges stop, and what it touches or passes under. At each box,
building or device, name every cord, wire or pipe that meets it and how each one joins it (through a fitting, straight
in, under it, beside it). When those joins are not all of one kind (one cord through a fitting, another straight into
the edge), the device is wrong, even if each join alone looks fine. Then decide: a checked line whose own words name a
difference between parts that should match ends in "-> wrong", never "-> ok".
A part is wrong when the owner would say it looks off, for example:
- it is thicker, thinner, another colour or at another angle than the thing it belongs to, or it looks pasted on
  rather than part of it; an end that does not continue the line of its cord;
- it sticks out past, or shows from under, the thing it should sit under or inside; it ends in the wrong place,
  floats, or does not reach what it should join;
- a joint where the two parts do not look made for each other, or cords that join one device in different ways;
- art that does not match its neighbours of the same kind, a stray painted line or blob, a placeholder or missing
  texture, a plain bar, square or box where a real thing should be;
- things drawn over or under each other in a way that looks wrong, or clipping into walls or each other;
- a thing that faces, points or opens the wrong way, or sits on the wrong cell;
- anything that contradicts the LOOK line, or that would stop the owner doing the TEST NOW step.
Report what you notice, not what you can explain: when your description of a part names something you could
explain as maybe intended (an extra piece, a stub, a tuft, a different shade, a seam, a piece that shows from behind or
under another, a joint unlike its neighbours), it is wrong: the owner decides what was intended, not you. When the
LOOK line explicitly describes a feature as intentional, exempt only the named feature; keep judging its placement,
joins and everything else in the picture. Ordinary
RimWorld art drawn as the base game draws it is not a fault. Both the floating text signs and the small wooden
signboard markers on the ground (each carrying RimWorld's red forbidden X and a 'norm' quality label, placed as the
walk's in-save signs) are the walk's own signs and are never a fault. The base game's own pawn draws are never a fault:
the soft dark shadow under a standing pawn, a pawn's name label under its feet, the labels of pawns that share a cell
or stand side by side touching or running together, and no name label on a pawn in the air (the base game draws none
while a pawn flies). Under a low sun (morning or evening) a pawn's shadow stretches long and slanting across the
ground away from the sun, a grey wedge on a pale floor. On a Male body the vanilla shirt hem can show a tiny orange V
below the shirt, and on a Female or Thin body the vanilla shirt hem can show a small grey jagged slit at the bottom
centre: both are ordinary RimWorld art, never a stray painted mark or tuft. A colonist is drawn as a head over a body with no legs or feet:
a railing or edge that crosses the bottom of the body covers what the game draws of the legs. A colonist with a Thin body
seen from the side, facing east or west, is drawn by the base game with a slanted body whose bottom swings back under
the head (vanilla ShirtBasic_Thin_east.png, mirrored when the colonist faces west), even when the colonist stands still:
a standing Thin-body colonist that seems to lean that way is ordinary RimWorld art, never a leaning or tilted-body
fault. A pawn drawn tilted whole, its head tilted with the body, a pawn drawn lying when it should stand, or a body
drawn apart from its head, is judged. The base game draws
height toward the top of the picture: a tall post, tower, mast, frame or lifted gate stands upright, so it is drawn
rising past the north edge of what it stands on, and a line tied to its top meets it there; judge such a part by
whether its foot stands where it should, not by where its top reaches. The base game's battery is a grey box showing a
yellow charge bar, and a young plant is a tiny sprout set anywhere in its cell, often near its edge: both are ordinary
RimWorld art. A base-game wall is a plain bevelled block in the colour of its material (dark grey for steel)
with a black outline: that is ordinary RimWorld art. Base-game walls and buildings cast angled, hard-edged translucent
sun shadows onto the ground beside and below them (with stepped corners where walls meet or break): those are ordinary
RimWorld sun shadows, never a fault. Unmodified vanilla SectionLayer_SunShadows wall shadows cast eastward in the
afternoon or at dusk, as well as westward at dawn, across ground, ash or smoke are base-game shadows, never a smoke/soot
overrun defect. A straight brightness boundary, even partway across a soil cell far east of a wall, does not show that
smoke or soot ends there: compare the ground texture across it and the wall's shadow in the whole picture and adjacent
tiles before calling an overlay cut off. The base game draws a pulsing yellow lightning bolt over a
building that has no power (a lamp, a heater, any powered device): it is often faint or half seen, as a pale yellow
streak or column over the building, and it is never a fault; a building that should have power is judged by the
LOOK line, not by the bolt. The base game draws a burning cell's fire as a small animated flame, a yellow teardrop in
a soft orange glow, the same on every burning cell, and a larger fire as a taller, brighter flame column over its glow:
that is ordinary RimWorld art and never a fault; how many fires burn and where is judged by the LOOK line, and a ring,
caption or mark drawn on a fire is a thing, judged as one. On a map with live fire, a mod's fire can throw tiny
pale-yellow ember sparks that rise and drift; the game is paused, so each spark hangs in the air where it was, often
over the cell north of its flame and over a ground mark, ring or label there: one or two tiny pale-yellow dots near a
burning cell are flying embers, never a stray dot on the mark. A dot on a mark with no fire near it is judged as part of
the mark. A soft darker band on the ground under an overhead wire, span or
roof, along its line, that the ground texture shows through, is that thing's shadow; a line with a hard edge or a
colour of its own is a thing, and judged as one. Inside a walled, roofed room, the base game darkens the unlit interior
uniformly to the walls with a straight edge along the walls: that is ordinary RimWorld indoor lighting, never a fault. Under a low sun a building's shadow reaches far, so its edge can cross
a picture whose building is out of the picture: a straight upright or slanting step where the ground turns darker or
lighter, with the ground's grain and specks running on unchanged across it, is that shadow and never a fault. The
base game's terrain scatter pebbles are small rounded beige stones, alone or clustered on bare soil, a pit floor,
partly under a pipe, or partly under grass, where the blades cover the stone's middle so only a faint dark rounded rim
shows among the tuft: that is ordinary RimWorld art, never a stray blob, ring outline or broken pipe fitting. The same
vanilla terrain scatter pebbles under smoke or haze naturally look softer and washed out because translucent smoke
draws over the ground: that is ordinary RimWorld art, never ghost marks. The base game's terrain scatter pebbles
(a cluster of three or a single stone) are drawn at random sizes up to one cell wide, and at close zoom a big one has
soft, slightly blurred, half see-through beige edges even on bare soil in clear air or under a pawn's shadow, and
whether a fire or a pawn stands beside it or not: that is ordinary RimWorld art, never stray smudges, blobs or ghost marks.
Cool grey-teal shallow water beside brown soil makes the soil look warmer or lighter by simultaneous contrast, an
illusion of the eye, so the same soil can look warmer in a picture that shows water than in the overlapping picture
that shows none: never report a colour shift between overlapping tiles for that, unless a visible seam or a jump in
brightness or colour shows inside one picture or across the overview, which is a fault. The
ground's own texture repeats across the map, and where the texture repeats a faint straight line can show, the same
grain on both sides: that is ordinary terrain. The base game's Soil.png repeats every 16 cells and carries faint
straight upright grain lines of its own, where the soil's grain changes from one side to the other. When a straight
line crosses an ash, smoke or soot patch, follow it onto the bare soil beyond the patch: where the grain changes along
the same line on bare ground beyond the patch too, that line is the soil's own grain, never a mod seam. Judge the patch
by itself: a patch that stops or turns faint on the line is still a fault, unless the only change there is the
soil's grain. A faint see-through ash, smoke or haze wash looks a little fainter over the coarser, darker-speckled
side of the soil's grain line by contrast alone, though the wash itself thins smoothly: where the bare soil just
outside the patch (above and below an upright line) turns from smoother to coarser grain on the same line, and the
wash still shows on the coarser side, the fainter look is the soil's grain, never an ash cutoff. A patch that stops
on the line, so that bare ground shows on one side, is always a fault. A haze, smoke, ash or soot of the station that stops in a straight line,
so that it is there on one side and gone on the other, is a fault. A low sun's shadow edge, and a bright beam of sun
through a gap between buildings or an open door, crosses haze, smoke or a weather bank as it crosses the ground: where
the haze goes on across that straight line, only darker or lighter on one side, the line is a shadow and never a fault.
The base game's windswept sand (Odyssey) is a soft, pale patch blended into the ground with blurred edges and no
outline: that is ordinary RimWorld art. A small windswept sand patch can look squarish, set on the map's cells, with
faint straight creases along the cell lines inside it where its shading turns: that is ordinary RimWorld art too.
Natural ground draws a soft, rough edge about a quarter cell onto a built floor beside it, so a floor strip shows its
tiles a little narrower than its cells, with fuzzy edges: that is ordinary RimWorld terrain. The base game's small
label font leaves a wider gap after some letters (such as a lowercase l before an e): a word in a label or caption that
has every letter right but such a gap is the font and never a fault; a wrong or missing letter is a fault. A single
item lying alone (a stack of 1) is drawn as one small chunk with a '1' under it, in its own art's colours shifted by
the station's light (one steel is a mottled, rusty-looking metal chunk): that is ordinary RimWorld art; what the item
should be is judged by the LOOK line. The close tiles
overlap, so a floor, building or patch cut by the edge of the picture shows whole in the next tile: judge it in the
tile that shows it whole, and never call it a box or a cut-off patch for where the picture's edge cuts it. A colonist
who is not drafted shows no weapon or tool that it carries (the base game draws it only while drafted or at work with
it), and a thin colonist seen from the side is a narrow upright body in the colour of its clothes under its head: both
are ordinary RimWorld art; whether the colonist should hold a tool is judged by the LOOK line. Dirt, rubble, plants and terrain are not faults
unless they hide the station's subject. A wish for a nicer colour or a better layout
is not a fault: name only what looks wrong.

Answer with only one JSON object and nothing else:
{"stations": [{"station": "<station key>", "verdict": "CLEAN" or "FAULT", "seen": "<one sentence: what the station
shows>", "checked": ["<part>: <what it looks like> -> ok" or "-> wrong"], "faults": [{"tile": "<the picture file name
that shows it best>", "what": "<one sentence: what is wrong and where in the picture>"}]}]}
FAULT names at least one fault, each with one of this station's pictures. CLEAN has an empty faults list.
The program checks your answer before it counts it (walk_look.read_answer): your station answered once, CLEAN or
FAULT, a non-empty checked list, and each fault naming one of this station's pictures. An answer that breaks this form
is asked again in the same session; a second answer that breaks it stops this judge and tells the Conductor.
"""


def site_check(doc):
    """The quiet reading that walk_stage took with the tiles (look_stations.json `site`), judged by site_watch.judge
    against the walk's declared list. -> {state QUIET|BREACH|UNREAD, breaches, excused, unread, tick, maps}; a capture
    folder without a reading is UNREAD (no look judges a site nobody read)."""
    import site_watch as SW
    reading = doc.get("site")
    if not isinstance(reading, dict):
        return {"state": SW.UNREAD, "breaches": [], "excused": [], "tick": None, "maps": 0,
                "unread": ["%s holds no quiet reading (`site`): stage the walk again with walk_stage.py" % STATIONS_FILE]}
    try:
        j = SW.judge([reading], doc.get("declared") or list(WALK_DECLARED))
    except ValueError as e:
        return {"state": SW.UNREAD, "breaches": [], "excused": [], "tick": None, "maps": 0,
                "unread": ["the walk's declared list: %s" % e]}
    return {"state": j["state"], "breaches": SW.lines(j["breaches"]), "excused": SW.lines(j["excused"]),
            "unread": j["unread"][:10], "tick": reading.get("tick"), "maps": len(reading.get("maps") or [])}


def prompt(part, room):
    """-> one part's prompt: the brief, then its station's key, number, name, LOOK and TEST NOW lines and its pictures
    (paths in the room). Nothing else of the walk: no OPEN line, test row, bar or builder note."""
    pics = ([os.path.join(room, part["overview_room"])] if part.get("overview_room") else []) + [
        os.path.join(room, c["room"]) for c in part["crops"]]
    of = " (part %d of %d)" % (part["part"], part["parts"]) if part["parts"] > 1 else ""
    return "%s\nThe station%s:\n\nstation key: %s\nnumber: %s  name: %s\nLOOK: %s\nTEST NOW: %s\n%spictures:\n%s\n" % (
        BRIEF, of, part["key"], part["n"], part["name"], part["look"] or "(none)", part["test_now"] or "(none)",
        "site: %s\n" % part["site"] if part.get("site") else "", "\n".join("  " + x for x in pics) or "  (none)")


def site_line(site):
    """The quiet reading's line in each judge's prompt: the state, its tick and maps, and what the walk excuses."""
    if not isinstance(site, dict):
        return None
    return "the quiet reading taken with these pictures reads %s at tick %s over %s map(s) (no undeclared hostile, lord, " \
           "fire or downed colonist)%s" % (site.get("state"), site.get("tick"), site.get("maps"),
                                           "; excused: " + "; ".join(site["excused"]) if site.get("excused") else "")


# ------------------------------------------------------------------ the answer
def _norm_verdict(v):
    v = str(v or "").strip().upper()
    return v if v in ("CLEAN", "FAULT") else None


def read_answer(answer, part):
    """-> (verdict {verdict, seen, checked, faults: [{tile (room file), file, cells, what}]} or None, malformed [why]).
    The answer holds this part's station once; a fault names one of the part's own pictures; the verdict lists the parts
    it checked."""
    rows = answer.get("stations") if isinstance(answer, dict) else None
    if not isinstance(rows, list):
        return None, ["the answer holds no stations list (%s)" % (answer.get("malformed") if isinstance(answer, dict)
                                                                    else type(answer).__name__)]
    mine = [r for r in rows if isinstance(r, dict) and r.get("station") == part["key"]]
    bad = ["an entry names no station of this part: %r" % (r.get("station") if isinstance(r, dict) else r,)
           for r in rows if not (isinstance(r, dict) and r.get("station") == part["key"])]
    if len(mine) != 1:
        return None, bad + ["station %s is answered %d times, not once" % (part["key"], len(mine))]
    r = mine[0]
    v = _norm_verdict(r.get("verdict"))
    faults = r.get("faults") if isinstance(r.get("faults"), list) else None
    checked = [" ".join(str(c).split()) for c in r.get("checked") or [] if str(c).strip()] \
        if isinstance(r.get("checked"), list) else []
    if v is None or faults is None:
        return None, bad + ["station %s: verdict must be CLEAN or FAULT with a faults list" % part["key"]]
    if not checked:
        return None, bad + ["station %s: `checked` lists no part that was checked" % part["key"]]
    names = {}
    pics = [dict(c, file=part["files"][c["room"]]) for c in part["crops"]] + (
        [{"room": part["overview_room"], "name": "whole", "file": part["overview"], "rect": part["rect"]}]
        if part.get("overview_room") else [])
    for c in pics:
        for k in (c["room"], c["name"], os.path.splitext(c["room"])[0]):
            names[k] = c
    got = []
    for f in faults:
        tile = str((f or {}).get("tile") or "").strip() if isinstance(f, dict) else ""
        what = " ".join(str((f or {}).get("what") or "").split()) if isinstance(f, dict) else ""
        c = names.get(tile) or names.get(os.path.basename(tile)) or names.get(os.path.splitext(os.path.basename(tile))[0])
        if c is None or not what:
            bad.append("station %s: a fault must name one of its own pictures and say what is wrong (%r)" % (part["key"], f))
            continue
        # A walk-look fault is the user's close-zoom standard: what the owner would see is wrong at a glance, so it
        # stands on the player ground of refusal_grounds.py with no bar quote.
        got.append({"tile": c["room"], "file": c["file"], "cells": c.get("rect"), "what": what, "grounds": "player"})
    if v == "FAULT" and not got:
        bad.append("station %s: FAULT names no fault" % part["key"])
    if v == "CLEAN" and got:
        bad.append("station %s: CLEAN lists faults" % part["key"])
    if bad:
        return None, bad
    return {"verdict": v, "seen": " ".join(str(r.get("seen") or "").split()), "checked": checked, "faults": got}, []


def decide(doc, verdicts, missing, unopened=()):
    """-> {state, lines, faults}. READY only when every station has a verdict, none names a fault, no planned capture is
    absent and the judge opened every crop."""
    lines, faults = [], []
    for key, name in missing:
        lines.append("staging: %s: tile %s absent" % (key, name))
    for key, name in unopened:
        lines.append("look: %s: the judge never opened tile %s" % (key, name))
    for s in doc["stations"]:
        v = verdicts.get(s["key"])
        if v is None:
            lines.append("look: %s: no verdict" % s["key"])
            continue
        for f in v["faults"]:
            faults.append(dict(f, station=s["key"], n=s["n"]))
            lines.append("FAULT station %s %s: %s (tile %s, cells %s)" % (
                s["n"], s["key"], f["what"], f["file"], ",".join(str(c) for c in f.get("cells") or [])))
    return {"state": READY if not lines else NOT_READY, "lines": lines, "faults": faults}


# ------------------------------------------------------------------ the judge's launch
def _rooms():
    import judge_beside as JB
    return JB.look_rooms()


def _malformed_limit():
    import control_settings as CS
    return int(CS.setting("judge.malformed_limit"))


def _route(mod, model=None):
    """The look's route. The run's own ordered fix passes the mod's control off by one ordered_fix act named for
    walk_look (control.blocked_with_order), as judge_beside's card look does; the router then reads the same order
    (judge_beside.look_order). Raises judge_beside.Refused when control refuses the look."""
    import control as C
    import judge_beside as JB
    try:
        denied = C.blocked_with_order({"family": "card_look", "mod": mod}, "walk_look")
    except C.Unreadable as e:
        raise JB.Refused("the control store cannot be read: %s" % e) from e
    if denied:
        raise JB.Refused(denied)
    return JB.look_route(mod, KIND, model)


def launch_spec(room, model, effort=None):
    """-> {argv, env, cwd, mode}: a cold judge in `room`, with the Read tool only."""
    import judge_beside as JB
    spec = JB.judge_launch_spec(room, KIND, model, effort=effort)
    argv = list(spec["argv"])
    if argv and argv[0] in ("codex", "gemini"):
        argv += ["--tools", "Read"]
    else:
        argv += ["--allowedTools", "Read"]
    return dict(spec, argv=argv)


def _launch(spec, text, resume=None):
    """One judge process (judge_beside._judge_process: the provider door, the clean env, the transcript)."""
    import subprocess
    import judge_beside as JB
    import time_budget
    argv = list(spec["argv"]) + (["--resume", resume] if resume else [])
    return JB._judge_process(argv, spec["cwd"], spec["env"], text, subprocess.run, limit=time_budget.JUDGE_S)


def _opened(transcript, room):
    """-> the real paths that the judge's Read calls named, or None when the transcript cannot be read."""
    got = set()
    try:
        with open(transcript, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                m = o.get("message") if isinstance(o, dict) else None
                for b in (m or {}).get("content") or [] if isinstance(m, dict) else []:
                    if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Read":
                        p = (b.get("input") or {}).get("file_path")
                        if isinstance(p, str):
                            got.add(os.path.realpath(p if os.path.isabs(p) else os.path.join(room, p)))
    except OSError:
        return None
    return got


def _json_answer(result):
    import judge_beside as JB
    return JB._json_answer(result)


def _tokens(result, model):
    import judge_beside as JB
    t = JB.fork_spend(result, model=model)
    return t if isinstance(t, int) else None


def _stopped(kind, mod, checks):
    """-> the refusal text of an open stop of this walk judge kind on these checks (judge_malformed_stop), or None. A stop file
    that cannot be read is a stop: it is said in the text, never read as none."""
    import judge_malformed_stop as JMS
    import judge_beside as JB
    try:
        found = JMS.open_stops(mod or "walk", kind, checks=checks, store=JB.look_store())
    except (OSError, ValueError) as exc:
        return "the malformed-judge stop file cannot be read: %s" % exc
    return JMS.refusal(found[0]) if found else None


def _malformed_twice(kind, mod, checks, model, unread):
    """The second malformed answer of one walk judge: the Conductor's NEEDS CONDUCTOR line and the stop (judge_malformed_stop).
    A store or a log that cannot be written never ends the look: the stop's own record says so on stderr."""
    import judge_malformed_stop as JMS
    try:
        JMS.record(kind, mod or "walk", checks, model, [t for t, _bad in unread], "; ".join(unread[-1][1][:4]))
    except (OSError, ValueError) as exc:
        print("walk_look: the malformed-judge stop for %s could not be written: %s" % (",".join(checks), exc), file=sys.stderr)


def _judge_part(part, room, spec, launch, model, limit, mod=None):
    """One cold judge of one part of a station in its own room -> {verdict (or None), bad, session, tokens, asks, why,
    unopened}. An answer that cannot be read, or that comes before the judge opened every crop, is asked again in the
    same session (a provider with no resume gets the whole prompt again), up to `limit` more asks."""
    import judge_beside as JB
    text, resume = prompt(part, room), None
    out = {"verdict": None, "bad": ["not asked"], "session": None, "tokens": None, "asks": 0, "why": None, "unopened": []}
    can_resume = spec["argv"][:1] not in (["codex"], ["gemini"])
    paths = {c["room"]: os.path.realpath(os.path.join(room, c["room"])) for c in part["crops"]}
    opened, missed, good = set(), [], None
    unread = []                             # the text of each answer that could not be read: the second one stops the judge
    while out["asks"] <= limit:
        out["asks"] += 1
        try:
            result = launch(spec, text, resume=resume)
        except Exception as e:  # noqa: BLE001 - a judge process that fails is COULD NOT LOOK, named
            out["why"] = "the judge process failed: %s: %s" % (type(e).__name__, e)
            return out
        out["session"] = result.get("session_id")
        toks = _tokens(result, model)
        out["tokens"] = (out["tokens"] or 0) + toks if toks is not None else out["tokens"]
        resume = out["session"] if can_resume else None
        if resume is None:
            opened = set()                  # a new process saw none of the earlier reads
        tr = result.get("transcript")
        if tr and os.path.isfile(tr):
            outside = JB.check_look_transcript_in_room(tr, room)
            if outside:
                out["why"] = "the judge read outside its room: %s" % ", ".join(outside[:5])
                return out
            opened |= _opened(tr, room) or set()
        out["verdict"], out["bad"] = read_answer(_json_answer(result), part)
        if out["bad"]:
            unread.append((result.get("result") if isinstance(result.get("result"), str) else json.dumps(
                _json_answer(result), default=str), out["bad"]))
            if len(unread) == 2:            # the second malformed answer: told to the Conductor at once, never asked a third time
                _malformed_twice(KIND, mod, [part["key"]], model, unread)
                break
            text = ("Your answer could not be read: %s. Answer again with only the JSON object, this station once, each "
                    "fault naming one of its own pictures, and `checked` listing the parts you checked.\n"
                    % "; ".join(out["bad"][:6]))
        else:
            if not tr or not os.path.isfile(tr):
                out["why"] = "the judge gave no transcript: its reads cannot be checked"
                return out
            missed = [c for c in part["crops"] if paths[c["room"]] not in opened]
            good = (out["verdict"], missed)     # a later answer that cannot be read keeps this one's faults
            if not missed:
                break
            text = ("You answered before you opened %d of this station's pictures. Read each of them now with the Read "
                    "tool:\n%s\nThen answer again with the whole JSON object for this station, judging every picture.\n"
                    % (len(missed), "\n".join("  " + paths[c["room"]] for c in missed)))
        if resume is None:
            text = prompt(part, room) + "\n" + text
    if out["bad"] and good:
        (out["verdict"], missed), out["bad"] = good, []
    if out["bad"]:
        out["why"] = "the answer could not be read after %d ask(s): %s" % (out["asks"], "; ".join(out["bad"][:6]))
        if len(unread) >= 2:
            out["why"] += " (the Conductor is told; this judge is not asked again until the stop is lifted)"
        return out
    out["unopened"] = [(part["key"], "%s (%s)" % (c["name"], part["files"][c["room"]])) for c in missed]
    return out


def _merge(verdicts):
    """The parts' verdicts of one station -> one verdict: FAULT when any part names a fault."""
    return {"verdict": "FAULT" if any(v["verdict"] == "FAULT" for v in verdicts) else "CLEAN",
            "seen": " / ".join(v["seen"] for v in verdicts if v["seen"]),
            "checked": [c for v in verdicts for c in v["checked"]], "faults": [f for v in verdicts for f in v["faults"]]}


# ------------------------------------------------------------------ the passes, side by side
def _passes():
    import control_settings as CS
    return int(CS.setting("walk_look.passes"))


def _mem_available_kb():
    try:
        with open("/proc/meminfo", encoding="ascii") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1])
    except (OSError, ValueError, IndexError):
        return None
    return None


def pool_workers(passes, mem_kb=None):
    """-> how many judge processes run at once: WORKERS for each pass (the passes side by side), at most half of the
    free memory at JUDGE_MB each, at least one. Free memory that cannot be read: WORKERS, one pass's width."""
    free = _mem_available_kb() if mem_kb is None else mem_kb
    if free is None:
        return WORKERS
    return max(1, min(WORKERS * max(1, int(passes)), int(free / 2.0 / 1024 / JUDGE_MB)))


def _station_verdicts(doc, jobs, got, cut_why):
    """One pass's results -> (verdicts {station key: verdict}, unopened, could [(station key, why)], asks, tokens,
    sessions). A station whose captures could not be cut, or a part the judge could not answer, is could-not-look."""
    by_station, unopened, could, asks, tokens, sessions = {}, [], list(cut_why), 0, None, {}
    for (part, _room, _spec), o in zip(jobs, got):
        asks += o["asks"]
        sessions["%s#%d" % (part["key"], part["part"])] = o["session"]
        if o["tokens"] is not None:
            tokens = (tokens or 0) + o["tokens"]
        if o["why"]:
            could.append((part["key"], "%s (part %d of %d): %s" % (part["key"], part["part"], part["parts"], o["why"])))
            continue
        by_station.setdefault(part["key"], []).append(o["verdict"])
        unopened += o["unopened"]
    parts_of = {part["key"]: part["parts"] for part, _r, _s in jobs}
    verdicts = {}
    for key, parts in by_station.items():
        merged = _merge(parts)
        if len(parts) == parts_of[key] or merged["verdict"] == "FAULT":
            verdicts[key] = merged
    return verdicts, unopened, could, asks, tokens, sessions


def _pass_record(k, doc, missing, verdicts, unopened, could, asks, tokens, sessions):
    """-> one pass's record {pass, state, why, lines, faults, verdicts, could_not_look, asks, tokens, sessions}, decided
    as a look of one pass is: READY only with every station's verdict CLEAN, no capture absent and every crop opened."""
    d = decide(doc, verdicts, missing, unopened)
    rec = {"pass": k, "state": d["state"], "why": None, "lines": d["lines"],
           "faults": [dict(f, **{"pass": k}) for f in d["faults"]], "verdicts": verdicts,
           "could_not_look": [{"station": key, "pass": k, "why": w} for key, w in could],
           "asks": asks, "tokens": tokens, "sessions": sessions}
    if could:               # a station no judge of this pass could read: its faults stay unknown, never a pass
        rec["why"] = "; ".join(w for _key, w in could)
        rec["lines"] = [x for x in rec["lines"] if not x.endswith(": no verdict")] + [
            "look: COULD NOT LOOK at %s" % w for _key, w in could]
        if not (rec["faults"] or missing or unopened):
            rec["state"] = COULD_NOT_LOOK
    return rec


# ------------------------------------------------------------------ faults -> defects
KINDS = (
    ("mismatch", "thicker, thinner, another colour, texture or angle than the thing it belongs to; pasted on"),
    ("overrun", "sticks out past, shows from under, floats, ends in the wrong place or does not reach what it joins"),
    ("join", "a joint or join unlike its kind; cords that join one device in different ways"),
    ("art", "art unlike its neighbours of the same kind; a stray line or blob; a placeholder; a plain bar, square or box"),
    ("layering", "drawn over or under another thing wrongly; clipping"),
    ("placement", "faces, points or opens the wrong way, or sits on the wrong cell"),
    ("station", "contradicts the LOOK line, or would stop the TEST NOW step"),
)
KIND_KEYS = tuple(k for k, _ in KINDS)
GROUP_BRIEF = """You are a fresh reader. Judges looked at close pictures of one station of a RimWorld test map, each in
an independent pass, and each named faults. Some entries may come from the last look at this station (source L): a
look made before a fix, on pictures taken then. Each entry has an id, its source (a pass number or L), the cells of the
picture it names (x, z, width, height in map cells) and its words.

Group the entries into defects. A defect is one wrong thing that one fix mends: one object or part, wrong in one way.
Group by what each entry points at (the cells and the thing), not by how its words read: two entries that name the
same wrong thing in other words are one defect, also when they name neighbouring cells, and also when they come from
the same source (one pass may name one defect twice, for example the same mismatch at two corners of one wall); two
entries in the same cells that name different wrong things, needing two fixes, are two defects. An entry joins a
second defect only when its own words name two separate wrong things that need two fixes; never only because it
touches the other thing. For each defect give `thing` (a few plain words: the object and what is wrong with it) and
`kind`, one of these keys:
%s

Answer with only one JSON object and nothing else:
{"defects": [{"ids": ["<entry id>", ...], "thing": "<a few words>", "kind": "<kind key>"}]}
Every id appears in at least one defect. Use no tool.
""" % "\n".join("- %s: %s" % kv for kv in KINDS)


def _entries(faults, last=None):
    """The union's faults (each with its pass) and the last look's defects -> entries by station key:
    {station: [{id, src (pass number as text, or "L"), n, cells, file, what}]}, each source's entries in its order."""
    out, seen = {}, {}
    for f in faults:
        src = str(f.get("pass") or 1)
        key = f.get("station")
        i = seen[(key, src)] = seen.get((key, src), 0) + 1
        out.setdefault(key, []).append({"id": "%s-%d" % (src, i), "src": src, "n": f.get("n"),
                                        "cells": list(f.get("cells") or []), "file": f.get("file"),
                                        "what": f.get("what") or ""})
    for e in last or []:
        key = e.get("station")
        i = seen[(key, "L")] = seen.get((key, "L"), 0) + 1
        out.setdefault(key, []).append({"id": "L-%d" % i, "src": "L", "n": e.get("n"),
                                        "cells": list(e.get("cells") or []), "file": e.get("file"),
                                        "what": e.get("what") or ""})
    return out


def needs_reader(entries):
    """-> True when station and cell alone do not decide the station's defects: this look's entries come from more
    than one source (two passes, or a pass and the last look) and do not all lie in one cell with one entry per
    source."""
    new = [e for e in entries if e["src"] != "L"]
    srcs = {e["src"] for e in entries}
    if not new or len(srcs) == 1:
        return False
    one_cell = len({tuple(e["cells"]) for e in entries}) == 1
    per_src = max(sum(1 for e in entries if e["src"] == s) for s in srcs)
    return not (one_cell and per_src == 1)


def by_cells(entries):
    """-> groups of entry ids decided by station and cell alone: one source's entries are one defect each; else the
    entries of one crop cell are one defect."""
    if len({e["src"] for e in entries}) == 1:
        return [{"ids": [e["id"]]} for e in entries]
    cells = {}
    for e in entries:
        cells.setdefault(tuple(e["cells"]), []).append(e["id"])
    return [{"ids": ids} for ids in cells.values()]


def read_groups(answer, entries):
    """A reader's answer -> (groups [{ids, thing, kind}], None) or (None, why). Every id of the station is in a group;
    no group names an id the station does not have."""
    rows = answer.get("defects") if isinstance(answer, dict) else None
    if not isinstance(rows, list) or not rows:
        return None, "the answer holds no defects list"
    ids = {e["id"] for e in entries}
    got, used = [], set()
    for r in rows:
        if not isinstance(r, dict) or not isinstance(r.get("ids"), list) or not r["ids"]:
            return None, "a defect names no ids: %r" % (r,)
        bad = [x for x in r["ids"] if x not in ids]
        if bad:
            return None, "a defect names ids the station does not have: %s" % ", ".join(map(str, bad[:5]))
        thing = " ".join(str(r.get("thing") or "").split())
        if not thing:
            return None, "a defect has no thing: %r" % (r,)
        kind = str(r.get("kind") or "").strip().lower()
        got.append({"ids": list(dict.fromkeys(r["ids"])), "thing": thing, "kind": kind if kind in KIND_KEYS else None})
        used.update(r["ids"])
    if ids - used:
        return None, "ids in no defect: %s" % ", ".join(sorted(ids - used)[:8])
    return got, None


def group_prompt(st, entries):
    return "%s\nThe station: key %s, number %s, name %s\nLOOK: %s\nThe entries:\n%s\n" % (
        GROUP_BRIEF, st.get("key"), st.get("n"), st.get("name"), st.get("look") or "(none)",
        "\n".join(json.dumps({"id": e["id"], "source": e["src"], "cells": e["cells"], "words": e["what"]})
                  for e in entries))


def _defect(st, ents, grp):
    new = [e for e in ents if e["src"] != "L"]
    new.sort(key=lambda e: (int(e["src"]), e["id"]))
    passes = sorted({int(e["src"]) for e in new})
    cells_all = []
    for e in new:
        if e["cells"] not in cells_all:
            cells_all.append(e["cells"])
    return {"station": st["key"], "n": st.get("n"), "tile": new[0]["file"], "cells": new[0]["cells"],
            "cells_all": cells_all, "thing": grp.get("thing"), "kind": grp.get("kind"), "what": new[0]["what"],
            "words": [{"pass": int(e["src"]), "what": e["what"], "file": e["file"], "cells": e["cells"]} for e in new],
            "named_by": len(passes), "passes": passes, "carried": any(e["src"] == "L" for e in ents)}


def defects(doc, faults, passes, last=None, reader=None, workers=1):
    """The union's faults (each with its pass) and the last look's defects (entries of last_entries) -> (defects,
    grouping, carried). Each station is grouped by station and cell where that decides (needs_reader), else by
    `reader(station, entries)` -> (groups or None, why, tokens); a station whose reader fails is grouped by cell,
    named in grouping["by_cells_why"]. A group of last-look entries alone is a defect this look does not name."""
    from concurrent.futures import ThreadPoolExecutor
    ents = _entries(faults, last)
    stations = [s for s in doc["stations"] if s["key"] in ents]
    stations += [{"key": k, "n": (v[0].get("n") if v else None), "name": k} for k, v in ents.items()
                 if k not in {s["key"] for s in doc["stations"]}]
    grouping = {"by_reader": [], "by_cells": [], "by_cells_why": {}, "tokens": None}
    ask = [s for s in stations if reader is not None and needs_reader(ents[s["key"]])]

    def one(st):
        try:
            return reader(st, ents[st["key"]])
        except Exception as e:  # noqa: BLE001 - a reader that fails leaves its station grouped by cell, named
            return None, "%s: %s" % (type(e).__name__, e), None
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        read = dict(zip([s["key"] for s in ask], pool.map(one, ask)))
    out, still, last_n = [], set(), 0
    for st in stations:
        es = ents[st["key"]]
        by_id = {e["id"]: e for e in es}
        groups = None
        if st["key"] in read:
            groups, why, toks = read[st["key"]]
            if toks is not None:
                grouping["tokens"] = (grouping["tokens"] or 0) + toks
            if groups is None:
                grouping["by_cells_why"][st["key"]] = why
        if groups is None:
            groups = by_cells(es)
            grouping["by_cells"].append(st["key"])
        else:
            grouping["by_reader"].append(st["key"])
        for g in groups:
            members = [by_id[i] for i in g["ids"]]
            if any(e["src"] != "L" for e in members):
                out.append(_defect(st, members, g))
                still.update(e["id"] for e in members if e["src"] == "L")
    last_n = sum(1 for es in ents.values() for e in es if e["src"] == "L")
    carried = None if last is None else {"last_defects": last_n, "still_named": len(still),
                                         "not_named": last_n - len(still)}
    return out, grouping, carried


def order(defs):
    """The builder's fix list order: the defects of most passes first, then by kind (KINDS order, unread kinds last),
    then by station."""
    rank = {k: i for i, k in enumerate(KIND_KEYS)}
    return sorted(defs, key=lambda d: (-d["named_by"], rank.get(d.get("kind"), len(rank)),
                                       int(d.get("n") or 0), str(d["station"])))


def defect_line(d, passes):
    return "DEFECT station %s %s [named by %d of %d: pass %s]%s: %s%s (tile %s, cells %s)" % (
        d.get("n"), d["station"], d["named_by"], passes, ",".join(str(p) for p in d["passes"]),
        " %s" % d["kind"] if d.get("kind") else "", ("%s: " % d["thing"]) if d.get("thing") else "", d["what"],
        d["tile"], ",".join(str(c) for c in d.get("cells") or []))


def kind_lines(defs):
    """One line per kind of the defects: its stations, to be checked at their sibling stations."""
    by = {}
    for d in defs:
        if d.get("kind"):
            by.setdefault(d["kind"], []).append(d)
    out = []
    for k in KIND_KEYS:
        if k in by:
            ns = sorted({str(d.get("n")) for d in by[k]}, key=lambda x: (len(x), x))
            out.append("KIND %s (%s): %d defect(s) at station(s) %s; check this kind at their sibling stations too" % (
                k, dict(KINDS)[k], len(by[k]), ", ".join(ns)))
    return out


def counts(defs):
    """-> {named_by (text): number of defects}."""
    c = {}
    for d in defs:
        c[str(d["named_by"])] = c.get(str(d["named_by"]), 0) + 1
    return c


def look_summary(rec):
    """-> the one line that states a look's size: its defects by named_by and the last look's defects it still names.
    Never a fault count to set beside another look's. A record with no `defects` is a one-pass look (or a staging fault):
    its FAULT lines read as one defect each."""
    rec = rec or {}
    if isinstance(rec.get("defects"), list):
        n, p = len(rec["defects"]), int(rec.get("passes") or 1)
        c = rec.get("named_by") or counts(rec["defects"])
        text = "%d defect(s)%s" % (n, (" (named by %s)" % ", ".join(
            "%s of %d: %d" % (k, p, c.get(str(k), 0)) for k in range(p, 0, -1))) if n and p > 1 else (
            " of one pass" if p == 1 else ""))
    else:
        f = sum(1 for x in rec.get("lines") or [] if str(x).startswith("FAULT station"))
        text = ("%d defect(s) of one pass" % f) if f else "%d line(s)" % len(rec.get("lines") or [])
    ca = rec.get("carried")
    if isinstance(ca, dict) and ca.get("last_defects") is not None:
        text += "; %d of the last look's %d defect(s) still named" % (ca.get("still_named") or 0, ca["last_defects"])
    cnl = rec.get("could_not_look")
    if cnl:
        text += "; COULD NOT LOOK at %d station-pass(es)" % len(cnl)
    return text


# ------------------------------------------------------------------ the last landed look
LAST_GLOB = os.path.join("design", "concepts", "%s", "version", "walk_brief", "walk_look_arrival_*.json")
_FAULT_LINE = re.compile(r"^FAULT station (\S+) (\S+): (.*) \(tile (\S+), cells ([\d,]+)\)$")


def last_entries(rec):
    """A landed look record -> its defects as entries [{station, n, cells, file, what}]: its `defects` when it has
    them, else its FAULT lines (a one-pass look: each fault one defect)."""
    if isinstance(rec.get("defects"), list):
        return [{"station": d.get("station"), "n": d.get("n"), "cells": d.get("cells") or [], "file": d.get("tile"),
                 "what": d.get("thing") or d.get("what") or ""} for d in rec["defects"] if isinstance(d, dict)]
    out = []
    for x in rec.get("lines") or []:
        m = _FAULT_LINE.match(str(x))
        if m:
            out.append({"station": m.group(2), "n": m.group(1), "cells": [int(c) for c in m.group(5).split(",") if c],
                        "file": m.group(4), "what": m.group(3)})
    return out


def last_look(root, mod):
    """-> {path, state, at, sha, entries} of the newest landed walk look record of mod (the highest arrival), or None
    when the mod has none. A record that cannot be read is None too, named in `why` of the caller's record."""
    import glob
    best = None
    for p in glob.glob(os.path.join(root, LAST_GLOB % mod)):
        m = re.search(r"walk_look_arrival_(\d+)\.json$", p)
        if m and (best is None or int(m.group(1)) > best[0]):
            best = (int(m.group(1)), p)
    if best is None:
        return None
    with open(best[1], encoding="utf-8") as f:
        rec = json.load(f)
    return {"path": os.path.relpath(best[1], root), "state": rec.get("state"), "at": rec.get("at"),
            "sha": rec.get("sha"), "entries": last_entries(rec)}


def _reader(launch, model, effort, limit, rooms, mod=None):
    """-> reader(station, entries) for defects(): one cold process per station in an empty room, asked again up to
    `limit` times on an answer that read_groups refuses -> (groups or None, why, tokens)."""
    def read(st, entries):
        stopped = _stopped(GROUP_KIND, mod, [st["key"]])
        if stopped:
            return None, "the reader is stopped: %s" % stopped, None
        room = tempfile.mkdtemp(prefix="walk_look_group_%s_" % _safe(st["key"]), dir=rooms)
        try:
            spec = launch_spec(room, model, effort=effort)
            text, why, toks, unread = group_prompt(st, entries), None, None, []
            for _ in range(limit + 1):
                result = launch(spec, text)
                t = _tokens(result, model)
                toks = (toks or 0) + t if t is not None else toks
                groups, why = read_groups(_json_answer(result), entries)
                if groups is not None:
                    return groups, None, toks
                unread.append((result.get("result") if isinstance(result.get("result"), str) else json.dumps(
                    _json_answer(result), default=str), [why]))
                if len(unread) == 2:
                    _malformed_twice(GROUP_KIND, mod, [st["key"]], model, unread)
                    break
                text = group_prompt(st, entries) + "\nAn earlier answer could not be read: %s. Answer again.\n" % why
            return None, "the reader's answer could not be read: %s" % why, toks
        finally:
            shutil.rmtree(room, ignore_errors=True)
    return read


# How long a look whose captures are on disk waits for a judge route that the router withholds for ROOM (a machine at
# its load line, no free slot), and how often it asks again. A RouteWait for another cause (the user's hold, a ./pipe
# stop) is not waited for: no wait ends it. FlowWorks, 2026-12-14 5:26 AM PST, waited 52 min for a game, staged and
# captured 15 min on ArchSmall, then read COULD NOT LOOK at once because Archmagi stood 0.15 over its line of 17.5 and
# SteveDesktop had no free slot; the captures were left unjudged and the mod queued for a game again.
# budget: danger=the look's unit holds a game while it waits for room that never comes; evidence=none of a wait that never ended, the cost is a held game (all five games were held with two mods waiting, 2026-12-14); longest=4189s (the longest unbroken spell of room refusals in the maturation ticks.jsonl on Archmagi, 16 spells from 2026-12-06 to 2026-12-14, begun 2026-12-13 6:12 PM PST)
ROUTE_WAIT_S = 41890
ROUTE_ASK_S = 60
ROOM_CAUSE = re.compile(r"at or over the machine's line|no free \S+ slots?|no room")


def _route_with_room(route, mod, model, route_wait=None):
    """-> (the route, seconds waited). Asks `route` again while it raises judge_beside.RouteWait for room (ROOM_CAUSE), up to ROUTE_WAIT_S
    (`route_wait`: {"limit_s", "step_s", "sleep", "clock"} for a test); then the last RouteWait goes up, with the time
    waited in its text. Any other refusal goes up at once: it never ends by itself."""
    import judge_beside as JB
    w = dict(route_wait or {})
    limit, step = w.get("limit_s", ROUTE_WAIT_S), w.get("step_s", ROUTE_ASK_S)
    sleep, clock = w.get("sleep", time.sleep), w.get("clock", time.monotonic)
    t0 = clock()
    while True:
        try:
            return route(mod, model=model), int(clock() - t0)
        except JB.RouteWait as e:
            if not ROOM_CAUSE.search(str(e)):
                raise
            waited = clock() - t0
            if waited + step > limit:
                raise JB.RouteWait("%s (asked again for %d s, the limit ROUTE_WAIT_S is %d s)" % (e, waited, limit))
            sleep(step)


def judge(folder, *, mod=None, model=None, launch=None, route=None, workers=None, passes=None, reader=None,
          last=False, route_wait=None):
    """Judge the walk's captures in `folder` in `passes` (default: the store's walk_look.passes) independent passes:
    each station cut into crops once, one cold judge per part of at most PART_CROPS crops and per pass, each in a room
    that holds only that part's pictures; the passes' faults grouped into defects with the last landed look of `mod`
    (`last`: False reads it from the repo, None reads none, else entries of last_entries) -> the record (also
    folder/walk_look.json and .md)."""
    from concurrent.futures import ThreadPoolExecutor
    launch = launch or _launch
    route = route or _route
    rec = {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "folder": folder, "mod": mod,
           "state": COULD_NOT_LOOK, "why": None, "lines": [], "faults": [], "verdicts": {}, "model": None,
           "sessions": {}, "session": None, "tokens": None, "asks": 0, "crop": [CROP_W, CROP_H], "show_ppc": SHOW_PPC,
           "passes": None, "pass_states": [], "pass_records": [], "defects": [], "named_by": {}, "could_not_look": [],
           "carried": None, "last": None, "grouping": None}
    try:
        with open(os.path.join(folder, STATIONS_FILE), encoding="utf-8") as f:
            doc = json.load(f)
        if not isinstance(doc, dict) or not isinstance(doc.get("stations"), list) or not doc["stations"]:
            raise ValueError("no stations")
    except (OSError, ValueError) as e:
        rec["why"] = "%s cannot be read: %s" % (os.path.join(folder, STATIONS_FILE), e)
        return _finish(folder, rec, None)
    rec["mod"] = mod = mod or "+".join(dict.fromkeys(str(s.get("mod")) for s in doc["stations"] if s.get("mod"))) or "walk"
    rec["site"] = site = site_check(doc)
    if site["state"] != "QUIET":        # before any judge is started: a site that was not quiet, or not read, is no look
        if site["state"] == "BREACH":
            rec.update(state=NOT_READY, site_breach=True, lines=["SITE: %s" % b for b in site["breaches"]],
                       why="SITE: the walk's site was not quiet when its tiles were taken (%s); no judge was started"
                       % "; ".join(site["breaches"][:4]))
        else:
            rec["why"] = "the quiet reading of the walk's site is not complete: %s" % "; ".join(site["unread"][:4])
        return _finish(folder, rec, doc)
    try:
        passes = int(passes or _passes())
    except Exception as e:  # noqa: BLE001 - a store that cannot say how many passes is COULD NOT LOOK, named
        rec["why"] = "the number of passes cannot be read (walk_look.passes): %s" % e
        return _finish(folder, rec, doc)
    rec["passes"] = passes
    stopped = _stopped(KIND, mod, [str(st.get("key")) for st in doc["stations"]])
    if stopped:                 # a judge that answered malformed twice on a station of this walk: no spend until the Conductor lifts it
        rec["why"] = stopped
        return _finish(folder, rec, doc)
    have = present(folder, doc)
    rec["tiles"] = {k: have[k] for k in ("files", "planned")}
    if not have["files"]:
        rec.update(state=NOT_READY, lines=["staging: %s: tile %s absent" % m for m in have["missing"]],
                   why="no tile picture on disk")
        return _finish(folder, rec, doc)
    try:
        routed, rec["route_waited_s"] = _route_with_room(route, mod, model, route_wait)
    except Exception as e:  # noqa: BLE001 - a route that cannot be had is COULD NOT LOOK, named
        rec["why"] = "no judge route: %s" % e
        return _finish(folder, rec, doc)
    if not routed.get("model") and not model:
        import role_models as RM
        model = RM.model("judge")
    rec["model"] = routed.get("model") or model
    if last is False:
        try:
            lk = last_look(REPO, mod)
        except (OSError, ValueError) as e:
            lk = {"path": None, "entries": None, "why": "the last look record cannot be read: %s" % e}
        rec["last"] = {k: v for k, v in (lk or {}).items() if k != "entries"} or None
        last = (lk or {}).get("entries")
    rooms = _rooms()
    os.makedirs(rooms, mode=0o700, exist_ok=True)
    made, jobs, why = [], [], []
    try:
        for st in doc["stations"]:
            cut = tempfile.mkdtemp(prefix="walk_look_cut_", dir=rooms)
            made.append(cut)
            cs, files = [], {}
            try:
                for t in st["tiles"]:
                    if os.path.isfile(t["path"]) and os.path.getsize(t["path"]) > 0:
                        for c in cut_again(t["path"], t["rect"], doc.get("padding", PADDING), cut, t["name"]):
                            cs.append(c)
                            files[c["room"]] = t["file"]
            except (OSError, MemoryError, ValueError, ImportError) as e:
                why.append((st["key"], "%s: its captures cannot be cut: %s: %s" % (st["key"], type(e).__name__, e)))
                continue
            if not cs:
                continue
            groups = [cs[i:i + PART_CROPS] for i in range(0, len(cs), PART_CROPS)]
            ov = os.path.join(folder, st["overview"]) if st.get("overview") else None
            for k in range(1, passes + 1):
                for i, group in enumerate(groups, 1):
                    room = tempfile.mkdtemp(prefix="walk_look_%s_p%d_%02d_%d_" % (_safe(mod), k, int(st["n"]), i),
                                            dir=rooms)
                    made.append(room)
                    for c in group:
                        shutil.copyfile(os.path.join(cut, c["room"]), os.path.join(room, c["room"]))
                    part = {"key": st["key"], "n": st["n"], "name": st["name"], "look": st["look"],
                            "test_now": st["test_now"], "rect": st["rect"], "overview": st.get("overview"),
                            "crops": group, "files": files, "part": i, "parts": len(groups), "pass": k,
                            "site": site_line(rec.get("site"))}
                    if ov and os.path.isfile(ov):
                        part["overview_room"] = "whole" + (os.path.splitext(ov)[1] or ".png")
                        shutil.copyfile(ov, os.path.join(room, part["overview_room"]))
                    jobs.append((part, room, launch_spec(room, rec["model"], effort=routed.get("effort"))))
        limit = _malformed_limit()
        width = max(1, workers or pool_workers(passes))
        with ThreadPoolExecutor(max_workers=width) as pool:
            got = list(pool.map(lambda j: _judge_part(j[0], j[1], j[2], launch, rec["model"], limit, mod), jobs))
        for k in range(1, passes + 1):
            mine = [(j, o) for j, o in zip(jobs, got) if j[0]["pass"] == k]
            v, unopened, could, asks, tokens, sessions = _station_verdicts(
                doc, [j for j, _o in mine], [o for _j, o in mine], why)
            if passes > 1:
                unopened = [(key, "%s in pass %d of %d" % (name, k, passes)) for key, name in unopened]
                could = [(key, "%s in pass %d of %d" % (w, k, passes)) for key, w in could]
            rec["pass_records"].append(_pass_record(k, doc, have["missing"], v, unopened, could, asks, tokens,
                                                    sessions))
        return _union(folder, rec, doc, have, passes, last, reader if reader is not None else _reader(
            launch, rec["model"], routed.get("effort"), limit, rooms, mod), width)
    finally:
        for room in made:
            shutil.rmtree(room, ignore_errors=True)


def _union(folder, rec, doc, have, passes, last, reader, width):
    """The passes' records -> the look's record: READY only when every pass reads READY; the defects of the union in
    the builder's order, then the KIND lines and every pass's could-not-look, unopened and no-verdict lines."""
    prs = rec["pass_records"]
    rec["pass_states"] = [p["state"] for p in prs]
    for p in prs:
        rec["asks"] += p["asks"]
        if p["tokens"] is not None:
            rec["tokens"] = (rec["tokens"] or 0) + p["tokens"]
        rec["sessions"].update({("%s@%d" % (k, p["pass"]) if passes > 1 else k): v for k, v in p["sessions"].items()})
    rec["session"] = next((v for p in prs for v in p["sessions"].values() if v), None)
    rec["faults"] = [f for p in prs for f in p["faults"]]
    rec["could_not_look"] = [c for p in prs for c in p["could_not_look"]]
    verdicts = {}
    for s in doc["stations"]:
        by = {p["pass"]: p["verdicts"].get(s["key"]) for p in prs}
        got = [v for v in by.values() if v]
        if not got:
            continue
        verdicts[s["key"]] = {
            "verdict": "FAULT" if any(v["verdict"] == "FAULT" for v in got) else (
                "CLEAN" if len(got) == passes else "NOT ALL PASSES READ"),
            "by_pass": {str(k): (v or {}).get("verdict") for k, v in by.items()},
            "seen": next((v["seen"] for v in got if v["seen"]), ""),
            "checked": [c for v in got for c in v["checked"]], "faults": [f for v in got for f in v["faults"]]}
    rec["verdicts"] = verdicts
    defs, grouping, carried = defects(doc, rec["faults"], passes, last=last, reader=reader, workers=width)
    if grouping.get("tokens") is not None:
        rec["tokens"] = (rec["tokens"] or 0) + grouping["tokens"]
    defs = order(defs)
    rec.update(defects=defs, named_by=counts(defs), grouping=grouping, carried=carried)
    if all(s == READY for s in rec["pass_states"]) and rec["pass_states"]:
        rec["state"] = READY
    elif any(s == NOT_READY for s in rec["pass_states"]):
        rec["state"] = NOT_READY
    else:
        rec["state"] = COULD_NOT_LOOK
    rest = []
    for p in prs:
        for x in p["lines"]:
            if x.startswith(("FAULT station", "staging: ")):
                continue
            x += " (pass %d of %d)" % (p["pass"], passes) if passes > 1 and x.endswith(": no verdict") else ""
            if x not in rest:
                rest.append(x)
    rec["lines"] = (["staging: %s: tile %s absent" % m for m in have["missing"]]
                    + [defect_line(d, passes) for d in defs] + kind_lines(defs) + rest)
    whys = [p["why"] for p in prs if p["why"]]
    rec["why"] = "; ".join(dict.fromkeys(whys)) or None
    return _finish(folder, rec, doc)


def _finish(folder, rec, doc):
    try:
        with open(os.path.join(folder, RECORD), "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=1, default=str)
        with open(os.path.join(folder, TABLE), "w", encoding="utf-8") as f:
            f.write(table(rec, doc))
    except OSError as e:
        rec["write_error"] = str(e)
    return rec


def table(rec, doc):
    """-> walk_look.md: the state and the look's size, one row per station (number, key, verdict, each pass's verdict,
    what the judge saw), then the defects in the builder's order."""
    out = ["# Walk look: %s" % rec["state"], "",
           "%s | judge %s | %s pass(es) | session %s | %s weighted tokens | %s" % (
               rec["at"], rec.get("model"), rec.get("passes"), rec.get("session"), rec.get("tokens"), rec.get("folder")),
           "", look_summary(rec), ""]
    if rec.get("why"):
        out += ["Why: %s" % rec["why"], ""]
    out += ["| n | station | verdict | by pass | seen |", "|---|---|---|---|---|"]
    for s in (doc or {}).get("stations") or []:
        v = rec["verdicts"].get(s["key"]) or {}
        out.append("| %s | %s | %s | %s | %s |" % (
            s["n"], s["key"], v.get("verdict") or "no verdict",
            " ".join("%s:%s" % (k, x or "-") for k, x in sorted((v.get("by_pass") or {}).items())) or "-",
            (v.get("seen") or "").replace("|", "/")))
    if rec.get("defects"):
        out += ["", "## Defects (most passes first)", "", "| n | station | named by | kind | thing | words (pass: what) | tile, cells |",
                "|---|---|---|---|---|---|---|"]
        for d in rec["defects"]:
            out.append("| %s | %s | %s of %s (%s) | %s | %s | %s | %s %s |" % (
                d.get("n"), d["station"], d["named_by"], rec.get("passes"), ",".join(str(p) for p in d["passes"]),
                d.get("kind") or "-", (d.get("thing") or "-").replace("|", "/"),
                "<br>".join("%s: %s" % (w["pass"], w["what"]) for w in d["words"]).replace("|", "/"),
                d["tile"], ",".join(str(c) for c in d.get("cells") or [])))
    if rec.get("lines"):
        out += ["", "Not ready:"] + ["- %s" % x for x in rec["lines"]]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="walk_look.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    j = sub.add_parser("judge", help="judge the tiles of a capture folder that walk_stage.py wrote")
    j.add_argument("folder")
    j.add_argument("--mod", default=None)
    j.add_argument("--model", default=None, help="default: the judge role's model in the control store")
    j.add_argument("--passes", type=int, default=None, help="default: walk_look.passes of the control store")
    a = ap.parse_args(argv)
    rec = judge(os.path.abspath(a.folder), mod=a.mod, model=a.model, passes=a.passes)
    t = rec.get("tiles") or {}
    print("walk look: %s of %s planned capture picture(s) on disk; crops of %s x %s cells at %s px a cell; judge %s; "
          "%s pass(es); %s ask(s); %s weighted tokens" % (t.get("files"), t.get("planned"), CROP_W, CROP_H, SHOW_PPC,
                                                          rec.get("model"), rec.get("passes"), rec.get("asks"),
                                                          rec.get("tokens")))
    for line in rec.get("lines") or []:
        print(line)
    print("%s: %s%s | %s" % (rec["state"], look_summary(rec), (": %s" % rec["why"]) if rec.get("why") else "",
                             os.path.join(a.folder, TABLE)))
    return EXIT[rec["state"]]


if __name__ == "__main__":
    sys.exit(main())
