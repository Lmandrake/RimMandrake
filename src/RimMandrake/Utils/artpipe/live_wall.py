#!/usr/bin/env python3
"""live_wall.py: one page of the pictures that the art pipeline finished, newest first, written again every 20 s.

    python3 live_wall.py --hours 26 --out <page.html>      runs until --hours have passed

It reads the art daemon's state directory (state_dir.py) and changes nothing there. The page loads itself again. It shows drawings
BEFORE the second judge has read them, and says so. Danger of --hours: a forgotten writer that runs for ever.
"""
import argparse, html, os, time
from pathlib import Path
from urllib.parse import quote

import state_dir


def job_id(manifest: Path) -> str:
    return manifest.name[: -len(".manifest.json")]


def url(p: Path) -> str:
    s = str(p)
    if s.startswith("/mnt/") and s[6:7] == "/":
        s = "/%s:%s" % (s[5].upper(), s[6:])
    return "file://" + quote(s, safe="/:")


def page(state: Path, since: float, shown: int = 400) -> str:
    done = []
    for m in (state / "done").glob("*.manifest.json"):
        try:
            t = m.stat().st_mtime
        except OSError:
            continue
        if t >= since:
            done.append((t, m))
    done.sort(reverse=True)
    active = sorted(p.stem for p in (state / "active").glob("*.json"))
    waiting = sum(1 for _ in (state / "pending").glob("*.json"))
    cells = []
    for t, m in done[:shown]:
        i = job_id(m)
        png = state / "_artsrc" / i / (i + ".png")
        if not png.exists():
            continue
        cells.append('<a href="%s"><img loading="lazy" src="%s"><b>%s</b><i>%s</i></a>' % (
            url(png), url(png), html.escape(i.replace("hsw_", "").replace("_", " ")),
            time.strftime("%-I:%M %p", time.localtime(t))))
    hour = sum(t > time.time() - 3600 for t, _ in done)
    return """<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="20"><title>Art, live</title>
<style>body{background:#2b2622;color:#eee;font:15px sans-serif;margin:16px}h1{font-size:24px;margin:0 0 6px}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px;margin-top:14px}
a{background:#8b7d6b;color:#fff;text-decoration:none;padding:6px;border-radius:6px}img{width:100%%;height:158px;object-fit:contain}
b{display:block;font-size:12px}i{font-size:11px;opacity:.8}</style>
<h1>%d drawing now, %d waiting, %d finished (%d in the last hour)</h1>
<div>Read at %s. Straight from the artist: the second judge has not read these yet.</div>
<div>Now: %s</div><main>%s</main>""" % (len(active), waiting, len(done), hour, time.strftime("%-I:%M:%S %p"),
        html.escape(", ".join(a.replace("hsw_", "").replace("_", " ") for a in active)) or "none", "".join(cells))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hours", type=float, default=26)
    ap.add_argument("--back", type=float, default=1, help="also show the pictures of this many hours before the start")
    ap.add_argument("--out", required=True)
    ap.add_argument("--state")
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    start = time.time()
    state = Path(a.state) if a.state else state_dir.require()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    while time.time() - start < a.hours * 3600:
        tmp = out.with_suffix(".tmp")
        tmp.write_text(page(state, start - a.back * 3600), encoding="utf-8")
        os.replace(tmp, out)
        if a.once:
            break
        time.sleep(20)


if __name__ == "__main__":
    main()
