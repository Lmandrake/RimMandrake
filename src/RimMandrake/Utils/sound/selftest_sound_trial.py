#!/usr/bin/env python3
"""selftest_sound_trial.py: the promises of design/specs/2026-12-30-sound-trial/boundary.md, one test each.

The page tests run in headless Chromium with the sound muted, on made-up clips of 0.4 s. No sound leaves the machine.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402
import roster  # noqa: E402
import trial  # noqa: E402

KEY72 = [{"kind": "trial", "src": f"t{i}", "name": f"t{i}"} for i in range(60)] + \
        [{"kind": "refused", "src": f"r{i}", "name": f"r{i}"} for i in range(6)] + \
        [{"kind": "base", "src": f"b{i}", "name": f"b{i}"} for i in range(6)]


def marks(new, caught, base=0):
    return list(range(new)) + list(range(60, 60 + caught)) + list(range(66, 66 + base))


def tone(seconds, hz=440.0, amp=0.3, rate=trial.RATE):
    t = np.arange(int(seconds * rate)) / rate
    return np.repeat((amp * np.sin(2 * np.pi * hz * t))[:, None], 2, axis=1)


def make_folder(d, n=6, seconds=0.4, door=""):
    d = Path(d)
    (d / "clips").mkdir(parents=True)
    kinds = ["trial"] * (n - 2) + ["refused", "base"]
    for i in range(n):
        trial.write_wav(d / "clips" / f"{i:02d}.wav", tone(seconds, 300 + 50 * i))
    trial.write_json(d / "key.json", {"id": "T1", "port": 0, "door": door, "clips": [
        {"kind": k, "src": f"SECRET_{k}_{i}", "name": f"Clip {i}"} for i, k in enumerate(kinds)]})
    trial.write_json(d / "trial.json", {"id": "T1", "gap": 1.0, "seconds": 9, "clips": [
        {"name": f"Clip {i}", "line": f"Line {i}."} for i in range(n)]})
    (d / "index.html").write_bytes((HERE / "trial_page.html").read_bytes())
    return d


class Served:
    """The real server program on a real port. stop() kills it; start() brings it back on the same port."""

    def __init__(self, folder):
        self.folder, self.port = folder, 0
        self.start()

    def start(self):
        self.p = subprocess.Popen([sys.executable, str(HERE / "trial.py"), "serve", str(self.folder),
                                   "--port", str(self.port)], stdout=subprocess.PIPE, text=True)
        self.port = int(self.p.stdout.readline().strip().rstrip("/").rsplit(":", 1)[1])

    def stop(self):
        self.p.kill()
        self.p.wait()
        self.p.stdout.close()

    def get(self, path):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()


def wait_for(what, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        got = what()
        if got:
            return got
        time.sleep(0.02)
    raise AssertionError("it did not happen in %d s" % seconds)


class Result(unittest.TestCase):
    def test_table_of_the_design(self):
        for new, caught, base, want in [
                (9, 6, 0, "good"), (10, 6, 0, "cards"), (17, 5, 1, "cards"), (18, 6, 0, "wrong"), (0, 5, 1, "good"),
                (5, 4, 0, "no-reading"), (18, 4, 0, "no-reading"), (5, 6, 2, "no-reading")]:
            r = trial.judge(KEY72, marks(new, caught, base))
            self.assertEqual((want, new, caught, base), (r["verdict"], r["trial"], r["caught"], r["base"]))
            self.assertEqual(3, len(r["lines"]))
            self.assertTrue(r["next"])

    def test_failed_check_keeps_the_marks(self):
        """The user, 2026-12-31: his 30 marks were real refusals, and the result told him that they "tell us nothing"."""
        for caught, base in [(1, 3), (4, 0), (6, 2)]:
            r = trial.judge(KEY72, marks(30, caught, base))
            said = " ".join(r["lines"] + [r["next"]])
            self.assertEqual("no-reading", r["verdict"])
            self.assertNotIn("nothing", said)
            self.assertNotIn("did not work", said)
            self.assertIn("cannot say whether the sounds that you did not mark are good", said)
            self.assertIn("The 30 sounds that you marked are not used", said)
        # must stay green: a trial whose planted clips came out right says nothing of a failed check
        said = " ".join(trial.judge(KEY72, marks(5, 6, 0))["lines"])
        self.assertNotIn("cannot say", said)

    def test_range_is_exact(self):
        self.assertEqual((7, 27), trial.share_range(9, 60))       # both figures stand on the design page
        self.assertEqual((19, 43), trial.share_range(18, 60))
        self.assertEqual((0, 6), trial.share_range(0, 60))
        self.assertEqual((94, 100), trial.share_range(60, 60))


class Build(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)

    def test_broken_files_named(self):
        good = tone(2) * np.linspace(0.2, 1, 2 * trial.RATE)[:, None]
        self.assertEqual([], trial.faults(good, trial.RATE))
        self.assertEqual(["silent"], trial.faults(good * 0, trial.RATE))
        late = np.concatenate([np.zeros((trial.RATE, 2)), good])
        self.assertIn("starts with 1.0 s of silence", trial.faults(late, trial.RATE))
        hole = good.copy()
        hole[50000:50960] = 0
        self.assertIn("a hole of 20 ms", " ".join(trial.faults(hole, trial.RATE)))
        flat = np.clip(tone(2, 100, 1.0), -0.5, 0.5)
        self.assertIn("clipped", " ".join(trial.faults(flat, trial.RATE)))
        # must stay green: a clean deep tone, a quiet tone, and a rhythm of short sounds with silence between them
        for clean in (tone(5, 40, 0.8), tone(5, 200, 0.02)):
            self.assertEqual([], trial.faults(np.round(clean * 32767) / 32768, trial.RATE))
        beat = good * (np.arange(len(good)) % 9600 < 6000)[:, None]
        self.assertEqual([], trial.faults(beat, trial.RATE))

    def test_five_seconds_at_most(self):
        x = trial.cut(tone(9), loop=False)
        self.assertEqual(5 * trial.RATE, len(x))
        self.assertLess(abs(x[-1]).max(), 0.001)
        self.assertLess(abs(x[int(4.8 * trial.RATE):]).max(), 0.3 * 0.25)
        self.assertGreater(abs(x[int(3.9 * trial.RATE):4 * trial.RATE]).max(), 0.29)
        self.assertEqual(int(1.2 * trial.RATE), len(trial.cut(tone(1.2), loop=False)))

    def clip_list(self, n=8, broken=False):
        d = self.tmp / "refused"
        d.mkdir()
        clips = []
        for i in range(n):
            x = tone(0.6 if i % 2 else 7, 200 + 90 * i, 0.02 * (i + 1))
            trial.write_wav(d / f"{i}.wav", x * 0 if broken and i == 3 else x)
            clips.append({"kind": "refused", "src": f"{i}.wav", "loop": False, "name": f"N{i}", "line": "L."})
        # all come from one folder; the order rule has its own test
        self.addCleanup(setattr, trial, "play_order", trial.play_order)
        trial.play_order = lambda c, seed: list(range(len(c)))
        p = self.tmp / "list.json"
        p.write_text(json.dumps({"seed": 1, "clips": clips}))
        return p, d

    def test_even_loudness(self):
        lst, src = self.clip_list()
        self.assertEqual(0, trial.build(lst, self.tmp / "out", src, "", 1))
        files = sorted((self.tmp / "out" / "clips").glob("*.wav"))
        self.assertEqual(8, len(files))
        for f in files:
            level, peak = trial.loudness(f)
            self.assertLess(abs(level + 20), 0.5, f.name)
            self.assertLess(peak, -1)
            self.assertLessEqual(len(trial.decode(f)), 5 * trial.RATE)

    def test_peak_ceiling(self):
        def burst(ms, bed):
            x = tone(0.6, 300.0, bed)
            n = int(ms / 1000 * trial.RATE)
            a = int(0.1 * trial.RATE)
            b = 0.5 * np.sin(np.pi * np.arange(n) / n) * np.sin(2 * np.pi * 1000.0 * np.arange(n) / trial.RATE)
            x[a:a + n] += b[:, None]
            return x

        self.addCleanup(setattr, trial, "play_order", trial.play_order)
        trial.play_order = lambda c, seed: list(range(len(c)))
        d = self.tmp / "refused"
        d.mkdir()
        trial.write_wav(d / "under.wav", burst(10.0, 0.03))
        trial.write_wav(d / "over.wav", burst(8.5, 0.015))
        # must stay green: a sharp clip whose peak stays under -1 dBFS builds cleanly
        p_ok = self.tmp / "ok.json"
        p_ok.write_text(json.dumps({"seed": 1, "clips": [
            {"kind": "refused", "src": "under.wav", "loop": False, "name": "U", "line": "L."}]}))
        out_ok = self.tmp / "out_ok"
        self.assertEqual(0, trial.build(p_ok, out_ok, d, "", 1))
        level, peak = trial.loudness(out_ok / "clips" / "00.wav")
        self.assertLess(abs(level + 20), 0.5)
        self.assertGreater(peak, -3)
        self.assertLess(peak, -1)
        # over -1 dBFS after normalizing to -20 LUFS: build must refuse it and name the peak fault
        p_bad = self.tmp / "bad.json"
        p_bad.write_text(json.dumps({"seed": 1, "clips": [
            {"kind": "refused", "src": "over.wav", "loop": False, "name": "O", "line": "L."}]}))
        out_bad = self.tmp / "out_bad"
        self.assertEqual(1, trial.build(p_bad, out_bad, d, "", 1))
        rows = json.loads((out_bad / "measured.json").read_text(encoding="utf-8"))
        self.assertEqual(["over.wav"], [r["src"] for r in rows if r["faults"]])
        self.assertTrue(any("peaks at" in f for f in rows[0]["faults"]), rows[0]["faults"])

    def test_build_exits_1_on_a_broken_file(self):
        lst, src = self.clip_list(broken=True)
        self.assertEqual(1, trial.build(lst, self.tmp / "out", src, "", 1))
        rows = json.loads((self.tmp / "out" / "measured.json").read_text())
        self.assertEqual(["3.wav"], [r["src"] for r in rows if r["faults"]])

    def test_answers_are_not_overwritten(self):
        lst, src = self.clip_list()
        out = make_folder(self.tmp / "out")
        (out / "answers.json").write_text("{}")
        with self.assertRaises(SystemExit):
            trial.build(lst, out, src, "", 1)
        self.assertEqual("{}", (out / "answers.json").read_text())

    def test_plants_stand_apart(self):
        for seed in range(20):
            order = trial.play_order(KEY72, seed)
            self.assertEqual(list(range(72)), sorted(order))
            planted = [KEY72[i]["kind"] != "trial" for i in order]
            self.assertFalse(any(planted[:3]) or any(a and b for a, b in zip(planted, planted[1:])))

    def test_built_trial_json_hides_plants(self):
        lst, src = self.clip_list(n=2)
        out = self.tmp / "out"
        self.assertEqual(0, trial.build(lst, out, src, "", 1))
        raw = (out / "trial.json").read_text(encoding="utf-8")
        self.assertNotIn("refused", raw)
        self.assertNotIn("0.wav", raw)
        doc = json.loads(raw)
        self.assertEqual([{"name", "line"}] * 2, [set(c) for c in doc["clips"]])

    def test_build_resolves_relative_door(self):
        lst, src = self.clip_list(n=2)
        sub = self.tmp / "sub"
        sub.mkdir()
        door = sub / "door.py"
        door.write_text("import sys, pathlib\nwith open(pathlib.Path(__file__).with_name('told'), 'a') as f:\n"
                        "    f.write(' '.join(sys.argv[1:]) + '\\n')\n")
        out = self.tmp / "out"
        old_cwd = os.getcwd()
        self.addCleanup(os.chdir, old_cwd)
        os.chdir(self.tmp)
        self.assertEqual(0, trial.build(lst, out, src, "sub/door.py", 0))
        key = json.loads((out / "key.json").read_text(encoding="utf-8"))
        self.assertEqual(str(door.resolve()), key["door"])
        out_nodoor = self.tmp / "out_nodoor"
        self.assertEqual(0, trial.build(lst, out_nodoor, src, "", 0))
        self.assertEqual("", json.loads((out_nodoor / "key.json").read_text(encoding="utf-8"))["door"])
        elsewhere = self.tmp / "elsewhere"
        elsewhere.mkdir()
        os.chdir(elsewhere)
        t = trial.Trial(out)
        t.save({"trial": key["id"], "seq": 1, "pos": 2, "marks": [0]})
        told = wait_for(lambda: (sub / "told").exists() and (sub / "told").read_text(), seconds=5)
        self.assertTrue(told.startswith("say The user finished"))


class Server(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = make_folder(Path(t.name) / "f")

    def test_page_never_learns_the_plants(self):
        s = Served(self.dir)
        self.addCleanup(s.stop)
        (self.dir / "result.json").write_text("{}")
        for path in ("/key.json", "/result.json", "/answers.json", "/clips/../key.json", "/measured.json", "/trial.py"):
            self.assertEqual(404, s.get(path)[0], path)
        for path in ("/", "/trial.json", "/state", "/clips/00.wav"):
            code, body = s.get(path)
            self.assertEqual(200, code, path)
            self.assertNotIn(b"SECRET", body)
        t = trial.Trial(self.dir)
        self.assertNotIn("result", t.save({"trial": "T1", "seq": 1, "pos": 5, "marks": [4]}))
        self.assertIn("result", t.save({"trial": "T1", "seq": 2, "pos": 6, "marks": [4]}))

    def test_older_answers_refused(self):
        t = trial.Trial(self.dir)
        t.save({"trial": "T1", "seq": 5, "pos": 3, "marks": [1]})
        with self.assertRaises(trial.Stale):
            t.save({"trial": "T1", "seq": 4, "pos": 2, "marks": []})
        t.save({"trial": "T1", "seq": 5, "pos": 3, "marks": [1]})      # the same save again is no fault
        for wrong in ({"trial": "other"}, {"pos": 7}, {"marks": [5]}, {"marks": [1, 1]}, {"seq": None}):
            with self.assertRaises(ValueError):
                t.save({"trial": "T1", "seq": 6, "pos": 3, "marks": [1], **wrong})
        self.assertEqual([1], t.state()["marks"])

    def test_end_tells_the_conductor(self):
        door = self.dir / "door.py"
        door.write_text("import sys, pathlib\nwith open(pathlib.Path(__file__).with_name('told'), 'a') as f:\n"
                        "    f.write(' '.join(sys.argv[1:]) + '\\n')\n")
        key = json.loads((self.dir / "key.json").read_text())
        trial.write_json(self.dir / "key.json", {**key, "door": str(door)})
        t = trial.Trial(self.dir)
        t.save({"trial": "T1", "seq": 1, "pos": 5, "marks": [0, 4]})
        self.assertFalse((self.dir / "result.json").exists())
        t.save({"trial": "T1", "seq": 2, "pos": 6, "marks": [0, 4]})
        t.save({"trial": "T1", "seq": 3, "pos": 6, "marks": [0, 4]})
        told = wait_for(lambda: (self.dir / "told").exists() and (self.dir / "told").read_text())
        time.sleep(0.5)
        self.assertEqual(1, (self.dir / "told").read_text().count("\n"), told)
        self.assertTrue(told.startswith("say The user finished"))
        r = json.loads((self.dir / "result.json").read_text())
        self.assertEqual(["SECRET_trial_0", "SECRET_refused_4"], [m["src"] for m in r["marked"]])


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        env = dict(os.environ)
        libs = roster.browser_libs()
        if libs:
            env["LD_LIBRARY_PATH"] = libs + ":" + env.get("LD_LIBRARY_PATH", "")
        cls.pw = sync_playwright().start()
        cls.br = cls.pw.chromium.launch(env=env, args=["--mute-audio"])

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.pw.stop()

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)

    def serve(self, **kw):
        self.dir = make_folder(self.tmp / "f", **kw)
        self.srv = Served(self.dir)
        self.addCleanup(lambda: self.srv.stop())
        self.ctx = self.br.new_context()
        self.addCleanup(self.ctx.close)

    def open(self):
        pg = self.ctx.new_page()
        self.errors = []
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        pg.goto(f"http://localhost:{self.srv.port}/")
        pg.wait_for_selector("#go:visible")
        pg.click("#go")
        return pg

    def disk(self):
        return trial.read_json(self.dir / "answers.json") or {"pos": 0, "marks": []}

    def at(self, pg, pos):
        wait_for(lambda: pg.evaluate("document.body.dataset.pos") == str(pos))

    def test_press_counts_for_its_clip(self):
        self.serve()
        pg = self.open()
        self.at(pg, 1)
        time.sleep(0.15)                    # while clip 1 sounds
        pg.keyboard.down("Space")
        pg.keyboard.down("Space")           # held: the browser repeats the key
        pg.keyboard.up("Space")
        pg.keyboard.press("Space")
        self.assertIn("Clip 1", pg.inner_text("#said"))
        self.assertEqual("Marked bad", pg.inner_text("#mark"))
        self.at(pg, 3)
        time.sleep(1.1)                     # clip 3 (0.4 s) is over, its second is not
        pg.keyboard.press("Space")
        self.assertIn("Clip 3", pg.inner_text("#said"))
        pg.wait_for_selector("#end:visible")
        self.assertEqual([1, 3], self.disk()["marks"])
        self.assertEqual(3, pg.locator("#lines p").count())
        self.assertIn("What happens next", pg.inner_text("#next"))
        self.assertEqual([], self.errors)

    def test_backspace_takes_back(self):
        self.serve()
        pg = self.open()
        pg.keyboard.press("Backspace")
        self.assertIn("no press", pg.inner_text("#said"))
        pg.keyboard.press("Space")
        self.at(pg, 1)
        pg.keyboard.press("Space")
        pg.keyboard.press("Backspace")
        self.assertIn("Clip 1", pg.inner_text("#said"))
        self.assertEqual("", pg.inner_text("#mark"))
        wait_for(lambda: self.disk()["marks"] == [0])
        self.at(pg, 2)
        pg.keyboard.press("Backspace")      # clip 0 is long over
        wait_for(lambda: self.disk()["marks"] == [])

    def test_pause_stops_the_time(self):
        self.serve()
        pg = self.open()
        for stop, go in ((lambda: pg.keyboard.press("p"), lambda: pg.keyboard.press("p")),
                         (lambda: pg.evaluate("dispatchEvent(new Event('blur'))"), lambda: pg.click("#on"))):
            stop()
            was = pg.evaluate("document.body.dataset.pos")
            clock = pg.evaluate("ctx.currentTime")
            time.sleep(2.5)                 # longer than a clip and its second
            self.assertLess(pg.evaluate("ctx.currentTime") - clock, 0.2)        # the sound itself stands still
            self.assertEqual(was, pg.evaluate("document.body.dataset.pos"))
            self.assertIn("Paused", pg.inner_text("#why"))
            pg.keyboard.press("Backspace")
            self.assertIn("Paused", pg.inner_text("#why"))      # a key while it rests does not hide that
            go()
            self.at(pg, int(was) + 1)
        # the button that he clicked does not take the space bar
        pg.keyboard.press("Space")
        self.assertIn("Heard", pg.inner_text("#said"))
        self.assertTrue(pg.is_hidden("#paused"))

    def test_closed_page_loses_nothing(self):
        self.serve()
        pg = self.open()
        self.at(pg, 2)
        pg.keyboard.press("Space")
        wait_for(lambda: self.disk()["marks"] == [2])
        self.srv.stop()                     # the server dies: the browser alone holds the next press
        self.at(pg, 3)
        pg.keyboard.press("Space")
        pg.wait_for_selector("#trouble:visible")
        self.assertEqual([2], self.disk()["marks"])
        pg.close()
        self.srv.start()
        pg = self.ctx.new_page()
        pg.goto(f"http://localhost:{self.srv.port}/")
        pg.wait_for_selector("#go:visible")
        self.assertEqual("Go on", pg.inner_text("#go"))
        wait_for(lambda: self.disk()["marks"] == [2, 3])
        pg.click("#go")
        self.at(pg, 3)
        self.assertEqual("Marked bad", pg.inner_text("#mark"))
        pg.wait_for_selector("#end:visible")
        self.assertEqual([2, 3], self.disk()["marks"])
        pg.reload()                         # opened once more after the end
        pg.wait_for_selector("#end:visible")

    def test_older_window_reloads(self):
        self.serve()
        pg = self.open()
        self.at(pg, 1)
        urllib.request.urlopen(urllib.request.Request(      # another window saves through the same server
            f"http://127.0.0.1:{self.srv.port}/state", headers={"Content-Type": "application/json"},
            data=json.dumps({"trial": "T1", "seq": 99, "pos": 4, "marks": [0]}).encode())).close()
        pg.keyboard.press("Space")
        pg.wait_for_selector("#go:visible")
        self.assertEqual([0], self.disk()["marks"])


def run(*names):
    """Run the named cases; an AssertionError when one of them is not green."""
    out = unittest.TextTestRunner(verbosity=0).run(unittest.defaultTestLoader.loadTestsFromNames(names, sys.modules[__name__]))
    assert out.testsRun == len(names) and out.wasSuccessful(), f"red: {names}"


def t_table_of_the_design():
    run("Result.test_table_of_the_design")


def t_failed_check_keeps_the_marks():
    run("Result.test_failed_check_keeps_the_marks")


def t_range_is_exact():
    run("Result.test_range_is_exact")


def t_page_never_learns_the_plants():
    run("Server.test_page_never_learns_the_plants", "Build.test_built_trial_json_hides_plants")


def t_press_counts_for_its_clip():
    run("Page.test_press_counts_for_its_clip")


def t_backspace_takes_back():
    run("Page.test_backspace_takes_back")


def t_pause_stops_the_time():
    run("Page.test_pause_stops_the_time")


def t_closed_page_loses_nothing():
    run("Page.test_closed_page_loses_nothing")


def t_older_answers_refused():
    run("Server.test_older_answers_refused", "Page.test_older_window_reloads")


def t_even_loudness():
    run("Build.test_even_loudness", "Build.test_peak_ceiling")


def t_five_seconds_at_most():
    run("Build.test_five_seconds_at_most")


def t_broken_files_named():
    run("Build.test_broken_files_named", "Build.test_build_exits_1_on_a_broken_file")


def t_plants_stand_apart():
    run("Build.test_plants_stand_apart")


def t_answers_are_not_overwritten():
    run("Build.test_answers_are_not_overwritten")


def t_end_tells_the_conductor():
    run("Server.test_end_tells_the_conductor", "Build.test_build_resolves_relative_door")


def main():
    red = 0
    for t in (t_table_of_the_design,
              t_failed_check_keeps_the_marks,
              t_range_is_exact,
              t_page_never_learns_the_plants,
              t_press_counts_for_its_clip,
              t_backspace_takes_back,
              t_pause_stops_the_time,
              t_closed_page_loses_nothing,
              t_older_answers_refused,
              t_even_loudness,
              t_five_seconds_at_most,
              t_broken_files_named,
              t_plants_stand_apart,
              t_answers_are_not_overwritten,
              t_end_tells_the_conductor):
        try:
            t()
            print("ok   " + t.__name__)
        except AssertionError as e:
            red += 1
            print(f"FAIL {t.__name__}: {e}")
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
