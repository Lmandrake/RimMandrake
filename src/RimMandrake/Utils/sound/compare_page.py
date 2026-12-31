#!/usr/bin/env python3
"""compare_page.py: a small page on which the user hears an old sound beside a new one and says better, same or worse.

Promises: design/specs/2026-12-31-biome-score/boundary.md. Checks: selftest_sound_compare.py.

    compare_page.py build SPEC.json DEST [--port N]   write DEST: index.html, page.json, the sounds, a copy of this file
    compare_page.py serve DEST [--port N]             serve DEST (the copy in DEST runs with no other file)
    compare_page.py install DEST                      a user unit that serves DEST and starts again with the machine
    compare_page.py answers DEST                      what the user answered so far

SPEC: {"title", "intro", "port", "rows": [{"id", "name", "old": {"file", "label"}, "new": {"file", "label"}, "says":
"<one line: what the new sound should tell the listener>"}]}. Files are paths beside SPEC or absolute paths.
The page calls the old one "Sound 1" and the new one "Sound 2". The labels and `says` stand on the page only after the
row is answered, so that no word tells the listener what to answer; keep them out of `title` and `intro`. `build` makes
the two sounds of a pair equally loud.
DEST/answers.json holds {row id: {"answer": "better"|"same"|"worse", "note", "at"}}; each click is written at once.
Exit 0 done; 1 the page is not served or a file is missing; 2 a bad call.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8866
ANSWERS = ("better", "same", "worse")
# budget: danger=a hung systemctl holds the install for good; longest=2 s (2026-12-31)
CALL_S = 600
LOUD = -20.0        # LUFS: both sounds of a pair play at this loudness...
TOP = -1.0          # dBTP: ...or lower, so that neither comes nearer to full scale than this

PAGE = """<!doctype html><meta charset="utf-8"><title>{title}</title>
<style>body{{font:18px/1.5 system-ui,sans-serif;background:#16181d;color:#e8e6e3;max-width:880px;margin:32px auto;padding:0 20px}}
h1{{font-size:28px}}h2{{font-size:22px;margin:0 0 6px}}.row{{background:#22252c;border-radius:14px;padding:18px 22px;margin:22px 0}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:10px 0}}.pair div{{background:#1b1d23;border-radius:10px;padding:10px 12px}}
audio{{width:100%}}.says{{color:#b9c4d6;margin:8px 0}}button{{font:inherit;padding:10px 22px;margin:6px 10px 6px 0;border-radius:10px;border:2px solid #555;
background:#2c3038;color:inherit;cursor:pointer}}button.on{{background:#2f6f4f;border-color:#58c08a}}input{{font:inherit;width:100%;box-sizing:border-box;
padding:8px;border-radius:8px;border:1px solid #555;background:#1b1d23;color:inherit;margin-top:6px}}.saved{{color:#58c08a;min-height:1.5em}}.dim{{color:#9aa3b2}}</style>
<h1>{title}</h1><p>{intro}</p><div id="rows"></div><p class="dim">Each click is saved at once. You can close this page at any time.</p>
<script>
const $ = (t, p = {{}}, ...kids) => {{ const e = Object.assign(document.createElement(t), p); e.append(...kids); return e; }};
let P, A = {{}}, Q = Promise.resolve();
function save(id) {{
  Q = Q.then(async () => {{
    try {{
      const r = await fetch("/answer", {{method: "POST", headers: {{"Content-Type": "application/json"}}, body: JSON.stringify({{id, ...A[id]}})}});
      document.getElementById("s-" + id).textContent = r.ok ? "Saved." : "NOT SAVED: the server refused it (" + r.status + ").";
    }} catch (e) {{
      document.getElementById("s-" + id).textContent = "NOT SAVED: cannot reach the server.";
    }}
  }});
  return Q;
}}
function draw() {{
  const box = document.getElementById("rows"), all = []; box.replaceChildren();
  for (const row of P.rows) {{
    const a = A[row.id] = A[row.id] || {{answer: "", note: ""}};
    const side = (s, n) => {{ const au = $("audio", {{controls: true, preload: "auto", src: s.file}}); all.push(au);
      return $("div", {{}}, $("div", {{textContent: "Sound " + n}}), au); }};
    const note = $("input", {{placeholder: "A note, if you want (it is saved when you leave the box)", value: a.note}});
    note.oninput = () => {{ a.note = note.value; }};
    note.onchange = () => {{ a.note = note.value; save(row.id); }};
    const says = $("div", {{className: "says"}});
    const btns = ["better", "same", "worse"].map(w => $("button", {{textContent: w}}));
    const mark = () => {{       // only the lit button and the line below change: a sound that plays goes on
      for (const b of btns) b.className = b.textContent === a.answer ? "on" : "";
      says.textContent = a.answer ? "Sound 1: " + (row.old.label || "the old one") + ". Sound 2: " + (row.new.label || "the new one") + ". It was meant to tell you: " + row.says : "";
    }};
    for (const b of btns) b.onclick = () => {{ a.answer = b.textContent; a.note = note.value; save(row.id); mark(); }};
    box.append($("div", {{className: "row"}}, $("h2", {{textContent: row.name}}), $("div", {{className: "pair"}}, side(row.old, 1), side(row.new, 2)),
      $("div", {{}}, "Sound 2 is ", ...btns), note, $("div", {{className: "saved", id: "s-" + row.id}}), says));
    mark();
  }}
  all.forEach(x => x.onplay = () => all.forEach(y => y !== x && y.pause()));
}}
(async () => {{ P = await (await fetch("/page.json")).json(); A = await (await fetch("/answers")).json(); draw(); }})();
</script>
"""

TEMPLATE = "rm-sound-compare@.service"      # its text lives in Utils/systemd, the one home of every unit


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def write_json(path, obj):
    tmp = Path(path).with_name(Path(path).name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def loudness(path):
    """-> (LUFS, dBTP) of a sound file, or None when it is too short or too quiet to have a loudness."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=CALL_S)
    if p.returncode:
        raise SystemExit(f"NOT READ: ffmpeg could not decode {path}: {p.stderr.strip()[-200:]}")
    tail = p.stderr[p.stderr.rfind("Summary:"):]
    lufs, peak = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", tail), re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", tail)
    if not lufs or not peak or float(lufs.group(1)) <= -69:
        return None
    return float(lufs.group(1)), float(peak.group(1))


def level(pair):
    """Make the sounds of a pair equally loud: at LOUD, or lower where a peak would pass TOP. A sound is only turned up
    or down; nothing squeezes or cuts it. The files are written over."""
    got = [loudness(p) for p in pair]
    if None in got:
        print(f"NOT LEVELLED (too short or too quiet to measure): {', '.join(p.name for p in pair)}")
        return
    want = min([LOUD] + [lufs + TOP - peak for lufs, peak in got])
    for p, (lufs, _) in zip(pair, got):
        tmp = p.with_name("tmp-" + p.name)
        done = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(p), "-af", f"volume={want - lufs:.2f}dB:precision=double",
                               *(["-c:a", "pcm_s16le"] if p.suffix == ".wav" else []), str(tmp)], capture_output=True, text=True, timeout=CALL_S)
        if done.returncode:
            raise SystemExit(f"ffmpeg could not level {p}: {done.stderr.strip()[-200:]}")
        os.replace(tmp, p)
    print(f"levelled to {want:.1f} LUFS: {', '.join(p.name for p in pair)}")


def build(spec_file, dest, port=None):
    spec_file, dest = Path(spec_file).resolve(), Path(dest).resolve()
    spec = json.loads(spec_file.read_text(encoding="utf-8"))
    dest.mkdir(parents=True, exist_ok=True)
    rows = []
    for row in spec["rows"]:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", row["id"]):
            raise SystemExit(f"a row id is letters, digits, _ and -: {row['id']}")
        out = {"id": row["id"], "name": row["name"], "says": row["says"]}
        for side in ("old", "new"):
            src = Path(row[side]["file"])
            src = src if src.is_absolute() else spec_file.parent / src
            if not src.is_file():
                print(f"MISSING {src}")
                return 1
            name = f"{row['id']}.{side}{src.suffix.lower()}"
            if src.resolve() != (dest / name).resolve():
                shutil.copyfile(src, dest / name)
            out[side] = {"file": name, "label": row[side].get("label", "")}
        level([dest / out[side]["file"] for side in ("old", "new")])
        rows.append(out)
    write_json(dest / "page.json", {"title": spec["title"], "port": port or spec.get("port") or PORT, "rows": rows})
    (dest / "index.html").write_text(PAGE.format(title=html.escape(spec["title"]), intro=html.escape(spec.get("intro", ""))),
                                     encoding="utf-8")
    shutil.copyfile(Path(__file__).resolve(), dest / "compare_page.py")
    print(f"built {dest}: {len(rows)} rows")
    return 0


class Store:
    def __init__(self, dest):
        self.dest = Path(dest).resolve()
        self.page = read_json(self.dest / "page.json")
        if not self.page:
            raise SystemExit(f"{self.dest} holds no page.json: build the page first")
        self.ids = {r["id"] for r in self.page["rows"]}
        self.lock = threading.Lock()

    def answers(self):
        return read_json(self.dest / "answers.json") or {}

    def save(self, a):
        """Write one answer. ValueError: not an answer of this page."""
        if not (isinstance(a, dict) and a.get("id") in self.ids and a.get("answer") in ANSWERS + ("",)
                and isinstance(a.get("note", ""), str) and len(a.get("note", "")) <= 2000):
            raise ValueError("not an answer of this page")
        with self.lock:
            all_ = self.answers()
            all_[a["id"]] = {"answer": a["answer"], "note": a.get("note", ""), "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
            write_json(self.dest / "answers.json", all_)
        return all_[a["id"]]


def handler(store):
    files = {"index.html", "page.json"} | {r[s]["file"] for r in store.page["rows"] for s in ("old", "new")}

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def reply(self, code, body, mime="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode()
            total, part = len(body), re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", "")) if code == 200 else None
            if part and int(part.group(1)) < total:     # a player asks for a part when the user jumps inside a sound
                first, last = int(part.group(1)), min(int(part.group(2) or total - 1), total - 1)
                body, code = body[first:last + 1], 206
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Accept-Ranges", "bytes")
            if code == 206:
                self.send_header("Content-Range", f"bytes {first}-{last}/{total}")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/answers":
                return self.reply(200, store.answers())
            name = "index.html" if path == "/" else path[1:]
            if name not in files:
                return self.reply(404, {"error": "not served"})
            try:
                body = (store.dest / name).read_bytes()
            except OSError:
                return self.reply(404, {"error": "not there"})
            mime = {".html": "text/html; charset=utf-8", ".json": "application/json", ".wav": "audio/wav",
                    ".ogg": "audio/ogg", ".mp3": "audio/mpeg"}.get(Path(name).suffix, "application/octet-stream")
            self.reply(200, body, mime)

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            # a page of another site cannot send this type without asking first, and it gets no permission here
            if self.path != "/answer" or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self.reply(400, {"error": "not an answer"})
            try:
                self.reply(200, store.save(json.loads(body)))
            except ValueError as e:
                self.reply(400, {"error": str(e)})

        def log_message(self, *a):
            pass

    return H


class Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        """A player drops the line when he jumps in a sound or leaves the page: no fault. Every other error is printed."""
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def serve(dest, port=None):
    store = Store(dest)
    with Server(("127.0.0.1", port if port is not None else store.page["port"]), handler(store)) as srv:
        print(f"http://localhost:{srv.server_address[1]}/", flush=True)
        srv.serve_forever()


def unit_name(dest):
    """The instance of TEMPLATE for DEST: the folder in systemd's path escaping, which %f in the unit turns back."""
    path = str(Path(dest).resolve()).strip("/").encode("utf-8")
    safe = b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:_."
    inst = "".join("-" if c == 47 else chr(c) if c in safe and not (i == 0 and c == 46) else "\\x%02x" % c
                   for i, c in enumerate(path))
    return TEMPLATE.replace("@", "@" + inst)


def install(dest, unit_dir=None, systemctl=("systemctl", "--user")):
    """Enable a user unit that serves DEST: it starts now, after a crash, and when the machine starts. Run it from the tree:
    the unit's text is read from Utils/systemd, which the copy in DEST does not have."""
    dest = Path(dest).resolve()
    Store(dest)
    home = Path(__file__).resolve().parents[1] / "systemd" / TEMPLATE
    if not home.is_file():
        print(f"no {home}: run install from the tree's compare_page.py, not from the copy in the page's folder")
        return 1
    unit_dir = Path(unit_dir or Path.home() / ".config/systemd/user")
    unit_dir.mkdir(parents=True, exist_ok=True)
    name = unit_name(dest)
    (unit_dir / TEMPLATE).write_text(home.read_text(encoding="utf-8"), encoding="utf-8")
    for args in (["daemon-reload"], ["enable", name], ["restart", name]):
        p = subprocess.run([*systemctl, *args], capture_output=True, text=True, timeout=CALL_S)
        if p.returncode:
            print(f"systemctl {' '.join(args)} failed: {(p.stdout + p.stderr).strip()[-300:]}")
            return 1
    print(f"installed {name}: {unit_dir / TEMPLATE}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    b = sub.add_parser("build")
    b.add_argument("spec")
    b.add_argument("dest")
    b.add_argument("--port", type=int)
    s = sub.add_parser("serve")
    s.add_argument("dest")
    s.add_argument("--port", type=int)
    sub.add_parser("install").add_argument("dest")
    sub.add_parser("answers").add_argument("dest")
    a = ap.parse_args(argv)
    if a.verb == "build":
        return build(a.spec, a.dest, a.port)
    if a.verb == "serve":
        return serve(a.dest, a.port)
    if a.verb == "install":
        return install(a.dest)
    store = Store(a.dest)
    got = store.answers()
    for r in store.page["rows"]:
        g = got.get(r["id"])
        print(f"{r['id']}: " + (f"{g['answer'] or 'no answer'} at {g['at']}" + (f" | {g['note']}" if g["note"] else "")
                                if g else "NOT ANSWERED"))
    print(f"answers: {sum(1 for r in store.page['rows'] if got.get(r['id'], {}).get('answer'))} of {len(store.page['rows'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
