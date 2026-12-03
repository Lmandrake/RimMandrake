#!/usr/bin/env python3
"""selftest_backfill_git_disk.py — backfill.step_git decides "on disk now" from the worktree (review wave 90).

A history picture whose bytes are not on disk today is copied into the store. The old code asked the newest
texture snapshot instead, so a picture the snapshot listed but that was deleted since was never stored, and was
recorded on_disk_now=True. A PURGED picture is never copied back into the store by the git or donor step (a
2026-12-02 run re-stored 702 the owner had deleted, 64 of them banned). Offline: a throwaway git repo, ledger and store under one temp dir.
"""
from __future__ import annotations

import atexit
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

tempfile.tempdir = os.environ["TMPDIR"] = tempfile.mkdtemp(prefix="st_selftest_backfill_git_disk_")
atexit.register(shutil.rmtree, tempfile.tempdir, True)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
FAILS = []


def check(cond, msg, detail=""):
    print(("PASS " if cond else "FAIL ") + msg + ("" if cond else f"  [{str(detail)[:400]}]"))
    if not cond:
        FAILS.append(msg)


def png(color):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGBA", (8, 8), color).save(b, "PNG")
    return b.getvalue()


def git(repo, *a):
    subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True,
                   env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                            GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null"))


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="bf-git-"))
    os.environ.update(ARTSTORE=str(tmp / "store"), ART_LEDGER_DIR=str(tmp / "ledger"),
                      ART_SRC_ROOT=str(tmp / "repo" / "src"), ART_SEAT="BUILD")
    import artledger as L
    import backfill as BF
    repo = tmp / "repo"
    tex = repo / "src" / "RimMandrake" / "M" / "Textures"
    tex.mkdir(parents=True)
    git(repo, "init", "-q")
    gone, kept = png((200, 10, 10, 255)), png((10, 200, 10, 255))
    (tex / "gone.png").write_bytes(gone)
    (tex / "kept.png").write_bytes(kept)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "add")
    # a dated snapshot that still lists gone.png, then gone.png is deleted from disk and history moves on
    snap = tmp / "ledger" / "snapshots"
    snap.mkdir(parents=True)
    rel = "src/RimMandrake/M/Textures/"
    (snap / "2026-10-04_textures.tsv").write_text(
        "sha256\tbytes\tpath\n" + "".join(f"{L.sha256_bytes(b)}\t{len(b)}\t{rel}{n}\n"
                                          for n, b in (("gone.png", gone), ("kept.png", kept))))
    git(repo, "rm", "-q", f"{rel}gone.png")
    git(repo, "commit", "-q", "-m", "rm")
    old_root = L.REPO_ROOT
    L.REPO_ROOT = repo
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            r = BF.step_git(budget=60)
    finally:
        L.REPO_ROOT = old_root
    sg, sk = L.sha256_bytes(gone), L.sha256_bytes(kept)
    check(L.store_has(sg), "a history picture deleted since the last snapshot is copied into the store", r)
    check(not L.store_has(sk), "a picture still on disk is not duplicated into the store", r)
    ev = {e["sha"]: e for e in L.read_events() if e.get("type") == "variant" and e.get("kind") == "git"}
    check(ev.get(sg, {}).get("on_disk_now") is False and ev.get(sk, {}).get("on_disk_now") is True,
          "on_disk_now describes the worktree", {k[:8]: v.get("on_disk_now") for k, v in ev.items()})
    # `art.py backfill artpipe` with no _artsrc to read is UNMEASURED: it must not exit 0 like a clean import
    import argparse
    import art as A
    old_ap = BF.ARTPIPE
    BF.ARTPIPE = tmp / "no_artpipe_here"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            rc = A.cmd_backfill(argparse.Namespace(step="artpipe", budget=60))
    finally:
        BF.ARTPIPE = old_ap
    check(rc != 0, "an UNMEASURED backfill step exits non-zero", rc)
    # the same class in the donor and canon steps (w94): a source that is not there is UNMEASURED, never a clean 0
    saved = BF.BUNDLES, BF.CENSUS_CSV, BF.CANON
    BF.BUNDLES, BF.CENSUS_CSV, BF.CANON = tmp / "no_bundles", tmp / "no_census.csv", tmp / "no_canon"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            rc_d = A.cmd_backfill(argparse.Namespace(step="donor", budget=60))
            rc_c = A.cmd_backfill(argparse.Namespace(step="canon", budget=60))
            BF.BUNDLES = tmp / "bundles"
            BF.BUNDLES.mkdir()
            r_half = BF.step_donor(budget=60)
            BF.CENSUS_CSV.write_text("source,path,row_id\n")
            rc_ok = A.cmd_backfill(argparse.Namespace(step="donor", budget=60))
    finally:
        BF.BUNDLES, BF.CENSUS_CSV, BF.CANON = saved
    check(rc_d != 0, "backfill donor with neither donor source present exits non-zero", rc_d)
    check(rc_c != 0, "backfill canon with no canon_references dir exits non-zero", rc_c)
    check("census" in r_half.get("error", "").lower() or "no_census" in r_half.get("error", ""),
          "backfill donor names the one source it could not see", r_half)
    check(rc_ok == 0, "control: backfill donor with both sources present (and empty) exits 0", rc_ok)
    # a picture he purged stays out of the store, though git history and a donor bundle still hold its bytes
    dead, donor_dead = png((10, 10, 200, 255)), png((200, 200, 10, 255))
    (tex / "dead.png").write_bytes(dead)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "add dead")
    git(repo, "rm", "-q", f"{rel}dead.png")
    git(repo, "commit", "-q", "-m", "rm dead")
    sd, sdd = L.sha256_bytes(dead), L.sha256_bytes(donor_dead)
    w = L.Writer()
    for s in (sd, sdd):
        w.add({"type": "purge", "id": L.det_id("purge", s), "sha": s, "by": "owner", "said": "fixture"})
    w.flush()
    pkg = tmp / "bundles2" / "pkg"                                  # kept.png is a slot of ours (step_git saw it)
    pkg.mkdir(parents=True)
    (pkg / "kept.png").write_bytes(donor_dead)
    loose = tmp / "loose" / "Textures" / "x.png"
    loose.parent.mkdir(parents=True)
    loose.write_bytes(donor_dead)
    census = tmp / "census.csv"
    census.write_text(f"source,path,row_id\ndonor-loose,{loose},x\n")
    BF._PURGED = None
    saved, L.REPO_ROOT = (BF.BUNDLES, BF.CENSUS_CSV), repo
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            BF.step_git(budget=60)
            git_stored = L.store_has(sd)
            BF.BUNDLES, BF.CENSUS_CSV = tmp / "bundles2", tmp / "no_census.csv"
            r_b = BF.step_donor(budget=60)
            bundle_stored = L.store_has(sdd)
            BF.BUNDLES, BF.CENSUS_CSV = tmp / "no_bundles", census
            BF.step_donor(budget=60)
            loose_stored = L.store_has(sdd)
    finally:
        L.REPO_ROOT = old_root
        BF.BUNDLES, BF.CENSUS_CSV = saved
    check(not git_stored, "backfill git does not copy a purged history picture back into the store")
    check(not bundle_stored, "backfill donor does not store a purged bundle picture", r_b)
    check(not loose_stored, "backfill donor does not store a purged loose picture")
    # A later owner reversal makes a previously skipped history blob eligible again.
    w = L.Writer()
    w.add({"type": "unpurge", "id": L.det_id("unpurge", sd), "sha": sd, "by": "owner",
           "said": "restore this picture", "follows": L.det_id("purge", sd)})
    w.flush()
    BF._PURGED = None
    L.REPO_ROOT = repo
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            BF.step_git(budget=60)
    finally:
        L.REPO_ROOT = old_root
    check(L.store_has(sd), "git backfill imports a previously skipped history picture after owner unpurge")
    check(any(e.get("kind") == "git" and e.get("sha") == sd for e in L.read_events()),
          "git backfill records the history variant after owner unpurge")
    # the game-copy import (gametex.py ingest) is the third writer of donor bytes: same rule for its three paths
    import gametex as G
    game_index = {
        "files": {"things/d": [[0, 0, "single", "/inactive/d.png"]]},
        "mods": [{"name": "Inactive", "dir": "/inactive", "packageId": "inactive", "root": "mods",
                  "load_index": -1}],
        "bundle_files": {"things/d": [["active", "single", "/active/d.png", "container"]]},
        "stats": {}, "load_order": "active", "roots": {},
    }
    resolved = G.resolve_res("things/d", game_index)
    check([c["packageId"] for c in resolved["copies"]] == ["inactive"] and
          [b["path"] for b in resolved["bundle"]] == ["/active/d.png"],
          "inactive loose copies leave the indexed bundle visible", resolved)
    game = tmp / "game"
    game.mkdir()
    keys = ("copy", "variant", "bundle")
    controls = ("live_copy", "live_variant", "live_bundle")
    bytes_of = {k: png((i * 30, 90, 90, 255)) for i, k in enumerate(keys + controls, 1)}
    files = {k: game / f"{k}.png" for k in bytes_of}
    for k, data in bytes_of.items():
        files[k].write_bytes(data)
    shas = {k: L.sha256_bytes(bytes_of[k]) for k in bytes_of}
    w = L.Writer()
    for s in (shas[k] for k in keys):
        w.add({"type": "purge", "id": L.det_id("purge", s), "sha": s, "by": "owner", "said": "fixture"})
    w.flush()
    BF._PURGED = None
    saved = G.deftex, G.resolve_res
    G.deftex = lambda *a, **k: {"capture": "cap", "defs": {"D": {"tex": ["things/d"]}}}
    G.resolve_res = lambda tp: {
        "copies": [{"packageId": "donor.pkg", "mod": "Donor", "root": "r", "winner": True,
                    "faces": {"single": str(files["copy"]), "south": str(files["live_copy"])},
                    "variants": [str(files[k]) for k in ("variant", "copy", "live_variant")]}],
        "bundle": [{"path": str(files[k]), "facing": "single", "source": "b", "how": "exact"}
                   for k in ("bundle", "live_bundle")],
        "searched": [],
    }
    try:
        G.ingest(["D"])
    finally:
        G.deftex, G.resolve_res = saved
    for k in keys:
        check(not L.store_has(shas[k]), f"gametex ingest does not store a purged {k} picture")
    for k in controls:
        check(L.store_has(shas[k]), f"gametex ingest stores an unpurged {k} control")
    print("ALL PASS" if not FAILS else f"{len(FAILS)} FAIL")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
