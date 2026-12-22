#!/usr/bin/env python3
"""mod_roadmap.py: the page of every mod and the order we plan to make them in (the user's order, 2026-12-22).

The order and words are hand-edited in mod_roadmap.json. Versions of run mods are read from the newest HanSolo run.
Each mod folder under src/ (one with About/About.xml) that the JSON does not name is shown as "not placed yet".

    mod_roadmap.py            write the page into the public monitors folder (rm-public-monitors uploads that folder)
    mod_roadmap.py --push     also upload it now and read it back; exit 1 when the public copy is not this one
    mod_roadmap.py --out F    write to F only
"""
import argparse, datetime, glob, html, json, os, re, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(os.path.dirname(HERE))
SITE = "/mnt/d/ClaudeWork/rimmandrake/public_monitors/site/roadmap.html"
DEST = "myrandus:myrandus.com/monitors/roadmap.html"
URL = "https://www.myrandus.com/monitors/roadmap.html"
RUNS = os.path.join(os.environ.get("HANSOLO_HOME", os.path.expanduser("~/hansolo")), "runs")
E = html.escape


def version(spec):
    if not spec.startswith("run:"):
        return spec
    run, _, mod = spec[4:].partition("/")
    dirs = sorted(d for d in glob.glob(os.path.join(RUNS, run + "-2*")) if os.path.isdir(d))
    for d in reversed(dirs):
        f = os.path.join(d, "mod", mod or run, "About", "About.xml")
        if os.path.isfile(f):
            m = re.search(r"<modVersion>([^<]+)", open(f, encoding="utf-8-sig", errors="replace").read())
            if m:
                return m.group(1).strip()
    return "version not read"


def folders():
    return {f.split(os.sep)[-3] for f in glob.glob(os.path.join(SRC, "*", "*", "About", "About.xml"))}


def card(m, n=None):
    name, line, state, ver, _ = m
    v = version(ver)
    return "<li>%s<div><b>%s</b>%s%s%s</div></li>" % (
        "<i>%d</i>" % n if n else "", E(name), " <span class=v>%s</span>" % E(v) if v else "",
        "<p>%s</p>" % E(line) if line else "", "<em>%s</em>" % E(state) if state else "")


def build():
    d = json.load(open(os.path.join(HERE, "mod_roadmap.json"), encoding="utf-8"))
    placed, body, nav = set(d["not_scheduled"]["folders"]), [], []
    for s in d["sections"]:
        groups = s.get("groups") or [{"title": "", "mods": s["mods"]}]
        total = sum(len(g["mods"]) for g in groups)
        nav.append("<a class=%s href='#%s'><b>%d</b>%s</a>" % (s["key"], s["key"], total, E(s["title"])))
        body.append("<section id=%s class=%s><h2>%s</h2><p class=sub>%s</p>" % (s["key"], s["key"], E(s["title"]), E(s["sub"])))
        for g in groups:
            if g["title"]:
                body.append("<h3>%s</h3>" % E(g["title"]))
            body.append("<ul>%s</ul>" % "".join(card(m, i if s["key"] == "next" else None) for i, m in enumerate(g["mods"], 1)))
            for m in g["mods"]:
                placed.update(m[4])
        body.append("</section>")
    have = folders()
    lost = sorted(have - placed)
    if lost:
        body.append("<section class=later><h2>Not placed yet</h2><p class=sub>%s</p></section>" % E(", ".join(lost)))
    gone = sorted(placed - have)
    if gone:
        print("in mod_roadmap.json but no mod folder has the name: " + ", ".join(gone), file=sys.stderr)
    t = d["not_scheduled"]
    body.append("<section class=later><h2>%s</h2><p class=sub>%s %s.</p></section>" % (
        E(t["title"]), E(t["sub"]), E(", ".join(f for f in t["folders"] if f in have))))
    stamp = datetime.datetime.now().astimezone().strftime("%a %b %-d, %-I:%M:%S %p Pacific")
    return PAGE % (stamp, "".join(nav), "".join(body)), stamp, lost


PAGE = """<!DOCTYPE html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta name=robots content="noindex,nofollow"><title>RimMandrake: mod roadmap</title><style>
body{background:#171310;color:#efe7d9;font:16px/1.45 Inter,Segoe UI,Helvetica,Arial,sans-serif;margin:0}
main{max-width:1120px;margin:0 auto;padding:28px 20px 60px}h1{font-size:30px;margin:0}
.sub,.stamp{color:#b5a993;margin:2px 0 14px}.stamp{font-size:14px}
nav{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:18px 0 8px}
nav a{background:#211b16;border-top:4px solid var(--c);padding:10px 14px;color:#efe7d9;text-decoration:none;border-radius:4px}
nav b{display:block;font-size:28px;line-height:1.1}
.done{--c:#7bc96f}.now{--c:#ffb347}.next{--c:#5fb3d9}.later{--c:#8f8470}
section{margin-top:34px}h2{font-size:22px;margin:0;border-left:6px solid var(--c);padding-left:12px}
h3{font-size:16px;color:#d9c9ac;margin:20px 0 8px}
ul{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:8px}
li{background:#211b16;border-radius:4px;padding:10px 14px;display:flex;gap:12px}
li i{font-style:normal;color:var(--c);font-weight:700;min-width:22px;text-align:right}
li p{margin:2px 0;color:#cfc3ae;font-size:14.5px}li em{font-style:normal;color:var(--c);font-size:14px}
.v{color:#b5a993;font-size:13.5px}#later ul{grid-template-columns:repeat(auto-fill,minmax(220px,1fr))}#later li{padding:7px 12px}
</style></head><body><main><h1>RimMandrake mod roadmap</h1><p class=stamp>Updated %s. The order changes often.</p>
<nav>%s</nav>%s</main></body></html>"""


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--push", action="store_true")
    a.add_argument("--out", default=SITE)
    o = a.parse_args()
    page, stamp, lost = build()
    with open(o.out + ".tmp", "w", encoding="utf-8") as f:
        f.write(page)
    os.replace(o.out + ".tmp", o.out)
    print("wrote %s; not placed: %s" % (o.out, ", ".join(lost) or "none"))
    if o.push:
        r = subprocess.run(["rsync", "-t", "--chmod=F644", o.out, DEST], capture_output=True, text=True, timeout=300)  # danger: a dead ssh never ends
        if r.returncode:
            print("COULD NOT PUSH: rsync exit %d %s" % (r.returncode, r.stderr.strip()))
            return 1
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        ok = stamp in urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
        print(("published, read back: " if ok else "PUBLIC COPY IS NOT THIS PAGE: ") + URL)
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
