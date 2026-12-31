#!/usr/bin/env python3
"""trial.py: the six-minute sound trial. 72 clips play by themselves; the user presses Space when one is bad.

Design: design/specs/2026-12-29-sound-without-review/ADVICE.md §The smallest trial.
Promises: design/specs/2026-12-30-sound-trial/boundary.md. Checks: selftest_sound_trial.py.

    trial.py build LIST.json DEST [--refused DIR] [--door owner_door.py] [--port N]   cut, level and measure the clips, write the folder
    trial.py serve DEST [--port N]     serve the page (this file is copied into DEST, and runs from there with no other)
    trial.py open DEST                 start the server when it is down, then open the page in front of the user
    trial.py result DEST               the answers so far and, after the last clip, the result

DEST holds: "Open the sound trial.cmd" (the user's double-click), index.html, trial.json (what the page may know), clips/, key.json (which clip is which; never served),
measured.json, answers.json (written at each press), result.json (after the last clip).
Exit 0 done; 1 a clip is broken, the trial is not finished, or the page did not open; 2 a bad call.
"""
import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = 8848
MAX_S = 5.0         # a clip plays at most this long (the design page)
GAP_S = 1.0         # the quiet after a clip; a press in it counts for that clip (the brief)
RATE = 48000
LEVEL = -20.0       # every clip's loudest 0.4 s, in LUFS. The sharpest clip peaks 18.6 dB above that, so none is limited
PEAK_MAX = -1.0     # dBFS
KINDS = ("trial", "refused", "base")
UNIT = "rm-sound-trial-page"
# budget: danger=a hung systemctl, ffmpeg or window opener holds the command or the message for good; longest=13 s
# (open_front.py, whose own wait ends at 30 s). A plain number: the copy of this file in DEST has no time_budget.py
CALL_S = 600


# ---- the result (the table of the design page) ----------------------------------------------------------------

def share_range(k, n):
    """-> (low, high) in 100: the 95% range of the true share when k of n were bad (Clopper-Pearson)."""
    from math import comb

    def upper_tail(p):      # P(X >= k)
        return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))

    def lower_tail(p):      # P(X <= k)
        return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))

    def solve(rises):       # the p where the rising function reaches 0
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if rises(mid) > 0 else (mid, hi)
        return lo

    low = 0.0 if k == 0 else solve(lambda p: upper_tail(p) - 0.025)
    high = 1.0 if k == n else solve(lambda p: 0.025 - lower_tail(p))
    return round(100 * low), round(100 * high)


def judge(key, marks):
    """The table of the design page. key: the clips in play order, each with its kind. marks: the marked positions.
    -> {verdict, trial, caught, base, lines (three), next}"""
    marked = {k: [i for i in marks if key[i]["kind"] == k] for k in KINDS}
    total = {k: sum(c["kind"] == k for c in key) for k in KINDS}
    bad, caught, base = (len(marked[k]) for k in KINDS)
    n, missed = total["trial"], total["refused"] - caught
    out = {"trial": bad, "caught": caught, "base": base}
    droids, games = total["refused"], total["base"]
    if missed >= 2 or base >= 2:
        why = []
        if missed >= 2:
            why.append(f"we hid {droids} droid sounds in it that you refused in September, and {missed} of them got past")
        if base >= 2:
            why.append(f"we hid {games} sounds of the base game in it, and {base} of them were marked as bad")
        # A mark is his refusal of that clip, whatever the planted clips did. The planted clips test one thing only:
        # whether a clip that he did NOT mark can be taken as good. When they fail, that is all the trial cannot say.
        return dict(out, verdict="no-reading", lines=[
            f"You marked {bad} of the {n} new sounds as bad. The {bad} sounds that you marked are not used.",
            f"One check did not hold: {', and '.join(why)}.",
            "So this test cannot say whether the sounds that you did not mark are good."],
            next="The sounds that you marked are refused, with today's date. The sounds that you did not mark do not go "
                 "into the game because of this test. An agent reads your marks by kind of sound. "
                 "You do not need to do anything.")
    low, high = share_range(bad, n)
    lines = [
        f"You marked {bad} of the {n} new sounds as bad. So of all the sounds made in that one night, probably {low} to "
        f"{high} in every 100 are bad.",
        f"The test itself worked. You caught {caught} of the {droids} droid sounds that you refused in September, and you "
        f"marked {base} of the {games} sounds of the base game."]
    if bad <= 9:
        return dict(out, verdict="good", lines=lines + ["That is good enough to use these sounds."],
                    next="The sounds that you marked are replaced. The others go into the game without another listening "
                         "test. After that you get a key to press in the game when a sound is bad.")
    if bad >= 18:
        return dict(out, verdict="wrong", lines=lines + [
            "That is too many. You would keep hearing bad sounds while you play."],
            next="We stop using the sounds of that night. New ones are made from real recordings and from human voices.")
    return dict(out, verdict="cards", lines=lines + [
        "That is in the middle: some kinds of sound are good enough and others are not."],
        next="Each kind of sound with a mark waits until you have heard a short sample of that kind. "
             "The others go into the game.")


# ---- the answers ----------------------------------------------------------------------------------------------

class Stale(Exception):
    """The page holds older answers than the disk (the trial went on in another window)."""


def write_json(path, obj):
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


class Trial:
    def __init__(self, folder):
        self.dir = Path(folder).resolve()
        self.key = read_json(self.dir / "key.json")
        if not self.key:
            raise SystemExit(f"{self.dir} holds no key.json: build the trial first")
        self.n = len(self.key["clips"])
        self.lock = threading.Lock()

    def state(self):
        return read_json(self.dir / "answers.json") or {"trial": self.key["id"], "seq": 0, "pos": 0, "marks": []}

    def save(self, new):
        """Write the page's answers. ValueError: not answers of this trial. Stale: older than the disk."""
        ok = (isinstance(new, dict) and new.get("trial") == self.key["id"]
              and all(type(new.get(k)) is int for k in ("seq", "pos")) and 0 <= new["pos"] <= self.n
              and isinstance(new.get("marks"), list) and all(type(i) is int for i in new["marks"])
              and len(set(new["marks"])) == len(new["marks"])
              and all(0 <= i <= min(new["pos"], self.n - 1) for i in new["marks"]))
        if not ok:
            raise ValueError("not answers of this trial")
        with self.lock:
            old = self.state()
            if new["seq"] <= old["seq"]:
                if all(new[k] == old[k] for k in ("seq", "pos", "marks")):
                    return self.shown(old)      # the same save sent again
                raise Stale()
            keep = {k: new[k] for k in ("trial", "seq", "pos", "marks")}
            keep["at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
            write_json(self.dir / "answers.json", keep)
            if keep["pos"] == self.n:
                self.finish(keep)
            return self.shown(keep)

    def shown(self, st):
        """What the page may see: the answers, and the result only after the last clip."""
        out = {k: st[k] for k in ("trial", "seq", "pos", "marks")}
        if st["pos"] == self.n:
            r = judge(self.key["clips"], st["marks"])
            out["result"] = {"lines": r["lines"], "next": r["next"]}
        return out

    def finish(self, st):
        r = judge(self.key["clips"], st["marks"])
        clips = self.key["clips"]
        r["marked"] = [{k: clips[i][k] for k in ("kind", "src", "name")} for i in sorted(st["marks"])]
        r["missed"] = [{k: c[k] for k in ("kind", "src", "name")} for i, c in enumerate(clips)
                       if c["kind"] == "refused" and i not in st["marks"]]
        r["at"] = st["at"]
        first = not (self.dir / "result.json").exists()
        write_json(self.dir / "result.json", r)
        if first and self.key.get("door"):
            threading.Thread(target=self.tell, args=(r,), daemon=True).start()

    def tell(self, r):
        """One line to the Conductor, so that the end of the trial starts the next step without a person."""
        words = "The user finished the six-minute sound trial. " + " ".join(r["lines"]) + " NEXT: " + r["next"] + \
                f" Read {self.dir}/result.json"
        p = subprocess.run([sys.executable, self.key["door"], "say", words, "--who", "SOUND-TRIAL", "--no-ledger"],
                           capture_output=True, text=True, timeout=CALL_S)
        print(f"told the Conductor: exit {p.returncode} {(p.stdout + p.stderr).strip()[-300:]}", flush=True)


# ---- the server -----------------------------------------------------------------------------------------------

def handler(trial):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def reply(self, code, body, mime="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/state":
                return self.reply(200, trial.shown(trial.state()))
            name = "index.html" if path == "/" else path[1:]
            # key.json and result.json say which clips are planted, so the page can never ask for them
            if not re.fullmatch(r"index\.html|trial\.json|clips/\d\d\.wav", name):
                return self.reply(404, {"error": "not served"})
            try:
                body = (trial.dir / name).read_bytes()
            except OSError:
                return self.reply(404, {"error": "not there"})
            self.reply(200, body, {"l": "text/html; charset=utf-8", "v": "audio/wav"}.get(name[-1], "application/json"))

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n)
            # a page of another site cannot send this type without asking first, and it gets no permission here
            if self.path != "/state" or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self.reply(400, {"error": "not an answer"})
            try:
                self.reply(200, trial.save(json.loads(body)))
            except Stale:
                self.reply(409, trial.shown(trial.state()))
            except ValueError as e:
                self.reply(400, {"error": str(e)})

        def log_message(self, *a):
            pass

    return H


def serve(folder, port):
    with ThreadingHTTPServer(("127.0.0.1", port), handler(Trial(folder))) as srv:
        print(f"http://localhost:{srv.server_address[1]}/", flush=True)
        srv.serve_forever()


def answers_at(port, trial_id):
    """True when the server of this trial answers on the port."""
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/state", timeout=5) as r:
            return json.load(r).get("trial") == trial_id
    except (OSError, ValueError):
        return False


def open_page(folder, show=True):
    folder = Path(folder).resolve()
    key = read_json(folder / "key.json")
    port = key["port"]
    if not answers_at(port, key["id"]):
        subprocess.run(["systemctl", "--user", "stop", UNIT], capture_output=True, timeout=CALL_S)
        p = subprocess.run(["systemd-run", "--user", "--collect", "--unit", UNIT, "-p", "Restart=on-failure",
                            "-p", f"StandardOutput=append:{folder}/serve.log", "-p", f"StandardError=append:{folder}/serve.log",
                            "/usr/bin/python3", str(folder / "trial.py"), "serve", str(folder), "--port", str(port)],
                           capture_output=True, text=True, timeout=CALL_S)
        for _ in range(100):
            if p.returncode or answers_at(port, key["id"]):
                break
            time.sleep(0.2)
    if not answers_at(port, key["id"]):
        print(f"the page's server does not answer on port {port}: see {folder}/serve.log and `systemctl --user status {UNIT}`")
        return 1
    print(f"served: http://localhost:{port}/")
    if not show:
        return 0
    return subprocess.run([sys.executable, str(HERE.parent / "open_front.py"), f"http://localhost:{port}/"],
                          timeout=CALL_S).returncode


# ---- the build ------------------------------------------------------------------------------------------------

def ffmpeg(*args):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-nostats", *args], capture_output=True, timeout=CALL_S)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace").strip()[-400:])
    return p


def decode(path, rate=None):
    """-> float32 stereo samples (n, 2); at the file's own rate when no rate is given."""
    import numpy as np
    how = ["-ar", str(rate)] if rate else []
    raw = ffmpeg("-i", str(path), "-ac", "2", *how, "-f", "f32le", "-").stdout
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 2).copy()


def write_wav(path, x):
    import wave
    import numpy as np
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((np.clip(np.round(x * 32767), -32768, 32767)).astype("<i2").tobytes())


def loudness(path):
    """-> (the loudest 0.4 s in LUFS, the true peak in dBFS)."""
    p = ffmpeg("-i", str(path), "-af", "apad=pad_dur=1,ebur128=metadata=1:peak=true,"
               "ametadata=print:key=lavfi.r128.M:file=-", "-f", "null", "-")
    m = [float(v) for v in re.findall(rb"r128\.M=(\S+)", p.stdout) if v != b"nan"]
    return max(m), float(re.findall(rb"Peak:\s+(\S+) dBFS", p.stderr)[-1])


def flat_ms(x, rate):
    """Milliseconds in which the wave is cut off flat at its highest level, in the worse channel. A clean low tone also
    stands still at its top for some 16-bit samples, but it arrives there in steps of one: only an edge counts."""
    import numpy as np
    peak, worst = np.abs(x).max(), 0
    for y in x.T:
        step = np.abs(np.diff(y))
        still = (step <= peak * 1e-7) & (np.abs(y[1:]) >= 0.98 * peak)
        n = 0
        for r in re.finditer("11+", "".join("1" if s else "0" for s in still)):     # 3 or more equal samples
            a, b = r.span()
            before, after = step[a - 1] if a else 0, step[b] if b < len(step) else 0
            if max(before, after) > 2.5 / 32768:
                n += b - a
        worst = max(worst, n)
    return 1000 * worst / rate


def faults(x, rate):
    """What a program can hear wrong in a file: silence, a hole, clipping. [] = nothing found.
    Silence and holes count in the part that plays, clipping in the whole file, because the game plays the whole file."""
    import numpy as np
    if not len(x) or np.abs(x).max() < 0.001:
        return ["silent"]
    out = []
    if flat_ms(x, rate) >= 1:       # 6 of the 217 clips of the night of 2026-12-19 reach 1 ms; the next has 0.7
        out.append(f"clipped for {flat_ms(x, rate):.1f} ms")
    x = x[:int(MAX_S * rate)]
    peak = float(np.abs(x).max())
    f = max(1, int(rate * 0.02))
    frames = np.abs(x[:len(x) // f * f]).max(axis=1).reshape(-1, f).max(axis=1)
    quiet = frames <= max(peak * 0.001, 1e-4)       # 60 dB under the clip's own peak
    if quiet.mean() > 0.5:
        out.append(f"silent for {quiet.mean():.0%} of its time")
    lead = int(np.argmin(quiet)) * 0.02
    if lead > 0.5:
        out.append(f"starts with {lead:.1f} s of silence")
    dead, w, holes = np.abs(x).max(axis=1) == 0, int(rate * 0.01), []
    for r in re.finditer("1+", "".join("1" if b else "0" for b in dead)):
        a, b = r.span()
        if b - a >= rate * 0.005 and a > w and b < len(x) - w and min(
                np.abs(x[a - w:a]).max(), np.abs(x[b:b + w]).max()) > peak * 0.1:
            holes.append(f"a hole of {1000 * (b - a) / rate:.0f} ms at {a / rate:.2f} s")
    if len(holes) <= 3:             # many of them are a rhythm that the sound is made of
        out += holes
    return out


def cut(x, loop):
    """The part that plays: at most MAX_S, a long sound fades out over its last second, no click at either end."""
    import numpy as np
    n = int(MAX_S * RATE)
    long = len(x) > n or loop
    x = x[:n].copy()
    if loop:
        k = int(0.03 * RATE)
        x[:k] *= np.linspace(0, 1, k)[:, None]
    k = min(len(x), int((1.0 if long else 0.01) * RATE))
    x[-k:] *= np.linspace(1, 0, k)[:, None]
    return x


def play_order(clips, seed):
    """A random order in which the first three clips are not planted and no two planted ones follow each other."""
    rng = random.Random(seed)
    order = list(range(len(clips)))
    for _ in range(100000):
        rng.shuffle(order)
        planted = [clips[i]["kind"] != "trial" for i in order]
        if not any(planted[:3]) and not any(a and b for a, b in zip(planted, planted[1:])):
            return order
    raise SystemExit("no order keeps the planted clips apart: too many of them")


def source_file(clip, refused_root, work):
    if clip["kind"] == "refused":
        return Path(refused_root).expanduser() / clip["src"]
    sys.path.insert(0, str(HERE))
    import roster
    if clip["kind"] == "base":
        import zipfile
        zp, entry = roster.vanilla_entries(clip["src"], roster.game_dir())[0]
        p = work / (re.sub(r"\W+", "_", clip["src"]) + ".ogg")
        p.write_bytes(zipfile.ZipFile(zp).read(entry))
        return p
    need = json.loads((Path(os.environ.get("SOUND_DB") or HERE.parents[3] / "infrastructure" / "sound")
                       / "needs" / (clip["src"] + ".json")).read_text(encoding="utf-8"))
    sid = need["cands"][0]
    return next((roster.default_store() / sid[:2]).glob(sid + ".*"))


OPENER = """@echo off
rem Starts the server of the page when it is down, then opens the page.
wsl.exe -e python3 {dest}/trial.py open {dest} --no-show
if errorlevel 1 (pause & exit /b 1)
start "" http://localhost:{port}/
"""


def build(list_file, dest, refused_root, door, port):
    import tempfile
    d = json.loads(Path(list_file).read_text(encoding="utf-8"))
    dest = Path(dest).resolve()
    door = str(Path(door).expanduser().resolve()) if door else ""
    if (dest / "answers.json").exists():
        raise SystemExit(f"{dest} holds answers of the user: build into another folder, or move answers.json away first")
    (dest / "clips").mkdir(parents=True, exist_ok=True)
    order = play_order(d["clips"], d["seed"])
    key, page, measured, broken = [], [], [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for at, i in enumerate(order):
            c = d["clips"][i]
            src = source_file(c, refused_root, Path(tmp))
            own = decode(src)
            own_rate = int(re.search(rb"(\d+) Hz", ffmpeg("-i", str(src), "-t", "0", "-f", "null", "-").stderr).group(1))
            bad = faults(own, own_rate)
            x = cut(decode(src, RATE), c["loop"])
            out = dest / "clips" / f"{at:02d}.wav"
            level = peak = None
            if "silent" not in bad:
                raw = Path(tmp) / "raw.f32"      # measured from a float file, so no peak is lost
                raw.write_bytes(x.astype("<f4").tobytes())
                p = Path(tmp) / "raw.wav"
                ffmpeg("-y", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", str(raw), "-c:a", "pcm_f32le", str(p))
                was, _ = loudness(p)
                x = x * 10 ** ((LEVEL - was) / 20)
                write_wav(out, x)
                level, peak = loudness(out)
                if abs(level - LEVEL) > 0.5:
                    bad.append(f"plays at {level:.1f} LUFS, not {LEVEL:.0f}")
                if peak > PEAK_MAX:
                    bad.append(f"peaks at {peak:.1f} dBFS")
            broken += bool(bad)
            key.append({k: c[k] for k in ("kind", "src", "name")})
            page.append({"name": c["name"], "line": c["line"]})
            measured.append({"clip": f"{at:02d}.wav", "src": c["src"], "seconds": round(len(x) / RATE, 2),
                             "lufs": level, "peak": peak, "faults": bad})
            print(f"{at:02d} {c['kind']:7s} {c['src'][-44:]:44s} {len(x) / RATE:4.1f} s  {level} LUFS  {peak} dBFS  "
                  + ("; ".join(bad) or "ok"))
    tid = uuid.uuid4().hex[:12]
    write_json(dest / "key.json", {"id": tid, "port": port, "door": door, "clips": key})
    write_json(dest / "trial.json", {"id": tid, "gap": GAP_S, "clips": page,
                                     "seconds": round(sum(m["seconds"] + GAP_S for m in measured))})
    write_json(dest / "measured.json", measured)
    shutil.copyfile(HERE / "trial_page.html", dest / "index.html")
    shutil.copyfile(Path(__file__).resolve(), dest / "trial.py")
    (dest / "Open the sound trial.cmd").write_text(OPENER.format(dest=dest, port=port), encoding="ascii", newline="")
    levels = [m["lufs"] for m in measured if m["lufs"] is not None]
    print(f"{len(page)} clips, {sum(m['seconds'] + GAP_S for m in measured) / 60:.1f} minutes, loudness "
          f"{min(levels):.1f} to {max(levels):.1f} LUFS, {broken} broken")
    return 1 if broken else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    b = sub.add_parser("build")
    b.add_argument("list")
    b.add_argument("dest")
    b.add_argument("--refused", default="~/dev/MandrakeAudio/build/candidates")
    b.add_argument("--door", default="")
    b.add_argument("--port", type=int, default=PORT)
    s = sub.add_parser("serve")
    s.add_argument("dest")
    s.add_argument("--port", type=int, default=PORT)
    o = sub.add_parser("open")
    o.add_argument("dest")
    o.add_argument("--no-show", action="store_true", help="start the server only")
    sub.add_parser("result").add_argument("dest")
    a = ap.parse_args(argv)
    if a.verb == "build":
        return build(a.list, a.dest, a.refused, a.door, a.port)
    if a.verb == "serve":
        return serve(a.dest, a.port)
    if a.verb == "open":
        return open_page(a.dest, not a.no_show)
    t = Trial(a.dest)
    st = t.state()
    if st["pos"] < t.n:
        print(f"NOT FINISHED: at clip {st['pos'] + 1} of {t.n}, {len(st['marks'])} marked")
        return 1
    print((t.dir / "result.json").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
