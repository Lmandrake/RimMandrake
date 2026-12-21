#!/usr/bin/env python3
"""selftest_modset_swap_books_per_game.py -- every swap's marker outlives the clone that wrote it, one book per game.

Danger 1, found 2026-11-24 (RIMMANDRAKE_STAGE_SLACK_WALK_SMALL_LIST_ARCHSMALL_NO_FULL_LIST): a marker written on one game
(ArchBig) refused a swap on ArchSmall twelve days later, because both games shared one book. So each game has its own.

Danger 2, found 2026-12-21 (RIMMANDRAKE_AFTER_HIS_BROWN_SQUARE_LOOK_ON_ARCHBIG_STOP): a detached run swapped ArchBig to
tier explosiveknockback_visit from its own clone without --by; the marker and before-copy went into that clone's
gitignored deployed/config and were deleted with the clone, so --restore from any other clone refused and the list
before the swap was lost. So a swap without --by keeps its book in agent storage (RM_DATA_ROOT), never in a clone.

What must hold: modset_builder.swap_book() is under $RM_DATA_ROOT/modset_swaps and not under the clone; game b's book is
not game a's; an apply in one clone is undone by --restore run from another clone, after the first clone is deleted.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FAILS = []


def ok(cond, msg):
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        FAILS.append(msg)


def env_for(inst, root):
    env = dict(os.environ, RM_DATA_ROOT=root)
    env.pop("RM_GAME_INSTANCE", None)
    if inst:
        env["RM_GAME_INSTANCE"] = inst
    return env


def book(inst, root, cwd=HERE):
    code = "import modset_builder as M; print(getattr(M, 'swap_book', lambda: M.BACKUPS)())"
    r = subprocess.run([sys.executable, "-c", code], cwd=cwd, env=env_for(inst, root),
                       capture_output=True, text=True, timeout=120)
    return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "ERR " + r.stderr[-300:]


def under(p, top):
    p, top = os.path.normcase(os.path.abspath(p)), os.path.normcase(os.path.abspath(top))
    return p == top or p.startswith(top + os.sep)


def write_list(path, ids):
    root = ET.Element("ModsConfigData")
    ET.SubElement(root, "version").text = "1.6"
    act = ET.SubElement(root, "activeMods")
    for i in ids:
        ET.SubElement(act, "li").text = i
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ET.ElementTree(root).write(path)


def fake_clone(dst):
    """Mirror REPO at dst with links, real folders along src/RimMandrake/Utils, no deployed/ -> dst's Utils folder."""
    path = ["src", "RimMandrake", "Utils"]
    here, there = REPO, dst
    os.makedirs(there)
    for step in path + [None]:
        for f in os.listdir(here):
            if f in (step, "deployed", ".git", "__pycache__"):
                continue
            os.symlink(os.path.join(here, f), os.path.join(there, f))
        if step:
            here, there = os.path.join(here, step), os.path.join(there, step)
            os.makedirs(there)
    return there


# Runs in a child so that each "clone" imports its own copy of modset_builder, as two clones on one machine do, and
# exercises M.main()'s real --apply and --restore book selection rather than passing swap_book() from the test.
CHILD = r"""
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, sys.argv[1])
import modset_builder as M

ordered = [M.CORE, M.ZOOM, "mandrake.tier"]
installed = {pid: {"name": pid} for pid in ordered}
argv = ["modset_builder.py", "--tier", "bridge", "--apply"] if sys.argv[2] == "apply" else ["modset_builder.py", "--restore"]
with patch.multiple(
    M, CONFIG=sys.argv[3], CONFIG_LOCK=sys.argv[4],
    scan=lambda: installed, bridge_ok=lambda *_: True, driver_ok=lambda *_: True,
    game_running=lambda: False, resolve_tier=lambda tier, inst: (ordered, [], []),
    full_mod_count=lambda: 0, game_version=lambda: None, journal=lambda *a, **kw: None,
), patch.object(sys, "argv", argv), patch.dict(
    sys.modules, {"telemetry_emit": SimpleNamespace(emit_change=lambda *a, **kw: None)},
):
    sys.exit(M.main())
"""


with tempfile.TemporaryDirectory() as tmp:
    root = os.path.join(tmp, "storage")
    a, a2, b = book(None, root), book("a", root), book("b", root)
    ok(under(a, os.path.join(root, "modset_swaps")), "game a's book is in agent storage (%s)" % a)
    ok(not under(a, REPO), "game a's book is not inside the clone (%s)" % a)
    ok(os.path.normpath(a2) == os.path.normpath(a), "RM_GAME_INSTANCE=a is game a's book (%s)" % a2)
    ok(under(b, os.path.join(root, "modset_swaps")) and os.path.normpath(b) != os.path.normpath(a),
       "game b has its own book in agent storage (%s)" % b)

    # Two "clones": each mirrors this repo through links (deployed/ left out, so a clone's own swap book starts empty),
    # with real folders down to Utils so modset_builder finds its clone root from its own path. Clone 1 applies and is
    # deleted; while game a's swap is active, game b swaps and restores in its own book; then clone 2 restores game a.
    clones = [fake_clone(os.path.join(tmp, n)) for n in ("clone1", "clone2")]
    cfg = os.path.join(tmp, "Config", "ModsConfig.xml")
    cfg_b = os.path.join(tmp, "Config_b", "ModsConfig.xml")
    lock = os.path.join(tmp, ".modset-config.lock")
    write_list(cfg, ["ludeon.rimworld", "mandrake.before"])
    write_list(cfg_b, ["ludeon.rimworld", "mandrake.before_b"])
    before = open(cfg).read()
    before_b = open(cfg_b).read()
    env = env_for(None, root)
    env_b = env_for("b", root)
    r1 = subprocess.run([sys.executable, "-c", CHILD, clones[0], "apply", cfg, lock], env=env, capture_output=True,
                        text=True, timeout=300)
    ok(r1.returncode == 0 and "mandrake.tier" in open(cfg).read(), "clone 1 swapped the list (rc %d %s)"
       % (r1.returncode, (r1.stdout + r1.stderr).strip()[-300:]))
    shutil.rmtree(os.path.join(tmp, "clone1"))      # the detached run ends; its clone is deleted
    rb1 = subprocess.run([sys.executable, "-c", CHILD, clones[1], "apply", cfg_b, lock], env=env_b,
                         capture_output=True, text=True, timeout=300)
    rb2 = subprocess.run([sys.executable, "-c", CHILD, clones[1], "restore", cfg_b, lock], env=env_b,
                         capture_output=True, text=True, timeout=300)
    ok(rb1.returncode == 0 and rb2.returncode == 0 and open(cfg_b).read() == before_b,
       "game b swaps and restores while game a's swap is active (rc %d/%d: %s)"
       % (rb1.returncode, rb2.returncode, (rb1.stdout + rb1.stderr + rb2.stdout + rb2.stderr).strip()[-300:]))
    r2 = subprocess.run([sys.executable, "-c", CHILD, clones[1], "restore", cfg, lock], env=env, capture_output=True,
                        text=True, timeout=300)
    ok(r2.returncode == 0 and open(cfg).read() == before,
       "clone 2 restores the list from before the swap after clone 1 is gone (rc %d: %s)"
       % (r2.returncode, (r2.stdout + r2.stderr).strip()[-300:]))

print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
sys.exit(1 if FAILS else 0)
