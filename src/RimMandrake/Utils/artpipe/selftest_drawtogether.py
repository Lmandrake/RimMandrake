#!/usr/bin/env python3
"""Tests for design/specs/2026-12-25-art-drawn-together/boundary.md: several pictures from one Codex request, each finished by a
program. Real daemons on throwaway queues, a mock worker, the away service through a fake `ssh`. No network, no Codex.

    python3 src/RimMandrake/Utils/artpipe/selftest_drawtogether.py [t_name ...]     exit 0 all pass, 1 a failure
"""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("ARTPIPE_STATE_DIR", tempfile.mkdtemp(prefix="drawtogether_state_"))
import art_finish as F  # noqa: E402
import artpiped  # noqa: E402
import drawtogether as T  # noqa: E402
import imagecall  # noqa: E402
import mock_codex_worker as M  # noqa: E402
import selftest_artpipe as SA  # noqa: E402
import selftest_awaydraw as AW  # noqa: E402
from selftest_awaydraw import eq, wait  # noqa: E402


# ------------------------------------------------------------------------------------------------------- finishing

def job(prompt="a red bead, alone", w=256, h=256, **kw):
    return {"id": "j", "prompt": prompt, "canvas": {"width": w, "height": h}, **kw}


def render(tmp, box, size=(1254, 1254), colour=(200, 40, 40, 255), name="r.png"):
    im = Image.new("RGBA", size)
    if box:
        ImageDraw.Draw(im).rectangle((box[0], box[1], box[2] - 1, box[3] - 1), fill=colour)
    im.save(tmp / name)
    return tmp / name


def finished(tmp, r, j, master=None):
    done = F.finish(r, j, tmp / "o.png", master)
    im = Image.open(tmp / "o.png")
    return done, im, (F._solid(im.getchannel("A")) if im.mode == "RGBA" else None)


def near(a, b, by=2):
    assert a and all(abs(x - y) <= by for x, y in zip(a, b)), "%s is not near %s" % (a, b)


def t_an_object_is_centred_and_keeps_its_margin():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        r = render(tmp, (0, 300, 900, 750))
        done, im, box = finished(tmp, r, job())
        eq((done["rule"], im.size), ("fit", (256, 256)))
        near(box, (8, 68, 248, 188))                # 94% wide, in the middle, as tall as it was drawn
        done, im, box = finished(tmp, r, job("a head that fills about the middle half of the canvas"))
        eq(done["rule"], "half")
        near(box, (64, 96, 192, 160))
        done, im, box = finished(tmp, render(tmp, (600, 600, 640, 640)), job(w=1024, h=1024))
        near(box, (492, 492, 532, 532))             # a small render is not enlarged


def t_a_strip_meets_both_edges():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        r = render(tmp, (100, 300, 1700, 600), (1774, 887))
        im = Image.open(r)
        ImageDraw.Draw(im).rectangle((40, 440, 99, 460), fill=(200, 40, 40, 255))       # a feathered end
        im.save(r)
        done, im, box = finished(tmp, r, job("a rope: one strip that runs from the left edge to the right edge", 1024, 512))
        eq(done["rule"], "strip")
        a = im.getchannel("A")
        for x in (0, 1023):
            assert sum(a.crop((x, 0, x + 1, 512)).histogram()[200:]) > 160, "the end at %d is thin" % x


def t_a_change_of_a_picture_keeps_its_frame():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        r = render(tmp, (100, 100, 500, 700))
        for words in ("Keep the same object. Now it is burned", "the view is unchanged, now it is open",
                      "same parts, colours, camera and size. Now it is open"):
            done, im, box = finished(tmp, r, job(words, derive_from="m"))
            eq(done["rule"], "frame", words)
            near(box, (20, 20, 102, 143))
        r_tall = render(tmp, (100, 10, 500, 1244))
        done, im, box = finished(tmp, r_tall, job("the view is unchanged, now it is open", derive_from="m"))
        eq(done["rule"], "frame")
        near((box[0] + box[2], box[1], box[3]), (122, 8, 248))          # shrunk into margin, kept at its own x centre (61)


def t_a_turned_view_is_as_tall_as_its_master():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        master = render(tmp, (300, 100, 900, 1100), name="m.png")                       # 80% tall
        done, im, box = finished(tmp, render(tmp, (500, 200, 700, 1100)), job("seen from behind", derive_from="m"), master)
        eq((done["rule"], box[3] - box[1] in range(203, 207)), ("turned", True), box)
        near((box[0] + box[2], box[1] + box[3]), (256, 256))
        done, im, box = finished(tmp, render(tmp, (200, 900, 1000, 1100)), job("seen from behind", derive_from="m"), master)
        assert box[3] - box[1] < 60, "a view that is really lower stays lower: %s" % (box,)


def t_a_ground_covers_its_canvas_and_tinted_art_is_grey():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        r = render(tmp, (0, 0, 1254, 1254))
        done, im, _ = finished(tmp, r, job("sand", background="opaque"))
        eq((done["rule"], im.mode, im.size, im.getpixel((0, 0))), ("frame", "RGB", (256, 256), (200, 40, 40)))
        r = render(tmp, (300, 300, 900, 900))
        _, im, _ = finished(tmp, r, job("a hood in neutral greyscale"))
        assert len(set(im.getpixel((128, 128))[:3])) == 1, "the hue stayed"
        _, im, _ = finished(tmp, r, job("a beard in neutral greyscale on #ff00ff"))
        eq(im.getpixel((128, 128))[:3], (200, 40, 40), "the key colour is cut out later by its hue")
        im_key = Image.new("RGBA", (1254, 1254), (255, 0, 255, 255))
        ImageDraw.Draw(im_key).rectangle((300, 300, 899, 899), fill=(200, 40, 40, 255))
        im_key.save(tmp / "rk.png")
        done, im, _ = finished(tmp, tmp / "rk.png", job("a beard in neutral greyscale on #ff00ff", derive_from="m"))
        eq((done["rule"], im.getpixel((0, 0)), im.getpixel((128, 128))[:3]), ("frame", (255, 0, 255, 255), (200, 40, 40)))


def t_dust_goes_and_a_useless_render_is_refused():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        im = Image.new("RGBA", (1254, 1254), (0, 0, 0, F.DUST))
        ImageDraw.Draw(im).rectangle((400, 400, 799, 799), fill=(200, 40, 40, 255))
        im.save(tmp / "r.png")
        near(finished(tmp, tmp / "r.png", job())[2], (8, 8, 248, 248))
        eq(Image.open(tmp / "o.png").getpixel((1, 1))[3], 0)
        for box, why in ((None, "empty"), ((0, 0, 1254, 1254), "solid ground")):
            (tmp / "o.png").unlink(missing_ok=True)
            try:
                F.finish(render(tmp, box), job(), tmp / "o.png")
            except ValueError as e:
                assert why in str(e), e
            else:
                raise AssertionError("a render that is %s was taken" % why)
            assert not (tmp / "o.png").exists()
        def fogged(solid, foot=1254):
            im = Image.new("RGBA", (1254, 1254), (200, 200, 200, 0))
            im.paste((210, 210, 210, 30), (0, 0, 1254, 500))
            im.paste((90, 60, 30, solid), (400, 200, 900, foot))
            im.save(tmp / "fog.png")
            return tmp / "fog.png"
        try:
            F.finish(fogged(255, 1000), job(), tmp / "o.png")
        except ValueError as e:
            assert "fog" in str(e), e
        else:
            raise AssertionError("a subject in a grey fog was taken")
        F.finish(fogged(240, 1000), job(), tmp / "o.png")          # a cloud, soft all over, is what the job asked for
        F.finish(fogged(255), job(), tmp / "o.png")                # a subject that meets the edge of its render


# -------------------------------------------------------------------------------------------------- who goes with whom

def order(key, *kin, writes=False):
    return T.Order(imagecall.Shot(key, "p", Path("/x"), agent_writes=writes), kin)


def together(n, slots=None):
    g = object.__new__(T.Together)          # without the thread that serves the orders
    g.slots, g.way, g.cv, g.waiting = slots, T.Way(n), threading.Condition(), []
    return g


def keys(orders):
    return [o.shot.key for o in orders]


def t_a_request_is_made_of_like_pictures():
    g = together(3)
    g.waiting = [order("a", "f", "f_x", "m1"), order("b", "g", "g_y", "m9"), order("c", "f", "f_z", "m2"), order("d", "f", "f_x", "m1"),
                 order("e", "f", "f_x", "m3"), order("v1", "f", "f_x", "m1", writes=True), order("v2", "q", "q", "", writes=True),
                 order("v3", "f", "f_x", "m1", writes=True)]
    eq([keys(g._pick(3)) for _ in range(4)], [["a", "d", "e"], ["b", "c"], ["v1", "v3"], ["v2"]])
    eq(g.waiting, [])


def t_each_order_is_answered_whatever_the_drawing_does():
    calls = []

    def draw(place, shots, on_result):
        calls.append(place)
        on_result(shots[0].key, imagecall.Call(0, "", "", 1.0, False, "ANSWERED", "answered"))
        raise RuntimeError("the machine burned")
    slots = artpiped.Slots(1)
    g = T.Together(slots, T.Way(4), draw)
    first = slots.get()
    got = {}
    ts = [threading.Thread(target=lambda k=k: got.setdefault(k, g.draw(order(k)))) for k in "abc"]
    [t.start() for t in ts]
    wait(lambda: len(g.waiting) == 3, "the orders wait")
    slots.put(first)
    [t.join(20) for t in ts]
    eq(sorted(o.call.code for o in got.values()), [0, 1, 1])
    assert all("burned" in o.call.err for o in got.values() if o.call.code), got
    eq((len(calls), {o.of for o in got.values()}, slots.taken[None]), (1, {3}, 0), "one request, and the slot is free again")


def t_an_order_that_waits_can_be_given_back():
    slots = artpiped.Slots(1)
    drawn = []
    g = T.Together(slots, T.Way(4), lambda place, shots, on: [drawn.append(s.key) or on(s.key, imagecall.Call(
        0, "", "", 1.0, False, "ANSWERED", "answered")) for s in shots])
    first, o = slots.get(), order("a")
    t = threading.Thread(target=g.draw, args=(o,))
    t.start()
    wait(lambda: g.waiting, "it waits")
    g.give_back("stop")
    t.join(10)
    eq((o.call.outcome, o.call.not_run), ("NOT_ASKED", True))
    slots.put(first)
    eq((g.draw(order("b")).call.code, drawn), (0, ["b"]), "and the next one is drawn")


def t_a_stop_waits_only_for_what_is_being_drawn():
    ids = "abcdefgh"
    with scene({i: {"behavior": "ok", "sleep_s": 1.5} for i in ids}) as q:
        for i in ids:
            SA.make_job(q.pending, i, None)
        d = q.daemon("--way", "2")
        wait(q.asked, "nothing is drawn")
        d.send_signal(2)
        d.wait(300)
        asked = [k for r in q.asked() for k in r["keys"]]
        eq((q.names(q.done), q.names(q.active), q.names(q.failed)), (sorted(asked), [], []))
        assert q.names(q.pending) and "codex channel disabled" not in (q.root / "daemon.log").read_text()


def t_the_detectors_cut_holds_for_all_machines_together():
    slots = artpiped.Slots(2)
    slots.offer("guardian", 2)
    slots.cut(3)
    got = [slots.get() for _ in range(3)]
    eq(got, [None, None, "guardian"])
    t = threading.Thread(target=lambda: got.append(slots.get()), daemon=True)
    t.start()
    time.sleep(0.2)
    eq(len(got), 3, "no more than three at once")
    slots.put(None)
    t.join(10)
    eq(len(got), 4)


def t_the_two_switches_are_read_while_the_daemon_runs():
    store, clock, said = {"art.program_finishes": True, "art.pictures_per_request": 4}, [0.0], []

    def make():
        return T.Way(say=said.append, clock=lambda: clock[0], read=lambda name: store[name])
    w = make()
    eq(w.now(), 4)
    store["art.program_finishes"] = False
    eq(w.now(), 4, "the store is not read for each picture")
    clock[0] += T.REREAD_S
    eq(w.now(), 0, "the agent finishes")
    store.update({"art.program_finishes": True, "art.pictures_per_request": 1})
    clock[0] += T.REREAD_S
    eq(w.now(), 1)
    store.clear()
    clock[0] += T.REREAD_S
    eq(w.now(), 1, "a store that cannot be read changes nothing")
    eq(make().now(), 0, "and at a start it gives the way that needs no store")
    assert "could not be read" in said[-1], said


def t_the_switches_are_declared():
    sys.path.insert(0, str(HERE.parents[1] / "rimflow"))
    import control_settings as CS
    for name in T.SETTINGS:
        assert name in CS.DECLARATIONS, name
    eq(CS.DECLARATIONS["art.pictures_per_request"].value_type.bounds, (1, T.MAX_TOGETHER))


def t_the_words_for_the_image_tool_hold_nothing_for_an_agent():
    j = dict(SA.job_dict("hsw_x", None), background="transparent")
    for words, there in ((artpiped.build_job_prompt(j), True), (artpiped.build_job_prompt(j, to_tool=True), False)):
        eq(("[artpipe job" in words, artpiped.NO_PREAMBLE_LINE in words), (there, there))
        assert j["prompt"] in words and "exactly 64x64" in words


# ------------------------------------------------------------------------------------------------------ whole daemons

class Scene(AW.Scene):
    def __init__(self, tmp, control):
        super().__init__(tmp, control)
        self.requests = tmp / "requests.jsonl"
        self.requests.touch()
        self.env["ARTPIPE_MOCK_REQUESTS"] = str(self.requests)
        self.worker = SA.MOCK_WORKER

    def daemon(self, *extra):
        argv = self.daemon_args("-N", "1", "--away", "guardian", "--way", "4", *extra)
        return subprocess.Popen(argv, env=self.env, stdout=open(self.root / "daemon.log", "a"), stderr=subprocess.STDOUT)

    def drain(self, *extra):
        eq(self.daemon("--once", *extra).wait(300) in (0, 1), True)
        return (self.root / "daemon.log").read_text()

    def asked(self):
        return [json.loads(x) for x in self.requests.read_text().splitlines()]

    def manifest(self, i, where=None):
        return json.loads(((where or self.done) / (i + ".manifest.json")).read_text())

    def holds_its_own(self, i):
        im = Image.open(self.artsrc / i / (i + ".png"))
        eq(im.size, (64, 64), i)
        got = im.convert("RGBA").getpixel((32, 32))
        assert all(abs(a - b) <= 2 for a, b in zip(got, (*M.colour_of(i), 255))), "%s holds another picture" % i
        eq(Image.open(self.artsrc / i / (i + "_source_128x128.png")).size, (128, 128), "the render is kept")


@contextlib.contextmanager
def scene(control=None):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        q = Scene(Path(td), control or {})
        try:
            yield q
        finally:
            q.close()


def t_every_job_gets_its_own_picture_from_few_requests():
    ids = ["hsw_%s_%d" % (k, i) for k in ("abyss", "war") for i in range(5)]
    with scene({i: {"behavior": "ok", "sleep_s": 1} for i in ids}) as q:
        for i in ids:
            SA.make_job(q.pending, i, None)
        log = q.drain()
        eq((q.names(q.done), q.names(q.failed), q.names(q.pending), q.names(q.active)), (sorted(ids), [], [], []), log[-1500:])
        asked = q.asked()
        eq(sorted(k for r in asked for k in r["keys"]), sorted(ids), "each is asked for once")
        assert len(asked) < 8, "ten pictures in %d requests" % len(asked)
        for i in ids:
            q.holds_its_own(i)
            m = q.manifest(i)
            eq((m["way"], m["finish"]["rule"], m["daemon_attempts"]), (4, "fit", 1))
        assert max(q.manifest(i)["pictures_in_request"] for i in ids) > 1
        assert all("[artpipe job" not in s["prompt"] for r in asked for s in r["shots"])


def t_one_to_a_request_is_a_switch_of_its_own():
    with scene() as q:
        for i in "abc":
            SA.make_job(q.pending, i, None)
        q.drain("--way", "1")
        eq((sorted(r["keys"][0] for r in q.asked()), {len(r["keys"]) for r in q.asked()}, q.names(q.done)),
           (["a", "b", "c"], {1}, ["a", "b", "c"]))
        [q.holds_its_own(i) for i in "abc"]


def t_with_the_switch_off_the_agent_finishes_as_before():
    with scene() as q:
        SA.make_job(q.pending, "a", q.reference)
        q.drain("--way", "0")
        eq((q.asked(), q.names(q.done), q.manifest("a")["way"], q.manifest("a")["finish"]), ([], ["a"], 0, None))


def t_a_failed_picture_fails_alone():
    with scene({"b": "tool_error", "a": {"behavior": "ok", "sleep_s": 0.5}}) as q:
        for i in "abcd":
            SA.make_job(q.pending, i, None)
        q.drain()
        eq((q.names(q.done), q.names(q.failed)), (["a", "c", "d"], ["b"]))
        eq(q.manifest("b", q.failed)["daemon_attempts"], artpiped.MAX_CODEX_ATTEMPTS)
        [q.holds_its_own(i) for i in "acd"]


def t_a_limit_in_a_request_costs_the_pictures_after_it_nothing():
    """Each of a, b and c would be refused, and a refusal files it as failed. Only the first one asked for is."""
    with scene({"z": {"behavior": "ok", "sleep_s": 2}, **{i: "rate_limited" for i in "abc"}}) as q:
        SA.make_job(q.pending, "z", None, priority=1)
        d = q.daemon()
        try:
            wait(q.asked, "the slot is taken")
            for i in "abc":
                SA.make_job(q.pending, i, None, refusals=artpiped.RATE_LIMIT_REQUEUES)
            wait(lambda: q.names(q.failed) and not q.names(q.active), "one is refused, none goes on", 60)
        finally:
            d.send_signal(2)
            d.wait(300)
        log = (q.root / "daemon.log").read_text()
        assert "codex channel disabled" not in log, log[-1500:]
        eq((q.names(q.done), len(q.names(q.failed)), len(q.names(q.pending))), (["z"], 1, 2), log[-1500:])
        eq(sorted(k for r in q.asked() for k in r["keys"]), ["a", "b", "c", "z"], "none was asked for again")


def t_a_request_that_could_not_start_spends_no_attempt():
    with scene({i: "dead_login" for i in "ab"}) as q:
        for i in "ab":
            SA.make_job(q.pending, i, None)
        q.env["ARTPIPE_PREFLIGHT_RECHECK_S"] = "600"
        log = q.drain()
        eq((q.names(q.pending), q.names(q.failed)), (["a", "b"], []), log[-1500:])
        assert "codex channel disabled" in log


def t_a_worker_that_dies_loses_one_attempt_of_one_picture():
    got = {}
    with tempfile.TemporaryDirectory() as td:
        control = Path(td) / "c.json"
        control.write_text(json.dumps({"b": "crash"}))
        shots = [imagecall.Shot(k, "p", Path(td) / (k + ".png")) for k in "abcd"]
        with mock.patch.dict(os.environ, ARTPIPE_MOCK_CONTROL=str(control)):
            imagecall.call_many(SA.MOCK_WORKER, shots, 60, "low", None, None, got.setdefault)
    eq({k: (c.code, c.outcome, c.not_run) for k, c in got.items()},
       {"a": (0, "ANSWERED", False), "b": (3, None, False), "c": (2, "NOT_ASKED", True), "d": (2, "NOT_ASKED", True)})


def t_a_turned_view_is_left_to_the_agent_and_a_change_is_not():
    with scene() as q:
        for i, words in (("a", "seen from behind"), ("b", "the view is unchanged, now it is burned")):
            SA.make_job(q.pending, i, q.reference, prompt=words)
        SA.make_job(q.pending, "c", None)
        q.drain()
        eq({s["key"]: (s["agent_writes"], len(s["images"])) for r in q.asked() for s in r["shots"]},
           {"a": (True, 1), "b": (False, 1), "c": (False, 0)})


def t_guardian_draws_several_to_a_request_too():
    ids = ["j%d" % i for i in range(9)]
    with scene({i: {"behavior": "ok", "sleep_s": 1.0} for i in ids}) as q:
        for n, i in enumerate(ids):
            SA.make_job(q.pending, i, q.reference if n == 8 else None, prompt="the view is unchanged" if n == 8 else None)
        q.serve(1)
        log = q.drain()
        eq((q.names(q.done), q.names(q.failed)), (ids, []), log[-1500:])
        away = [i for i in ids if q.manifest(i)["drawn_on"] == "guardian"]
        eq(sorted(away), sorted(k for r in q.asked() if r["home"] == str(q.away_home) for k in r["keys"]))
        assert len(away) > 1 and any(len(r["keys"]) > 1 for r in q.asked() if r["home"] == str(q.away_home)), q.asked()
        [q.holds_its_own(i) for i in ids[:8]]
        eq(list((q.root / "away_work").iterdir()), [], "nothing stays on the other machine")


def t_a_lost_machine_costs_its_pictures_nothing():
    ids = ["j%d" % i for i in range(6)]
    with scene({i: {"behavior": "ok", "sleep_s": 1.5} for i in ids}) as q:
        for i in ids:
            SA.make_job(q.pending, i, None)
        q.serve(1)
        d = q.daemon("--once")
        wait(lambda: any(r["home"] == str(q.away_home) for r in q.asked()), "nothing was drawn away")
        q.service.kill()
        subprocess.run(["pkill", "-KILL", "-f", str(q.away_home)])
        eq(d.wait(300), 0, (q.root / "daemon.log").read_text()[-1500:])
        eq((q.names(q.done), q.names(q.failed)), (ids, []))
        [q.holds_its_own(i) for i in ids]


def main():
    tests = [t_an_object_is_centred_and_keeps_its_margin, t_a_strip_meets_both_edges,
             t_a_change_of_a_picture_keeps_its_frame, t_a_turned_view_is_as_tall_as_its_master,
             t_a_ground_covers_its_canvas_and_tinted_art_is_grey, t_dust_goes_and_a_useless_render_is_refused,
             t_a_request_is_made_of_like_pictures, t_each_order_is_answered_whatever_the_drawing_does,
             t_an_order_that_waits_can_be_given_back, t_a_stop_waits_only_for_what_is_being_drawn,
             t_the_detectors_cut_holds_for_all_machines_together, t_the_two_switches_are_read_while_the_daemon_runs,
             t_the_switches_are_declared, t_the_words_for_the_image_tool_hold_nothing_for_an_agent,
             t_every_job_gets_its_own_picture_from_few_requests, t_one_to_a_request_is_a_switch_of_its_own,
             t_with_the_switch_off_the_agent_finishes_as_before, t_a_failed_picture_fails_alone,
             t_a_limit_in_a_request_costs_the_pictures_after_it_nothing,
             t_a_request_that_could_not_start_spends_no_attempt, t_a_worker_that_dies_loses_one_attempt_of_one_picture,
             t_a_turned_view_is_left_to_the_agent_and_a_change_is_not, t_guardian_draws_several_to_a_request_too,
             t_a_lost_machine_costs_its_pictures_nothing]
    tests = [t for t in tests if not sys.argv[1:] or t.__name__ in sys.argv[1:]]

    def one(t):
        try:
            t()
            return "PASS  " + t.__name__, 0
        except Exception as e:  # noqa: BLE001 - a test that raises is a failure with its cause, never a skip
            return "FAIL  %s  -- %s: %s" % (t.__name__, type(e).__name__, str(e)[-900:]), 1
    with ThreadPoolExecutor(3) as pool:
        bad = 0
        for line, n in pool.map(one, tests):
            print(line, flush=True)
            bad += n
    print("%d of %d failed" % (bad, len(tests)) if bad else "ALL PASS (%d tests)" % len(tests))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
