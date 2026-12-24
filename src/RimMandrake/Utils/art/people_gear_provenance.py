#!/usr/bin/env python3
"""people_gear_provenance.py — record, and prove, which pictures of the people-and-gear mods are a donor mod's bytes.

The mods below carried thousands of pictures copied from other mods with no donor record, so the texture audit read them
as UNPROVEN, never as owed a redraw, and the art feeder never saw them (RIMMANDRAKE_FEED_ART_QUEUE_WITH_WEAK_PEOPLE_AND_GEAR).
A picture is a donor's only when its bytes are IDENTICAL (sha256) to a file of a workshop mod; everything else stays
unclaimed. StarWarsRaces' OR and SWX trees have their own manifest (species_heads_provenance.py) and are skipped.

    record [--apply]   hash our pictures against every workshop mod (on this machine, or over ssh where the workshop is),
                       write people_gear_provenance.json, and with --apply add one kind=donor event per new sha to the
                       art ledger (idempotent). About 3 minutes; `--mods <id>...` reads only the named donors.
    check              offline: the manifest is well formed, and no row's bytes are claimed for two donors"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

if globals().get("__file__", "<stdin>") == "<stdin>":      # sent to the workshop's machine on stdin (remote_scan)
    HERE = REPO = MANIFEST = None
else:
    HERE = Path(__file__).resolve().parent
    REPO = HERE.parents[3]
    MANIFEST = HERE / "people_gear_provenance.json"
MODS = ("src/RimStarWars", "src/RimUtinni/UtinniPatches", "src/RimMandrake/TheRot")
SKIP = "/StarWarsRaces/Textures/RimMandrakeSW/"
ITEM = "RIMMANDRAKE_FEED_ART_QUEUE_WITH_WEAK_PEOPLE_AND_GEAR"
WORKSHOP = "/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100"


def scan(want: dict, only=None, workshop: str = WORKSHOP) -> dict:
    """want {sha: size} -> {"hits": {sha: [mod id/path]}, "mods": {id: [packageId, name]}, "files": n}. Runs alone."""
    import os
    import re
    from concurrent.futures import ThreadPoolExecutor
    sizes = set(want.values())

    def walk(mod):
        out = []
        for d, _, files in os.walk(os.path.join(workshop, mod)):
            if "/Textures" in d:
                for f in files:
                    p = os.path.join(d, f)
                    if f.lower().endswith(".png") and os.path.getsize(p) in sizes:
                        out.append(p)
        return out

    def digest(p):
        with open(p, "rb") as fh:
            return p, hashlib.sha256(fh.read()).hexdigest()
    hits, mods = {}, {}
    with ThreadPoolExecutor(12) as ex:
        files = [p for r in ex.map(walk, sorted(only or os.listdir(workshop))) for p in r]
        for p, s in ex.map(digest, files):
            if s in want:
                hits.setdefault(s, []).append(p[len(workshop) + 1:])
    for mod in {h.split("/")[0] for v in hits.values() for h in v}:
        with open(os.path.join(workshop, mod, "About", "About.xml"), encoding="utf-8-sig", errors="replace") as fh:
            t = fh.read()
        pick = [re.search(rf"<{k}>\s*(.*?)\s*</{k}>", t, re.S) for k in ("packageId", "name")]
        mods[mod] = [m.group(1) if m else "unknown" for m in pick]
    return {"hits": hits, "mods": mods, "files": len(files)}


def remote_scan(want: dict, only=None) -> dict:
    sys.path.insert(0, str(HERE))
    import species_heads_redraw as D
    # The file goes on stdin with one call line appended (an exec of an encoded blob is an endpoint-security
    # signature: on Monolith a file holding such a line is deleted within seconds, measured 2026-12-24).
    call = f"\nprint(json.dumps(scan(*json.loads({json.dumps(json.dumps([want, only]))}))))\n"
    r = subprocess.run(D.ARCHMAGI + ["python3 -"], input=Path(__file__).read_text(encoding="utf-8") + call,
                       capture_output=True, text=True, timeout=1800)        # hang guard: the scan takes about a minute
    if r.returncode:
        raise SystemExit("UNMEASURED: the workshop scan failed: " + r.stderr.strip()[-400:])
    return json.loads(r.stdout)


def ours() -> dict:
    """{repo-relative path: (sha, size)} of the pictures in scope."""
    out = {}
    for root in MODS:
        for p in sorted((REPO / root).rglob("*.png")):
            rel = p.relative_to(REPO).as_posix()
            if "/Textures/" in rel and SKIP not in rel:
                b = p.read_bytes()
                out[rel] = (hashlib.sha256(b).hexdigest(), len(b))
    return out


def rows_of(files: dict, found: dict) -> list[dict]:
    rows, donor_of = {}, {}         # two donor mods may ship the same file: one of them is named, for every copy of ours
    for rel, (sha, _) in sorted(files.items()):
        locs = found["hits"].get(sha)
        if locs:
            tail = rel.split("/Textures/", 1)[1].lower()
            loc = min(locs, key=lambda h: (not h.lower().endswith("/textures/" + tail), h))
            loc = donor_of.setdefault(sha, loc)
            pkg, name = found["mods"][loc.split("/")[0]]
            rows[rel] = dict(ours=rel, sha=sha, donor_loc=loc, donor_pkg=pkg.lower(), donor_mod=name)
    return [rows[k] for k in sorted(rows)]


def donor_events(rows: list[dict]) -> list[dict]:
    import artledger as L
    evs, seen = [], set()
    for r in rows:
        if r["sha"] in seen:
            continue
        seen.add(r["sha"])
        pt = L.parse_texfile(r["ours"].split("/Textures/", 1)[1])
        evs.append({"type": "variant", "id": L.det_id("variant", "donor", r["sha"], "loose:" + r["donor_loc"]),
                    "sha": r["sha"], "kind": "donor", "how": "loose", "loc": "loose:" + r["donor_loc"],
                    "donor_pkg": r["donor_pkg"], "donor_mod": r["donor_mod"], "date": "", "res": pt["res"],
                    "facing": pt["facing"], "mask": pt["mask"],
                    "bound_by": f"sha256-identical to {r['donor_mod']} copy; ours at {r['ours']}", "item": ITEM})
    return evs


def check(rows: list[dict]) -> list[str]:
    bad, by_sha = [], {}
    for r in rows:
        if len(r["sha"]) != 64 or not r["donor_loc"] or not r["donor_pkg"]:
            bad.append(f"{r['ours']}: incomplete row")
        by_sha.setdefault(r["sha"], set()).add(r["donor_pkg"])
    return bad + [f"{s[:12]}: claimed for {sorted(v)}" for s, v in by_sha.items() if len(v) > 1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("record"); p.add_argument("--apply", action="store_true")
    p.add_argument("--mods", nargs="+", help="read only these workshop ids (default: every mod, about 3 minutes)")
    sub.add_parser("check")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        rows = json.loads(MANIFEST.read_text())["rows"]
        bad = check(rows)
        print("\n".join(bad[:20] + [f"{'FAIL' if bad else 'PASS'}: {len(rows)} donor-identical pictures"]))
        return 1 if bad else 0
    files = ours()
    want = {sha: size for sha, size in files.values()}
    found = scan(want, a.mods) if Path(WORKSHOP).is_dir() else remote_scan(want, a.mods)
    rows = rows_of(files, found)
    MANIFEST.write_text('{"rows": [\n' + ",\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n]}\n")
    print(f"{len(rows)} of {len(files)} pictures are a donor's bytes ({found['files']} workshop files compared)")
    if a.apply:
        sys.path[:0] = [str(HERE), str(HERE.parent)]
        import artledger as L
        w = L.Writer()
        n = sum(w.add(e) for e in donor_events(rows))
        w.flush()
        print(f"art ledger: {n} new donor event(s)")
    return 0


if __name__ == "__main__" and HERE is not None:     # HERE is None when sent on stdin
    sys.exit(main())
