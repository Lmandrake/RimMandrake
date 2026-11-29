#!/usr/bin/env python3
"""selftest_dispatch_game_item_prose.py -- the promises of design/specs/2026-11-29-dispatch-game-item-prose/boundary.md,
by name.

Item RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_SHARE (found and fixed there). Measured 2026-11-29: the Dispatch step filed the in-game
visit item and the share item of Pyrelands visit 1 with --needs game-up and no items/<ID>.md, and the claim preflight
refused each run's first claim on E12 (no confirmed `## refs` line). Fixtures only: a temp items folder and a stand-in
git status; no ledger, no game.

    python3 src/RimMandrake/rimflow/selftest_dispatch_game_item_prose.py      exit 0: every check passes
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils", "testq"))
sys.dont_write_bytecode = True
ROOT = tempfile.mkdtemp(prefix="game_item_prose_")
os.environ.update(RM_CONTROL_DB=os.path.join(ROOT, "control.db"), RM_MATURATION_DISPATCH_DIR=os.path.join(ROOT, "state"),
                  RM_RUN_VOIDS_FILE=os.path.join(ROOT, "voids.json"))
import maturation_dispatch as MD     # noqa: E402
import ticket_preflight as TP         # noqa: E402

FAILS = []
SHARE = "RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_SHARE"
TITLE = "Pyrelands Stage 6: in-game visit 1, a share run on ArchBig for 17 undecided checks beside its driver"


def check(ok, what):
    print("%s  %s" % ("ok  " if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def t_prose_passes_e12():
    text = MD.game_item_prose(SHARE, TITLE, "delegated: maturation_dispatch.py; a free game")
    decls, bad, _t, _m = TP.parse(text)
    check(not bad, "prose-passes-e12: no bad refs line: %r" % bad)
    check([d for d in decls if d[3] == "declared" and d[0] == "none" and d[1]],
          "prose-passes-e12: one confirmed `none: <why>` line: %r" % decls)
    for sec in ("## spec", "## verify", "## criteria"):
        check(("\n%s\n" % sec) in text, "prose-passes-e12: carries %s" % sec)
    check(text.startswith("# %s\n" % SHARE) and TITLE in text, "prose-passes-e12: names the item and its title")


def t_written_for_game_up_only():
    items = os.path.join(ROOT, "items")
    os.makedirs(items)
    p = MD.write_game_item_prose(SHARE, TITLE, "why", "game-up", items_dir=items)
    path = os.path.join(items, SHARE + ".md")
    check(p == path and os.path.isfile(path), "written-for-game-up-only: game-up writes items/<ID>.md (%r)" % p)
    check(MD.write_game_item_prose("RIMMANDRAKE_BUILD_X_Y_Z", TITLE, "why", "offline", items_dir=items) is None
          and not os.path.exists(os.path.join(items, "RIMMANDRAKE_BUILD_X_Y_Z.md")),
          "written-for-game-up-only: another needs writes nothing")
    with open(path, "w") as f:
        f.write("# hand prose\n")
    check(MD.write_game_item_prose(SHARE, TITLE, "why", "game-up", items_dir=items) is None
          and open(path).read() == "# hand prose\n", "written-for-game-up-only: an existing file is never overwritten")


def t_published_with_the_shard():
    import ingest
    saved = ingest.shard_path
    shard = os.path.join(ROOT, "RUNNER.jsonl")
    with open(shard, "w") as f:
        f.write(json.dumps({"seat": "RUNNER", "event": "spawn", "name": SHARE}) + "\n")
        f.write(json.dumps({"seat": "RUNNER", "event": "spawn", "name": "HARNESS_REPAIR_CAUSE_AB12"}) + "\n")
    st = ("?? infrastructure/state/items/%s.md\n?? infrastructure/state/items/HARNESS_REPAIR_CAUSE_AB12.md\n"
          "?? infrastructure/state/items/RIMMANDRAKE_DRIVE_OTHER_IN_GAME_VISIT_TWO_SHARE.md\n"
          " M infrastructure/state/items/OTHER_ITEM.md\n" % SHARE)

    class G:
        returncode, stdout = 0, st
    try:
        ingest.shard_path = lambda: shard
        got = ingest.repair_prose_paths(lambda *a: G)
    finally:
        ingest.shard_path = saved
    check("infrastructure/state/items/%s.md" % SHARE in got,
          "published-with-the-shard: the spawned share item's prose is staged: %r" % got)
    check("infrastructure/state/items/HARNESS_REPAIR_CAUSE_AB12.md" in got,
          "published-with-the-shard: a spawned repair's template is still staged: %r" % got)
    check(not any("OTHER" in g for g in got), "published-with-the-shard: prose of an item not spawned is not staged: %r" % got)


def main():
    for t in (t_prose_passes_e12, t_written_for_game_up_only, t_published_with_the_shard):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a raise (a missing function on the parent) is that promise's FAIL
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("%d FAIL" % len(FAILS) if FAILS else "all pass")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
