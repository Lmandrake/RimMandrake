#!/usr/bin/env python3
"""booth.py: the voice booth. The user records animal sounds with his own voice and hears at once what they become.

Promises: design/specs/2026-12-31-voice-booth/boundary.md. Checks: selftest_voice_booth.py.

    booth.py build DEST            the animals, their pictures and the page into DEST; the programs too, so that DEST runs alone
    booth.py serve DEST [--port N] serve the page (the unit rm-voice-booth.service runs the copy in DEST)
    booth.py env                   make the Python environment of the changes, when it is not there
    booth.py picks DEST [--add]    the sounds that he kept, one line each; --add hands them to ./sound as candidates

DEST holds: takes/<animal>/<call>/<time>.wav (each take as recorded: 48 kHz, 24 bit, one channel) with a .json beside it (animal,
call, microphone, what a program heard in it, what he kept), kept/ (the changed sounds that he kept), changed/ (a cache: every
file in it can be made again), examples/ (free recordings of other people, one for each kind of animal), place.json (where he is).
The takes are his voice: this program sends nothing to another machine, and it answers only to a page on this one.
Exit 0 done; 1 a fault, in words; 2 a bad call.
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import wave
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

HERE = Path(__file__).resolve().parent
PORT = 8871
ENV = Path(os.environ.get("VOICE_BOOTH_ENV") or Path.home() / ".venvs/voicebooth")
NEEDS = ("numpy", "scipy", "praat-parselmouth", "pillow")
RATE = 48000
# danger=a broken page fills the memory of the server; a take of ten minutes is 87 MB, the page ends a take after two
MAX_BYTES = 100_000_000
# the browser itself refuses to send anything from this page to another address
ONLY_HERE = "default-src 'self'; img-src 'self' data:; script-src 'self' 'unsafe-inline' blob:; style-src 'self' 'unsafe-inline'; form-action 'none'; frame-ancestors 'none'"
ALIVE_S = 300           # how often the server asks itself for the page and writes alive.json
# budget: danger=a hung pip, git or ./sound holds a command for good; longest=34 s (the whole build)
CALL_S = 1800
# budget: danger=a server that hangs is taken for alive; evidence=urlopen without an end waits for good; longest=0.02 s (one measured run)
ASK_S = 60
NAME = r"[A-Za-z][A-Za-z0-9_]{0,60}"
STAMP = r"\d{8}-\d{6}-\d{3}"
EVENT = {"call": "Call", "angry": "Angry", "hurt": "Wounded", "death": "Death"}     # the names that the sound roster uses


def write_file(path, data):
    """The whole file or none of it, on the disk when this returns."""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def write_json(path, obj):
    write_file(path, json.dumps(obj, indent=1, ensure_ascii=False).encode())


def read_wav(data):
    """-> samples from -1 to 1. ValueError: not a take (48 kHz, one channel, 16 or 24 bit)."""
    import numpy as np
    try:
        with wave.open(io.BytesIO(data)) as w:
            rate, wide, ch, raw = w.getframerate(), w.getsampwidth(), w.getnchannels(), w.readframes(w.getnframes())
    except (wave.Error, EOFError) as e:
        raise ValueError(f"not a WAV file: {e}") from None
    if rate != RATE or ch != 1 or wide not in (2, 3) or not raw:
        raise ValueError(f"a take is 48000 Hz, one channel, 16 or 24 bit; this has {rate} Hz, {ch} channels, {8 * wide} bit, {len(raw)} bytes")
    if wide == 2:
        return np.frombuffer(raw, "<i2") / 32768
    b = np.frombuffer(raw, np.uint8).reshape(-1, 3)
    return ((b[:, 0].astype(np.int32) << 8 | b[:, 1].astype(np.int32) << 16 | b[:, 2].astype(np.int32) << 24) >> 8) / 8388608


def wav24(x):
    import numpy as np
    v = np.clip(np.round(np.asarray(x) * 8388607), -8388608, 8388607).astype("<i4")
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(3)
        w.setframerate(RATE)
        w.writeframes(v.view(np.uint8).reshape(-1, 4)[:, :3].tobytes())
    return out.getvalue()


class NotThere(Exception):
    pass


class Booth:
    def __init__(self, folder):
        self.dir = Path(folder).resolve()
        try:
            rows = json.loads((self.dir / "animals.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise SystemExit(f"{self.dir} holds no animals.json: run booth.py build first") from None
        self.animals = {a["id"]: a for a in rows}
        self.lock = threading.Lock()
        # other treatments, or another kind or size of an animal, make other sounds: the cache of the old ones goes
        bodies = json.dumps([(a["id"], a["kind"], a["size"]) for a in rows]).encode()
        mark = hashlib.sha256((HERE / "booth_dsp.py").read_bytes() + bodies).hexdigest()[:10]
        self.cache = self.dir / "changed" / mark
        for old in (self.dir / "changed").glob("*"):
            if old != self.cache:
                shutil.rmtree(old, ignore_errors=True)
        self.ready = lru_cache(maxsize=12)(self._ready)

    # ---- the takes

    def home(self, animal, call):
        a = self.animals.get(animal)
        if not a or call not in [c["key"] for c in a["calls"]]:
            raise NotThere(f"no animal {animal!r} with a call {call!r}")
        return self.dir / "takes" / animal / call

    def save(self, animal, call, stamp, data, mic=""):
        """A take, as it came from the page, on the disk at once. The same take sent again changes nothing."""
        import booth_dsp
        x = read_wav(data)
        home = self.home(animal, call)
        home.mkdir(parents=True, exist_ok=True)
        path = home / (stamp + ".wav")
        with self.lock:
            if path.exists() and path.read_bytes() != data:
                raise ValueError(f"another take has the name {stamp} already")
            if not path.exists():
                write_file(path, data)
            if not path.with_suffix(".json").exists():
                write_json(path.with_suffix(".json"), {"id": stamp, "animal": animal, "call": call, "mic": mic[:200],
                                                       "look": booth_dsp.look(x), "kept": []})
        return self.info(animal, call, stamp)

    def info(self, animal, call, stamp):
        try:
            return json.loads((self.home(animal, call) / (stamp + ".json")).read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise NotThere(f"no take {stamp} of {animal} {call}") from None

    def state(self):
        """Every take of a listed call, from the disk: a folder of takes is the one record."""
        takes = {}
        for wav in sorted((self.dir / "takes").glob("*/*/*.wav")):
            animal, call = wav.parts[-3:-1]
            try:
                self.home(animal, call)
            except NotThere:            # an animal or a call that left the list: its files stay on the disk
                continue
            try:
                row = self.info(animal, call, wav.stem)
            except NotThere:            # a take whose .json was never written
                row = self.save(animal, call, wav.stem, wav.read_bytes())
            takes.setdefault(animal, {}).setdefault(call, []).append(row)
        try:
            place = json.loads((self.dir / "place.json").read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            place = {}
        return {"takes": takes, "place": place}

    def put_away(self, animal, call, stamp, away):
        """He does not want to see this take any more. The file stays."""
        with self.lock:
            row = self.info(animal, call, stamp)
            row["away"] = bool(away)
            write_json(self.home(animal, call) / (stamp + ".json"), row)
        return row

    # ---- the changed sounds

    def source(self, animal, call, stamp):
        path = self.dir / "examples" / (self.animals[animal]["kind"] + ".wav") if call == "example" and animal in self.animals \
            else self.home(animal, call) / (stamp + ".wav")
        if not path.exists():
            raise NotThere(f"no take {stamp} of {animal} {call}")
        return path

    def _ready(self, path):
        import booth_dsp
        return booth_dsp.ready(read_wav(Path(path).read_bytes()))

    def changed(self, animal, call, stamp, key, throat=1.0):
        """The path of one changed sound, made now when it is not there yet."""
        import booth_dsp
        a, throat = self.animals.get(animal), round(min(2.0, max(.5, float(throat))), 2)
        src = self.source(animal, call, stamp)
        if key not in booth_dsp.KINDS[a["kind"]]:
            raise NotThere(f"{animal} has no change {key!r}")
        out = self.cache / animal / call / f"{stamp}_{key}_{throat:.2f}.wav"
        if not out.exists():
            sound = booth_dsp.change(self.ready(str(src)), a["kind"], a["size"], throat, only=key, is_ready=True)[0]["sound"]
            data = wav24(sound)
            with self.lock:
                out.parent.mkdir(parents=True, exist_ok=True)
                write_file(out, data)
        return out

    def keep(self, animal, call, stamp, key, throat, on=True):
        """Keep one changed sound of a take, or let it go again. The take itself is never touched."""
        throat = round(min(2.0, max(.5, float(throat))), 2)
        src = self.changed(animal, call, stamp, key, throat) if on else None
        name = f"{animal}_{call}_{stamp}_{key}.wav"
        with self.lock:
            row = self.info(animal, call, stamp)
            row["kept"] = [k for k in row["kept"] if k["key"] != key]
            if on:
                (self.dir / "kept").mkdir(exist_ok=True)
                write_file(self.dir / "kept" / name, src.read_bytes())
                row["kept"].append({"key": key, "throat": throat, "file": name})
            else:
                (self.dir / "kept" / name).unlink(missing_ok=True)
            write_json(self.home(animal, call) / (stamp + ".json"), row)
        return row


# ---- the server -----------------------------------------------------------------------------------------------

def handler(booth):
    import booth_dsp

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def reply(self, code, body, mime="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=3600" if mime == "image/png" else "no-store")
            self.send_header("Content-Security-Policy", ONLY_HERE)
            self.end_headers()
            self.wfile.write(body)

        def run(self, work):
            # the page of another site can reach this port through a name of its own: his voice answers only to this machine
            if (self.headers.get("Host") or "").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
                return self.reply(403, {"error": "only for this machine"})
            try:
                work(urlsplit(self.path))
            except NotThere as e:
                self.reply(404, {"error": str(e)})
            except (ValueError, KeyError) as e:
                self.reply(400, {"error": str(e)})
            except OSError as e:            # the disk is full or gone: the page must know that the take is not safe
                print(f"{self.path}: {e}", flush=True)
                self.reply(500, {"error": f"the disk refused: {e}"})

        def do_GET(self):
            self.run(self.get)

        def get(self, url):
            path, q = url.path, dict(parse_qsl(url.query))
            if path == "/":
                return self.reply(200, (HERE / "booth_page.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/animals.json":
                kinds = {k: [{"key": t, "title": booth_dsp.T[t][0], "words": booth_dsp.T[t][1]} for t in v] for k, v in booth_dsp.KINDS.items()}
                have = [p.stem for p in (booth.dir / "examples").glob("*.wav")]
                return self.reply(200, {"animals": list(booth.animals.values()), "kinds": kinds, "examples": have})
            if path == "/state":
                return self.reply(200, booth.state())
            if m := re.fullmatch(rf"/pictures/({NAME})\.png", path):
                file = booth.dir / "pictures" / (m[1] + ".png")
                if not file.exists():
                    raise NotThere(path)
                return self.reply(200, file.read_bytes(), "image/png")
            if m := re.fullmatch(rf"/(raw|changed)/({NAME})/({NAME})/({STAMP}|0)(?:/({NAME}))?\.wav", path):
                what, animal, call, stamp, key = m.groups()
                if animal not in booth.animals:
                    raise NotThere(path)
                if what == "raw":
                    return self.reply(200, booth.source(animal, call, stamp).read_bytes(), "audio/wav")
                return self.reply(200, booth.changed(animal, call, stamp, key or "", q.get("throat", 1)).read_bytes(), "audio/wav")
            raise NotThere(path)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BYTES:
                self.close_connection = True
                return self.reply(413, {"error": "too long for a take"})
            self.body = self.rfile.read(n)
            # a page of another site cannot send this header without asking first, and it gets no permission here
            if self.headers.get("X-Voice-Booth") != "1":
                return self.reply(403, {"error": "not the page of the booth"})
            self.run(self.post)

        def post(self, url):
            if url.path == "/take":
                q = dict(parse_qsl(url.query))
                if not re.fullmatch(STAMP, q["id"]):
                    raise ValueError("a take is named by its time")
                return self.reply(200, booth.save(q["animal"], q["call"], q["id"], self.body, q.get("mic", "")))
            d = json.loads(self.body)
            if url.path == "/place":
                booth.home(d["animal"], d["call"])
                write_json(booth.dir / "place.json", {"animal": d["animal"], "call": d["call"]})
                return self.reply(200, {})
            if not re.fullmatch(STAMP, str(d["id"])):
                raise ValueError("a take is named by its time")
            if url.path == "/keep":
                return self.reply(200, booth.keep(d["animal"], d["call"], d["id"], d["key"], d.get("throat", 1), d.get("on", True)))
            if url.path == "/away":
                return self.reply(200, booth.put_away(d["animal"], d["call"], d["id"], d.get("away", True)))
            raise NotThere(url.path)

        def log_message(self, *a):
            pass

    return H


def beat(folder, port):
    """alive.json is written only after the page and the list of animals really came through the port."""
    import urllib.request
    while True:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=ASK_S) as r:
                page = r.read()
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/animals.json", timeout=ASK_S) as r:
                n = len(json.load(r)["animals"])
            if n and b"</html>" in page:
                write_json(folder / "alive.json", {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "animals": n, "port": port})
        except (OSError, ValueError) as e:
            print(f"the booth does not answer itself: {e}", flush=True)
        time.sleep(ALIVE_S)


def serve(folder, port):
    booth = Booth(folder)
    with ThreadingHTTPServer(("127.0.0.1", port), handler(booth)) as srv:
        port = srv.server_address[1]
        print(f"http://localhost:{port}/", flush=True)
        threading.Thread(target=beat, args=(booth.dir, port), daemon=True).start()
        srv.serve_forever()


# ---- the commands ---------------------------------------------------------------------------------------------

def env(*more):
    """The Python of the changes, with these packages too. -> its path."""
    py = ENV / "bin" / "python"
    if not py.exists() or subprocess.run([str(py), "-c", "import " + ", ".join(["numpy", "scipy", "parselmouth", "PIL", *more])], capture_output=True, timeout=CALL_S).returncode:
        uv = shutil.which("uv")
        subprocess.run([uv, "venv", "-q", "--allow-existing", str(ENV)] if uv else [sys.executable, "-m", "venv", str(ENV)],
                       check=True, timeout=CALL_S)
        subprocess.run([uv, "pip", "install", "-q", "--python", str(py), *NEEDS, *more] if uv else
                       [str(py), "-m", "pip", "install", "-q", *NEEDS, *more], check=True, timeout=CALL_S)
    return str(py)


def build(dest):
    dest = Path(dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    rc = subprocess.run([env(), str(HERE / "booth_animals.py"), "build", str(dest)], timeout=CALL_S).returncode
    if rc:
        return rc
    for name in ("booth.py", "booth_dsp.py", "booth_page.html"):
        write_file(dest / name, (HERE / name).read_bytes())
    print(f"built: {dest}. A server that runs shows it after: systemctl --user restart rm-voice-booth")
    return 0


def picks(folder, add):
    booth = Booth(folder)
    rows = [(a, c, t, k) for a, calls in booth.state()["takes"].items() for c, ts in calls.items() for t in ts for k in t["kept"]]
    rc = 0
    for animal, call, take, kept in rows:
        a, file = booth.animals[animal], booth.dir / "kept" / kept["file"]
        need = f"{animal}_{EVENT.get(call, call.capitalize())}"
        print(f"{need}  {kept['key']} throat {kept['throat']}  {file}")
        if not add:
            continue
        sound = [str(HERE.parents[3] / "sound")]
        if subprocess.run([*sound, "show", need], capture_output=True, timeout=CALL_S).returncode:
            mod = "/".join(a["file"].split("/")[:3])
            rc |= subprocess.run([*sound, "need", "add", need, "--family", "voice", "--mod", mod, "--desc", f"{a['name']}: {call}"],
                                 timeout=CALL_S).returncode
        rc |= subprocess.run([*sound, "add", need, str(file), "--origin", "owned", "--source", f"voice booth, take {take['id']}, change {kept['key']}"],
                             timeout=CALL_S).returncode
    print(f"{len(rows)} kept")
    return 1 if rc else 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="do", required=True)
    sp.add_parser("env")
    sp.add_parser("build").add_argument("dest")
    p = sp.add_parser("serve"); p.add_argument("dest"); p.add_argument("--port", type=int, default=PORT)
    p = sp.add_parser("picks"); p.add_argument("dest"); p.add_argument("--add", action="store_true")
    a = ap.parse_args(argv)
    if a.do == "env":
        print(env())
        return 0
    if a.do == "build":
        return build(a.dest)
    if a.do == "picks":
        return picks(a.dest, a.add)
    return serve(a.dest, a.port)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
