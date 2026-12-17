#!/usr/bin/env python3
"""selftest_walk_look.py - the promises of design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md, offline.

No game and no model: the judge is a fake launch that writes a transcript and answers JSON. Each test is named for its
promise.
"""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
# a twice-malformed judge writes a stop to the look store and a line to the Conductor log: both go to temporary files here
_ISOLATE = tempfile.mkdtemp(prefix="st_walk_look_store_")
os.environ["RM_CARDS_LOOK_STORE"] = os.path.join(_ISOLATE, "looks")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(_ISOLATE, "conductor_log.md")
import walk_look as WL  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, (": " + detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


STATIONS = [
    {"key": "ground_cords_modern", "mod": "M", "n": 1, "name": "ground_cords_modern", "rect": [16, 30, 18, 9],
     "look": "Does the Modern live end match its cord colour?", "test_now": "Compare the blue cord and its live cut end.",
     "open": ["SECRET_OPEN_LINE the fray is orange"]},
    {"key": "shock_floor", "mod": "M", "n": 7, "name": "shock_floor", "rect": [154, 72, 20, 9],
     "look": "Does the live floor zap?", "test_now": "Draft a colonist over each strip."},
]


def _folder(d, stations=STATIONS, drop=()):
    """A capture folder as walk_stage writes it: look_stations.json and a picture for each planned tile, less `drop`."""
    doc = WL.plan(stations, 250, 250)
    for st in doc["stations"]:
        for t in st["tiles"]:
            if t["name"] in drop:
                continue
            p = os.path.join(d, t["file"])
            os.makedirs(os.path.dirname(p), exist_ok=True)
            _capture(p, t["rect"], doc["padding"])
    import site_watch
    doc["site"] = site_watch.quiet_fixture()       # walk_stage's quiet reading of a quiet walk site
    WL.write_stations(d, doc)
    return doc


PPC = 8         # the fixtures' captures: 8 px a cell, shown to the fake judge at SHOW (a small picture, a fast test)
SHOW = 16


def _colour(i, j):
    return ((i * 7) % 256, (j * 11) % 256, 90)


def _capture(path, rect, padding):
    """A capture picture of `rect` with `padding` cells around it, PPC px a cell, each cell coloured by its cell."""
    from PIL import Image
    x, z, w, h = rect
    p = padding
    im = Image.new("RGB", ((w + 2 * p) * PPC, (h + 2 * p) * PPC))
    for i in range(x - p, x + w + p):
        for j in range(z - p, z + h + p):
            px, py = (i - (x - p)) * PPC, ((z + h + p) - 1 - j) * PPC
            im.paste(_colour(i, j), (px, py, px + PPC, py + PPC))
    im.save(path)


class FakeJudge:
    """A judge launch: reads every tile of the room (a transcript of Read calls) and answers `answer(doc, room)`."""

    def __init__(self, answer, read_all=True, outside=None):
        self.answer, self.read_all, self.outside, self.calls, self.keys = answer, read_all, outside, [], {}

    def __call__(self, spec, prompt, resume=None):
        self.calls.append({"spec": spec, "prompt": prompt, "resume": resume})
        room = spec["cwd"]
        lines = []
        tiles = []
        for root, _dirs, files in os.walk(room):
            for f in sorted(files):
                if f.endswith(".png"):
                    tiles.append(os.path.join(root, f))
        self.calls[-1]["skipped"] = [] if self.read_all else tiles[1:]
        if not self.read_all:
            tiles = tiles[:1]
        if self.outside:
            tiles.append(self.outside)
        for i, p in enumerate(tiles):
            lines.append({"type": "assistant", "timestamp": "2999-01-01T00:00:00Z",   # after any real file: an outside file is never "made here" (WSL rewrites /etc/hostname at each boot)
                          "message": {"id": "m%d" % i, "content": [
                              {"type": "tool_use", "id": "u%d" % i, "name": "Read", "input": {"file_path": p}}]}})
        tr = os.path.join(spec["cwd"] + ".transcript.jsonl")
        with open(tr, "w", encoding="utf-8") as f:
            f.write("\n".join(json.dumps(x) for x in lines) + "\n")
        ans = self.answer(len(self.calls))
        self.keys["sess-%d" % len(self.calls)] = set(re.findall(r"^station key: (.+)$", prompt, re.M)) or self.keys.get(
            resume, set())
        if isinstance(ans, dict):           # one judge per station: it answers for the station its prompt names
            keys = set(re.findall(r"^station key: (.+)$", prompt, re.M)) or self.keys.get(resume, set())
            ans = dict(ans, stations=[x for x in ans["stations"] if x.get("station") in keys])
        return {"result": ans if isinstance(ans, str) else json.dumps(ans), "session_id": "sess-%d" % len(self.calls),
                "transcript": tr, "usage": {"input_tokens": 10, "output_tokens": 5, "cache_read_input_tokens": 0,
                                            "cache_creation_input_tokens": 0}, "modelUsage": {"claude-opus-5-5": {}}}


def _route(*_a, **_kw):
    return {"provider": "Claude", "model": "opus", "effort": "high", "bound": False}


def _clean(doc):
    return {"stations": [{"station": s["key"], "verdict": "CLEAN", "seen": "cords on sand", "checked": ["each cord end: ok"],
                          "faults": []} for s in doc["stations"]]}


def _judge(d, judge, *, route=_route, **kw):
    """One look on folder d. The tests of one pass's mechanics pin passes=1; the tests of the passes give their own."""
    kw.setdefault("passes", 1)
    kw.setdefault("last", None)
    out = io.StringIO()
    rooms = tempfile.mkdtemp(prefix="st_walk_look_rooms_")
    try:       # a store of its own for each look: a stop that one test's planted malformed judge sets must not refuse the next
        with contextlib.redirect_stdout(out), patch.object(WL, "_rooms", return_value=rooms), \
                patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": tempfile.mkdtemp(prefix="looks_", dir=_ISOLATE)}), \
                patch.object(WL, "SHOW_PPC", SHOW):
            rec = WL.judge(d, mod="M", launch=judge, route=route, workers=1, **kw)
    finally:
        shutil.rmtree(rooms, ignore_errors=True)
    return rec, out.getvalue()


def t_a_station_is_cut_into_close_tiles():
    ts = WL.tiles([16, 124, 66, 40])
    cells = set()
    dup = 0
    for x, z, w, h in ts:
        for i in range(x, x + w):
            for j in range(z, z + h):
                dup += (i, j) in cells
                cells.add((i, j))
    want = {(i, j) for i in range(16, 82) for j in range(124, 164)}
    check("a_station_is_cut_into_close_tiles",
          cells == want and dup == 0 and all(w <= WL.CAPTURE_W and h <= WL.CAPTURE_H for _x, _z, w, h in ts)
          and ts[0] == (16, 124, 12, 9) and len(ts) == 30, "%d tiles, dup %d, first %s" % (len(ts), dup, ts[:1]))
    check("a_small_rect_is_one_tile", WL.tiles([3, 4, 5, 2]) == [(3, 4, 5, 2)], str(WL.tiles([3, 4, 5, 2])))
    doc = WL.plan([dict(STATIONS[0], rect=[245, 30, 18, 9])], 250, 250)
    check("a_tile_plan_cuts_the_rect_to_the_map",
          [t["rect"] for t in doc["stations"][0]["tiles"]] == [[245, 30, 5, 9]],
          str(doc["stations"][0]["tiles"]))


def t_a_capture_is_cut_into_crops_shown_close():
    """Each capture is cut into CROP_W x CROP_H-cell crops with up to one cell of border inside the capture, scaled to
    SHOW_PPC: every cell center matches the capture (screen-up is +z)."""
    from PIL import Image
    with tempfile.TemporaryDirectory(prefix="st_walk_look_crop_") as d:
        cap = os.path.join(d, "cap.png")
        _capture(cap, [10, 20, 12, 9], 1)
        got = WL.crops(cap, [10, 20, 12, 9], 1, d, "t00", show_ppc=SHOW)
        expected = [[x, z, 4, 3] for z in (20, 23, 26) for x in (10, 14, 18)]
        rects = [crop["rect"] for crop in got]
        check("a_capture_is_cut_into_crops_shown_close", rects == expected,
              "rects=%s expected=%s" % (rects, expected))
        for crop, (x, z, w, h) in zip(got, expected):
            with Image.open(os.path.join(d, crop["room"])) as picture:
                im = picture.convert("RGB")
            size = ((w + 2) * SHOW, (h + 2) * SHOW)
            check("crop_size_at_%d_%d" % (x, z), im.size == size and crop["ppc_seen"] == SHOW,
                  "size=%s expected=%s ppc_seen=%s" % (im.size, size, crop["ppc_seen"]))
            if im.size != size:
                continue
            actual = [im.getpixel((col * SHOW + SHOW // 2, row * SHOW + SHOW // 2))
                      for row in range(h + 2) for col in range(w + 2)]
            colors = [_colour(x - 1 + col, z + h - row)
                      for row in range(h + 2) for col in range(w + 2)]
            check("crop_pixels_at_%d_%d" % (x, z), actual == colors,
                  "cell centers differ from the capture")
        tiny = os.path.join(d, "tiny.png")
        _capture(tiny, [10, 20, 1, 1], 0)
        default_got = WL.crops(tiny, [10, 20, 1, 1], 0, d, "def")
        with Image.open(os.path.join(d, default_got[0]["room"])) as default_im:
            default_size = default_im.size
        check("default_crops_show_at_192_px_per_cell",
              len(default_got) == 1 and default_size == (192, 192) and default_got[0]["ppc_seen"] == 192.0,
              "got=%s size=%s" % (default_got, default_size))


def t_a_cut_that_runs_out_of_memory_is_cut_again():
    """A capture whose cut fails for want of memory (OSError ENOMEM or MemoryError) is cut again after a wait, so the
    station still gets its verdict; a cut that never gets memory, or fails for any other cause, is COULD NOT LOOK named."""
    import errno
    real, sleeps = WL.crops, []

    def flaky(fail, times):
        n = {"calls": 0}

        def cut(*a, **kw):
            n["calls"] += 1
            if n["calls"] <= times:
                raise fail
            return real(*a, **kw)
        return cut, n
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d)
        for label, fail in (("enomem", OSError(errno.ENOMEM, "Cannot allocate memory")), ("memoryerror", MemoryError())):
            cut, n = flaky(fail, 1)
            with patch.object(WL, "crops", cut), patch.object(WL, "_sleep", sleeps.append):
                rec, _ = _judge(d, FakeJudge(lambda k: _clean(doc)))
            check("a_cut_that_runs_out_of_memory_is_cut_again_" + label,
                  rec["state"] == WL.READY and set(rec["verdicts"]) == {s["key"] for s in doc["stations"]}
                  and len(sleeps) == 1,
                  "%s %s sleeps=%s" % (rec["state"], rec.get("why"), sleeps))
            del sleeps[:]
        cut, n = flaky(OSError(errno.ENOMEM, "Cannot allocate memory"), 10 ** 6)
        with patch.object(WL, "crops", cut), patch.object(WL, "_sleep", sleeps.append):
            rec, _ = _judge(d, FakeJudge(lambda k: _clean(doc)))
        check("a_cut_that_never_gets_memory_is_could_not_look",
              rec["state"] == WL.COULD_NOT_LOOK and "cannot be cut" in (rec.get("why") or "")
              and n["calls"] == len(doc["stations"]) * WL.CUT_TRIES and len(sleeps) == n["calls"] - len(doc["stations"]),
              "%s %s calls=%d sleeps=%d" % (rec["state"], rec.get("why"), n["calls"], len(sleeps)))
        del sleeps[:]
        cut, n = flaky(OSError(errno.ENOENT, "gone"), 1)
        with patch.object(WL, "crops", cut), patch.object(WL, "_sleep", sleeps.append):
            rec, _ = _judge(d, FakeJudge(lambda k: _clean(doc)))
        check("a_cut_that_fails_for_another_cause_is_not_cut_again",
              rec["state"] == WL.COULD_NOT_LOOK and n["calls"] >= 1 and sleeps == [],
              "%s calls=%d sleeps=%s" % (rec["state"], n["calls"], sleeps))


def t_the_count_is_the_count_of_files():
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d, drop=("t01_x28_z30",))
        n_plan = sum(len(s["tiles"]) for s in doc["stations"])
        got = WL.present(d, doc)
        check("the_count_is_the_count_of_files", got["files"] == n_plan - 1 and got["planned"] == n_plan,
              str({k: got[k] for k in ("files", "planned")}))
        import walk_stage as WS
        check("the_capture_line_counts_files_on_disk",
              WS.capture_line({"a": os.path.join(d, "nope.png"), "b": doc["stations"][0]["tiles"][0]["path"]}, got)
              .startswith("1 station picture(s) on disk"), WS.capture_line({"a": "/nope"}, got))


def t_the_bridge_phase_takes_the_close_tiles():
    """walk_stage._stage, with a fake game from the load to the end: one picture per station, the planned tiles of each
    station (one withheld by the game), look_stations.json beside them, and the capture line counted on disk."""
    import walk_stage as WS
    with tempfile.TemporaryDirectory(prefix="st_walk_look_bridge_") as d:
        shots = os.path.join(d, "game_shots")
        os.makedirs(shots)
        asked = []

        def call(tool, **kw):
            if tool == "jawa/first_exception":
                return {"state": "NONE_SEEN"}
            if tool == "rimworld/load_game_ready":
                return {"success": True}
            if tool == "jawa/companion_handshake":
                return {"game": {"programState": "Playing", "save": "S"}}
            if tool == "jawa/list_things":
                return {"success": True, "countMatched": 3}
            if tool == "jawa/list_pawns":
                return {"pawns": []}
            if tool == "rimworld/get_game_info":
                return {"ticksGame": 100}
            if tool == "jawa/window_list_close":
                return {"success": True, "windows": []}
            if tool == "jawa/map_info":
                return {"sizeX": 250, "sizeZ": 250}
            if tool == "rimworld/screenshot_cell_rect":
                root = float(kw.get("rootSize") or 24)
                ppc = WL.CAPTURE_PPC * 0.5 * 24 / root        # the current zoom gives half the capture's px per cell
                asked.append((kw["fileName"].split("_t")[0], kw["x"], kw["z"], kw["width"], kw["height"], ppc))
                reply = {"success": True, "appliedRootSize": root, "paddedRect": {"width": kw["width"], "height": kw["height"]},
                         "clipRect": {"width": kw["width"] * ppc, "height": kw["height"] * ppc}}
                if kw["fileName"].startswith("walklook_") and "t01_x28_z30" in kw["fileName"]:
                    return dict(reply, path=os.path.join(shots, "never_written.png"))
                p = os.path.join(shots, kw["fileName"] + ".png")
                with open(p, "wb") as f:
                    f.write(b"png")
                return dict(reply, path=p)
            return {"success": True}

        stations = [{"name": s["name"], "rect": s["rect"]} for s in STATIONS]
        look = WS.look_entries({"stations": stations}, [dict(s, mod="M") for s in STATIONS])
        job = {"do": "stage", "action": "load", "save": "S", "stations": stations, "mod": "M", "labels": [],
               "look": look, "out": d}
        res, steps = {"steps": []}, []
        WS._stage(job, call, res, lambda name, what: steps.append((name, what)))
        doc = json.load(open(os.path.join(d, WL.STATIONS_FILE), encoding="utf-8"))
        planned = sum(len(s["tiles"]) for s in doc["stations"])
        line = dict(steps).get("capture", "")
        shot_tiles = [a for a in asked if a[0].startswith("walklook") and abs(a[5] - WL.CAPTURE_PPC * 0.5) > 1]
        check("the_bridge_phase_takes_the_close_tiles",
              res.get("ok") is True and planned == len(WL.tiles([16, 30, 18, 9])) + len(WL.tiles([154, 72, 20, 9]))
              and res.get("tiles") == {"files": planned - 1, "planned": planned}
              and line == "2 station picture(s) on disk; %d of %d close tile picture(s) on disk" % (planned - 1, planned)
              and shot_tiles and all(abs(a[5] - WL.CAPTURE_PPC) < 1 for a in shot_tiles)
              and shot_tiles[0][1:5] == (16 - WL.PADDING, 30 - WL.PADDING, WL.CAPTURE_W + 2 * WL.PADDING,
                                         WL.CAPTURE_H + 2 * WL.PADDING)
              and doc["stations"][0]["look"] == STATIONS[0]["look"]
              and doc["stations"][0]["overview"] == "ground_cords_modern.png",
              "res=%s line=%r asked=%s" % ({k: res.get(k) for k in ("ok", "step", "why", "tiles")}, line, asked))


def t_a_route_withheld_for_room_is_asked_again():
    """A machine at its load line or a full slot count ends by itself: the look, whose captures are on disk, asks the
    router again and judges; a refusal that never ends by itself, and a wait past the limit, read COULD NOT LOOK."""
    import judge_beside as JB

    def judge(spec, text, resume=None):
        return {"returncode": 0, "text": "", "session": "s"}

    def fake_wait(limit=41890):
        now, slept = [0.0], []

        def sleep(s):
            slept.append(s)
            now[0] += s
        return {"limit_s": limit, "step_s": 60, "sleep": sleep, "clock": lambda: now[0]}, slept

    with tempfile.TemporaryDirectory() as d:
        doc = _folder(d)
        asked = []

        def opens_third(*_a, **_kw):
            asked.append(1)
            if len(asked) < 3:
                raise JB.RouteWait("Archmagi: 1.26 per CPU is at or over the machine's line")
            return _route()
        w, slept = fake_wait()
        fj = FakeJudge(lambda n: _clean(doc))
        rec, _ = _judge(d, fj, route=opens_third, route_wait=w)
        check("a route withheld for room is asked again, and the look goes on to judge",
              len(asked) == 3 and slept == [60, 60] and rec.get("route_waited_s") == 120
              and rec["state"] == WL.READY and len(fj.calls) == len(doc["stations"]),
              str((len(asked), slept, rec["state"], len(fj.calls), rec.get("why"))))
    with tempfile.TemporaryDirectory() as d:
        _folder(d)
        asked = []

        def never(*_a, **_kw):
            asked.append(1)
            raise JB.RouteWait("no free Claude slots")
        w, slept = fake_wait(limit=180)
        rec = WL.judge(d, mod="M", launch=judge, route=never, workers=1, passes=1, last=None, route_wait=w)
        check("a route withheld past the limit reads COULD NOT LOOK and names the wait",
              rec["state"] == WL.COULD_NOT_LOOK and "no free Claude slots" in rec["why"] and "ROUTE_WAIT_S" in rec["why"]
              and slept == [60, 60, 60] and len(asked) == 4, str((rec["state"], rec["why"], slept)))
    with tempfile.TemporaryDirectory() as d:
        _folder(d)
        asked = []

        def fault(*_a, **_kw):
            asked.append(1)
            raise JB.Refused("refused: unknown model x")
        w, slept = fake_wait()
        rec = WL.judge(d, mod="M", launch=judge, route=fault, workers=1, passes=1, last=None, route_wait=w)
        check("a refusal that never ends by itself is not waited for",
              rec["state"] == WL.COULD_NOT_LOOK and len(asked) == 1 and slept == [], str((rec["state"], asked, slept)))
    with tempfile.TemporaryDirectory() as d:
        _folder(d)
        asked = []

        def held(*_a, **_kw):
            asked.append(1)
            raise JB.RouteWait("HELD BY OWNER (mod:M): his hold")
        w, slept = fake_wait()
        rec = WL.judge(d, mod="M", launch=judge, route=held, workers=1, passes=1, last=None, route_wait=w)
        check("a hold or a stop, which no wait ends, is not waited for",
              rec["state"] == WL.COULD_NOT_LOOK and len(asked) == 1 and slept == [] and "HELD BY OWNER" in rec["why"],
              str((rec["state"], asked, slept)))


def t_an_absent_capture_is_a_staging_fault():
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d, drop=("t01_x28_z30",))
        rec, text = _judge(d, FakeJudge(lambda n: _clean(doc)))
        check("an_absent_capture_is_a_staging_fault",
              rec["state"] == WL.NOT_READY and any("staging: ground_cords_modern: tile t01_x28_z30 absent" in f
                                                   for f in rec["lines"]), str(rec.get("lines")))


def t_the_judge_sees_only_the_pictures_and_the_lines():
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d)
        with open(os.path.join(d, "walk_stage.json"), "w") as f:
            f.write('{"secret": "SECRET_RECORD"}')
        fj = FakeJudge(lambda n: _clean(doc))
        rooms = tempfile.mkdtemp(prefix="st_walk_look_rooms_")
        seen_rooms = []

        def spy(spec, prompt, resume=None):
            seen_rooms.append(sorted(os.path.relpath(os.path.join(r, f), spec["cwd"])
                                     for r, _d, fs in os.walk(spec["cwd"]) for f in fs))
            return fj(spec, prompt, resume)
        try:
            with contextlib.redirect_stdout(io.StringIO()), patch.object(WL, "_rooms", return_value=rooms), \
                    patch.object(WL, "SHOW_PPC", SHOW):
                WL.judge(d, mod="M", launch=spy, route=_route, workers=1, passes=1, last=None)
        finally:
            shutil.rmtree(rooms, ignore_errors=True)
        repo = os.path.realpath(WL.REPO)
        want = [sorted("%s_c%02d_x%d_z%d.png" % (t["name"], k, c[0], c[1]) for t in s["tiles"]
                       for k, c in enumerate(WL.tiles(t["rect"], WL.CROP_W, WL.CROP_H))) for s in doc["stations"]]
        check("each_station_has_its_own_room_of_its_own_tiles",
              seen_rooms == want and all(not os.path.realpath(c["spec"]["cwd"]).startswith(repo + os.sep)
                                         for c in fj.calls), "%s want %s" % (seen_rooms, want))
        prompt = fj.calls[0]["prompt"]
        check("the_prompt_holds_look_and_test_now_and_no_open",
              "Does the Modern live end match its cord colour?" in prompt and "Compare the blue cord" in prompt
              and "Draft a colonist" not in prompt and "SECRET_OPEN_LINE" not in prompt and "SECRET_RECORD" not in prompt,
              prompt[-400:])
        argv = fj.calls[0]["spec"]["argv"]
        check("the_judge_starts_cold_with_read_only",
              "--resume" not in argv and "--fork-session" not in argv and all(c["resume"] is None for c in fj.calls)
              and argv[argv.index("--allowedTools") + 1] == "Read", str(argv))
        check("the_judge_env_holds_no_builder_vars",
              not any(k.startswith(("RM_DETACHED_", "CLAUDE_CODE_", "RIMFLOW_")) for k in fj.calls[0]["spec"]["env"]),
              str(fj.calls[0]["spec"]["env"]))
        with open(os.path.join(d, "whole.png"), "wb") as f:
            f.write(b"png whole")
        doc["stations"][0]["overview"] = "whole.png"
        WL.write_stations(d, doc)
        fj = FakeJudge(lambda n: _clean(doc))
        rec, _ = _judge(d, fj)
        check("the_whole_station_picture_goes_with_its_tiles",
              rec["state"] == WL.READY and "whole.png" in fj.calls[0]["prompt"].split("pictures:")[-1]
              and "whole.png" not in fj.calls[1]["prompt"].split("pictures:")[-1], str(rec.get("lines")))
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d2:
        doc2 = _folder(d2)
        rec, _ = _judge(d2, FakeJudge(lambda n: _clean(doc2), outside="/etc/hostname"))
        check("a_judge_that_read_outside_its_room_could_not_look",
              rec["state"] == WL.COULD_NOT_LOOK and "outside" in rec["why"], str(rec.get("why")))


def t_ready_only_with_every_verdict_and_no_fault():
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d)
        rec, _ = _judge(d, FakeJudge(lambda n: _clean(doc)))
        check("ready_on_every_verdict_clean", rec["state"] == WL.READY and rec["faults"] == [], str(rec.get("lines")))

        def one_fault(n):
            a = _clean(doc)
            a["stations"][0] = {"station": "ground_cords_modern", "verdict": "FAULT", "seen": "a cord",
                                "checked": ["the cut end: wrong"], "faults": [{"tile": "t00_x16_z30_c00_x16_z30.png", "what": "the cut end is a bright stub"}]}
            return a
        rec, _ = _judge(d, FakeJudge(one_fault))
        check("a_fault_is_not_ready",
              rec["state"] == WL.NOT_READY and rec["faults"][0]["file"].endswith("t00_x16_z30.png")
              and rec["faults"][0]["cells"] == [16, 30, 4, 3]
              and "the cut end is a bright stub" in rec["faults"][0]["what"], str(rec.get("faults")))

        def missing_station(n):
            a = _clean(doc)
            a["stations"] = a["stations"][:1]
            return a
        rec, _ = _judge(d, FakeJudge(missing_station))
        check("a_station_with_no_verdict_is_not_ready",
              rec["state"] == WL.COULD_NOT_LOOK and any("shock_floor" in x for x in rec["lines"]),
              str(rec.get("lines")))

        def wrong_tile(n):
            a = _clean(doc)
            a["stations"][1] = {"station": "shock_floor", "verdict": "FAULT", "seen": "x", "checked": ["mat: wrong"],
                                "faults": [{"tile": "t00_x16_z30_c00_x16_z30.png", "what": "bad"}]}
            return a
        fj = FakeJudge(wrong_tile)
        rec, _ = _judge(d, fj)
        check("a_fault_on_another_stations_tile_is_asked_again_then_could_not_look",
              rec["state"] == WL.COULD_NOT_LOOK and len(fj.calls) == 1 + 2        # the second malformed answer ends the asking (judge_malformed_stop)
              and "shock_floor" in rec["why"], "%s calls=%d" % (rec.get("why"), len(fj.calls)))

        fj = FakeJudge(lambda n: "not json" if n == 1 else _clean(doc))
        rec, _ = _judge(d, fj)
        check("a_malformed_answer_is_asked_again",
              rec["state"] == WL.READY and len(fj.calls) == 3 and fj.calls[1]["resume"] == "sess-1",
              "%s calls=%d" % (rec.get("why"), len(fj.calls)))

        def missing_tile(n):
            a = one_fault(n)
            del a["stations"][0]["faults"][0]["tile"]
            return a

        fj = FakeJudge(missing_tile)
        with patch.object(WL, "_malformed_limit", return_value=2):
            rec, _ = _judge(d, fj)
        check("a_fault_without_a_tile_is_retried_then_could_not_look",
              rec["state"] == WL.COULD_NOT_LOOK and "ground_cords_modern" in rec["why"]
              and [c["resume"] for c in fj.calls] == [None, "sess-1", None],
              "%s resumes=%s" % (rec.get("why"), [c["resume"] for c in fj.calls]))

        def unchecked(n):
            a = _clean(doc)
            if n == 1:
                a["stations"][0]["checked"] = []
            return a
        fj = FakeJudge(unchecked)
        rec, _ = _judge(d, fj)
        check("a_verdict_that_lists_no_checked_part_is_asked_again",
              rec["state"] == WL.READY and len(fj.calls) == 3 and fj.calls[1]["resume"] == "sess-1",
              "%s calls=%d" % (rec.get("why"), len(fj.calls)))

        def one_fault_one_blind(n):
            a = one_fault(n)
            a["stations"][1]["verdict"] = "MAYBE"
            return a
        rec, _ = _judge(d, FakeJudge(one_fault_one_blind))
        check("a_fault_still_shows_when_another_station_could_not_be_read",
              rec["state"] == WL.NOT_READY and rec["faults"] and any("COULD NOT LOOK at shock_floor" in x
                                                                    for x in rec["lines"]), str(rec.get("lines")))

        with tempfile.TemporaryDirectory(prefix="st_walk_look_parts_") as split:
            split_doc = _folder(split, stations=STATIONS[:1])

            station = split_doc["stations"][0]
            station["overview"] = "station.png"
            _capture(os.path.join(split, station["overview"]), station["rect"], 0)
            WL.write_stations(split, split_doc)
            crop_names = [
                "%s_c%02d_x%d_z%d.png" % (tile["name"], k, x, z)
                for tile in station["tiles"]
                for k, (x, z, _, _) in enumerate(WL.tiles(tile["rect"], WL.CROP_W, WL.CROP_H))
            ]
            part_size = len(crop_names) - 1
            rooms = []

            def fault_then_unreadable(n):
                return one_fault(n) if n == 1 else "not json"

            fj = FakeJudge(fault_then_unreadable)

            def inspect_room(spec, prompt, resume=None):
                if resume is None:
                    rooms.append(sorted(os.path.relpath(os.path.join(root, f), spec["cwd"])
                                        for root, _, files in os.walk(spec["cwd"]) for f in files))
                return fj(spec, prompt, resume)

            with patch.object(WL, "PART_CROPS", part_size):
                rec, _ = _judge(split, inspect_room)
            want = [sorted(crop_names[:part_size] + ["whole.png"]),
                    sorted(crop_names[part_size:] + ["whole.png"])]
            check("each_part_room_has_only_its_crops_and_the_station_overview",
                  rooms == want, "rooms=%s want=%s" % (rooms, want))
            check("a_fault_survives_an_unreadable_part_of_the_same_station",
                  rec["state"] == WL.NOT_READY and len(rec["faults"]) == 1
                  and rec["faults"][0]["station"] == "ground_cords_modern"
                  and rec["faults"][0]["cells"] == [16, 30, 4, 3]
                  and any("COULD NOT LOOK at ground_cords_modern (part 2 of 2)" in x for x in rec["lines"]),
                  str(rec["lines"]))

            fj = FakeJudge(lambda n: _clean(split_doc) if n == 1 else "not json")
            with patch.object(WL, "PART_CROPS", part_size), patch.object(WL, "_malformed_limit", return_value=2):
                rec, _ = _judge(split, fj)
            check("a_clean_part_does_not_cover_an_unreadable_part_of_the_same_station",
                  rec["state"] == WL.COULD_NOT_LOOK
                  and "ground_cords_modern (part 2 of 2)" in (rec.get("why") or "")
                  and [c["resume"] for c in fj.calls] == [None, None, "sess-2"],
                  "%s resumes=%s" % (rec.get("lines"), [c["resume"] for c in fj.calls]))

            other_part_crop = crop_names[-1]

            def fault_on_other_part(n):
                if n > 2:           # the second malformed answer of part 1 ends its asking; the next call is part 2's
                    return _clean(split_doc)
                answer = one_fault(n)
                answer["stations"][0]["faults"][0]["tile"] = other_part_crop
                return answer

            fj = FakeJudge(fault_on_other_part)
            with patch.object(WL, "PART_CROPS", part_size), patch.object(WL, "_malformed_limit", return_value=2):
                rec, _ = _judge(split, fj)
            check("a_fault_on_another_parts_crop_is_retried_then_could_not_look",
                  rec["state"] == WL.COULD_NOT_LOOK and not rec["faults"]
                  and "ground_cords_modern (part 1 of 2)" in rec["why"]
                  and [c["resume"] for c in fj.calls] == [None, "sess-1", None],
                  "%s resumes=%s" % (rec.get("why"), [c["resume"] for c in fj.calls]))

        fj = FakeJudge(lambda n: _clean(doc), read_all=False)
        with patch.object(WL, "_malformed_limit", return_value=2):
            rec, _ = _judge(d, fj)
        resumes = [c["resume"] for c in fj.calls]
        check("a_tile_the_judge_never_opened_is_not_ready",
              rec["state"] == WL.NOT_READY and resumes == [None, "sess-1", "sess-2", None, "sess-4", "sess-5"]
              and any("never opened tile t00_x16_z30_c01_x20_z30 (" in x for x in rec["lines"]),
              "state=%s resumes=%s lines=%s" % (rec["state"], resumes, rec["lines"][:2]))


def t_each_judge_part_holds_at_most_forty_crops():
    with tempfile.TemporaryDirectory(prefix="st_walk_look_part_limit_") as d:
        doc = _folder(d, stations=[dict(STATIONS[0], rect=[16, 30, 60, 9])])
        station = doc["stations"][0]
        station["overview"] = "station.png"
        _capture(os.path.join(d, station["overview"]), station["rect"], 0)
        WL.write_stations(d, doc)
        expected_crops = {
            "%s_c%02d_x%d_z%d.png" % (tile["name"], k, x, z)
            for tile in station["tiles"]
            for k, (x, z, _, _) in enumerate(WL.tiles(tile["rect"], WL.CROP_W, WL.CROP_H))
        }
        judge = FakeJudge(lambda n: _clean(doc))
        rooms = []

        def inspect_room(spec, prompt, resume=None):
            rooms.append(set(os.listdir(spec["cwd"])))
            return judge(spec, prompt, resume)

        rec, _ = _judge(d, inspect_room)
        crops = [room - {"whole.png"} for room in rooms]
        check("each_judge_part_holds_at_most_forty_crops",
              rec["state"] == WL.READY and len(expected_crops) == 45
              and [len(part) for part in crops] == [40, 5]
              and set().union(*crops) == expected_crops
              and all("whole.png" in room for room in rooms)
              and all(call["resume"] is None for call in judge.calls)
              and len({call["spec"]["cwd"] for call in judge.calls}) == 2,
              "state=%s crops per launch=%s" % (rec["state"], [len(part) for part in crops]))


def _first_crop(doc, key):
    t = [s for s in doc["stations"] if s["key"] == key][0]["tiles"][0]
    c = WL.tiles(t["rect"], WL.CROP_W, WL.CROP_H)[0]
    return "%s_c00_x%d_z%d.png" % (t["name"], c[0], c[1])


def t_a_crop_the_judge_skipped_is_asked_for_again():
    """A judge that answered without opening some of its crops is asked, in the same session, to open the named crops
    and answer again; the look is READY when it then opened them all (GimmeSomeSlack walk look arrival 2, station 8: ten
    crops never opened and no second ask: RIMMANDRAKE_FIX_WALK_LOOK_JUDGE_BRIEF_AND_STITCH_SEAMS)."""
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d)

        def check_retry_paths(calls):
            for previous, retry in zip(calls, calls[1:]):
                if retry["resume"] is None:
                    continue
                skipped = previous["skipped"]
                omitted = [path for path in skipped if path not in retry["prompt"]]
                check("retry_names_every_skipped_crop_" + retry["resume"],
                      len(skipped) > 1 and not omitted, "skipped=%d omitted=%s" % (len(skipped), omitted))

        class Skips(FakeJudge):
            def __call__(self, spec, prompt, resume=None):
                self.read_all = resume is not None      # the first ask skips crops; the resumed ask opens them
                return FakeJudge.__call__(self, spec, prompt, resume)
        fj = Skips(lambda n: _clean(doc))
        rec, _ = _judge(d, fj)
        check_retry_paths(fj.calls)
        again = [c for c in fj.calls if c["resume"]]
        check("a_crop_the_judge_skipped_is_asked_for_again",
              rec["state"] == WL.READY and len(again) == len(doc["stations"])
              and all(c["resume"].startswith("sess-") for c in again)
              and all("Read" in c["prompt"] for c in again),
              "%s %s" % (rec.get("lines"), [(c["resume"], c["prompt"][:160]) for c in again]))

        class SkipsTwice(FakeJudge):
            def __call__(self, spec, prompt, resume=None):
                self.read_all = len(self.calls) == 2
                return super().__call__(spec, prompt, resume)

        with tempfile.TemporaryDirectory(prefix="st_walk_look_skip_twice_") as single:
            single_doc = _folder(single, stations=STATIONS[:1])
            fj = SkipsTwice(lambda n: _clean(single_doc))
            with patch.object(WL, "_malformed_limit", return_value=2):
                rec, _ = _judge(single, fj)
            check_retry_paths(fj.calls)
            resumes = [c["resume"] for c in fj.calls]
            check("a_crop_still_skipped_on_the_first_retry_is_asked_for_again",
                  rec["state"] == WL.READY and resumes == [None, "sess-1", "sess-2"],
                  "%s resumes=%s" % (rec.get("lines"), resumes))

        def fault_then_unreadable(n):
            if n % 2:
                a = _clean(doc)
                for x in a["stations"]:
                    x.update(verdict="FAULT", checked=["the cut end: wrong"],
                             faults=[{"tile": _first_crop(doc, x["station"]), "what": "a stub"}])
                return a
            return "not json"
        fj = FakeJudge(fault_then_unreadable, read_all=False)
        with patch.object(WL, "_malformed_limit", return_value=1):
            rec, _ = _judge(d, fj)
        check_retry_paths(fj.calls)
        check("a_skipped_crop_ask_that_comes_back_unreadable_keeps_the_faults",
              rec["state"] == WL.NOT_READY and len(rec["faults"]) == len(doc["stations"])
              and any("never opened" in x for x in rec["lines"]), str(rec.get("lines"))[:400])


def _screen_call(asked, shots, wide=13.33, tall=7.5, current_root=24):
    """A fake bridge whose game window shows `wide` x `tall` cells at CAPTURE_PPC (Steve2: 1280 x 720 px at 96)."""
    def call(tool, **kw):
        if tool == "rimworld/screenshot_cell_rect":
            root = float(kw.get("rootSize") or current_root)
            ppc = WL.CAPTURE_PPC * 0.5 * 24 / root
            k = WL.CAPTURE_PPC * 0.5 * 24 / WL.CAPTURE_PPC        # the rootSize that gives CAPTURE_PPC
            asked.append((kw["fileName"], kw["x"], kw["z"], kw["width"], kw["height"], ppc))
            p = os.path.join(shots, kw["fileName"] + ".png")
            with open(p, "wb") as f:
                f.write(b"png")
            view_w, view_h = wide * root / k, tall * root / k
            w, h = kw["width"], kw["height"]
            return {"success": True, "appliedRootSize": root, "path": p,
                    "fullyVisible": w <= view_w and h <= view_h,
                    "paddedRect": {"width": kw["width"], "height": kw["height"]},
                    "clipRect": {"width": min(w, view_w) * ppc, "height": min(h, view_h) * ppc},
                    "cameraDuringCapture": {"rootSize": root, "viewRect": {"width": view_w, "height": view_h}}}
        return {"success": True}
    return call


def t_a_tile_is_one_shot():
    """Each close tile, with its padding, is shot in one screen shot at CAPTURE_PPC: on a game window too small for a
    12 x 9 tile the tiles shrink to fit (whole crops where a crop fits), so no tile is stitched from shots taken apart
    (Steve2, 1280 x 720: GimmeSomeSlack walk look arrival 2, stations 6 and 8, read stitch seams as faults)."""
    import walk_stage as WS
    if os.path.join(UTILS, "modcheck") not in sys.path:
        sys.path.insert(0, os.path.join(UTILS, "modcheck"))
    import play_zoom as PZ
    with tempfile.TemporaryDirectory(prefix="st_walk_look_shot_") as d:
        shots = os.path.join(d, "game_shots")
        os.makedirs(shots)
        asked = []
        base = _screen_call(asked, shots)

        def call(tool, **kw):
            if tool == "jawa/first_exception":
                return {"state": "NONE_SEEN"}
            if tool == "rimworld/get_game_info":
                return {"ticksGame": 100}
            if tool == "jawa/companion_handshake":
                return {"game": {"programState": "Playing", "save": "S"}}
            if tool == "jawa/list_things":
                return {"success": True, "countMatched": 3}
            if tool == "jawa/list_pawns":
                return {"pawns": []}
            if tool == "jawa/window_list_close":
                return {"success": True, "windows": []}
            if tool == "jawa/map_info":
                return {"sizeX": 250, "sizeZ": 250}
            return base(tool, **kw)
        stations = [{"name": s["name"], "rect": s["rect"]} for s in STATIONS]
        look = WS.look_entries({"stations": stations}, [dict(s, mod="M") for s in STATIONS])
        job = {"do": "stage", "action": "load", "save": "S", "stations": stations, "mod": "M", "labels": [],
               "look": look, "out": d}
        res, steps = {"steps": []}, []
        WS._stage(job, call, res, lambda name, what: steps.append((name, what)))
        doc = json.load(open(os.path.join(d, WL.STATIONS_FILE), encoding="utf-8"))
        tile_shots = [a for a in asked if a[0].startswith("walklook") and "_probe" not in a[0]]
        rects = [t["rect"] for s in doc["stations"] for t in s["tiles"]]
        cover = all(sorted((i, j) for t in s["tiles"] for i in range(t["rect"][0], t["rect"][0] + t["rect"][2])
                           for j in range(t["rect"][1], t["rect"][1] + t["rect"][3]))
                    == sorted((i, j) for i in range(s["rect"][0], s["rect"][0] + s["rect"][2])
                              for j in range(s["rect"][1], s["rect"][1] + s["rect"][3])) for s in doc["stations"])
        check("a_tile_is_one_shot",
              res.get("ok") is True and doc["capture"] == [8, 3] and cover
              and len(tile_shots) == len(rects) and not any("_b0" in a[0] or "_b1" in a[0] for a in tile_shots)
              and all(a[3] <= 11 and a[4] <= 5 for a in tile_shots),
              "res=%s capture=%s shots=%s" % ({k: res.get(k) for k in ("ok", "step", "why")}, doc.get("capture"),
                                              tile_shots[:4]))

        class Fail(Exception):
            pass
        cal, asked2 = PZ.Calibration(), []
        sess = WS._Session(_screen_call(asked2, shots))
        try:
            PZ.shoot(sess, cal, (0, 0, 12, 9), 1, WL.CAPTURE_PPC, "big", Fail, one_shot=True)
            refused = None
        except Fail as e:
            refused = str(e)
        check("a_tile_that_would_need_two_shots_is_refused_not_stitched",
              refused is not None and "one shot" in refused and not any("_b" in a[0] for a in asked2),
              "refused=%r asked=%s" % (refused, asked2))


        asked3 = []
        sess = WS._Session(_screen_call(asked3, shots, wide=1280 / 96, current_root=12))
        cal = PZ.Calibration()
        PZ.calibrate(sess, cal, (15, 29, 14, 11), "close_zoom", Fail)
        fit = PZ.fit(cal, WL.CAPTURE_PPC)
        try:
            path = PZ.shoot(sess, cal, (16, 30, 8, 3), 1, WL.CAPTURE_PPC, "close_tile", Fail, one_shot=True)
        except Fail as e:
            path = str(e)
        check("a_probe_at_capture_zoom_keeps_the_screen_fit_and_the_tile_shot",
              fit == (11, 5) and path.endswith("close_tile.png") and abs(asked3[-1][5] - WL.CAPTURE_PPC) < 1,
              "fit=%s result=%s asked=%s" % (fit, path, asked3))

        # Transient 5000ms RimBridge main-thread timeout on 1 of 665 tiles (Ignition walk look arrival 1, Ash storm
        # t27_x25_z116) must retry once rather than dropping the tile as absent; non-timeout errors still fail at once.
        timeout_calls = []
        base_to = _screen_call([], shots, wide=1280 / 96, current_root=12)

        def timeout_once(tool, **kw):
            if tool == "rimworld/screenshot_cell_rect":
                timeout_calls.append(kw.get("fileName"))
                if len(timeout_calls) == 1:
                    return {"success": False, "message": "Timed out waiting for main-thread work after 5000ms."}
            return base_to(tool, **kw)

        try:
            retry_path = PZ.shoot(WS._Session(timeout_once), cal, (16, 30, 8, 3), 1, WL.CAPTURE_PPC,
                                  "retry_tile", Fail, one_shot=True)
            retry_err = None
        except Fail as e:
            retry_path, retry_err = None, str(e)
        check("a_transient_timeout_on_one_tile_is_retried_once",
              retry_err is None and retry_path and retry_path.endswith("retry_tile.png") and len(timeout_calls) == 2,
              "path=%r err=%r calls=%s" % (retry_path, retry_err, timeout_calls))

        non_timeout_calls = []

        def hard_fail(tool, **kw):
            if tool == "rimworld/screenshot_cell_rect":
                non_timeout_calls.append(kw.get("fileName"))
                return {"success": False, "message": "bridge disconnected"}
            return base_to(tool, **kw)

        try:
            PZ.shoot(WS._Session(hard_fail), cal, (16, 30, 8, 3), 1, WL.CAPTURE_PPC, "hard_tile", Fail, one_shot=True)
            hard_err = None
        except Fail as e:
            hard_err = str(e)
        check("a_non_timeout_tile_failure_stops_without_retrying",
              hard_err is not None and "bridge disconnected" in hard_err and len(non_timeout_calls) == 1,
              "err=%r calls=%s" % (hard_err, non_timeout_calls))

        clipped = {"fullyVisible": False, "appliedRootSize": 12,
                   "clipRect": {"width": 1280, "height": 720}, "paddedRect": {"width": 14, "height": 11}}
        cal = PZ.Calibration()
        check("a_clipped_reply_cannot_teach_the_zoom", not cal.learn(clipped) and cal.k is None, "k=%s" % cal.k)


def t_the_verdicts_are_written_beside_the_captures():
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d)

        def one_fault(n):
            a = _clean(doc)
            a["stations"][1] = {"station": "shock_floor", "verdict": "FAULT", "seen": "mats", "checked": ["mat: wrong"],
                                "faults": [{"tile": "t01_x166_z72_c00_x166_z72.png", "what": "the mat is a grey square"}]}
            return a
        _judge(d, FakeJudge(one_fault))
        try:
            rec = json.load(open(os.path.join(d, WL.RECORD), encoding="utf-8"))
            md = open(os.path.join(d, WL.TABLE), encoding="utf-8").read()
        except (OSError, ValueError) as e:
            check("the_verdicts_are_written_beside_the_captures", False, str(e))
            return
        check("the_verdicts_are_written_beside_the_captures",
              rec["state"] == WL.NOT_READY and rec["model"] == "opus" and rec["session"] == "sess-1"
              and isinstance(rec.get("tokens"), int) and rec["verdicts"]["shock_floor"]["verdict"] == "FAULT"
              and "the mat is a grey square" in md and "| 7 |" in md, md[:300])


    with tempfile.TemporaryDirectory(prefix="st_walk_look_ready_") as d:
        doc = _folder(d)
        _judge(d, FakeJudge(lambda n: _clean(doc)))
        name = "the_verdicts_are_written_beside_the_captures_when_ready"
        try:
            with open(os.path.join(d, WL.RECORD), encoding="utf-8") as f:
                rec = json.load(f)
            with open(os.path.join(d, WL.TABLE), encoding="utf-8") as f:
                md = f.read()
        except (OSError, ValueError) as e:
            check(name, False, str(e))
            return
        verdicts = {key: verdict["verdict"] for key, verdict in rec["verdicts"].items()}
        check(name, rec["state"] == WL.READY
              and verdicts == {s["key"]: "CLEAN" for s in doc["stations"]}
              and all("| %s | CLEAN |" % s["key"] in md for s in doc["stations"]),
              "%s %s" % (verdicts, md[:300]))


def t_the_look_runs_under_the_walk_hold():
    import judge_beside as JB
    seen = {}

    def router(req):
        seen.update(req)
        return {"provider": "Claude", "model": "opus", "effort": "high", "machine": None}
    JB.route_judge_look("M", WL.KIND, binds=True, router_fn=router)
    check("the_look_is_routed_as_an_offline_judge",
          seen.get("needs") == "offline" and seen.get("stage") is None and "game" not in (seen.get("pins") or {}),
          str(seen))
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d)
        import control

        def refuse(*_a, **_k):
            raise AssertionError("the walk look read a control hold")
        with patch.object(control, "blocked", side_effect=refuse):
            rec, _ = _judge(d, FakeJudge(lambda n: _clean(doc)))
        check("the_look_reads_no_hold_and_no_scene_file", rec["state"] == WL.READY, str(rec.get("why")))


def t_the_stager_prints_ready_only_after_the_look():
    import walk_stage as WS
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        R = WS.Run("M", "ArchBig", d)
        R.letter = "a"

        def fake_sh_factory(rc, rec):
            def fake_sh(step, argv, timeout=WS.STEP_S):
                fake_sh.argv = argv
                if rec is not None:
                    with open(os.path.join(d, WL.RECORD), "w", encoding="utf-8") as f:
                        json.dump(rec, f)
                return rc, "look printed this"
            return fake_sh

        fault_rec = {"state": WL.NOT_READY, "lines": ["FAULT station 1 ground_cords_modern: the end is a stub "
                                                      "(tile look/01_ground_cords_modern/t00_x16_z30.png)"],
                     "faults": [{"station": "ground_cords_modern"}]}
        out = io.StringIO()
        with patch.object(R, "sh", side_effect=fake_sh_factory(1, fault_rec)), contextlib.redirect_stdout(out):
            try:
                R.look()
                stop = None
            except WS.Stop as e:
                stop = e
        check("a_look_with_faults_is_not_ready",
              stop is not None and stop.step == "look" and stop.code == WS.EX_FAULT and "1 defect(s)" in stop.why
              and "t00_x16_z30.png" in out.getvalue(), "%s %r" % (stop and (stop.step, stop.code, stop.why), out.getvalue()))
        with patch.object(R, "sh", side_effect=fake_sh_factory(2, {"state": WL.COULD_NOT_LOOK, "why": "no route"})):
            try:
                R.look()
                stop = None
            except WS.Stop as e:
                stop = e
        check("a_look_that_could_not_finish_is_not_ready",
              stop is not None and stop.code == WS.EX_BLIND and "COULD NOT LOOK" in stop.why, str(stop and stop.why))
        with patch.object(R, "sh", side_effect=fake_sh_factory(0, {"state": WL.READY, "lines": [], "faults": []})):
            try:
                got = R.look()
            except WS.Stop as e:
                got = e
        check("a_clean_look_lets_ready_print", isinstance(got, str) and "look READY" in got, str(got))
        with patch.object(R, "sh", side_effect=fake_sh_factory(0, None)):
            if os.path.exists(os.path.join(d, WL.RECORD)):
                os.remove(os.path.join(d, WL.RECORD))
            try:
                got = R.look()
            except WS.Stop as e:
                got = e
        check("a_look_that_wrote_no_record_is_not_ready", isinstance(got, WS.Stop) and got.code == WS.EX_BLIND, str(got))
    import game_lock

    with tempfile.TemporaryDirectory(prefix="st_walk_stage_only_") as d:
        env = {WS.AIMED_ENV: "a", WS.HELD_ENV: "1",
               WS.LIST_ENV: json.dumps({"want": [], "spec": {"tier": "t"}, "rows": []})}
        cfg = {"save": "S", "stations": [{"name": "s", "rect": [1, 2, 3, 4]}]}
        out = io.StringIO()
        with (
            patch.dict(os.environ, env),
            patch.object(game_lock, "check_game", return_value="a"),
            patch.object(game_lock, "run", side_effect=AssertionError("offline test must not take the game lock")),
            patch.object(WS, "load_config", return_value=cfg),
            patch.object(WS, "walk_labels", return_value=([], [])),
            patch.object(WS, "test_now_stale", return_value=None),
            patch.object(WS, "_win", side_effect=str),
            patch.object(WS, "guard_off", return_value="offline guard") as guard_off,
            patch.object(WS.Run, "deploy"),
            patch.object(WS.Run, "game_up"),
            patch.object(WS.Run, "stage", return_value={"save": "S"}) as stage,
            patch.object(WS.Run, "look", return_value="look READY") as look,
            contextlib.redirect_stdout(out),
        ):
            rc = WS.main(["M", "--game", "ArchBig", "--out", d, "--stage-only"])
        lines = out.getvalue().splitlines()
        check("stage_only_stages_without_a_look_and_prints_staged",
              rc == WS.EX_OK and stage.call_count == 1 and look.call_count == 0 and guard_off.call_count == 0
              and any(line.startswith("STAGED ") for line in lines)
              and not any(line.startswith("READY ") for line in lines), out.getvalue())

        for case_name, stop_err, want_rc, want_text in (
            ("fault_look_keeps_launch_guard_on",
             WS.Stop("look", "1 defect(s) of one pass (each above)", WS.EX_FAULT),
             WS.EX_FAULT, "NOT READY M on ArchBig: look: 1 defect(s)"),
            ("blind_look_keeps_launch_guard_on",
             WS.Stop("look", "COULD NOT LOOK: no route", WS.EX_BLIND),
             WS.EX_BLIND, "NOT READY M on ArchBig: look: COULD NOT LOOK: no route"),
        ):
            out = io.StringIO()
            with (
                patch.dict(os.environ, dict(env, RM_HOST="archmagi")),   # game a reads ArchBig on any machine
                patch.object(game_lock, "check_game", return_value="a"),
                patch.object(game_lock, "run", side_effect=AssertionError("offline test must not take the game lock")),
                patch.object(WS, "load_config", return_value=cfg),
                patch.object(WS, "walk_labels", return_value=([], [])),
                patch.object(WS, "test_now_stale", return_value=None),
                patch.object(WS, "_win", side_effect=str),
                patch.object(WS, "guard_off", return_value="offline guard") as guard_off,
                patch.object(WS.Run, "deploy"),
                patch.object(WS.Run, "game_up"),
                patch.object(WS.Run, "stage", return_value={"save": "S"}),
                patch.object(WS.Run, "look", side_effect=stop_err),
                contextlib.redirect_stdout(out),
            ):
                rc = WS.main(["M", "--game", "ArchBig", "--out", d])
            lines = out.getvalue().splitlines()
            check(case_name,
                  rc == want_rc and guard_off.call_count == 0 and any(want_text in line for line in lines)
                  and not any(line.startswith("READY ") for line in lines),
                  "rc=%s guard_off=%d text=%r" % (rc, guard_off.call_count, out.getvalue()))
    with open(os.path.join(UTILS, "walk_stage.py"), encoding="utf-8") as f:
        body = f.read().split("def stage_main(a):")[1].split("\ndef ")[0]
    check("ready_is_printed_after_the_look", body.index("R.look()") < body.index('print("READY'))


def t_the_brief_exempts_walk_signboards():
    """The judge's brief exempts both the floating text signs and the walk's wooden signboard markers (RM_StationSign,
    which carry RimWorld's red forbidden X and 'norm' quality label), while keeping the fault rules intact."""
    brief = " ".join(WL.BRIEF.lower().split())
    check("the_brief_exempts_walk_signboards",
          "floating text signs" in brief and "wooden signboard" in brief and "forbidden x" in brief
          and "'norm'" in brief and "never a fault" in brief,
          "brief missing wooden signboard / red X / norm exemption")
    check("the_brief_keeps_fault_rules",
          "contradicts the look line" in brief and "ordinary rimworld art" in brief,
          "brief lost core fault rules")


def t_the_brief_exempts_base_game_pawn_draws():
    """The judge's brief names the base game's own pawn draws (the shadow under a standing pawn, name labels that touch
    when pawns share a cell, no name label on a pawn in the air) as never a fault, while keeping the fault rules
    (ExplosiveKnockback walk look arrival 2, faults 10 to 13: RIMMANDRAKE_RECORD_KNOCKBACK_WALK_LOOK_JUDGE_ERRORS_ARRIVAL_TWO)."""
    brief = " ".join(WL.BRIEF.lower().split())
    check("the_brief_exempts_base_game_pawn_draws",
          "shadow" in brief and "standing pawn" in brief and "name label" in brief and "share a cell" in brief
          and "in the air" in brief,
          "brief missing the base game's pawn shadow / touching labels / no label in flight")
    check("the_brief_still_faults_the_mods_own_draws",
          "placeholder or missing texture" in brief and "clipping into walls" in brief,
          "brief lost the fault rules that a mod's own draws answer to")


def t_the_brief_names_base_game_walls_shadows_and_the_whole_pictures_scale():
    """The judge's brief names a base-game wall's plain bevelled block as ordinary art, a soft see-through shadow of an
    overhead wire as a shadow (a hard-edged line stays a thing), and the whole picture as too small to count or judge
    small parts by (GimmeSomeSlack walk look arrival 2, stations 3, 5 and 6:
    RIMMANDRAKE_FIX_WALK_LOOK_JUDGE_BRIEF_AND_STITCH_SEAMS), while keeping the fault rules."""
    brief = " ".join(WL.BRIEF.lower().split())
    check("the_brief_names_base_game_walls_shadows_and_the_whole_pictures_scale",
          "bevelled block" in brief and "overhead wire" in brief and "ground texture shows through" in brief
          and "hard edge" in brief and "close tiles" in brief and "whole.png is small" in brief,
          "brief missing the base-game wall / overhead shadow / whole picture scale lines")
    check("the_brief_still_names_stray_lines",
          "a stray painted line or blob" in brief and "report what you notice" in brief, "brief lost a fault rule")


# ------------------------------------------------------------------ one look is three passes, read as defects
# (RIMMANDRAKE_ONE_WALK_LOOK_IS_THREE_JUDGING_PASSES_READ_AS). The fixture: the three stored judge outputs of the
# measurement of 2026-12-13 (A the recorded look, B and C the repeats) and its hand grouping.
DATA = os.path.join(HERE, "..", "..", "..", "design", "RimMandrake", "walk_look_judge_repeat_2026-12-13.data")


def _fixture():
    """-> (doc, faults, hand): the 35 stations of FlowWorks's look 2, its 300 faults as a three-pass union (pass 1, 2, 3
    for A, B, C), and the hand grouping of defects.txt as {station: [set of (pass, index within the station's pass)]}."""
    with open(os.path.join(DATA, "faults.json"), encoding="utf-8") as f:
        raw = json.load(f)
    faults, idx, fid = [], {}, {}
    for k, v in raw.items():
        src, st = "ABC".index(k[0]) + 1, str(v["n"])
        i = idx[(st, src)] = idx.get((st, src), 0) + 1
        fid[k] = (st, "%d-%d" % (src, i))
        faults.append({"station": st, "n": v["n"], "pass": src, "cells": v["cells"], "file": v["tile"],
                       "tile": v["tile"], "what": v["what"]})
    ns = sorted({v["n"] for v in raw.values()})
    doc = {"stations": [{"key": str(n), "n": n, "name": "station %d" % n, "look": "", "test_now": "", "rect": [0, 0, 1, 1],
                         "tiles": []} for n in ns]}
    hand = {}
    with open(os.path.join(DATA, "defects.txt"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            st, label, ids = [x.strip() for x in line.split("|")]
            hand.setdefault(st.rstrip("*"), []).append((label, [fid[i][1] for i in ids.split()]))
    return doc, faults, hand


def _hand_reader(hand, kinds=None, calls=None):
    """A reader that answers the hand grouping of its station (an oracle: the plumbing, not the model)."""
    def read(st, entries):
        if calls is not None:
            calls.append(st["key"])
        ids = {e["id"] for e in entries}
        groups = [{"ids": [i for i in g if i in ids], "thing": label,
                   "kind": (kinds or (lambda _l: None))(label)} for label, g in hand.get(st["key"], [])]
        groups = [g for g in groups if g["ids"]]
        rest = ids - {i for g in groups for i in g["ids"]}
        groups += [{"ids": [i], "thing": "x", "kind": None} for i in sorted(rest)]
        return groups, None, 7
    return read


def _pairs(groups):
    out = set()
    for g in groups:
        g = sorted(set(g))
        out.update((a, b) for i, a in enumerate(g) for b in g[i + 1:])
    return out


def _three(doc, by_pass):
    """A judge answer for each room by its pass (the room's name carries _p<k>_): by_pass(k) -> answer."""
    def answer_for(spec):
        m = re.search(r"_p(\d+)_", os.path.basename(spec["cwd"]))
        return by_pass(int(m.group(1)) if m else 0)

    class Judge(FakeJudge):
        def __call__(self, spec, prompt, resume=None):
            self.answer = lambda n: answer_for(spec)
            return FakeJudge.__call__(self, spec, prompt, resume)
    return Judge(None)


def _fault_at(doc, key, tile, what):
    a = _clean(doc)
    for x in a["stations"]:
        if x["station"] == key:
            x.update(verdict="FAULT", checked=["a part: wrong"], faults=[{"tile": tile, "what": what}])
    return a


def t_a_look_is_three_passes_and_records_the_union():
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d)
        j = _three(doc, lambda k: _fault_at(doc, "shock_floor", "t01_x166_z72_c00_x166_z72.png", "the mat is grey (pass %d)" % k))
        rec, _ = _judge(d, j, passes=3, reader=lambda st, e: (None, "no reader in this test", None))
        rooms = {c["spec"]["cwd"] for c in j.calls}
        check("a_look_judges_each_part_once_in_each_pass_in_its_own_room",
              rec["passes"] == 3 and len(j.calls) == 3 * len(doc["stations"]) and len(rooms) == len(j.calls)
              and {re.search(r"_p(\d)_", os.path.basename(r)).group(1) for r in rooms} == {"1", "2", "3"},
              "passes=%s calls=%d rooms=%d" % (rec.get("passes"), len(j.calls), len(rooms)))
        check("the_record_holds_each_pass_and_the_union_of_their_faults",
              [p["pass"] for p in rec["pass_records"]] == [1, 2, 3] and rec["pass_states"] == [WL.NOT_READY] * 3
              and sorted(f["pass"] for f in rec["faults"]) == [1, 2, 3]
              and all("(pass %d)" % f["pass"] in f["what"] for f in rec["faults"]), str(rec.get("faults")))
        import control as C
        import control_settings as S
        import control_snapshot as SNAP

        db = os.path.join(d, "control.db")
        C.init(db, seed_settings=False)
        S.seed_fixture_store(db, steps=["steering-judges", "steering-walk-look"])
        S.set_values({"walk_look.passes": 2}, "test the configured walk look pass count", p=db)
        j = _three(doc, lambda k: _clean(doc))
        with patch.dict(os.environ, {"RM_CONTROL_DB": db}), patch.object(SNAP, "use_snapshot", return_value=False):
            rec, _ = _judge(d, j, passes=None)
        check("the_number_of_passes_is_the_stores_setting",
              rec["state"] == WL.READY and rec["passes"] == 2 and rec["pass_states"] == [WL.READY] * 2
              and [p["pass"] for p in rec["pass_records"]] == [1, 2]
              and len(j.calls) == 2 * len(doc["stations"]), "%s, %d calls" % (rec.get("passes"), len(j.calls)))
        with patch.object(WL, "_passes", side_effect=RuntimeError("walk_look.passes: MISSING")):
            rec, _ = _judge(d, _three(doc, lambda k: _clean(doc)), passes=None)
        check("a_store_with_no_passes_setting_could_not_look",
              rec["state"] == WL.COULD_NOT_LOOK and "walk_look.passes" in (rec.get("why") or ""), str(rec.get("why")))
    check("the_passes_run_side_by_side_while_memory_allows",
          WL.pool_workers(3, mem_kb=64 * 1024 * 1024) == 3 * WL.WORKERS
          and WL.pool_workers(3, mem_kb=2 * 1024 * WL.JUDGE_MB * 5) == 5
          and WL.pool_workers(3, mem_kb=1) == 1, "%s %s" % (WL.pool_workers(3, mem_kb=64 * 1024 * 1024),
                                                            WL.pool_workers(3, mem_kb=2 * 1024 * WL.JUDGE_MB * 5)))
    with patch.object(WL, "_mem_available_kb", return_value=None):
        check("free_memory_that_cannot_be_read_runs_one_pass_wide", WL.pool_workers(3) == WL.WORKERS)


def t_the_record_lists_defects_with_named_by():
    doc, faults, hand = _fixture()
    main = [f for f in faults if f["station"] != "96"]           # station 96: pass 1 could not look (ENOMEM)
    defs, grouping, carried = WL.defects(doc, main, 3)
    c = WL.counts(defs)
    check("by_cell_alone_on_the_fixture",
          len(defs) == sum(c.values()) and carried is None and not grouping["by_reader"]
          and all(set(d) >= {"station", "tile", "cells", "thing", "kind", "words", "named_by", "passes"} for d in defs),
          "%d defects %s" % (len(defs), c))
    print("     fixture, by cell alone: %d defects, named by 3/2/1: %s/%s/%s" % (len(defs), c.get("3"), c.get("2"),
                                                                                 c.get("1")))
    calls = []
    defs, grouping, carried = WL.defects(doc, main, 3, reader=_hand_reader(hand, calls=calls))
    c = WL.counts(defs)
    asked = {s["key"] for s in doc["stations"] if WL.needs_reader(WL._entries(main).get(s["key"], []))}
    check("a_reader_groups_only_the_stations_that_cell_alone_cannot_decide",
          set(calls) == asked and set(grouping["by_reader"]) == asked and len(asked) < 34, "%d asked" % len(asked))
    check("with_the_hand_grouping_as_reader_the_counts_come_near_the_measured",
          abs(c.get("3", 0) - 54) <= 3 and abs(c.get("2", 0) - 38) <= 3 and abs(c.get("1", 0) - 50) <= 3,
          str(c))
    print("     fixture, hand grouping as reader on %d stations: %d defects, named by 3/2/1: %s/%s/%s (measured "
          "54/38/50)" % (len(asked), len(defs), c.get("3"), c.get("2"), c.get("1")))
    d26 = [d for d in defs if d["station"] == "26" and "knob" in (d.get("thing") or "")]
    check("a_defect_has_its_station_tile_thing_words_and_passes",
          len(d26) == 1 and d26[0]["named_by"] == 3 and d26[0]["passes"] == [1, 2, 3] and len(d26[0]["words"]) == 3
          and d26[0]["tile"].endswith(".png") and len(d26[0]["cells"]) == 4, str(d26))
    bad = _hand_reader(hand)
    defs2, grouping2, _ = WL.defects(doc, main, 3, reader=lambda st, e: (None, "malformed", None) if st["key"] == "26"
                                     else bad(st, e))
    check("a_station_whose_reader_fails_is_grouped_by_cell_and_named",
          "26" in grouping2["by_cells"] and grouping2["by_cells_why"].get("26") == "malformed"
          and any(d["station"] == "26" for d in defs2), str(grouping2.get("by_cells_why")))
    ents = WL._entries(main)["26"]
    good = [{"ids": [e["id"] for e in ents], "thing": "all", "kind": "art"}]
    check("a_reader_answer_must_place_every_id_and_no_other",
          WL.read_groups({"defects": good}, ents)[0] is not None
          and WL.read_groups({"defects": [dict(good[0], ids=good[0]["ids"][1:])]}, ents)[0] is None
          and WL.read_groups({"defects": [dict(good[0], ids=good[0]["ids"] + ["9-9"])]}, ents)[0] is None
          and WL.read_groups({"stations": []}, ents)[0] is None)


def t_ready_needs_every_pass_clean_at_every_station():
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d)
        rec, _ = _judge(d, _three(doc, lambda k: _clean(doc)), passes=3, reader=None)
        check("every_pass_clean_reads_ready", rec["state"] == WL.READY and rec["pass_states"] == [WL.READY] * 3,
              str(rec.get("lines")))
        j = _three(doc, lambda k: _fault_at(doc, "ground_cords_modern", "t00_x16_z30_c00_x16_z30.png", "a stub")
                   if k == 2 else _clean(doc))
        rec, _ = _judge(d, j, passes=3, reader=None)
        check("one_pass_naming_a_defect_is_not_ready_though_two_read_clean",
              rec["state"] == WL.NOT_READY and rec["pass_states"] == [WL.READY, WL.NOT_READY, WL.READY]
              and rec["verdicts"]["ground_cords_modern"]["verdict"] == "FAULT"
              and rec["defects"][0]["named_by"] == 1 and rec["defects"][0]["passes"] == [2], str(rec.get("lines")))
        check("the_fix_list_includes_the_defect_named_only_by_pass_two",
              any(line.startswith("DEFECT station 1 ground_cords_modern [named by 1 of 3: pass 2]")
                  and "a stub (tile look/01_ground_cords_modern/t00_x16_z30.png," in line for line in rec["lines"]),
              str(rec["lines"]))
    import maturation as M
    with tempfile.TemporaryDirectory(prefix="st_walk_look_read_") as root:
        p = os.path.join(root, M.rel("M", M.WALK_LOOK % 1))
        os.makedirs(os.path.dirname(p))
        for states, want in (([WL.READY] * 3, True), ([WL.READY, WL.NOT_READY, WL.READY], False)):
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"state": "READY", "lines": [], "build": "b1", "passes": 3, "pass_states": states}, f)
            got = M.walk_look_read(root, "M", rec={"pre_human_arrivals": 1}, build=("b1", None))
            check("the_gate_reads_ready_only_when_every_pass_reads_ready: %s" % states, got["ready"] is want,
                  str(got["why"]))


def t_the_fix_list_is_the_whole_union_three_pass_defects_first():
    doc, faults, hand = _fixture()
    kinds = (lambda label: "art" if re.search(r"black|placeholder|box", label) else "overrun"
             if re.search(r"past|run|stick|float|hang", label) else None)
    defs, _g, _c = WL.defects(doc, faults, 3, reader=_hand_reader(hand, kinds=kinds))
    defs = WL.order(defs)
    lines = [WL.defect_line(x, 3) for x in defs] + WL.kind_lines(defs)
    nb = [int(re.search(r"\[named by (\d)", x).group(1)) for x in lines if x.startswith("DEFECT")]
    check("every_defect_of_the_union_is_on_the_list_most_passes_first",
          len(nb) == len(defs) and nb == sorted(nb, reverse=True) and nb[0] == 3 and nb[-1] == 1
          and sum(len(x["words"]) for x in defs) >= len(faults), "%d lines" % len(nb))
    first3 = [x for x in defs if x["named_by"] == 3]
    ks = [x.get("kind") for x in first3]
    rank = {k: i for i, k in enumerate(WL.KIND_KEYS)}
    check("within_a_named_by_the_defects_are_grouped_by_kind",
          [rank.get(k, 99) for k in ks] == sorted(rank.get(k, 99) for k in ks), str(ks[:12]))
    kl = [x for x in lines if x.startswith("KIND art")]
    check("a_kind_line_names_its_stations_to_check_at_their_siblings",
          len(kl) == 1 and "26" in kl[0] and "60" in kl[0] and "sibling" in kl[0], str(kl))
    import maturation_autonomy as AUT
    check("the_fault_stewards_brief_says_every_defect_is_fixed",
          "named by one pass" in AUT.WALK_FAULTS_TASK and "sibling" in AUT.WALK_FAULTS_TASK, AUT.WALK_FAULTS_TASK[:200])


def t_no_reader_reads_progress_from_two_counts():
    with tempfile.TemporaryDirectory(prefix="st_walk_look_last_") as root:
        wb = os.path.join(root, "design", "concepts", "M", "version", "walk_brief")
        os.makedirs(wb)
        for n, line in ((2, "FAULT station 7 shock_floor: an old fault (tile look/x.png, cells 1,2,4,3)"),
                        (4, "FAULT station 7 shock_floor: the mat is grey (tile look/07_shock_floor/t01_x166_z72.png, "
                            "cells 166,72,4,3)")):
            with open(os.path.join(wb, "walk_look_arrival_%d.json" % n), "w", encoding="utf-8") as f:
                json.dump({"state": "NOT READY", "lines": [line, "look: COULD NOT LOOK at x"], "at": "t%d" % n}, f)
        lk = WL.last_look(root, "M")
        check("the_last_look_is_the_highest_arrival_and_a_one_pass_record_reads_as_defects",
              lk["path"].endswith("walk_look_arrival_4.json") and lk["entries"] == [
                  {"station": "shock_floor", "n": "7", "cells": [166, 72, 4, 3],
                   "file": "look/07_shock_floor/t01_x166_z72.png", "what": "the mat is grey"}], str(lk))
        check("a_mod_with_no_look_has_no_last_look", WL.last_look(root, "Other") is None)
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d)
        last = [{"station": "shock_floor", "n": 7, "cells": [166, 72, 4, 3], "file": "x.png", "what": "the mat is grey"},
                {"station": "ground_cords_modern", "n": 1, "cells": [16, 30, 4, 3], "file": "y.png", "what": "a stub"}]
        j = _three(doc, lambda k: _fault_at(doc, "shock_floor", "t01_x166_z72_c00_x166_z72.png", "the mat is a grey square"))

        def reader(st, entries):
            return [{"ids": [e["id"] for e in entries], "thing": "grey mat", "kind": "art"}], None, 5
        rec, _ = _judge(d, j, passes=3, reader=reader, last=last)
        check("the_record_says_how_many_of_the_last_looks_defects_this_look_still_names",
              rec["carried"] == {"last_defects": 2, "still_named": 1, "not_named": 1}
              and rec["defects"][0]["carried"] is True and rec["defects"][0]["named_by"] == 3, str(rec.get("carried")))
        summary = WL.look_summary(rec)
        check("the_summary_states_defects_by_named_by_and_the_carried_count",
              summary == "1 defect(s) (named by 3 of 3: 1, 2 of 3: 0, 1 of 3: 0); 1 of the last look's 2 defect(s) "
                         "still named", summary)
        import maturation_dispatch as MD
        landed = MD.walk_look_record("M", 1, 1, "NOT READY M on ArchSmall: look: ...", rec, "b1", None, "s1", "a", d,
                                     "u", "t")
        check("the_landed_record_keeps_the_defects_passes_and_carry",
              landed["defects"] == rec["defects"] and landed["passes"] == 3 and landed["carried"] == rec["carried"]
              and landed["pass_states"] == rec["pass_states"] and WL.look_summary(landed) == summary)
        subject = MD.walk_look_subject("M", landed, "a")
        check("the_land_subject_states_the_summary_not_a_line_count",
              summary in subject and "line(s)" not in subject, subject)
        import walk_stage as WS
        R = WS.Run("M", "ArchBig", d)
        R.letter = "a"
        with open(os.path.join(d, WL.RECORD), "w", encoding="utf-8") as f:
            json.dump(rec, f)
        with patch.object(R, "sh", return_value=(1, "look printed this")), contextlib.redirect_stdout(io.StringIO()):
            try:
                R.look()
                stop = None
            except WS.Stop as e:
                stop = e
        check("the_stagers_not_ready_line_states_the_summary",
              stop is not None and summary in stop.why and "fault(s)" not in stop.why, str(stop and stop.why))
        import maturation_autonomy as AUT
        row = {"mod": "M", "stage": "pre_human"}
        AUT.walk_look_route("/nonexistent", row, "1.0.0", fx_walk_look=lambda m: {
            "ready": False, "build_now": "b1", "state": "NOT READY", "lines": landed["lines"], "record": landed,
            "path": "p", "why": ["x"]})
        check("the_stewards_why_states_the_summary_not_a_line_count",
              summary in row.get("why", "") and "line(s)" not in row.get("why", "")
              and summary in row.get("steward_need", ""), str(row.get("why")))


def t_a_pass_that_could_not_look_is_never_clean():
    with tempfile.TemporaryDirectory(prefix="st_walk_look_") as d:
        doc = _folder(d)
        inner = _three(doc, lambda k: _clean(doc))

        def launch(spec, prompt, resume=None):
            if "_p2_07_" in os.path.basename(spec["cwd"]):
                raise OSError(12, "Cannot allocate memory")
            return inner(spec, prompt, resume)
        rec, _ = _judge(d, launch, passes=3, reader=None)
        cnl = [(c["station"], c["pass"]) for c in rec["could_not_look"]]
        check("a_station_one_pass_could_not_judge_is_could_not_look_for_that_station_and_pass",
              rec["state"] == WL.COULD_NOT_LOOK and cnl == [("shock_floor", 2)]
              and any("COULD NOT LOOK at shock_floor (part 1 of 1)" in x and "in pass 2 of 3" in x for x in rec["lines"])
              and rec["pass_states"] == [WL.READY, WL.COULD_NOT_LOOK, WL.READY], "%s %s" % (cnl, rec["lines"]))
        inner2 = _three(doc, lambda k: _fault_at(doc, "ground_cords_modern", "t00_x16_z30_c00_x16_z30.png", "a stub")
                        if k == 1 else _clean(doc))

        def launch2(spec, prompt, resume=None):
            if "_p2_07_" in os.path.basename(spec["cwd"]):
                raise OSError(12, "Cannot allocate memory")
            return inner2(spec, prompt, resume)
        rec, _ = _judge(d, launch2, passes=3, reader=None)
        check("a_defect_elsewhere_reads_not_ready_with_the_could_not_look_line",
              rec["state"] == WL.NOT_READY and [(c["station"], c["pass"]) for c in rec["could_not_look"]]
              == [("shock_floor", 2)] and any("in pass 2 of 3" in x for x in rec["lines"]), str(rec["lines"]))
        real = WL.crops

        def crops(path, *a, **kw):
            if "shock_floor" in path:
                raise OSError(5, "Input/output error")
            return real(path, *a, **kw)
        with patch.object(WL, "crops", side_effect=crops):
            rec, _ = _judge(d, _three(doc, lambda k: _clean(doc)), passes=3, reader=None)
        check("a_station_whose_captures_cannot_be_cut_could_not_look_in_every_pass",
              rec["state"] == WL.COULD_NOT_LOOK
              and sorted((c["station"], c["pass"]) for c in rec["could_not_look"]) == [("shock_floor", k) for k in (1, 2, 3)],
              str(rec.get("could_not_look")))



def t_the_brief_names_the_base_games_no_power_bolt():
    """The judge's brief names the base game's pulsing yellow lightning bolt over an unpowered building as ordinary art
    (GimmeSomeSlack walk look arrival 2, station 1: the bolt over an unpowered lamp and heater was named a "yellow glow
    column": RIMMANDRAKE_FIX_WALK_LOOK_ARRIVAL_TWO_JUDGE_MISREADS), while keeping the fault rules."""
    brief = " ".join(WL.BRIEF.lower().split())
    check("the_brief_names_the_base_games_no_power_bolt",
          "lightning bolt" in brief and "no power" in brief and "faint" in brief,
          "brief missing the base game's no-power lightning bolt line")
    check("the_brief_still_names_art_unlike_its_neighbours",
          "art that does not match its neighbours" in brief and "the owner decides what was intended" in brief,
          "brief lost a fault rule")
def t_the_brief_names_the_base_games_fire():
    """The judge's brief names the base game's fire (a small yellow teardrop flame in an orange glow on each burning
    cell, a taller flame column for a larger fire) as ordinary art, while the number and place of the fires stay the
    LOOK line's and a ring or caption on a fire stays a thing (Pyrelands walk look arrival 3, station 6: vanilla Fire
    named "flat placeholder sticker icons" by 3 of 3 passes in two looks running:
    RIMMANDRAKE_RECORD_PYRELANDS_WALK_LOOK_JUDGE_MISREADS)."""
    brief = " ".join(WL.BRIEF.lower().split())
    check("the_brief_names_the_base_games_fire",
          re.search(r"burning cell's fire[^.]*teardrop[^.]*flame column[^.]*: "
                    r"that is ordinary rimworld art and never a fault;", brief) is not None
          and "how many fires burn and where is judged by the look line" in brief,
          "brief must exempt both vanilla fire sprites while judging their count and placement")
    check("the_brief_still_judges_a_mark_on_a_fire",
          "a ring, caption or mark drawn on a fire is a thing" in brief and "placeholder or missing texture" in brief,
          "brief lost the rule that a mod's mark on a fire is judged")


def t_the_brief_names_base_game_wall_sun_shadows():
    """The judge's brief names base-game wall sun shadows (angled, hard-edged translucent shadows with stepped corners
    where walls meet or break) as ordinary RimWorld rendering (Pyrelands walk look arrival 3, station 5 t05_x24_z61.png:
    vanilla Granite Wall sun shadows were flagged as 'hard-edged grey boxes on the ash')."""
    brief = " ".join(WL.BRIEF.lower().split())
    check("the_brief_names_base_game_wall_sun_shadows",
          "sun shadows" in brief and "stepped corners" in brief and "base-game walls" in brief,
          "brief missing the base-game wall sun shadow line")


def t_the_brief_names_base_game_upright_draws_and_low_sun():
    """The judge's brief names the base game's upright draws (a post, tower, frame or lifted gate drawn rising toward
    the top of the picture, past the north edge of what it stands on), a pawn's long slanting shadow under a low sun,
    a colonist drawn with no legs, the battery's yellow charge bar and a young plant's tiny sprout as never a fault,
    while keeping the fault rules (FlowWorks walk look arrival 4, stations 26, 28, 63-67, 78, 89, 92 and 97:
    RIMMANDRAKE_RECORD_FLOWWORKS_WALK_LOOK_JUDGE_ERRORS_RUN_TWO)."""
    brief = " ".join(WL.BRIEF.lower().split())
    check("the_brief_names_base_game_upright_draws_and_low_sun",
          "toward the top of the picture" in brief and "past the north edge" in brief and "low sun" in brief
          and "no legs" in brief and "yellow charge bar" in brief and "tiny sprout" in brief,
          "brief missing the base game's upright draw / low-sun pawn shadow / legless colonist / battery / sprout")
    check("the_brief_still_faults_a_part_that_sticks_out",
          "sticks out past" in brief and "placeholder or missing texture" in brief,
          "brief lost the fault rules that a mod's own draws answer to")


def t_the_brief_names_run_three_base_game_looks():
    """The judge's brief names five looks of Ignition walk look run 3 as never a fault: the faint straight line where the
    ground's texture repeats, Odyssey's windswept sand as a soft pale patch, a building's long dawn or dusk shadow whose
    building is out of the picture, a thing cut by the picture's edge (judged in the tile that shows it whole), and a
    colonist who is not drafted showing no weapon (a thin colonist from the side is a narrow upright body under its
    head); while a mod's haze, smoke, ash or soot that stops in a straight line stays a fault
    (RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_FAULTS_RUN_THREE)."""
    brief = " ".join(WL.BRIEF.lower().split())
    check("the_brief_names_run_three_base_game_looks",
          "texture repeats" in brief and "windswept sand" in brief and "out of the picture" in brief
          and "edge of the picture" in brief and "not drafted" in brief and "thin colonist" in brief,
          "brief missing the ground repeat line / windswept sand / off-picture shadow / crop edge / undrafted weapon")
    check("the_brief_still_faults_a_haze_that_stops_in_a_straight_line",
          re.search(r"haze, smoke, ash or soot[^.]*stops in a straight line[^.]*is a fault", brief) is not None,
          "brief must keep a mod's overlay that ends in a straight edge a fault")


def t_the_brief_names_run_four_base_game_looks():
    """The judge's brief names five looks of Ignition walk look run 4 as never a fault: a low sun's shadow edge (or a
    beam through a gap or door) crossing a haze that goes on across it; a small windswept sand patch that looks squarish
    with straight creases along cell lines; the small label font's wider gap after a lowercase l; natural ground's
    rough edge about a quarter cell over a built floor; and a lone item (a stack of 1) drawn as one chunk coloured by
    the light; while a haze that stops in a straight line and a wrong or missing letter stay faults
    (RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_FAULTS_RUN_FOUR)."""
    brief = " ".join(WL.BRIEF.lower().split())
    check("the_brief_names_run_four_base_game_looks",
          re.search(r"shadow edge[^.]*beam[^.]*haze[^.]*only darker or lighter[^.]*never a fault", brief) is not None
          and re.search(r"windswept sand[^.]*squarish[^.]*creases along the cell lines", brief) is not None
          and "lowercase l" in brief and "quarter cell onto a built floor" in brief and "a stack of 1" in brief,
          "brief missing the shadow over haze / squarish sand creases / label font gap / ground edge over floor / lone item")
    check("the_brief_still_faults_a_haze_cut_and_a_wrong_letter",
          re.search(r"haze, smoke, ash or soot[^.]*stops in a straight line[^.]*is a fault", brief) is not None
          and "a wrong or missing letter is a fault" in brief,
          "brief must keep a mod's overlay that ends in a straight edge, and a misspelt caption, a fault")


def t_the_brief_names_eastward_dusk_wall_shadows():
    """The delivered prompt distinguishes eastward dusk wall shadows from a smoke overlay that really ends."""
    part = dict(STATIONS[0], part=1, parts=1, crops=[], overview_room=None)
    brief = " ".join(WL.prompt(part, "/judge_room").lower().split())
    check("the_brief_names_eastward_dusk_wall_shadows",
          re.search(r"unmodified vanilla sectionlayer_sunshadows[^.]*eastward[^.]*afternoon[^.]*dusk"
                    r"[^.]*westward[^.]*dawn[^.]*ground, ash or smoke[^.]*never a smoke/soot overrun defect\.",
                    brief) is not None,
          "delivered prompt must exempt vanilla wall shadows in both sun directions across ground, ash and smoke")
    check("the_brief_keeps_real_smoke_cutoffs_a_fault",
          re.search(r"haze, smoke, ash or soot[^.]*stops in a straight line[^.]*there on one side and gone on the other"
                    r"[^.]*is a fault", brief) is not None,
          "delivered prompt must still reject a smoke overlay that really ends at a straight boundary")


def t_the_brief_names_base_game_roofed_room_darkness():
    """The judge's brief names base-game unlit roofed-room indoor darkness (uniformly darkened interior ending along
    the walls) as ordinary RimWorld lighting, never a fault, while keeping hard-edged overlays over open ground a fault
    (Pyrelands walk look arrival 4, stations 4 and 5)."""
    brief = " ".join(WL.BRIEF.lower().split())
    check("the_brief_names_base_game_roofed_room_darkness",
          "walled, roofed room" in brief and "unlit interior" in brief and "ordinary rimworld indoor lighting" in brief,
          "brief missing base-game walled roofed room indoor lighting line")
    check("the_brief_still_faults_hard_edged_overlays_outside_walls",
          "a line with a hard edge or a colour of its own is a thing, and judged as one" in brief,
          "brief lost hard-edged overlay rule")


def t_the_brief_names_base_game_pebbles_and_shirt_hems():
    """The delivered prompt distinguishes vanilla scatter and the Male shirt hem from stray mod paint."""
    part = dict(STATIONS[0], part=1, parts=1, crops=[], overview_room=None)
    brief = " ".join(WL.prompt(part, "/judge_room").lower().split())
    check("the_brief_names_base_game_pebbles_and_shirt_hems",
          re.search(r"pebbles[^.]*beige[^.]*pit[^.]*pipe[^.]*ordinary rimworld art", brief) is not None
          and re.search(r"male[^.]*shirt hem[^.]*orange v[^.]*ordinary rimworld art", brief) is not None,
          "delivered prompt must identify vanilla ground pebbles and the orange V at a Male shirt hem")
    check("the_brief_names_pebbles_partly_under_grass",
          re.search(r"pebbles[^.]*partly under grass[^.]*rounded rim[^.]*ordinary rimworld art", brief) is not None,
          "delivered prompt must identify a vanilla pebble whose middle grass blades cover, leaving a faint rim")
    check("the_brief_keeps_stray_mod_paint_and_placeholders_a_fault",
          "a stray painted line or blob" in brief and "placeholder or missing texture" in brief,
          "vanilla art guidance must retain the rules for stray mod paint and placeholder textures")


def t_the_brief_names_pebbles_under_smoke_or_haze():
    """Smoke-softened vanilla Soil scatter must not be mistaken for mod ghost marks."""
    part = dict(STATIONS[0], part=1, parts=1, crops=[], overview_room=None)
    brief = " ".join(WL.prompt(part, "/judge_room").lower().split())
    check("the_brief_names_pebbles_under_smoke_or_haze",
          re.search(r"vanilla terrain scatter pebbles under smoke or haze[^.]*softer[^.]*washed out"
                    r"[^.]*ordinary rimworld art[^.]*never ghost marks", brief) is not None,
          "delivered prompt must identify vanilla pebbles softened and washed out by smoke, not ghost marks")
    check("the_brief_keeps_cut_off_smoke_a_fault",
          re.search(r"a haze, smoke, ash or soot[^.]*stops in a straight line[^.]*is a fault", brief) is not None,
          "the pebble exception must retain the fault rule for cut-off smoke overlays")


def t_the_brief_names_large_pebbles_in_clear_air_and_water_contrast():
    """Ignition run eleven: big soft-edged scatter pebbles on clear soil and soil beside water are vanilla looks."""
    part = dict(STATIONS[0], part=1, parts=1, crops=[], overview_room=None)
    brief = " ".join(WL.prompt(part, "/judge_room").lower().split())
    check("the_brief_names_large_soft_pebbles_in_clear_air",
          re.search(r"scatter pebbles[^.]*up to one cell wide[^.]*soft[^.]*blurred[^.]*clear air[^.]*shadow"
                    r"[^.]*ordinary rimworld art[^.]*never stray smudges", brief) is not None,
          "delivered prompt must identify cell-wide soft-edged vanilla pebbles on clear soil or under a pawn's shadow")
    check("the_brief_names_simultaneous_contrast_beside_water",
          re.search(r"water[^.]*soil[^.]*warmer or lighter[^.]*simultaneous contrast", brief) is not None
          and re.search(r"colour shift between overlapping tiles[^.]*unless[^.]*seam or (?:a )?jump", brief) is not None,
          "delivered prompt must identify soil beside water looking warmer by contrast, not a framing colour shift")
    check("the_brief_keeps_a_real_seam_a_fault",
          re.search(r"seam or (?:a )?jump[^.]*inside one (?:picture|tile)[^.]*is a fault", brief) is not None,
          "the contrast exception must keep a visible seam or brightness jump inside one picture a fault")


def t_the_brief_names_rising_embers_and_the_soil_grain_line():
    """Ignition arrival 1 run twelve (RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_EMBERS_AND_SOIL_SEAM): station 9 faulted two
    live rising embers (save emberFlights serials 238 and 239, from Fire56061 one cell south) as a stray dot on the
    lightning fire-start mark, and station 1 faulted vanilla Soil.png's own upright grain line, which runs on through
    bare soil where the mod draws nothing, as an ash seam. The cut-off-ash and mark-dot fault rules stay."""
    part = dict(STATIONS[0], part=1, parts=1, crops=[], overview_room=None)
    brief = " ".join(WL.prompt(part, "/judge_room").lower().split())
    check("the_brief_names_rising_ember_sparks_near_a_fire",
          re.search(r"pale-yellow ember sparks[^.]*paused[^.]*hangs?[^.]*mark", brief) is not None
          and re.search(r"pale-yellow dots? near a burning cell[^.]*flying embers?[^.]*never a stray dot", brief)
          is not None,
          "delivered prompt must name paused rising ember sparks over a nearby mark as flying embers")
    check("the_brief_keeps_a_dot_on_a_mark_with_no_fire_a_fault",
          re.search(r"no fire[^.]*part of the mark", brief) is not None,
          "the ember exception must keep a dot on a mark with no flame near it judged as the mark")
    check("the_brief_names_the_soil_grain_line_beyond_a_patch",
          re.search(r"soil\.png[^.]*every 16 cells[^.]*upright grain", brief) is not None
          and re.search(r"bare (?:soil|ground)[^.]*beyond the patch[^.]*never a mod seam", brief) is not None,
          "delivered prompt must name vanilla Soil.png's grain line that runs on past an ash or smoke patch")
    check("the_brief_keeps_a_patch_cut_on_the_grain_line_a_fault",
          re.search(r"patch that stops or turns faint on (?:the|that) line is still a fault", brief) is not None
          and re.search(r"a haze, smoke, ash or soot[^.]*stops in a straight line[^.]*is a fault", brief) is not None,
          "the soil grain exception must keep an ash or smoke patch cut on the line a fault")


def t_the_brief_names_the_thin_body_side_lean_and_a_wash_over_coarser_grain():
    """Ignition arrival 1 run thirteen (RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_THIN_BODY_SOIL): station 8 faulted Greg, a
    stationary Thin-body colonist facing west, as leaning; vanilla ShirtBasic_Thin_east.png draws that slant. Station 1
    faulted a faint ash wash that looks fainter over the coarser side of Soil.png's grain line, where the ash-over-soil
    luminance lift stays smooth (+10.4 .. +9.6 across x=151.6..152.6). A body that really tilts and a patch that stops
    on the line stay faults."""
    part = dict(STATIONS[0], part=1, parts=1, crops=[], overview_room=None)
    brief = " ".join(WL.prompt(part, "/judge_room").lower().split())
    check("the_brief_names_the_thin_body_side_lean",
          re.search(r"thin body[^.]*side[^.]*east or west[^.]*shirtbasic_thin_east", brief) is not None
          and re.search(r"thin-body colonist[^.]*lean[^.]*ordinary rimworld art[^.]*never a leaning", brief) is not None,
          "delivered prompt must name the vanilla Thin body's slanted side view (ShirtBasic_Thin_east) as ordinary art")
    check("the_brief_keeps_a_really_tilted_body_a_fault",
          re.search(r"head[^.]*tilted with (?:it|the body)[^.]*lying[^.]*is judged", brief) is not None,
          "the Thin-body exception must keep a whole pawn drawn tilted, or a body off its head, judged")
    check("the_brief_names_a_faint_wash_over_coarser_soil_grain",
          re.search(r"see-through[^.]*wash[^.]*fainter[^.]*coarser[^.]*grain[^.]*contrast", brief) is not None
          and re.search(r"bare soil just outside the patch[^.]*smoother to coarser[^.]*same line[^.]*never an? "
                        r"(?:ash|mod) cut", brief) is not None,
          "delivered prompt must name a faint wash that looks fainter over Soil.png's coarser grain as contrast")
    check("the_brief_keeps_a_patch_that_stops_on_the_line_a_fault",
          re.search(r"patch that stops on the line[^.]*bare ground[^.]*is always a fault", brief) is not None
          and re.search(r"patch that stops or turns faint on (?:the|that) line is still a fault", brief) is not None,
          "the wash exception must keep an ash or smoke patch that stops on the line a fault")


def t_flowworks_station_lines_identify_intentional_draws():
    """The real station plan carries narrow exceptions and fixture positions to the delivered judge prompt."""
    with open(os.path.join(WL.REPO, "design/concepts/FlowWorks/version/walk_stage.json"), encoding="utf-8") as f:
        stations = json.load(f)["stations"]
    plan = WL.plan([dict(s, n=s["number"]) for s in stations], 250, 250)
    prompts = {s["n"]: WL.prompt(dict(s, part=1, parts=1, crops=[], overview_room=None), "/judge_room")
               for s in plan["stations"]}
    looks = {n: p.split("\nLOOK: ", 1)[1].split("\nTEST NOW: ", 1)[0].lower() for n, p in prompts.items()}
    prompts = {n: " ".join(p.lower().split()) for n, p in prompts.items()}
    check("flowworks_station_lines_identify_intentional_draws",
          "25,28" in looks[1] and "24,34" in looks[1] and "dug ridge" in looks[1]
          and "lip band" in looks[1] and "undug pillar" in looks[1],
          "station 1 must locate the dug ridge and the separate undug pillar")
    check("flowworks_network_fixture_names_follow_the_map",
          re.search(r"central monitor[^.]*148,71[^.]*grey", looks[88]) is not None
          and re.search(r"sprinkler[^.]*150,71[^.]*brass[^.]*continuous pipe", looks[88]) is not None,
          "station 88 must distinguish the grey monitor from the brass sprinkler on continuous pipe")
    check("flowworks_shadow_suppression_is_local_to_its_station",
          "pit colonist casts no ground shadow" in looks[78] and "wireframe" in looks[78]
          and "no shadow" in looks[78] and "near cable" in looks[62] and "in front" in looks[62],
          "stations 78 and 62 must explain the suppressed shadows and the near cable over a pawn")
    check("flowworks_tar_is_intentionally_flat_and_opaque",
          "flat" in looks[90] and "opaque" in looks[90] and "untextured" in looks[90]
          and "still signs" in looks[90] and "clear water" in looks[90],
          "station 90 must retain the body-sign comparison while identifying the flat opaque tar")
    check("flowworks_repair_hardware_and_taped_cord_are_station_scoped",
          all("repair clamps" in looks[n] for n in (88, 91, 92, 93, 94))
          and "colour-taped salvage" in looks[94] and "pale step lip band" in looks[91]
          and not any(w in WL.BRIEF.lower() for w in ("scrapper", "opaque tar", "wireframe bridge")),
          "pipe repairs, taped cable and dug-step lip belong in the station LOOK lines")
    check("flowworks_exceptions_leave_real_faults_to_the_judge",
          "only the named feature" in prompts[88].lower()
          and "placeholder or missing texture" in prompts[88]
          and "does not reach what it should join" in prompts[94]
          and "things drawn over or under each other in a way that looks wrong" in prompts[62]
          and "follows the wall and floor" in prompts[91],
          "station exceptions must leave placeholders, broken joins, layering faults and the pipe path judged")


def t_the_brief_names_a_grey_shirt_hem_slit_on_every_body():
    """The judge of FlowWorks run five called a Female/Thin shirt hem's grey slit a stray tuft (St 8)."""
    part = dict(STATIONS[0], part=1, parts=1, crops=[], overview_room=None)
    brief = " ".join(WL.prompt(part, "/judge_room").lower().split())
    check("the_brief_names_a_grey_shirt_hem_slit_on_every_body",
          re.search(r"female[^.]*thin[^.]*shirt hem[^.]*grey[^.]*slit[^.]*ordinary rimworld art", brief) is not None,
          "delivered prompt must identify the grey slit at a Female or Thin shirt hem (FlowWorks run five, St 8)")


def t_flowworks_run_five_judge_errors_reach_their_stations():
    """The run-five judge errors are named in the delivered prompt of the station where each was made."""
    with open(os.path.join(WL.REPO, "design/concepts/FlowWorks/version/walk_stage.json"), encoding="utf-8") as f:
        stations = json.load(f)["stations"]
    plan = WL.plan([dict(s, n=s["number"]) for s in stations], 250, 250)
    looks = {s["n"]: WL.prompt(dict(s, part=1, parts=1, crops=[], overview_room=None), "/judge_room")
             .split("\nLOOK: ", 1)[1].split("\nTEST NOW: ", 1)[0].lower() for s in plan["stations"]}
    check("flowworks_station_one_compares_water_away_from_warm_soil",
          re.search(r"warm (?:brown )?soil[^.]*compare [^.]*water[^.]*away from (?:the )?soil", looks[1]) is not None,
          "station 1 must direct the judge to compare water away from the warm soil")
    check("flowworks_run_five_judge_errors_reach_their_stations",
          re.search(r"same depth[^.]*one colour", looks[1]) is not None and "contrast" in looks[1]
          and re.search(r"base game'?s battery", looks[93]) is not None
          and re.search(r"unused pump ports? carry copper end caps", looks[93]) is not None
          and re.search(r"base game'?s battery", looks[94]) is not None
          and "distinct silhouette" in looks[95] and "logical pipe" in looks[95]
          and "front, back" in looks[96] and "asymmetric" in looks[96],
          "stations 1, 93, 94, 95 and 96 must carry the run-five calibrations (water contrast, the base game's "
          "battery, copper caps on unused pump ports, grade silhouettes, true front and back views)")


def main():
    cases = (t_a_station_is_cut_into_close_tiles, t_a_capture_is_cut_into_crops_shown_close,
             t_a_cut_that_runs_out_of_memory_is_cut_again, t_the_count_is_the_count_of_files, t_the_bridge_phase_takes_the_close_tiles,
             t_a_route_withheld_for_room_is_asked_again, t_an_absent_capture_is_a_staging_fault, t_the_judge_sees_only_the_pictures_and_the_lines,
             t_ready_only_with_every_verdict_and_no_fault, t_each_judge_part_holds_at_most_forty_crops,
             t_the_verdicts_are_written_beside_the_captures,
             t_the_look_runs_under_the_walk_hold, t_the_stager_prints_ready_only_after_the_look,
             t_the_brief_exempts_walk_signboards, t_the_brief_exempts_base_game_pawn_draws,
             t_a_look_is_three_passes_and_records_the_union, t_the_record_lists_defects_with_named_by,
             t_ready_needs_every_pass_clean_at_every_station, t_the_fix_list_is_the_whole_union_three_pass_defects_first,
             t_no_reader_reads_progress_from_two_counts, t_a_pass_that_could_not_look_is_never_clean,
             t_a_crop_the_judge_skipped_is_asked_for_again, t_a_tile_is_one_shot,
             t_the_brief_names_base_game_walls_shadows_and_the_whole_pictures_scale,
             t_the_brief_names_the_base_games_no_power_bolt, t_the_brief_names_the_base_games_fire,
             t_the_brief_names_base_game_wall_sun_shadows, t_the_brief_names_base_game_upright_draws_and_low_sun,
             t_the_brief_names_run_three_base_game_looks, t_the_brief_names_run_four_base_game_looks,
             t_the_brief_names_base_game_roofed_room_darkness, t_the_brief_names_eastward_dusk_wall_shadows,
             t_the_brief_names_base_game_pebbles_and_shirt_hems, t_the_brief_names_pebbles_under_smoke_or_haze,
             t_the_brief_names_large_pebbles_in_clear_air_and_water_contrast,
             t_the_brief_names_rising_embers_and_the_soil_grain_line,
             t_the_brief_names_the_thin_body_side_lean_and_a_wash_over_coarser_grain,
             t_flowworks_station_lines_identify_intentional_draws,
             t_the_brief_names_a_grey_shirt_hem_slit_on_every_body, t_flowworks_run_five_judge_errors_reach_their_stations)
    for name in sorted(set(sys.argv[1:]) - {t.__name__ for t in cases}):  # a named case that does not exist ran nothing: red
        check(name, False, "no such case in selftest_walk_look")
    for t in cases:
        if sys.argv[1:] and t.__name__ not in sys.argv[1:]:     # `selftest_walk_look.py t_<case> ...` runs those cases
            continue
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a case that raises is a red case, and the others still run
            import traceback
            traceback.print_exc()
            check(t.__name__[2:], False, "raised %s: %s" % (type(e).__name__, e))
    print("selftest_walk_look: %s (%d fail)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
