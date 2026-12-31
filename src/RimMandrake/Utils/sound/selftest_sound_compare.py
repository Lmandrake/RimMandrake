#!/usr/bin/env python3
"""selftest_sound_compare.py: the comparing page and the score of a biome, one test per promise of
design/specs/2026-12-31-biome-score/boundary.md.
Each test works in a temp folder with sounds that it makes itself. No network; the unit test uses a stand-in systemctl."""
import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare_page  # noqa: E402
import noise  # noqa: E402
import score  # noqa: E402

R = score.RATE


def tone(seconds, hz):
    return 0.4 * np.sin(2 * np.pi * hz * np.arange(int(seconds * R)) / R)


def make_page(tmp, ids=("a",)):
    for name, hz in (("a_old.wav", 200), ("a_new.wav", 400)):
        score.write_wav(tmp / name, tone(0.3, hz))
    rows = [{"id": rid, "name": rid.upper(), "says": "s", "old": {"file": "a_old.wav", "label": "old"},
             "new": {"file": "a_new.wav", "label": "new"}} for rid in ids]
    spec = {"title": "T", "intro": "i", "rows": rows}
    (tmp / "spec.json").write_text(json.dumps(spec))
    assert compare_page.build(tmp / "spec.json", tmp / "page", port=0) == 0
    return tmp / "page"


class Served:
    def __init__(self, dest):
        self.p = subprocess.Popen([sys.executable, str(dest / "compare_page.py"), "serve", str(dest), "--port", "0"],
                                  stdout=subprocess.PIPE, text=True)
        self.url = self.p.stdout.readline().strip().rstrip("/")

    def get(self, path):
        try:
            with urllib.request.urlopen(self.url + path) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()

    def post(self, obj, ctype="application/json"):
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url + "/answer", data=json.dumps(obj).encode(),
                                                               headers={"Content-Type": ctype})) as r:
                return r.status
        except urllib.error.HTTPError as e:
            with e:
                return e.code

    def stop(self):
        self.p.kill()
        self.p.wait()
        self.p.stdout.close()


def t_page_serves_and_saves_each_click():
    with tempfile.TemporaryDirectory() as t:
        dest = make_page(Path(t), ids=("a", "z"))
        s = Served(dest)        # the copy in the folder serves it, with no other file of the repo
        try:
            assert s.get("/")[0] == 200 and b"better" in s.get("/")[1]
            assert s.get("/a.new.wav")[0] == 200 and s.get("/a.old.wav")[1][:4] == b"RIFF"
            # a player can jump to any place in a sound: the server answers a request for a part with that part
            whole = s.get("/a.new.wav")[1]
            with urllib.request.urlopen(urllib.request.Request(s.url + "/a.new.wav", headers={"Range": "bytes=100-199"})) as r:
                assert r.status == 206 and r.read() == whole[100:200], r.status
                assert r.headers["Content-Range"] == f"bytes 100-199/{len(whole)}", r.headers["Content-Range"]
            with urllib.request.urlopen(urllib.request.Request(s.url + "/a.new.wav", headers={"Range": "bytes=200-"})) as r:
                assert r.status == 206 and r.read() == whole[200:]
            assert s.post({"id": "a", "answer": "better", "note": "much"}) == 200
            got = json.loads((dest / "answers.json").read_text())
            assert got["a"]["answer"] == "better" and got["a"]["note"] == "much" and got["a"]["at"], got
            assert json.loads(s.get("/answers")[1])["a"]["answer"] == "better"
            # refused: a row the page does not hold, a word that is no answer, a form post of another site, any other file
            assert s.post({"id": "b", "answer": "better"}) == 400
            assert s.post({"id": "a", "answer": "great"}) == 400
            assert s.post({"id": "a", "answer": "worse"}, ctype="text/plain") == 400
            assert s.get("/answers.json")[0] == 404 and s.get("/compare_page.py")[0] == 404
            assert json.loads((dest / "answers.json").read_text())["a"]["answer"] == "better", "a refused post changed the answer"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                assert compare_page.main(["answers", str(dest)]) == 0
            out = buf.getvalue()
            assert "a: better " in out and "| much" in out and "z: NOT ANSWERED" in out and "answers: 1 of 2" in out, out
            # a row with only a note and no answer is not counted as answered
            assert s.post({"id": "z", "answer": "", "note": "later"}) == 200
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                assert compare_page.main(["answers", str(dest)]) == 0
            out = buf.getvalue()
            assert "z: no answer " in out and "| later" in out and "answers: 1 of 2" in out, out
            check_page_script(s.get("/")[1].decode("utf-8"), s.get("/page.json")[1].decode("utf-8"))
        finally:
            s.stop()


def browser(fn, dest):
    """Run fn(page) on a served copy in headless Chromium, muted. A machine with no browser is an error, never a pass."""
    import os
    import roster
    from playwright.sync_api import sync_playwright
    env = dict(os.environ)
    libs = roster.browser_libs()
    if libs:
        env["LD_LIBRARY_PATH"] = libs + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    s = Served(dest)
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(env=env, args=["--mute-audio", "--autoplay-policy=no-user-gesture-required"])
            pg = br.new_page()
            pg.goto(s.url)
            pg.wait_for_selector(".row")
            fn(pg)
            br.close()
    finally:
        s.stop()


def t_page_keeps_playing_while_he_answers():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for name in ("a_old.wav", "a_new.wav"):
            score.write_wav(t / name, tone(8, 300))
        (t / "spec.json").write_text(json.dumps({"title": "T", "intro": "i", "rows": [
            {"id": "a", "name": "A", "says": "a secret meaning",
             "old": {"file": "a_old.wav", "label": "old recording"},
             "new": {"file": "a_new.wav", "label": "new score"}}]}))
        assert compare_page.build(t / "spec.json", t / "page", port=0) == 0

        def go(pg):
            # nothing on the page says which sound is the new one or what to hear, until the row is answered
            text = pg.inner_text("body").lower()
            assert ("old" not in text and "new" not in text and "old recording" not in text
                    and "new score" not in text and "secret meaning" not in text), text
            pg.evaluate("document.querySelectorAll('audio')[0].play()")
            pg.wait_for_timeout(700)
            pg.get_by_role("button", name="better", exact=True).click()
            pg.wait_for_timeout(300)
            at, paused = pg.evaluate("[document.querySelectorAll('audio')[0].currentTime, document.querySelectorAll('audio')[0].paused]")
            assert not paused and at > 0.5, f"the answer stopped the sound: {at} s, paused {paused}"
            after = pg.inner_text("body")
            assert ("Sound 1: old recording" in after and "Sound 2: new score" in after
                    and "secret meaning" in after), f"the answered row did not reveal labels and meaning: {after}"
            pg.evaluate("document.querySelectorAll('audio')[1].play()")     # the second sound stops the first
            pg.wait_for_timeout(500)
            assert pg.evaluate("[...document.querySelectorAll('audio')].map(a => a.paused)") == [True, False]
        browser(go, t / "page")


def t_page_levels_each_pair():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        quiet, loud = 0.05 * tone(4, 500), tone(4, 500)
        loud[2 * R:2 * R + 50] = 1.0        # a spike at full scale: the pair may not be made so loud that it clips
        score.write_wav(t / "a_old.wav", quiet)
        score.write_wav(t / "a_new.wav", loud)
        score.write_wav(t / "short_old.wav", tone(0.1, 500))
        score.write_wav(t / "short_new.wav", tone(0.1, 500))
        (t / "spec.json").write_text(json.dumps({"title": "T", "rows": [
            {"id": "a", "name": "A", "says": "s", "old": {"file": "a_old.wav"}, "new": {"file": "a_new.wav"}},
            {"id": "b", "name": "B", "says": "s", "old": {"file": "short_old.wav"}, "new": {"file": "short_new.wav"}}]}))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            assert compare_page.build(t / "spec.json", t / "page", port=0) == 0
        out = buf.getvalue()
        got = [compare_page.loudness(t / "page" / f"a.{side}.wav") for side in ("old", "new")]
        assert abs(got[0][0] - got[1][0]) < 0.6, f"one sound of the pair is louder: {got}"
        assert all(lufs <= -19.5 for lufs, _ in got), f"a sound of the page is louder than -20 LUFS: {got}"
        assert all(peak <= -0.9 for _, peak in got), f"a sound of the page comes too near full scale: {got}"
        assert "NOT LEVELLED" in out and "b.old.wav" in out, f"unmeasurable pair was not named NOT LEVELLED: {out}"


def check_page_script(html_text, page_json):
    m = re.search(r"<script>(.*)</script>", html_text, re.S)
    assert m, "no <script> in index.html"
    node = shutil.which("node")
    assert node, "node not found to run page script"
    harness = """
const PAGE = %s;
function makeEl(tag) {
  const el = {
    tag, id: "", className: "", value: "", textContent: "", children: [],
    append(...kids) { for (const k of kids) if (k && typeof k === "object") this.children.push(k); },
    replaceChildren(...kids) { this.children = []; this.append(...kids); },
  };
  return el;
}
function walk(el, out = []) { out.push(el); for (const c of el.children) walk(c, out); return out; }
const rowsBox = makeEl("div"); rowsBox.id = "rows";
global.document = {
  createElement: makeEl,
  getElementById: id => walk(rowsBox).find(e => e.id === id) || null,
};
let inflight = 0, maxInflight = 0;
const posts = [], pending = [];
global.fetch = (url, opts) => {
  if (url === "/page.json") return Promise.resolve({ok: true, status: 200, json: async () => PAGE});
  if (url === "/answers") return Promise.resolve({ok: true, status: 200, json: async () => ({})});
  if (url === "/answer") {
    inflight++;
    if (inflight > maxInflight) maxInflight = inflight;
    const body = JSON.parse(opts.body);
    posts.push(body);
    return new Promise(resolve => pending.push(() => { inflight--; resolve({ok: true, status: 200}); }));
  }
  throw new Error("unexpected fetch: " + url);
};
%s
(async () => {
  const tick = () => new Promise(r => setImmediate(r));
  await tick(); await tick();
  const rowA = rowsBox.children[0];
  const audiosBefore = walk(rowA).filter(e => e.tag === "audio");
  const noteBefore = walk(rowA).find(e => e.tag === "input");
  const btnsBefore = walk(rowA).filter(e => e.tag === "button");
  const better = btnsBefore.find(b => b.textContent === "better");
  const worse = btnsBefore.find(b => b.textContent === "worse");
  if (audiosBefore.length !== 2 || !noteBefore || !better || !worse) throw new Error("missing row controls");

  // 1. Typing a note and clicking a rating button without prior onchange preserves audio/input DOM and saves both
  noteBefore.value = "loud wind";
  better.onclick();
  await tick();
  const audiosAfter = walk(rowsBox.children[0]).filter(e => e.tag === "audio");
  const noteAfter = walk(rowsBox.children[0]).find(e => e.tag === "input");
  if (audiosAfter[0] !== audiosBefore[0] || audiosAfter[1] !== audiosBefore[1])
    throw new Error("clicking a rating button recreated <audio> elements");
  if (noteAfter !== noteBefore || noteAfter.value !== "loud wind")
    throw new Error("clicking a rating button destroyed or cleared <input>");
  if (better.className !== "on" || worse.className !== "")
    throw new Error("button highlight did not update");
  if (!posts.length || posts[0].answer !== "better" || posts[0].note !== "loud wind")
    throw new Error("first click lost note or answer: " + JSON.stringify(posts));
  while (pending.length) { pending.shift()(); await tick(); }
  if (global.document.getElementById("s-a").textContent !== "Saved.")
    throw new Error("status text not updated: " + global.document.getElementById("s-a").textContent);

  // 2. Back-to-back onchange + onclick (blur then click) must serialize POSTs so an earlier POST cannot overtake a click
  noteBefore.value = "crisp";
  noteBefore.onchange();
  await tick();
  worse.onclick();
  await tick();
  if (maxInflight !== 1)
    throw new Error("concurrent POST /answer requests overlapped: maxInflight=" + maxInflight);
  while (pending.length) { pending.shift()(); await tick(); }
  const last = posts[posts.length - 1];
  if (last.answer !== "worse" || last.note !== "crisp")
    throw new Error("final saved payload wrong: " + JSON.stringify(last));
  if (worse.className !== "on" || better.className !== "")
    throw new Error("second click button highlight wrong");
})().catch(e => { console.error(e.stack || e); process.exit(1); });
""" % (page_json, m.group(1))
    r = subprocess.run([node, "-e", harness], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, f"page script failed:\n{r.stderr}{r.stdout}"


def t_unit_starts_again_with_the_machine():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        dest = make_page(t)
        dest = dest.rename(t / "a page-2.x")      # a space, a hyphen and a dot, as a real folder may hold
        log = t / "calls.txt"
        fake = t / "systemctl"
        fake.write_text(f"#!/bin/sh\necho \"$@\" >> {log}\n")
        fake.chmod(0o755)
        assert compare_page.install(dest, unit_dir=t / "units", systemctl=(str(fake),)) == 0
        name = compare_page.unit_name(dest)
        units = sorted(p.name for p in (t / "units").iterdir())
        assert units == ["rm-sound-compare@.service"], "one unit text serves every page: %s" % units
        unit = (t / "units" / units[0]).read_text()
        home = Path(compare_page.__file__).resolve().parents[1] / "systemd" / units[0]
        assert unit == home.read_text(), "the installed unit is the one in the units folder"
        assert "WantedBy=default.target" in unit and "Restart=always" in unit, unit
        assert "%f/compare_page.py serve %f" in unit, "the unit must run the copy in the folder, not a clone"
        assert name.startswith("rm-sound-compare@") and name.endswith(".service"), name
        path = subprocess.run(["systemd-escape", "--unescape", "--path", name[len("rm-sound-compare@"):-len(".service")]],
                              capture_output=True, text=True, check=True).stdout.strip()
        assert path == str(dest.resolve()), "the unit's name does not give the folder back: %s" % path
        calls = log.read_text().splitlines()
        assert calls == ["daemon-reload", "enable " + name, "restart " + name], calls
        fake.write_text("#!/bin/sh\nexit 1\n")      # a systemctl that fails is said, never passed over
        assert compare_page.install(dest, unit_dir=t / "units", systemctl=(str(fake),)) == 1


def small_score(tmp):
    """A source with three calls in a quiet hiss, and a score of a ground and three single parts."""
    rng = np.random.default_rng(1)
    x = 0.002 * rng.standard_normal(12 * R)
    for at, hz in ((2.0, 900), (5.0, 1400), (8.0, 600)):
        a = int(at * R)
        x[a:a + int(0.4 * R)] += tone(0.4, hz) * np.hanning(int(0.4 * R))
    score.write_wav(tmp / "src.wav", x)
    src = {"file": "src.wav", "url": "https://example.org/src", "rights": "public domain", "credit": "test"}
    part = lambda name, cut, **kw: dict({"name": name, "role": "single", "source": "s", "cuts": [cut]}, **kw)  # noqa: E731
    return {"biome": "Test", "seconds": 10, "seed": 3, "learn": "a test place", "sources": {"s": src}, "hush": [[4.0, 7.0]],
            "parts": [{"name": "ground", "role": "ground", "source": "s", "cuts": [[9.0, 11.5]], "gain_db": -20, "clean": 0},
                      part("call a", [2.0, 2.4], at=[1.0, 5.0], living=True, clean=0),
                      part("call b", [5.0, 5.4], at=[2.5, 8.5], living=True, clean=0),
                      part("drip", [8.0, 8.4], at=[5.5], clean=0)]}


def t_score_names_its_faults():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        sc = small_score(t)
        assert score.faults(sc) == [], score.faults(sc)
        good_path = t / "good.json"
        good_path.write_text(json.dumps(sc))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            assert score.main(["check", str(good_path)]) == 0
        bad = json.loads(json.dumps(sc))
        del bad["sources"]["s"]["rights"]
        assert any("rights" in f for f in score.faults(bad))
        bad = json.loads(json.dumps(sc))
        del bad["sources"]["s"]["url"]
        assert any("url" in f for f in score.faults(bad))
        bad_path = t / "bad.json"
        bad_path.write_text(json.dumps(bad))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            assert score.main(["check", str(bad_path)]) == 1
        assert "FAULT" in buf.getvalue() and "url" in buf.getvalue(), buf.getvalue()
        bad = json.loads(json.dumps(sc))
        bad["parts"] = bad["parts"][:2]
        assert any("fewer than 3 single parts" in f for f in score.faults(bad)), "a ground with one call passed as a score"
        bad = json.loads(json.dumps(sc))
        bad["parts"] = bad["parts"][1:]
        assert any("no ground" in f for f in score.faults(bad))
        bad = json.loads(json.dumps(sc))
        bad["sources"]["unused"] = dict(bad["sources"]["s"])
        assert any("no part uses" in f for f in score.faults(bad))
        del sc["learn"]
        assert any("`learn`" in f for f in score.faults(sc))


def t_score_performs_the_same_each_time():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        sc = small_score(t)
        a, log = score.render(sc, t)
        b, _ = score.render(sc, t)
        assert a.shape == (10 * R, 2) and np.array_equal(a, b), "two performances of one score differ"
        assert [n for _, n in log].count("call a") == 2 and (5.5, "drip") in log, log
        assert abs(np.abs(a).max() - score.PEAK) < 1e-6
        rms = lambda t0, t1: float(np.sqrt((a[int(t0 * R):int(t1 * R)] ** 2).mean()))  # noqa: E731
        # the hush: the living call at 5.0 s is silent (only the quiet ground goes on), the drip at 5.5 s (not living)
        # sounds, and the call at 1.0 s sounds
        assert rms(5.0, 5.4) < 0.25 * rms(1.0, 1.4), (rms(5.0, 5.4), rms(1.0, 1.4))
        assert rms(5.5, 5.9) > 0.5 * rms(1.0, 1.4), (rms(5.5, 5.9), rms(1.0, 1.4))
        sc["seed"] = 4
        sc["parts"][1].pop("at")
        sc["parts"][1]["every"] = [1.0, 2.0]
        c, log2 = score.render(sc, t)
        assert not np.array_equal(a, c) and [n for _, n in log2].count("call a") >= 4, log2


def t_score_hushes_slowly_and_shares_one_space():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        sc = small_score(t)
        sc["parts"] = [{"name": "crown", "role": "ground", "source": "s", "cuts": [[1.9, 2.5]], "gain_db": -10, "clean": 0,
                        "living": True, "fade": 0.05}] + sc["parts"][3:]
        rms = lambda x, t0, t1: float(np.sqrt((x[int(t0 * R):int(t1 * R)] ** 2).mean()))  # noqa: E731
        sharp, _ = score.render(sc, t)
        sc["hush_slow"] = [3.0, 1.0]        # the hush of 4.0 to 7.0 s falls over 3 s and comes back over 1 s
        slow, _ = score.render(sc, t)
        assert rms(slow, 5.05, 5.4) > 3 * rms(sharp, 5.05, 5.4), "the hush still cuts in at once"
        assert rms(slow, 6.7, 7.0) < 0.2 * rms(slow, 1.5, 3.5), "the slow hush never fell silent"
        assert rms(slow, 7.05, 7.35) < 0.25 * rms(slow, 8.1, 8.9), "the slow hush snapped back at once"
        assert rms(slow, 8.1, 8.9) > 0.7 * rms(slow, 1.5, 3.5), "the slow hush never came back"
        assert rms(slow, 8.1, 8.9) > 2 * rms(sharp, 8.1, 8.9), "the stated come-back duration was not used"
        # one shared space: a call that stands in it rings on after its end, on both sides; a call with no share does not
        sc = small_score(t)
        sc["parts"][0]["gain_db"] = -60
        sc["parts"][3].update(at=[5.5], pan=-1.0)
        dry, _ = score.render(sc, t)
        sc["space"] = 1.5
        same, _ = score.render(sc, t)
        assert np.array_equal(dry, same), "a space that no part stands in changed the sound"
        sc["parts"][3]["space"] = 0.5
        wet, _ = score.render(sc, t)
        assert np.array_equal(wet, score.render(sc, t)[0]), "two performances in one space differ"
        assert rms(wet[:, 1], 5.95, 6.3) > 3 * rms(dry[:, 1], 5.95, 6.3), "the call does not ring on in the space"
        assert rms(wet, 7.5, 8.4) < 2 * rms(dry, 7.5, 8.4), "the space never falls silent"


def t_score_ground_has_no_hole_at_a_join():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        sc = small_score(t)
        rng = np.random.default_rng(4)
        score.write_wav(t / "src.wav", 0.1 * rng.standard_normal(12 * R))
        for fade in (0.5, 1.5, 3.0):
            sc["seconds"], sc["hush"] = 24, []
            sc["parts"] = [{"name": "ground", "role": "ground", "source": "s", "cuts": [[1, 9]], "clean": 0, "fade": fade}]
            out, _ = score.render(sc, t)
            level = [float(np.sqrt((out[int(a * R):int((a + 0.25) * R)] ** 2).mean())) for a in np.arange(4, 20, 0.25)]
            assert min(level) > 0.6 * max(level), f"the ground sinks where one cut follows another (fade {fade} s): {min(level) / max(level):.2f}"


def t_score_keeps_the_two_sides_of_a_wide_part():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        sc = small_score(t)
        score.write_wav(t / "src.wav", np.stack([tone(12, 500), tone(12, 2000)], axis=1))
        sc["hush"], sc["parts"] = [], [{"name": "ground", "role": "ground", "source": "s", "cuts": [[1, 11]], "clean": 0, "wide": True}]
        out, _ = score.render(sc, t)
        hz = lambda y: float(np.fft.rfftfreq(R, 1 / R)[np.argmax(np.abs(np.fft.rfft(y[3 * R:4 * R])))])  # noqa: E731
        assert abs(hz(out[:, 0]) - 500) < 5 and abs(hz(out[:, 1]) - 2000) < 5, (hz(out[:, 0]), hz(out[:, 1]))
        sc["parts"][0]["wide"] = False
        out, _ = score.render(sc, t)
        assert np.allclose(out[:, 0], out[:, 1]), "a part that is not wide is one voice at one place"


def t_score_finds_the_single_sounds():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        small_score(t)
        ev = score.events(score.decode(t / "src.wav"))
        assert sorted(round(s) for s, _, _ in ev) == [2, 5, 8], ev
        assert all(0.2 < length < 0.6 and db > 12 for _, length, db in ev), ev
        try:
            score.decode(t / "none.wav")
            raise AssertionError("a missing file was read")
        except score.NotRead:
            pass
        # a performance does not play the same cut twice in a row across shuffle-bag refills
        times = [1.0 + i for i in range(16)]
        freqs = np.fft.rfftfreq(int(0.4 * R), 1 / R)
        for seed in (1, 2, 3):
            sc = small_score(t)
            sc["seconds"], sc["seed"], sc["hush"] = 18, seed, []
            sc["parts"] = [{"name": "two", "role": "single", "source": "s", "cuts": [[2.0, 2.4], [5.0, 5.4]],
                            "at": times, "clean": 0, "pan": 0, "speed": 1.0}]
            out, _ = score.render(sc, t)
            picked = []
            for at in times:
                seg = out[int(at * R):int(at * R) + int(0.4 * R), 0]
                peak_hz = float(freqs[np.argmax(np.abs(np.fft.rfft(seg)))])
                picked.append(0 if abs(peak_hz - 900) < abs(peak_hz - 1400) else 1)
            assert len(set(picked)) == 2, (seed, picked)
            assert all(a != b for a, b in zip(picked, picked[1:])), f"seed {seed}: same cut played twice in a row: {picked}"


def t_clean_takes_the_background_out():
    rng = np.random.default_rng(2)
    hiss = 0.02 * rng.standard_normal(3 * R)
    call = tone(1.0, 1000) * np.hanning(R)
    x = hiss.copy()
    x[R:2 * R] += call
    out = score.clean(x, x, amount=1.0)
    rms = lambda y: float(np.sqrt((y ** 2).mean()))  # noqa: E731
    assert rms(out[:R // 2]) < 0.2 * rms(x[:R // 2]), "the background stayed"
    assert rms(out[R + R // 4:2 * R - R // 4]) > 0.8 * rms(call[R // 4:-R // 4]), "the call was taken out with it"
    same = score.clean(x, x, amount=0)
    assert abs(rms(same) - rms(x)) < 0.02 * rms(x), "amount 0 changed the sound"
    assert len(score.respeed(call, 0.5)) == 2 * len(call) and score.respeed(call, 1.0) is call


def main():
    tests = [t_page_serves_and_saves_each_click, t_page_keeps_playing_while_he_answers, t_page_levels_each_pair,
             t_unit_starts_again_with_the_machine, t_score_names_its_faults,
             t_score_performs_the_same_each_time,
             t_score_hushes_slowly_and_shares_one_space, t_score_keeps_the_two_sides_of_a_wide_part,
             t_score_ground_has_no_hole_at_a_join,
             t_score_finds_the_single_sounds, t_clean_takes_the_background_out]
    fails = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except Exception as e:   # noqa: BLE001 - every failure is printed and counted
            fails += 1
            print(f"FAIL {t.__name__}: {type(e).__name__}: {e}")
    print(f"{len(tests) - fails}/{len(tests)} passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
