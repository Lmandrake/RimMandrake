#!/usr/bin/env python3
"""selftest_clone_park_slim: warm spares park slim and clone_damage skips sparse-omitted files
(LIVE_RESTORE_RM_POOL_ROOM, 2026-12-07).

Previously:
  1. clone_integrity.clone_damage ran `git ls-files -s -z` without checking skip-worktree, so every
     sparse-omitted media file in a slim clone read 'unreadable' (23,123 false hits), rejecting every
     slim clone from parking.
  2. clone_park.park never slimmed a returned full clone before renaming it to warm-*, leaving 6.17 GB
     full spares on SteveDesktop's 79 GB NVMe that both ate disk and inflated largest_clone_gb.

Real temp git repos only; nothing outside a temp dir is touched."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
sys.path.insert(0, HERE)
sys.path.insert(0, UTILS)

import clone_integrity as CI  # noqa: E402
import clone_park as CP  # noqa: E402
import scratch_clone as SC  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (": " + str(detail)[:400] if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def _git(cwd, *args):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError("git %s in %s failed: %s" % (" ".join(args), cwd, r.stderr.strip()))
    return r.stdout


def _make_origin(base):
    origin = os.path.join(base, "origin.git")
    seed = os.path.join(base, "seed")
    _git(base, "init", "--bare", "-b", "main", origin)
    _git(base, "init", "-b", "main", seed)
    _git(seed, "config", "user.name", "test")
    _git(seed, "config", "user.email", "test@example.com")
    os.makedirs(os.path.join(seed, "art"), exist_ok=True)
    os.makedirs(os.path.join(seed, "audio"), exist_ok=True)
    os.makedirs(os.path.join(seed, "sub"), exist_ok=True)
    with open(os.path.join(seed, "code.py"), "w", encoding="utf-8") as f:
        f.write("print('hello world')\n")
    with open(os.path.join(seed, "empty.txt"), "w", encoding="utf-8") as f:
        f.write("")
    with open(os.path.join(seed, "sub", "note.md"), "w", encoding="utf-8") as f:
        f.write("sub note\n")
    with open(os.path.join(seed, "art", "sprite.png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + b"X" * 1024)
    with open(os.path.join(seed, "audio", "hit.wav"), "wb") as f:
        f.write(b"RIFF" + b"Y" * 1024)
    _git(seed, "add", "-A")
    _git(seed, "commit", "-q", "-m", "initial")
    _git(seed, "remote", "add", "origin", origin)
    _git(seed, "push", "-q", "origin", "main")
    return origin


def _make_clone(origin, dest, mode="full"):
    _git(os.path.dirname(dest), "clone", "-q", origin, dest)
    if mode == "slim":
        SC.shape(dest, slim=True)
    elif mode == "cone":
        _git(dest, "sparse-checkout", "set", "--cone", "sub")
    return dest


def t_clone_damage_skips_sparse_omitted_files(origin, base):
    c = _make_clone(origin, os.path.join(base, "slim_damage"), mode="slim")
    check("slim clone omits media files on disk",
          SC.is_slim(c) and not os.path.exists(os.path.join(c, "art", "sprite.png"))
          and os.path.exists(os.path.join(c, "code.py")))
    dmg = CI.clone_damage(c)
    check("clone_damage returns empty on a clean slim clone (skips skip-worktree files)", dmg == [], dmg)

    code = os.path.join(c, "code.py")
    with open(code, "wb") as f:
        f.write(b"\0" * 64)
    dmg_nul = CI.clone_damage(c)
    check("clone_damage still catches a NUL-filled present file in a slim clone",
          dmg_nul == [("code.py", "nul")], dmg_nul)

    with open(code, "wb") as f:
        f.write(b"")
    dmg_empty = CI.clone_damage(c)
    check("clone_damage still catches an emptied present file in a slim clone",
          dmg_empty == [("code.py", "empty")], dmg_empty)

    os.remove(code)
    dmg_missing = CI.clone_damage(c)
    check("clone_damage still catches a missing non-sparse file in a slim clone",
          dmg_missing == [("code.py", "unreadable")], dmg_missing)


def t_park_slims_full_and_preserves_slim(origin, base):
    pool = os.path.join(base, "pool")
    os.makedirs(pool, exist_ok=True)

    full = _make_clone(origin, os.path.join(pool, "ITEM_FULL.det"), mode="full")
    with open(os.path.join(full, "untracked.tmp"), "w", encoding="utf-8") as f:
        f.write("junk")
    warm_from_full = CP.park(full, pool, keep=3, damage=CI.clone_damage)
    check("park of a full clone returns a warm path",
          bool(warm_from_full) and os.path.isdir(warm_from_full) and CP.is_warm(warm_from_full), warm_from_full)
    if warm_from_full:
        check("warm spare parked from a full clone is slim (no media on disk)",
              SC.is_slim(warm_from_full)
              and not os.path.exists(os.path.join(warm_from_full, "art", "sprite.png"))
              and not os.path.exists(os.path.join(warm_from_full, "audio", "hit.wav"))
              and os.path.exists(os.path.join(warm_from_full, "code.py"))
              and not os.path.exists(os.path.join(warm_from_full, "untracked.tmp")),
              {"is_slim": SC.is_slim(warm_from_full),
               "png_exists": os.path.exists(os.path.join(warm_from_full, "art", "sprite.png"))})
        check("warm spare parked from a full clone has clean git status",
              _git(warm_from_full, "status", "--porcelain", "--untracked-files=all").strip() == "")

    slim = _make_clone(origin, os.path.join(pool, "ITEM_SLIM.det"), mode="slim")
    warm_from_slim = CP.park(slim, pool, keep=3, damage=CI.clone_damage)
    check("park of an already-slim clone succeeds and stays slim",
          bool(warm_from_slim) and os.path.isdir(warm_from_slim) and SC.is_slim(warm_from_slim), warm_from_slim)

    cone = _make_clone(origin, os.path.join(pool, "ITEM_CONE.det"), mode="cone")
    warm_from_cone = CP.park(cone, pool, keep=3, damage=CI.clone_damage)
    check("park of a cone-sparse clone converts cleanly to a slim warm spare",
          bool(warm_from_cone) and os.path.isdir(warm_from_cone) and SC.is_slim(warm_from_cone)
          and os.path.exists(os.path.join(warm_from_cone, "code.py"))
          and not os.path.exists(os.path.join(warm_from_cone, "art", "sprite.png")), warm_from_cone)

    # Shelf full (3 warm spares): a 4th clone is not parked.
    fourth = _make_clone(origin, os.path.join(pool, "ITEM_FOURTH.det"), mode="slim")
    check("full warm shelf returns None", CP.park(fourth, pool, keep=3, damage=CI.clone_damage) is None)


def t_park_refuses_damaged_clone(origin, base):
    pool = os.path.join(base, "pool_dmg")
    os.makedirs(pool, exist_ok=True)
    c = _make_clone(origin, os.path.join(pool, "ITEM_DMG.det"), mode="full")
    res = CP.park(c, pool, keep=3, damage=lambda _p: [("code.py", "nul")])
    check("park refuses a damaged clone and keeps shelf empty",
          res is None and CP.warm_clones(pool) == [], (res, CP.warm_clones(pool)))


def t_park_works_without_utils_on_sys_path(origin, base):
    pool = os.path.join(base, "pool_nopath")
    os.makedirs(pool, exist_ok=True)
    c = _make_clone(origin, os.path.join(pool, "ITEM_NOPATH.det"), mode="full")
    utils_real = os.path.realpath(UTILS)
    saved_path, saved_mod = list(sys.path), sys.modules.pop("scratch_clone", None)
    sys.path[:] = [p for p in sys.path if os.path.realpath(p) != utils_real]
    try:
        warm = CP.park(c, pool, keep=1, damage=CI.clone_damage)
    finally:
        if saved_mod is not None:
            sys.modules["scratch_clone"] = saved_mod
        sys.path[:] = saved_path
    check("park imports scratch_clone without Utils on sys.path",
          bool(warm) and SC.is_slim(warm), warm)


def main():
    base = tempfile.mkdtemp(prefix="selftest-clone-park-slim-")
    try:
        origin = _make_origin(base)
        t_clone_damage_skips_sparse_omitted_files(origin, base)
        t_park_slims_full_and_preserves_slim(origin, base)
        t_park_refuses_damaged_clone(origin, base)
        t_park_works_without_utils_on_sys_path(origin, base)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print("selftest_clone_park_slim: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
