#!/usr/bin/env python3
"""selftest_judge_beside_despite_hold.py - a live look passes the game's pipe hold with a reason, as walk_stage.py does.

The Ignition 0.2.0 walk (2026-12-11): the walk card holds the game with `pipe off game:ArchBig` and stages the walk with
`walk_stage.py --despite-hold WHY`, then orders a fresh judge beside the staged game (`judge_beside.py look <Mod>
live_game`). The look was refused "Look could not finish: OFF (game:ArchBig ...)" with no way past, so no judge could read
the walk the card itself staged. `judge_beside.py look|prepare|capture --despite-hold WHY` passes that hold:
  CONTROL  control.blocked passes a control-layer `game:<g>` switch for a spec that names the game and carries
           despite_hold; never a hold of his (owner layer), never a mod, stage or `all` off, never another game's hold.
  CLI      the look's --despite-hold reaches the control read as the spec's despite_hold.
  HOLDER   LiveEvidence.holder with a reason reads the driver lock past the pipe hold; his OWNER hold still refuses, and
           without a reason the pipe hold refuses as before.
No game, no bridge: a throwaway control store and stubbed lock reads. Exit 0 all PASS, 1 a FAIL.
"""
import os
import shutil
import sys
import tempfile
from unittest.mock import Mock, patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
for d in (HERE, UTILS):
    if d not in sys.path:
        sys.path.insert(0, d)
# The specs name ArchBig and ArchSmall, Archmagi's games: their letters (game:a, game:b) are this machine's only on
# Archmagi (game_names.machine), so on SteveDesktop the hold on game:a never met the spec and three cases read red.
os.environ["RM_HOST"] = "archmagi"

import control as C  # noqa: E402
import control_settings as CS  # noqa: E402
import judge_beside as JB  # noqa: E402

RESULTS = []
WHY = "the user's walk: a fresh judge beside the staged walk"


def case(name, ok, detail=""):
    RESULTS.append((name, ok))
    print("%-4s %-62s %s" % ("PASS" if ok else "FAIL", name, "" if ok else detail))


def t_control(db):
    C.switch("game:a", True, "the user's walk", p=db)
    spec = {"family": "card_look", "mod": "Pyrelands", "game": "ArchBig", "stage": None}   # a mod on the advancing list (one_mod_rule)
    case("the game hold refuses a look with no reason", C.blocked(spec, p=db) is not None, C.blocked(spec, p=db))
    got = C.blocked(dict(spec, despite_hold=WHY), p=db)
    case("a reason passes the game's pipe hold", got is None, got)
    got = C.blocked(dict(spec, despite_hold="   "), p=db)
    case("a blank reason passes nothing", got is not None, got)
    C.switch("game:b", True, "another hold", p=db)
    got = C.blocked(dict(spec, game="ArchSmall", despite_hold=WHY), p=db)
    case("a reason on ArchSmall passes ArchSmall's own hold", got is None, got)
    C.switch("game:a", True, "his own hold", layer="owner", owner_said="hold ArchBig for me", p=db)
    got = C.blocked(dict(spec, despite_hold=WHY), p=db)
    case("his owner-layer hold on the game still refuses", got is not None, got)
    C.switch("game:a", False, "test: off", layer="owner", owner_said="free it", p=db)
    C.switch("mod:Pyrelands", True, "mod off", p=db)
    got = C.blocked(dict(spec, despite_hold=WHY), p=db)
    case("a reason never passes a mod off", got is not None, got)
    C.switch("mod:Pyrelands", False, "test: on", p=db)
    C.switch("stage:in_game", True, "stage off", p=db)
    got = C.blocked(dict(spec, stage="in_game", despite_hold=WHY), p=db)
    case("a reason never passes a stage off", got is not None and "stage:in_game" in got, got)
    C.switch("stage:in_game", False, "test: on", p=db)
    C.switch("all", True, "all off", p=db)
    got = C.blocked(dict(spec, despite_hold=WHY), p=db)
    case("a reason never passes `all` off", got is not None, got)
    C.switch("all", False, "test: on", p=db)


def t_cli():
    seen = []

    def blocked(spec, p=None, now=None):
        seen.append(dict(spec))
        return "STOP HERE"
    with patch.object(C, "blocked", blocked):
        try:
            rc = JB.main(["look", "Ignition", "live_game", "--sha", "0" * 40, "--game", "ArchBig", "--scene", "walk",
                          "--despite-hold", WHY])
        except SystemExit as e:          # the base: argparse does not know the flag
            rc = "argparse exit %s" % e.code
    case("look --despite-hold reaches the control read", rc == 2 and seen and seen[0].get("despite_hold") == WHY,
         "rc=%s seen=%s" % (rc, seen))
    seen.clear()
    with patch.object(C, "blocked", blocked):
        JB.main(["look", "Ignition", "live_game", "--sha", "0" * 40, "--game", "ArchBig", "--scene", "walk"])
    case("a look with no flag carries no reason", seen and not seen[0].get("despite_hold"), seen)


def t_cli_live_evidence():
    import scene_world

    sha = "0" * 40
    bridge = Mock()
    with (
        tempfile.TemporaryDirectory() as store,
        patch.object(C, "blocked", return_value=None),
        patch.object(JB, "published_commit", return_value=sha),
        patch.object(JB, "built_or_refuse"),
        patch.object(JB, "dry_room_or_refuse"),
        patch.object(JB, "_held_game", return_value=("a", "ArchBig")),
        patch.object(JB, "scene_contract_at", return_value={}),
        patch.object(JB, "look_store", return_value=store),
        patch.object(scene_world, "bridge", return_value=bridge),
        patch.object(JB, "card_launch_runner"),
        patch.object(JB.LiveEvidence, "holder", return_value=7),
        patch.object(JB, "LiveEvidence", wraps=JB.LiveEvidence) as evidence,
        patch.object(JB, "run_card_remediation", return_value={"verdict": "PASS"}),
    ):
        rc = JB.main(["look", "Ignition", "live_game", "--sha", sha, "--game", "ArchBig", "--scene", "walk",
                      "--despite-hold", WHY])
    got = evidence.call_args.kwargs.get("despite") if evidence.call_count == 1 else None
    case("look --despite-hold reaches the live evidence", rc == 0 and got == WHY, "rc=%s despite=%r" % (rc, got))


def t_holder():
    import game_lock as GL

    def query(g, pipe=True, path=None):
        r = {"game": g, "mine": True, "generation": 7, "line": "held by this process tree"}
        if pipe:
            r["pipe_hold"] = "the user's walk"
        return r

    def query_owner(g, pipe=True, path=None):
        return dict(query(g, pipe, path), owner_hold="his OWNER lock")
    with patch.object(GL, "query", query):
        live = JB.LiveEvidence("/repo", "Ignition", "a", {}, "/tmp", None, "abc")
        try:
            live.holder("a")
            refused = None
        except JB.Refused as e:
            refused = str(e)
        case("without a reason the pipe hold refuses the look's lock read", refused is not None, refused)
        try:
            live = JB.LiveEvidence("/repo", "Ignition", "a", {}, "/tmp", None, "abc", despite=WHY)
            got = live.holder("a")
        except (TypeError, JB.Refused) as e:
            got = "%s: %s" % (type(e).__name__, e)
        case("with a reason the look reads its lock past the pipe hold", got == 7, got)
    with patch.object(GL, "query", query_owner):
        try:
            live = JB.LiveEvidence("/repo", "Ignition", "a", {}, "/tmp", None, "abc", despite=WHY)
            live.holder("a")
            refused = None
        except (TypeError, JB.Refused) as e:
            refused = str(e)
        case("his OWNER hold still refuses a look with a reason", refused is not None, refused)


def main():
    tmp = tempfile.mkdtemp(prefix="st_judge_despite_")
    old = os.environ.get("RM_CONTROL_DB")
    db = os.path.join(tmp, "control.db")
    os.environ["RM_CONTROL_DB"] = db
    try:
        C.init(db)
        CS.seed_fixture_store(db, steps=("mod-pipeline-steering", "role-models"))
        for t in (lambda: t_control(db), t_cli, t_cli_live_evidence, t_holder):
            try:
                t()
            except Exception as e:  # noqa: BLE001 - a case that raises is a red case
                case(getattr(t, "__name__", "case"), False, "raised %s: %s" % (type(e).__name__, e))
    finally:
        if old is None:
            os.environ.pop("RM_CONTROL_DB", None)
        else:
            os.environ["RM_CONTROL_DB"] = old
        shutil.rmtree(tmp, True)
    bad = [n for n, ok in RESULTS if not ok]
    print("selftest_judge_beside_despite_hold: %s (%d of %d)" % ("FAIL" if bad else "PASS", len(RESULTS) - len(bad), len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
