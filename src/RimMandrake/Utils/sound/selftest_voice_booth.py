#!/usr/bin/env python3
"""selftest_voice_booth.py: the promises of design/specs/2026-12-31-voice-booth/boundary.md, one test each.

The page tests run in headless Chromium with the sound muted and a made-up microphone. Nobody is recorded, no sound leaves the machine.
Runs itself again in the environment of the booth (booth.py env), which holds scipy and parselmouth.
"""
import ast
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import booth  # noqa: E402

if __name__ == "__main__" and Path(sys.prefix).resolve() != booth.ENV.resolve():
    os.execv(booth.env("playwright"), [booth.env("playwright"), __file__, *sys.argv[1:]])

import numpy as np  # noqa: E402
from scipy import signal  # noqa: E402
import booth_animals  # noqa: E402
import booth_dsp as D  # noqa: E402
import voices  # noqa: E402

SR = D.SR


def voice(seconds=1.2, hz=150.0, top=3000, level=.4):
    """A made-up voice: the harmonics of a gliding tone, none over `top` Hz, with soft ends."""
    t = np.arange(int(seconds * SR)) / SR
    f = hz * 2 ** (.2 * np.sin(2 * np.pi * .7 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(k * ph) / k for k in range(1, int(top / (hz * 1.15)) + 1))
    return D.fade(x / np.abs(x).max() * level, .05, .15)


def take(room=-90.0, pause=.5):
    """Silence, a cry, silence, a cry, silence, in a room of this loudness."""
    q = np.zeros(int(pause * SR))
    x = np.concatenate([q, voice(), q, voice(.8, 190), q])
    return x + np.random.default_rng(1).normal(0, 10 ** (room / 20), len(x))


def hiss(x):
    """dB: what lies over 14 kHz, against the whole. The made-up voice has nothing there, at any speed that a change plays it."""
    f, p = signal.welch(x, SR, nperseg=4096)
    return 10 * np.log10(p[f > 14000].sum() / p.sum() + 1e-15)


def dirty(x):
    """What the user refuses, as a program can hear it."""
    out = ["hiss"] if hiss(x) > -55 else []
    return out + (["cut off"] if D.flat_ms(x) > .2 or np.abs(x).max() > .9 else [])


class Changes(unittest.TestCase):
    def every(self, x):
        for kind in D.KINDS:
            for size in (.2, 1.0, 9.0):
                for c in D.change(x, kind, size):
                    yield f"{kind} {size} {c['key']}", c["sound"]

    def test_changes_are_clean(self):
        n = 0
        for name, y in self.every(take()):
            self.assertEqual([], dirty(y), name)
            n += 1
        self.assertGreaterEqual(n, 3 * 3 * len(D.KINDS))
        y = D.change(take(), "giant", 9)[0]["sound"]              # planted: each fault that he named turns it red
        rng = np.random.default_rng(2)
        self.assertEqual(["hiss"], dirty(y * .8 + rng.normal(0, .004, len(y))))
        self.assertIn("hiss", dirty(np.round(y * .8 * 24) / 24))
        self.assertIn("cut off", dirty(np.clip(y * 4, -.8, .8)))

    def test_changes_are_clean_with_the_throat_moved(self):
        """Smaller and Bigger to their ends: a fast change of speed puts nothing up where the voice never was."""
        bad = [f"{kind} {size} {throat} {c['key']} {dirty(c['sound'])}" for kind in D.KINDS for size in (.02, 1.0, 9.0) for throat in (.5, 2.0)
               for c in D.change(take(), kind, size, throat) if dirty(c["sound"])]
        self.assertEqual([], bad)

    def test_room_is_taken_out(self):
        """A room 35 dB under the voice is gone from the pauses of a changed sound; the voice is still there."""
        x = take(room=-50)
        y = D.ready(x)
        lv = D.frames_db(y)
        self.assertGreater(lv.max(), -14)
        gap = D.frames_db(y[int(1.35 * SR):int(1.55 * SR)])        # the pause between the two cries
        self.assertLess(gap.max(), lv.max() - 60)
        raw = D.frames_db(x[int(1.85 * SR):int(2.05 * SR)])
        self.assertGreater(raw.max(), D.frames_db(x).max() - 48)   # the room was really there

    def test_even_loudness_and_length(self):
        for name, y in self.every(np.concatenate([take()] * 5)):
            self.assertLessEqual(np.abs(y).max(), 10 ** (-1 / 20) + 1e-6, name)
            self.assertLessEqual(D.loudness(y), -16.9, name)
            self.assertLessEqual(len(y), 9 * SR, name)
            self.assertLess(abs(y[-1]) + abs(y[0]), .01, name)

    def test_bigger_animal_deeper_voice(self):
        def pitch(size, throat=1.0):
            f = D.tune(D.change(take(), "grazer", size, throat, only="big_throat")[0]["sound"])
            return float(np.median(f[f > 0]))
        self.assertLess(pitch(9), pitch(1) * .7)
        self.assertGreater(pitch(.2), pitch(1) * 1.3)
        self.assertLess(pitch(1, 1.3), pitch(1) * .85)

    def test_a_poor_take_changes_nothing_into_noise(self):
        for x in (np.zeros(SR), np.zeros(10), np.random.default_rng(3).normal(0, 1e-6, SR), voice(.05), np.full(SR, .1)):
            for name, y in self.every(x):
                self.assertTrue(np.isfinite(y).all(), name)
        for x in (voice(.01), voice(.001)):                        # a key pressed twice: shorter than one window of the filters
            for name, y in self.every(x):
                self.assertTrue(np.isfinite(y).all(), name)
            for kind in D.KINDS:                                   # the smallest animal and throat: the fastest play, the shortest sound
                for c in D.change(x, kind, .02, .5):
                    self.assertTrue(np.isfinite(c["sound"]).all(), f"{kind} {c['key']}")

    def test_faults_of_a_take_are_named(self):
        def says(x):
            return " ".join(D.look(x)["says"])
        self.assertEqual("", says(take()))
        self.assertEqual("", says(take(room=-65)))
        self.assertIn("room is loud", says(take(room=-42)))
        self.assertIn("cut off", says(np.clip(take() * 4, -1, 1)))
        self.assertIn("gave no sound", says(np.zeros(SR)))
        self.assertIn("Very quiet", says(take() * .01))
        self.assertIn("Too short", says(voice(.1)))
        one_cry = np.concatenate([np.zeros(9 * SR), voice(.3, level=.25), np.zeros(SR)])      # one short loud cry in ten seconds
        self.assertEqual("", says(one_cry + np.random.default_rng(5).normal(0, 10 ** (-70 / 20), len(one_cry))))

    def test_every_kind_has_its_changes(self):
        for kind, keys in D.KINDS.items():
            self.assertIn(len(keys), (3, 4), kind)
            self.assertEqual(len(keys), len(set(keys)), kind)
            for k in keys:
                self.assertTrue(all(D.T[k]), k)


class Animals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src, cls.data = booth_animals.read_source(), booth_animals.read_data()

    def test_every_animal_that_needs_a_voice_is_there(self):
        rows, faults = booth_animals.animals(self.src, self.data)
        self.assertEqual([], faults)
        listed = {r["id"] for r in rows}
        shown = listed | {a for a, b in self.data["also"].items() if b in listed} | set(self.data["mute"])
        self.assertEqual([], [dn for dn, r in self.src.items() if booth_animals.needs_voice(dn, r, self.src) and dn not in shown])
        for r in rows:
            self.assertIn(r["kind"], D.KINDS)
            self.assertEqual(["call", "angry", "hurt", "death"], [c["key"] for c in r["calls"]][:4])
            self.assertTrue(all(c["hint"] and c["title"] for c in r["calls"]), r["id"])
            self.assertTrue(r["line"] and r["name"], r["id"])

    def test_a_new_animal_without_a_kind_is_named(self):
        src = dict(self.src, RM_Newcomer=dict(self.src["RM_Krellik"], sounds={}))
        self.assertEqual(["RM_Newcomer: needs a voice and has no kind"], booth_animals.animals(src, self.data)[1])
        src["RM_Newcomer"] = dict(src["RM_Newcomer"], sounds={"soundCall": "RM_Newcomer_Call"})      # it has a voice of its own
        self.assertEqual([], booth_animals.animals(src, self.data)[1])

    def test_a_sharer_whose_partner_left_the_page_is_named(self):
        """RM_GappoLesser shares the voice of RM_Gappo. Gappo gets a voice of its own, or goes mute, or shares another: the sharer is named."""
        a, b = "RM_GappoLesser", "RM_Gappo"
        self.assertEqual(b, self.data["also"][a])
        self.assertTrue(all(booth_animals.needs_voice(x, self.src[x], self.src) for x in (a, b)))
        fault = [f"{a}: shares the voice of {b}, which is not on the page"]
        voiced = dict(self.src, **{b: dict(self.src[b], sounds={"soundCall": b + "_Call"})})
        sharers = sorted(x for x, to in self.data["also"].items() if to == b)
        every = [f"{x}: shares the voice of {b}, which is not on the page" for x in sharers]
        self.assertIn(fault[0], every)
        self.assertEqual(every, booth_animals.animals(voiced, self.data)[1])
        self.assertEqual(every, booth_animals.animals(self.src, dict(self.data, mute=self.data["mute"] + [b]))[1])
        chain = dict(self.data, also=dict(self.data["also"], **{b: "RM_Krellik"}))
        self.assertEqual(every, booth_animals.animals(self.src, chain)[1])

    def test_an_animal_with_a_stand_in_still_needs_a_voice(self):
        """A stand-in of the sound roster plays only until the user records: its animal stays on the page."""
        with tempfile.TemporaryDirectory() as tmp:
            needs = Path(tmp) / "infrastructure" / "sound" / "needs"
            needs.mkdir(parents=True)
            for need, why in (("RM_A_Call", voices.STANDIN + ", until the user records or picks another"), ("RM_B_Call", "his pick")):
                (needs / (need + ".json")).write_text(json.dumps({"lock_by": {"why": why}}))
            self.assertEqual([True, False, False, False], [booth_animals.stand_in(Path(tmp), n) for n in ("RM_A_Call", "RM_B_Call", "RM_C_Call", None)])
        own = dict(self.src["RM_Krellik"], sounds={"soundCall": "RM_Krellik_Call"})
        self.assertTrue(booth_animals.needs_voice("RM_Krellik", dict(own, stand_in=True), self.src))
        self.assertFalse(booth_animals.needs_voice("RM_Krellik", dict(own, stand_in=False), self.src))
        for dn, r in self.src.items():
            self.assertEqual(booth_animals.stand_in(booth_animals.REPO, r["sounds"].get("soundCall")), r["stand_in"], dn)

    def test_refused_animals_first_then_the_most_heard(self):
        rows, _ = booth_animals.animals(self.src, self.data)
        refused = ["RM_FurnaceBeast", "RM_FireHawk", "RM_Chellow", "RM_Krellik", "RM_Muurrok"]
        first = [a for a in refused if booth_animals.needs_voice(a, self.src[a], self.src)]     # one that he has voiced leaves the page
        self.assertEqual(first, [r["id"] for r in rows[:len(first)]])
        heard = [r["heard"] for r in rows[len(first):]]
        self.assertEqual(sorted(heard, reverse=True), heard)


ANIMALS = [{"id": f"RM_T{i}", "name": f"Beast {i}", "line": f"Line {i}.", "kind": k, "size": s, "also": [], "file": "src/RimMandrake/Pyrelands/x.xml",
            "calls": [{"key": c, "title": c.title(), "when": "", "hint": f"Do {c}."} for c in ("call", "death")]}
           for i, (k, s) in enumerate((("giant", 9.0), ("bird", .5), ("bug", 1.0)))]
STAMP = "20270101-101010-001"


class Served:
    """The real server program on a real port. stop() kills it; start() brings it back on the same port."""

    def __init__(self, folder):
        self.folder, self.port = folder, 0
        (folder / "animals.json").write_text(json.dumps(ANIMALS))
        self.start()

    def start(self):
        self.p = subprocess.Popen([sys.executable, str(HERE / "booth.py"), "serve", str(self.folder), "--port", str(self.port)],
                                  stdout=subprocess.PIPE, text=True)
        self.port = int(self.p.stdout.readline().strip().rstrip("/").rsplit(":", 1)[1])

    def stop(self):
        self.p.kill()
        self.p.wait()
        self.p.stdout.close()

    def ask(self, path, body=None, headers=None):
        """-> (status, bytes)"""
        head = {"X-Voice-Booth": "1"} if headers is None else headers
        if body is not None and not isinstance(body, bytes):
            body = json.dumps(body).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", body, head)) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()


class Folder(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        self.srv = Served(self.dir)
        self.addCleanup(lambda: self.srv.stop())


class Server(Folder):
    URL = f"/take?animal=RM_T0&call=call&id={STAMP}&mic=M"

    def send(self):
        self.wav = booth.wav24(take())
        code, body = self.srv.ask(self.URL, self.wav)
        self.assertEqual(200, code, body)
        return json.loads(body)

    def test_a_take_is_on_the_disk_as_it_was_sent(self):
        row = self.send()
        home = self.dir / "takes/RM_T0/call"
        self.assertEqual(self.wav, (home / f"{STAMP}.wav").read_bytes())
        side = json.loads((home / f"{STAMP}.json").read_text())
        self.assertEqual(row, side)
        self.assertEqual(("RM_T0", "call", "M", []), (side["animal"], side["call"], side["mic"], side["look"]["says"]))
        self.srv.stop()                                            # killed, not ended
        self.srv.start()
        got = json.loads(self.srv.ask("/state")[1])["takes"]
        self.assertEqual([row], got["RM_T0"]["call"])
        self.assertEqual(self.wav, self.srv.ask(f"/raw/RM_T0/call/{STAMP}.wav")[1])

    def rebuilt(self, change):
        """The list of animals after another build, and the server started again on it."""
        animals = json.loads(json.dumps(ANIMALS))
        change(animals[0])
        self.srv.stop()
        (self.dir / "animals.json").write_text(json.dumps(animals))
        self.srv.start()

    def test_a_take_of_a_call_that_left_the_list(self):
        self.send()
        self.rebuilt(lambda a: a.update(calls=[c for c in a["calls"] if c["key"] != "call"]))
        code, body = self.srv.ask("/state")
        self.assertEqual(200, code, body)
        self.assertEqual({}, json.loads(body)["takes"])
        self.assertEqual(self.wav, (self.dir / f"takes/RM_T0/call/{STAMP}.wav").read_bytes())

    def test_another_body_makes_another_sound(self):
        self.send()
        url = f"/changed/RM_T0/call/{STAMP}/big_throat.wav"
        big = self.srv.ask(url)[1]
        self.rebuilt(lambda a: a.update(size=1.0))
        small = self.srv.ask(url)[1]
        self.assertNotEqual(big, small)
        self.rebuilt(lambda a: a.update(size=1.0, kind="frog"))
        self.assertNotEqual(small, self.srv.ask(url)[1])
        self.assertEqual(1, len(list((self.dir / "changed").iterdir())))    # the old sounds do not pile up

    def test_a_take_is_never_overwritten(self):
        self.send()
        self.assertEqual(200, self.srv.ask(self.URL, self.wav)[0])         # the same one again is fine
        self.assertEqual(400, self.srv.ask(self.URL, booth.wav24(voice()))[0])
        self.assertEqual(self.wav, (self.dir / f"takes/RM_T0/call/{STAMP}.wav").read_bytes())

    def test_a_take_without_its_record_is_found_again(self):
        self.send()
        (self.dir / f"takes/RM_T0/call/{STAMP}.json").unlink()             # the power went off between the two files
        self.assertEqual(STAMP, json.loads(self.srv.ask("/state")[1])["takes"]["RM_T0"]["call"][0]["id"])

    def test_keep_and_let_go(self):
        self.send()
        d = {"animal": "RM_T0", "call": "call", "id": STAMP, "key": "big_throat", "throat": 1.15}
        row = json.loads(self.srv.ask("/keep", d)[1])
        self.assertEqual([("big_throat", 1.15)], [(k["key"], k["throat"]) for k in row["kept"]])
        file = self.dir / "kept" / row["kept"][0]["file"]
        self.assertEqual(self.srv.ask(f"/changed/RM_T0/call/{STAMP}/big_throat.wav?throat=1.15")[1], file.read_bytes())
        self.assertNotEqual(self.srv.ask(f"/changed/RM_T0/call/{STAMP}/big_throat.wav")[1], file.read_bytes())
        self.assertEqual([], json.loads(self.srv.ask("/keep", dict(d, on=False))[1])["kept"])
        self.assertFalse(file.exists())
        self.assertTrue(json.loads(self.srv.ask("/away", d)[1])["away"])
        self.assertEqual(self.wav, (self.dir / f"takes/RM_T0/call/{STAMP}.wav").read_bytes())      # put away is not deleted

    def test_only_the_page_of_this_machine(self):
        self.send()
        raw = f"/raw/RM_T0/call/{STAMP}.wav"
        self.assertEqual(200, self.srv.ask(raw)[0])
        self.assertEqual(403, self.srv.ask(raw, headers={"Host": "evil.example:80"})[0])
        self.assertEqual(403, self.srv.ask(self.URL.replace("-001", "-002"), self.wav, headers={})[0])
        self.assertEqual(1, len(list(self.dir.glob("takes/*/*/*.wav"))))
        listen = subprocess.run(["ss", "-ltnH", f"sport = :{self.srv.port}"], capture_output=True, text=True).stdout
        self.assertEqual("127.0.0.1", listen.split()[3].rsplit(":", 1)[0])

    def test_bad_calls_are_refused_in_words(self):
        for path, body, want in (("/raw/../animals.json", None, 404), (f"/raw/RM_T0/nocall/{STAMP}.wav", None, 404),
                                 (f"/changed/RM_T0/call/{STAMP}/glass.wav", None, 404), (self.URL, b"RIFFnothing", 400),
                                 (self.URL.replace(STAMP, "../../x"), booth.wav24(voice()), 400),
                                 (self.URL.replace("RM_T0", "RM_Nobody"), booth.wav24(voice()), 404), ("/keep", {}, 400)):
            code, got = self.srv.ask(path, body)
            self.assertEqual(want, code, path)
            self.assertTrue(json.loads(got)["error"], path)
        self.assertEqual([], list(self.dir.glob("takes/*/*/*")))

    def test_a_full_disk_is_said(self):
        (self.dir / "takes").write_text("a file stands where the folder must be")
        code, got = self.srv.ask(self.URL, booth.wav24(take()))
        self.assertEqual(500, code)
        self.assertIn("disk", json.loads(got)["error"])

    def test_alive_only_when_it_answers(self):
        wait_for(lambda: (self.dir / "alive.json").exists())
        self.assertEqual(3, json.loads((self.dir / "alive.json").read_text())["animals"])

    def test_picks_go_to_the_sound_roster(self):
        self.send()
        self.srv.ask("/keep", {"animal": "RM_T0", "call": "call", "id": STAMP, "key": "big_throat"})
        env = dict(os.environ, SOUND_DB=str(self.dir / "db"), SOUNDSTORE=str(self.dir / "store"))
        r = subprocess.run([sys.executable, str(HERE / "booth.py"), "picks", str(self.dir), "--add"], capture_output=True, text=True, env=env)
        self.assertEqual(0, r.returncode, r.stdout + r.stderr)
        need = json.loads((self.dir / "db/needs/RM_T0_Call.json").read_text())
        self.assertEqual(("src/RimMandrake/Pyrelands", 1), (need["mod"], len(need["cands"])), need)


def wait_for(what, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        got = what()
        if got:
            return got
        time.sleep(.02)
    raise AssertionError("it did not happen in %d s" % seconds)


def write16(path, x):
    """The made-up microphone of Chromium reads 16 bit only."""
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).round().astype("<i2").tobytes())


def until(pg, words, seconds=60):
    """The page's own rule bars the waiting function of playwright (it needs eval)."""
    wait_for(lambda: pg.evaluate(words), seconds)


class Page(Folder):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        import roster
        cls.env = dict(os.environ)
        if libs := roster.browser_libs():
            cls.env["LD_LIBRARY_PATH"] = libs + ":" + cls.env.get("LD_LIBRARY_PATH", "")
        cls.pw = sync_playwright().start()

    @classmethod
    def tearDownClass(cls):
        cls.pw.stop()

    def open(self, mic=None, init=""):
        """The page, with this sound (looped) as its microphone."""
        if not hasattr(self, "ctx"):
            f = self.dir / "mic.wav"
            write16(f, take() if mic is None else mic)
            br = self.pw.chromium.launch(env=self.env, args=["--mute-audio", "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                                            f"--use-file-for-fake-audio-capture={f}", "--autoplay-policy=no-user-gesture-required"])
            self.addCleanup(br.close)
            self.ctx = br.new_context(viewport={"width": 1500, "height": 950})
            if init:
                self.ctx.add_init_script(init)
        pg = self.ctx.new_page()
        pg.set_default_timeout(60000)
        self.errors = []
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        pg.goto(f"http://localhost:{self.srv.port}/")
        until(pg, "document.querySelectorAll('#list button').length===3")
        pg.click("#open")
        pg.wait_for_selector("#gate", state="hidden")
        return pg

    def record(self, pg, seconds=1.5):
        had = pg.evaluate("+document.body.dataset.takes||0")
        pg.keyboard.press("Space")
        until(pg, "document.body.dataset.rec==='1'")
        time.sleep(seconds)
        pg.keyboard.press("Space")
        until(pg, f"+document.body.dataset.takes==={had + 1}")

    def takes(self, animal="RM_T0", call="call"):
        return sorted((self.dir / "takes" / animal / call).glob("*.wav"))

    def test_one_key_records_and_he_hears_it_raw_and_changed(self):
        pg = self.open()
        self.record(pg)
        f = wait_for(self.takes)[0]
        x = booth.read_wav(f.read_bytes())
        self.assertGreater(len(x) / SR, 1.4)
        self.assertGreater(np.abs(x).max(), .3)                    # the made-up voice stands at .4: it came through as it was
        self.assertLess(np.abs(x).max(), .5)
        keys = " ".join(["0", *D.KINDS["giant"]])
        wait_for(lambda: pg.evaluate("document.body.dataset.played||''").strip() == keys, 120)
        self.assertEqual(5, pg.locator(".row").count())
        self.assertEqual([], self.errors)

    def test_a_key_stops_the_sound_and_records_again(self):
        pg = self.open()
        self.record(pg)
        until(pg, "document.body.dataset.playing==='0'")
        self.record(pg, .5)
        wait_for(lambda: len(self.takes()) == 2)
        self.assertEqual(2, pg.locator("#takes button", has_text="Take ").count())

    def test_keep_next_and_go_on_later(self):
        pg = self.open()
        pg.select_option("#after", "first")
        self.record(pg, .8)
        first = D.KINDS["giant"][0]
        until(pg, f"document.body.dataset.playing==={first!r}")
        pg.keyboard.press("k")
        kept = wait_for(lambda: list((self.dir / "kept").glob("*.wav")))
        self.assertTrue(kept[0].name.endswith(f"_{first}.wav"))
        pg.wait_for_selector(".row.kept")
        pg.keyboard.press("n")
        self.assertEqual("Do death.", pg.text_content("#hint"))
        pg.keyboard.press("n")
        self.assertEqual("Beast 1", pg.text_content("#name"))
        wait_for(lambda: "RM_T1" in (self.dir / "place.json").read_text())
        pg.close()
        pg = self.open()
        self.assertEqual("Beast 1", pg.text_content("#name"))
        self.assertIn("1 of 6 calls", pg.text_content("#total"))
        pg.keyboard.press("b")
        pg.keyboard.press("b")
        self.assertEqual(1, pg.locator(".row.kept").count())

    def test_a_take_survives_a_dead_server(self):
        pg = self.open()
        self.srv.stop()
        self.record(pg, .6)
        pg.wait_for_selector("#trouble:visible")
        self.assertEqual([], self.takes())
        pg.close()                                                 # and he shuts the page too
        self.srv.start()
        pg = self.open()
        self.assertEqual(1, len(wait_for(self.takes)))
        pg.wait_for_selector("#trouble", state="hidden")

    def test_a_refused_take_does_not_hold_back_the_next(self):
        pg = self.open()
        pg.evaluate("box('readwrite',s=>s.put({id:'20000101-000000-000',animal:'RM_Gone',call:'call',mic:'',wav:wav(new Float32Array(4800))}))")
        self.record(pg, .6)
        wait_for(self.takes, 20)
        until(pg, "document.getElementById('trouble').textContent.includes('refused')")
        self.record(pg, .5)
        wait_for(lambda: len(self.takes()) == 2, 20)
        pg.wait_for_selector("#trouble:visible")                   # a good take does not hide the refused one
        until(pg, "box('readonly',s=>s.getAllKeys()).then(k=>k.join()==='20000101-000000-000')", 20)    # it is kept, the good ones went

    def test_a_take_with_no_sound_in_it_is_not_queued(self):
        pg = self.open()
        pg.evaluate("node.port.onmessage=null;pre=[]")             # the microphone went away: no frames come
        pg.keyboard.press("Space")
        until(pg, "document.body.dataset.rec==='1'")
        pg.keyboard.press("Space")
        until(pg, "document.body.dataset.rec===''")
        self.assertIn("gave nothing", pg.text_content("#say"))
        self.assertEqual(0, pg.evaluate("box('readonly',s=>s.count())"))
        self.assertEqual([], self.takes())

    def test_the_page_warns_of_the_room_and_of_a_dead_microphone(self):
        n = np.random.default_rng(4).normal(0, 1, 3 * SR)
        for mic, want in ((n * 10 ** (-40 / 20), "room is loud"), (n * 0, "no sound at all"), (n * 10 ** (-66 / 20), "room is quiet")):
            pg = self.open(mic)
            until(pg, f"document.getElementById('say').textContent.includes({want!r})")
            pg.close()
            self.ctx.browser.close()
            del self.ctx

    def test_the_input_that_records_the_loudspeakers_is_not_taken(self):
        pg = self.open(init="""const real=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);window.asked=[]
          const dev=[["a","What U Hear (Sound Blaster AE-7)"],["b","Microphone (Sound Blaster AE-7)"]]
          navigator.mediaDevices.enumerateDevices=async()=>dev.map(([deviceId,label])=>({deviceId,label,kind:"audioinput"}))
          navigator.mediaDevices.getUserMedia=async c=>{const id=c.audio.deviceId?.exact||"a";asked.push(c.audio);const s=await real({audio:true});const t=s.getAudioTracks()[0]
           Object.defineProperty(t,"label",{value:dev.find(d=>d[0]===id)[1]});t.getSettings=()=>({deviceId:id});return s}""")
        self.assertEqual("b", pg.input_value("#mic"))
        for c in pg.evaluate("asked"):                             # nothing between the mouth and the file
            self.assertEqual((False, False, False), (c["echoCancellation"], c["noiseSuppression"], c["autoGainControl"]))

    def test_the_page_can_send_nothing_elsewhere(self):
        pg = self.open()
        other = Served(Path(tempfile.mkdtemp(dir=self.dir)))       # a server that would answer anybody
        self.addCleanup(other.stop)
        go = "u=>fetch(u,{mode:'no-cors'}).then(()=>'sent',()=>'refused')"
        self.assertEqual("sent", pg.evaluate(go, f"http://localhost:{self.srv.port}/state"))
        self.assertEqual("refused", pg.evaluate(go, f"http://localhost:{other.port}/state"))


def run(*names):
    got = unittest.TextTestRunner(stream=open(os.devnull, "w"), verbosity=0).run(unittest.defaultTestLoader.loadTestsFromNames(names, sys.modules[__name__]))
    assert got.wasSuccessful() and got.testsRun == len(names), "\n".join(e for _, e in got.failures + got.errors) or "no test ran"


def t_changes_are_clean():
    run("Changes.test_changes_are_clean", "Changes.test_changes_are_clean_with_the_throat_moved")


def t_room_is_taken_out():
    run("Changes.test_room_is_taken_out")


def t_even_loudness():
    run("Changes.test_even_loudness_and_length")


def t_bigger_animal_deeper_voice():
    run("Changes.test_bigger_animal_deeper_voice")


def t_poor_take_is_no_fault():
    run("Changes.test_a_poor_take_changes_nothing_into_noise")


def t_faults_of_a_take_are_named():
    run("Changes.test_faults_of_a_take_are_named")


def t_three_or_four_changes():
    run("Changes.test_every_kind_has_its_changes")


def t_every_animal_is_there():
    run("Animals.test_every_animal_that_needs_a_voice_is_there", "Animals.test_a_new_animal_without_a_kind_is_named",
        "Animals.test_a_sharer_whose_partner_left_the_page_is_named",
        "Animals.test_an_animal_with_a_stand_in_still_needs_a_voice")


def t_order():
    run("Animals.test_refused_animals_first_then_the_most_heard")


def t_take_is_on_the_disk_at_once():
    run("Server.test_a_take_is_on_the_disk_as_it_was_sent", "Server.test_a_take_without_its_record_is_found_again",
        "Server.test_a_take_of_a_call_that_left_the_list")


def t_take_is_never_overwritten():
    run("Server.test_a_take_is_never_overwritten")


def t_keep_and_let_go():
    run("Server.test_keep_and_let_go", "Server.test_another_body_makes_another_sound")


def t_only_this_machine():
    run("Server.test_only_the_page_of_this_machine", "Page.test_the_page_can_send_nothing_elsewhere")


def t_bad_calls_in_words():
    run("Server.test_bad_calls_are_refused_in_words", "Server.test_a_full_disk_is_said")


def t_alive_only_when_it_answers():
    run("Server.test_alive_only_when_it_answers")


def t_picks_to_the_roster():
    run("Server.test_picks_go_to_the_sound_roster")


def t_one_key():
    run("Page.test_one_key_records_and_he_hears_it_raw_and_changed", "Page.test_a_key_stops_the_sound_and_records_again")


def t_go_on_later():
    run("Page.test_keep_next_and_go_on_later")


def t_take_survives_a_dead_server():
    run("Page.test_a_take_survives_a_dead_server", "Page.test_a_refused_take_does_not_hold_back_the_next")


def t_warns_of_room_and_microphone():
    run("Page.test_the_page_warns_of_the_room_and_of_a_dead_microphone", "Page.test_a_take_with_no_sound_in_it_is_not_queued")


def t_true_microphone():
    run("Page.test_the_input_that_records_the_loudspeakers_is_not_taken")


def every_test_is_wired():
    """Every test_* method of every TestCase here is named in a t_* runner that main() runs."""
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"), __file__)
    defined = {f"{n.name}.{m.name}" for n in tree.body if isinstance(n, ast.ClassDef)
               for m in n.body if isinstance(m, ast.FunctionDef) and m.name.startswith("test_")}
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    called = {x.id for x in ast.walk(funcs["main"]) if isinstance(x, ast.Name) and x.id in funcs}
    wired = {a.value for fn in called for c in ast.walk(funcs[fn])
             if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "run"
             for a in c.args if isinstance(a, ast.Constant) and isinstance(a.value, str)}
    assert defined <= wired, f"test(s) never run by main(): {sorted(defined - wired)}"


def main():
    red = 0
    for t in (every_test_is_wired,
              t_changes_are_clean,
              t_room_is_taken_out,
              t_even_loudness,
              t_bigger_animal_deeper_voice,
              t_poor_take_is_no_fault,
              t_faults_of_a_take_are_named,
              t_three_or_four_changes,
              t_every_animal_is_there,
              t_order,
              t_take_is_on_the_disk_at_once,
              t_take_is_never_overwritten,
              t_keep_and_let_go,
              t_only_this_machine,
              t_bad_calls_in_words,
              t_alive_only_when_it_answers,
              t_picks_to_the_roster,
              t_one_key,
              t_go_on_later,
              t_take_survives_a_dead_server,
              t_warns_of_room_and_microphone,
              t_true_microphone):
        try:
            t()
            print("ok   " + t.__name__, flush=True)
        except AssertionError as e:
            red += 1
            print(f"FAIL {t.__name__}: {e}", flush=True)
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
