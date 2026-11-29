#!/usr/bin/env python3
"""Selftest: deploy_custom_mods.py on a slim clone (no media on disk) brings the media back before it plans.

Why (RIMMANDRAKE_LOAD_FLOWWORKS_WALK_SAVE_ON_ARCHBIG_HE_WAITS, 2026-11-29): a detached helper's slim clone ran
`maturation.py game-repair FlowWorks`; the plan read 3530 deployed textures as files "the repo does not ship" and the
repair it offered was `--apply --prune`, which would have deleted them from the game. A slim clone is a fault of form,
so the deploy tool repairs it itself (scratch_clone.shape full) and says so.

    python3 src/RimMandrake/Utils/selftest_deploy_slim_clone.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import deploy_custom_mods as D                                  # noqa: E402
import scratch_clone as S                                       # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  -- " + detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def git(repo, *a):
    subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", *a],
                   check=True, capture_output=True, text=True)


def make_repo(root):
    os.makedirs(os.path.join(root, "Mod", "Textures"))
    for rel, text in (("Mod/About.xml", "<x/>"), ("Mod/Textures/a.png", "PNG")):
        with open(os.path.join(root, rel), "w") as fh:
            fh.write(text)
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "seed")


with tempfile.TemporaryDirectory() as tmp:
    slim = os.path.join(tmp, "slim")
    make_repo(slim)
    S.shape(slim, slim=True)
    png = os.path.join(slim, "Mod", "Textures", "a.png")
    check("planted: the slim clone holds no png on disk", not os.path.exists(png))
    widen = getattr(D, "widen_slim_clone", None)
    check("deploy_custom_mods has widen_slim_clone", widen is not None)
    if widen:
        note = widen(slim)
        check("a slim clone is made full and the png is back", os.path.exists(png) and not S.is_slim(slim), str(note))
        check("the repair says what it did", bool(note) and "slim" in note, str(note))
        full = os.path.join(tmp, "full")
        make_repo(full)
        check("a full clone is left alone (no note)", widen(full) is None)

# main() calls the repair before anything else, so no plan or --apply ever reads a slim tree.
called = []


class Sentinel(Exception):
    pass


def spy(root):
    called.append(root)
    raise Sentinel()


if hasattr(D, "widen_slim_clone"):
    real, argv = D.widen_slim_clone, sys.argv
    D.widen_slim_clone, sys.argv = spy, ["deploy_custom_mods.py", "--gate"]
    try:
        D.main()
    except Sentinel:
        pass
    except SystemExit:
        pass
    finally:
        D.widen_slim_clone, sys.argv = real, argv
check("main() runs the slim repair on the repo root first", called == [D.ROOT], str(called))

print("selftest_deploy_slim_clone: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
sys.exit(1 if FAILS else 0)
