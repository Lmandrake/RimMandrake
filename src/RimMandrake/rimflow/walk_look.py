#!/usr/bin/env python3
"""walk_look.py - a fresh judge looks at close tiles of every walk station before the walk reaches the user.

    python3 src/RimMandrake/rimflow/walk_look.py judge <capture folder> [--mod <Mod>] [--model <model>]

Page: design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md (the promises and the proof on the real tiles).
Tests: selftest_walk_look.py. Line: RIMMANDRAKE_GIVE_NO_WALK_TO_HIM_BEFORE_A_JUDGE_LOOKED_CLOSE.

The user, 3:05 PM PST 2026-12-13, at station 1 of the Gimme Some Slack walk: "station 1 clearly has bad ends added to
the cable that don't look right, should not have been shown to me like this. ... COME ON! You can check this stuff
easily. ... NO MORE. Go and take your own screenshots on each item RIGHT NOW, ON THIS VERY WALKTHROUGH, and capture your
own evidence and then judge it. This isn't what I'm for, ok?"

walk_stage.py captures each station in tiles of at most CAPTURE_W by CAPTURE_H cells at a measured CAPTURE_PPC
(plan(); the bridge phase takes them) and writes look_stations.json into the capture folder. `judge` cuts each capture
into crops of CROP_W by CROP_H cells shown at SHOW_PPC, puts each station's crops (in parts of at most PART_CROPS) and
its whole picture into rooms outside the repo, starts one cold judge (Read only) per part with the station's LOOK and
TEST NOW lines, and reads one verdict per part. READY only when every station has a verdict, no verdict names a fault,
every planned capture is on disk and the judge opened every crop. It writes walk_look.json and walk_look.md beside the
captures. Exit 0 READY, 1 NOT READY (faults), 2 COULD NOT LOOK. It needs no game, no pipe switch and no
judge_look_scenes.json: a pipe hold on the user's walk game does not refuse it.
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


def plan(stations, sx, sz):
    """stations: [{key, mod, n, name, rect, look, test_now, overview?}] -> the look_stations document: each station with
    its captures (`tiles`: {name, rect, file (relative to the capture folder)}), its rect cut to the sx x sz map first,
    and its whole-station picture (`overview`, relative to the capture folder) when it has one."""
    out = []
    for i, s in enumerate(stations, 1):
        n = s.get("n") or i
        folder = "/".join([TILE_DIR] + ([_safe(s["mod"])] if s.get("joint") else []) + ["%02d_%s" % (int(n), _safe(s["name"]))])
        rc = _clamp(s["rect"], sx, sz)
        ts = []
        for t in tiles(rc) if rc else []:
            name = "t%02d_x%d_z%d" % (len(ts), t[0], t[1])
            ts.append({"name": name, "rect": list(t), "file": folder + "/" + name + ".png"})     # "/": python.exe writes it
        out.append({"key": s.get("key") or s["name"], "mod": s.get("mod"), "n": n, "name": s["name"],
                    "rect": list(s["rect"]), "look": s.get("look") or "", "test_now": s.get("test_now") or "",
                    "overview": s.get("overview"), "tiles": ts, "off_map": rc is None})
    return {"capture": [CAPTURE_W, CAPTURE_H], "padding": PADDING, "ppc": CAPTURE_PPC, "stations": out}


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
about 192 pixels a cell). A large station is judged in parts: judge what your pictures show. The game is paused. Read
every picture with the Read tool, then answer. Use no other tool and read nothing outside this folder.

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
under another, a joint unlike its neighbours), it is wrong: the owner decides what was intended, not you. Ordinary
RimWorld art drawn as the base game draws it is not a fault. Both the floating text signs and the small wooden
signboard markers on the ground (each carrying RimWorld's red forbidden X and a 'norm' quality label, placed as the
walk's in-save signs) are the walk's own signs and are never a fault. The base game's own pawn draws are never a fault:
the soft dark shadow under a standing pawn, a pawn's name label under its feet, the labels of pawns that share a cell
or stand side by side touching or running together, and no name label on a pawn in the air (the base game draws none
while a pawn flies). Dirt, rubble, plants and terrain are not faults
unless they hide the station's subject. A wish for a nicer colour or a better layout
is not a fault: name only what looks wrong.

Answer with only one JSON object and nothing else:
{"stations": [{"station": "<station key>", "verdict": "CLEAN" or "FAULT", "seen": "<one sentence: what the station
shows>", "checked": ["<part>: <what it looks like> -> ok" or "-> wrong"], "faults": [{"tile": "<the picture file name
that shows it best>", "what": "<one sentence: what is wrong and where in the picture>"}]}]}
FAULT names at least one fault, each with one of this station's pictures. CLEAN has an empty faults list.
"""


def prompt(part, room):
    """-> one part's prompt: the brief, then its station's key, number, name, LOOK and TEST NOW lines and its pictures
    (paths in the room). Nothing else of the walk: no OPEN line, test row, bar or builder note."""
    pics = ([os.path.join(room, part["overview_room"])] if part.get("overview_room") else []) + [
        os.path.join(room, c["room"]) for c in part["crops"]]
    of = " (part %d of %d)" % (part["part"], part["parts"]) if part["parts"] > 1 else ""
    return "%s\nThe station%s:\n\nstation key: %s\nnumber: %s  name: %s\nLOOK: %s\nTEST NOW: %s\npictures:\n%s\n" % (
        BRIEF, of, part["key"], part["n"], part["name"], part["look"] or "(none)", part["test_now"] or "(none)",
        "\n".join("  " + x for x in pics) or "  (none)")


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
        got.append({"tile": c["room"], "file": c["file"], "cells": c.get("rect"), "what": what})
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
    import judge_beside as JB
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


def _judge_part(part, room, spec, launch, model, limit):
    """One cold judge of one part of a station in its own room -> {verdict (or None), bad, session, tokens, asks, why,
    unopened}."""
    text, resume = prompt(part, room), None
    out = {"verdict": None, "bad": ["not asked"], "session": None, "tokens": None, "asks": 0, "why": None, "unopened": []}
    result = None
    while out["bad"] and out["asks"] <= limit:
        out["asks"] += 1
        try:
            result = launch(spec, text, resume=resume)
        except Exception as e:  # noqa: BLE001 - a judge process that fails is COULD NOT LOOK, named
            out["why"] = "the judge process failed: %s: %s" % (type(e).__name__, e)
            return out
        out["session"] = result.get("session_id")
        toks = _tokens(result, model)
        out["tokens"] = (out["tokens"] or 0) + toks if toks is not None else out["tokens"]
        out["verdict"], out["bad"] = read_answer(_json_answer(result), part)
        if out["bad"]:
            resume = out["session"] if spec["argv"][:1] not in (["codex"], ["gemini"]) else None
            text = ("Your answer could not be read: %s. Answer again with only the JSON object, this station once, each "
                    "fault naming one of its own pictures, and `checked` listing the parts you checked.\n"
                    % "; ".join(out["bad"][:6]))
            if resume is None:
                text = prompt(part, room) + "\n" + text
    if out["bad"]:
        out["why"] = "the answer could not be read after %d ask(s): %s" % (out["asks"], "; ".join(out["bad"][:6]))
        return out
    import judge_beside as JB
    tr = result.get("transcript")
    if not tr or not os.path.isfile(tr):
        out["why"] = "the judge gave no transcript: its reads cannot be checked"
        return out
    outside = JB.check_look_transcript_in_room(tr, room)
    if outside:
        out["why"] = "the judge read outside its room: %s" % ", ".join(outside[:5])
        return out
    opened = _opened(tr, room) or set()
    out["unopened"] = [(part["key"], "%s (%s)" % (c["name"], part["files"][c["room"]])) for c in part["crops"]
                       if os.path.realpath(os.path.join(room, c["room"])) not in opened]
    return out


def _merge(verdicts):
    """The parts' verdicts of one station -> one verdict: FAULT when any part names a fault."""
    return {"verdict": "FAULT" if any(v["verdict"] == "FAULT" for v in verdicts) else "CLEAN",
            "seen": " / ".join(v["seen"] for v in verdicts if v["seen"]),
            "checked": [c for v in verdicts for c in v["checked"]], "faults": [f for v in verdicts for f in v["faults"]]}


def judge(folder, *, mod=None, model=None, launch=None, route=None, workers=None):
    """Judge the walk's captures in `folder`: each station cut into crops, one cold judge per part of at most PART_CROPS
    crops, each in a room that holds only that part's pictures -> the record (also folder/walk_look.json and .md)."""
    from concurrent.futures import ThreadPoolExecutor
    launch = launch or _launch
    route = route or _route
    rec = {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "folder": folder, "mod": mod,
           "state": COULD_NOT_LOOK, "why": None, "lines": [], "faults": [], "verdicts": {}, "model": None,
           "sessions": {}, "session": None, "tokens": None, "asks": 0, "crop": [CROP_W, CROP_H], "show_ppc": SHOW_PPC}
    try:
        with open(os.path.join(folder, STATIONS_FILE), encoding="utf-8") as f:
            doc = json.load(f)
        if not isinstance(doc, dict) or not isinstance(doc.get("stations"), list) or not doc["stations"]:
            raise ValueError("no stations")
    except (OSError, ValueError) as e:
        rec["why"] = "%s cannot be read: %s" % (os.path.join(folder, STATIONS_FILE), e)
        return _finish(folder, rec, None)
    rec["mod"] = mod = mod or "+".join(dict.fromkeys(str(s.get("mod")) for s in doc["stations"] if s.get("mod"))) or "walk"
    have = present(folder, doc)
    rec["tiles"] = {k: have[k] for k in ("files", "planned")}
    if not have["files"]:
        rec.update(state=NOT_READY, lines=["staging: %s: tile %s absent" % m for m in have["missing"]],
                   why="no tile picture on disk")
        return _finish(folder, rec, doc)
    try:
        routed = route(mod, model=model)
    except Exception as e:  # noqa: BLE001 - a route that cannot be had is COULD NOT LOOK, named
        rec["why"] = "no judge route: %s" % e
        return _finish(folder, rec, doc)
    if not routed.get("model") and not model:
        import role_models as RM
        model = RM.model("judge")
    rec["model"] = routed.get("model") or model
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
                why.append("%s: its captures cannot be cut: %s: %s" % (st["key"], type(e).__name__, e))
                continue
            if not cs:
                continue
            groups = [cs[i:i + PART_CROPS] for i in range(0, len(cs), PART_CROPS)]
            ov = os.path.join(folder, st["overview"]) if st.get("overview") else None
            for i, group in enumerate(groups, 1):
                room = tempfile.mkdtemp(prefix="walk_look_%s_%02d_%d_" % (_safe(mod), int(st["n"]), i), dir=rooms)
                made.append(room)
                for c in group:
                    shutil.copyfile(os.path.join(cut, c["room"]), os.path.join(room, c["room"]))
                part = {"key": st["key"], "n": st["n"], "name": st["name"], "look": st["look"],
                        "test_now": st["test_now"], "rect": st["rect"], "overview": st.get("overview"),
                        "crops": group, "files": files, "part": i, "parts": len(groups)}
                if ov and os.path.isfile(ov):
                    part["overview_room"] = "whole" + (os.path.splitext(ov)[1] or ".png")
                    shutil.copyfile(ov, os.path.join(room, part["overview_room"]))
                jobs.append((part, room, launch_spec(room, rec["model"], effort=routed.get("effort"))))
        limit = _malformed_limit()
        with ThreadPoolExecutor(max_workers=max(1, workers or WORKERS)) as pool:
            got = list(pool.map(lambda j: _judge_part(j[0], j[1], j[2], launch, rec["model"], limit), jobs))
        by_station, unopened = {}, []
        for (part, _room, _spec), o in zip(jobs, got):
            rec["asks"] += o["asks"]
            rec["sessions"]["%s#%d" % (part["key"], part["part"])] = o["session"]
            if o["tokens"] is not None:
                rec["tokens"] = (rec["tokens"] or 0) + o["tokens"]
            if o["why"]:
                why.append("%s (part %d of %d): %s" % (part["key"], part["part"], part["parts"], o["why"]))
                continue
            by_station.setdefault(part["key"], []).append(o["verdict"])
            unopened += o["unopened"]
        rec["session"] = next((v for v in rec["sessions"].values() if v), None)
        parts_of = {}
        for part, _r, _s in jobs:
            parts_of[part["key"]] = part["parts"]
        verdicts = {}
        for key, parts in by_station.items():
            merged = _merge(parts)
            if len(parts) == parts_of[key] or merged["verdict"] == "FAULT":
                verdicts[key] = merged
        rec["verdicts"] = verdicts
        rec.update(decide(doc, verdicts, have["missing"], unopened))
        if why:                 # a station no judge could read: its faults stay unknown, never a pass
            rec["why"] = "; ".join(why)
            seen = [x for x in rec["lines"] if not x.endswith(": no verdict")]
            rec["lines"] = seen + ["look: COULD NOT LOOK at %s" % w for w in why]
            if not (rec["faults"] or have["missing"] or unopened):
                rec["state"] = COULD_NOT_LOOK
        return _finish(folder, rec, doc)
    finally:
        for room in made:
            shutil.rmtree(room, ignore_errors=True)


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
    """-> walk_look.md: the state, then one row per station (number, key, verdict, what the judge saw, its faults)."""
    out = ["# Walk look: %s" % rec["state"], "",
           "%s | judge %s | session %s | %s weighted tokens | %s" % (
               rec["at"], rec.get("model"), rec.get("session"), rec.get("tokens"), rec.get("folder")), ""]
    if rec.get("why"):
        out += ["Why: %s" % rec["why"], ""]
    out += ["| n | station | verdict | seen | faults (tile: what) |", "|---|---|---|---|---|"]
    for s in (doc or {}).get("stations") or []:
        v = rec["verdicts"].get(s["key"]) or {}
        faults = "<br>".join("%s cells %s: %s" % (f["file"], ",".join(str(c) for c in f.get("cells") or []), f["what"])
                             for f in v.get("faults") or []) or "-"
        out.append("| %s | %s | %s | %s | %s |" % (s["n"], s["key"], v.get("verdict") or "no verdict",
                                                   (v.get("seen") or "").replace("|", "/"), faults.replace("|", "/")))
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
    a = ap.parse_args(argv)
    rec = judge(os.path.abspath(a.folder), mod=a.mod, model=a.model)
    t = rec.get("tiles") or {}
    print("walk look: %s of %s planned capture picture(s) on disk; crops of %s x %s cells at %s px a cell; judge %s; "
          "%s ask(s); %s weighted tokens" % (t.get("files"), t.get("planned"), CROP_W, CROP_H, SHOW_PPC, rec.get("model"),
                                             rec.get("asks"), rec.get("tokens")))
    for line in rec.get("lines") or []:
        print(line)
    print("%s%s | %s" % (rec["state"], (": %s" % rec["why"]) if rec.get("why") else "",
                         os.path.join(a.folder, TABLE)))
    return EXIT[rec["state"]]


if __name__ == "__main__":
    sys.exit(main())
