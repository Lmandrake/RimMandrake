#!/usr/bin/env python3
"""selftest_judge_beside_despite_hold.py - a live look passes the game's pipe hold with a reason, as walk_stage.py does.

The Ignition 0.2.0 walk (2026-12-11): the walk card holds the game with `pipe off game:ArchBig` and stages the walk with
`walk_stage.py --despite-hold WHY`, then orders a fresh judge beside the staged game (`judge_beside.py look <Mod>
live_game`). The look was refused "Look could not finish: OFF (game:ArchBig ...)" with no way past, so no judge could read
the walk the card itself staged. `judge_beside.py look|capture --despite-hold WHY` passes that hold:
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
import subprocess
import contextlib
import io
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


def t_prepare_and_capture_under_game_hold():
    import scene_world

    # prepare reads only the judge's reading list. It has no game argument, so the
    # game switches set by t_control must leave it free to prepare a session.
    sha = "0" * 40
    with (
        patch.object(JB, "refuse_if_malformed_stopped"),
        patch.object(JB, "published_commit", return_value=sha),
        patch.object(JB, "prepare") as prepare,
    ):
        rc = JB.main(["prepare", "Pyrelands", "live_game", "--sha", sha, "--model", "opus"])
    case("prepare needs no game under a game hold", rc == 0 and prepare.call_count == 1, rc)

    # capture checks the driver's lock through LiveEvidence.holder.
    reasons = []

    def stop_at_lock(live, game):
        reasons.append((game, live.despite))
        raise JB.Refused("STOP HERE")

    with (
        tempfile.TemporaryDirectory() as store,
        patch.object(JB, "published_commit", return_value=sha),
        patch.object(JB, "scene_contract_at", return_value={"states": {"before": {}}}),
        patch.object(JB, "look_store", return_value=store),
        patch.object(scene_world, "bridge"),
        patch.object(JB.LiveEvidence, "holder", stop_at_lock),
    ):
        rc = JB.main(["capture", "Ignition", "--sha", sha, "--game", "ArchBig", "--scene", "walk",
                      "--state", "before", "--despite-hold", WHY])
    case("capture --despite-hold reaches the driver lock", rc == 2 and reasons == [("a", WHY)], reasons)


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


def t_game_hold_reason_reaches_every_look():
    """The CLI must carry its reason through preparation, routing, validation and model admission.
    Real control reads use the throwaway store; no model or game is started.
    """
    import work_router as WR
    import maturation_dispatch as MD
    import report_cards as RC

    C.switch("game:a", True, "the user's walk")
    sha = "0" * 40
    seen = []

    def route(req):
        why = WR._check_start_stop(req, pin_game="ArchBig")
        seen.append((req, why))
        return {"provider": None, "why": why} if why else {"provider": "Codex", "model": "gpt-6.3-astra"}

    fx = {"binds": True, "router_route": route}
    with tempfile.TemporaryDirectory() as store, patch.object(JB, "look_store", return_value=store):
        for reason, allowed in ((WHY, True), (None, False), ("   ", False)):
            try:
                JB.prepare("/repo", "Pyrelands", "live_game", sha, "opus", Mock(),
                           game="ArchBig", router_fx=fx, despite=reason)
                got = True
            except JB.RouteWait:
                got = False
            case("prepare routes with reason %r" % reason, got == allowed, seen)
        with patch.object(JB, "look_inputs", side_effect=JB.CouldNotLook("PAST ROUTING")):
            try:
                JB.look("/repo", "Pyrelands", "live_game", sha, "opus", Mock(),
                        game="ArchBig", router_fx=fx, despite=WHY)
            except JB.CouldNotLook as exc:
                case("validation routes past the same game hold", str(exc) == "PAST ROUTING", str(exc))

        process = Mock(return_value=subprocess.CompletedProcess([], 0, stdout="{}", stderr=""))
        with (patch.object(RC, "unit_stop_check", return_value=lambda: None),
              patch.object(MD, "stage_spend", return_value=(0, 1000)),
              patch.object(MD, "load_cfg", return_value={}),
              patch.object(MD, "account_gate", return_value=(True, "")),
              patch.object(JB, "_process_spend", return_value=0),
              patch.object(JB, "_write_unit_spend")):
            for reason, allowed in ((WHY, True), (None, False), ("   ", False)):
                process.reset_mock()
                bounded = JB.card_launch_runner("Pyrelands", "live_game", "opus", 1000, process,
                                                game="a", despite=reason)
                try:
                    bounded(["true"])
                    got = True
                except JB.LoopStop:
                    got = False
                case("model admission with reason %r" % reason,
                     got == allowed and process.call_count == int(allowed), process.call_count)
            with patch.object(RC, "unit_stop_check", return_value=lambda: "write_now: stop this run"):
                bounded = JB.card_launch_runner("Pyrelands", "live_game", "opus", 1000, process,
                                                game="a", despite=WHY)
                try:
                    bounded(["true"])
                    stopped = False
                except JB.LoopStop as exc:
                    stopped = "stop this run" in str(exc)
                case("a game hold reason never passes a run stop", stopped)

    # A repair changes the pin under the same hold. The prepared session and
    # the CLI reason must still reach validation on the repaired commit.
    fixed = "1" * 40
    prep = {"session_id": "prepared"}
    refusal = {"clause": "bar", "observed": "the walk marker disappeared",
               "key": {"line_item": "bar", "target_id": "walk-marker", "fault_class": "missing"}}
    first = {"verdict": "REFUSE", "starts_fix": True, "look_id": "initial", "scope": ["bar"],
             "refusals": [refusal], "commit": sha}
    passed = {"verdict": "PASS", "look_id": "validation", "scope": ["bar"], "commit": fixed}
    run_loop = JB.run_judge_loop

    def offline_loop(*args, **kwargs):
        kwargs.update(fixer_clone=store, line_item_files={}, touched_since_fn=None,
                      mod_fixer_fn=Mock(return_value={"commit": fixed, "published_from": store,
                                                      "red_on_judged": True, "green_on_fix": True}))
        return run_loop(*args, **kwargs)

    import scene_world
    with (tempfile.TemporaryDirectory() as store,
          patch.object(C, "blocked_with_order", return_value=None),
          patch.object(JB, "refuse_if_malformed_stopped"),
          patch.object(JB, "published_commit", return_value=sha),
          patch.object(JB, "built_or_refuse"), patch.object(JB, "dry_room_or_refuse"),
          patch.object(JB, "_held_game", return_value=("a", "ArchBig")),
          patch.object(JB, "scene_contract_at", return_value={"bars": ["bar"]}),
          patch.object(JB, "look_store", return_value=store),
          patch.object(scene_world, "bridge"), patch.object(JB.LiveEvidence, "holder", return_value=7),
          patch.object(JB.LiveEvidence, "identity", return_value=("build", "list")),
          patch.object(JB, "card_launch_runner") as launch,
          patch.object(JB, "look_route", return_value={"model": "opus"}) as provider_route,
          patch.multiple(JB, _room_parent=Mock(return_value=store), _commit_json=Mock(return_value={}),
                         _bar_words=Mock(return_value={"bar": "Show the walk marker"}),
                         read_sealed_verdicts=Mock(return_value=[]), valid_seal=Mock(return_value=True),
                         verify_fork_target=Mock(return_value=(True, "")), run_judge_loop=offline_loop),
          patch.object(JB, "prepare", return_value=prep) as prepare,
          patch.object(JB, "look", side_effect=[first, passed]) as look,
          contextlib.redirect_stdout(io.StringIO()) as output):
        rc = JB.main(["look", "Pyrelands", "live_game", "--sha", sha, "--model", "opus", "--provider", "codex",
                      "--game", "ArchBig", "--scene", "walk", "--despite-hold", WHY], root=store)
    case("the live look passes the reason to model admission and routing",
         launch.call_args.kwargs.get("despite") == WHY and provider_route.call_args.kwargs.get("despite") == WHY,
         (launch.call_args, provider_route.call_args))
    attempts = [(call.args[3], call.kwargs.get("prep"), call.kwargs.get("despite")) for call in look.call_args_list]
    case("the prepared look keeps the reason through post-fix validation",
         rc == 0 and prepare.call_count == 1 and prepare.call_args.kwargs.get("despite") == WHY
         and attempts == [(sha, prep, WHY), (fixed, prep, WHY)],
         (prepare.call_args, attempts, output.getvalue()))


def t_ordered(db):
    """RIMMANDRAKE_A_HAND_LAUNCH_WITH_ORDERED_FIX_THAT_RUNS_REMOTE: three ordered runs on 2026-12-15 had their own
    judge_beside.py looks refused by the mod's pipe off: the look's control read never carried the run's order. Now a
    look inside a run whose admitted order covers the mod passes the mod's control off, and the pass is one ordered_fix
    act; an order that covers another mod passes nothing and the refusal says what it covers. Red on the parent: the
    look is refused and control.blocked_with_order is missing."""
    import contextlib
    import io
    C.switch("mod:GimmeSomeSlack", True, "pipe off GimmeSomeSlack", p=db)
    saved = {k: os.environ.pop(k, None) for k in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT")}
    try:
        for unit, mods in (("rm-detached-bench-judge-order-probe-1", ["GimmeSomeSlack"]),
                           ("rm-detached-bench-judge-order-probe-2", ["Ignition"])):
            got = C.admit({"family": "detached", "unit": unit, "item": "SOME_ITEM_TO_FIX", "model": "opus",
                           "ordered_fix": {"why": "his walk fault of 7:25", "by": "conductor", "mods": mods}}, p=db)
            case("control admits the ordered run %s" % unit[-1], got["ok"], got)

        def look(unit):
            os.environ["RM_ROLE_UNIT"] = unit
            err = io.StringIO()
            with patch.object(JB, "refuse_if_malformed_stopped", side_effect=JB.Refused("PAST THE GATE")), \
                    contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                rc = JB.main(["look", "GimmeSomeSlack", "live_game", "--sha", "0" * 40, "--game", "ArchBig",
                              "--scene", "walk", "--despite-hold", WHY])     # the walk's game hold
            return rc, err.getvalue()
        before = len(C._q("SELECT * FROM acts WHERE kind='ordered_fix'", p=db))
        rc, err = look("rm-detached-bench-judge-order-probe-1")
        case("an order that covers the mod passes its pipe off", "PAST THE GATE" in err, "rc=%s %s" % (rc, err))
        acts = C._q("SELECT * FROM acts WHERE kind='ordered_fix'", p=db)
        case("the pass is one ordered_fix act", len(acts) == before + 1, len(acts) - before)
        rc, err = look("rm-detached-bench-judge-order-probe-2")
        case("planted: an order of another mod passes nothing, and says what it covers",
             "PAST THE GATE" not in err and "OFF" in err and "covers Ignition, not GimmeSomeSlack" in err, err)
    finally:
        os.environ.pop("RM_ROLE_UNIT", None)
        os.environ.update({k: v for k, v in saved.items() if v is not None})
        C.switch("mod:GimmeSomeSlack", False, "test: on", p=db)


def main():
    tmp = tempfile.mkdtemp(prefix="st_judge_despite_")
    old = os.environ.get("RM_CONTROL_DB")
    db = os.path.join(tmp, "control.db")
    os.environ["RM_CONTROL_DB"] = db
    try:
        C.init(db)
        CS.seed_fixture_store(db, steps=("mod-pipeline-steering", "role-models", "steering-judges"))
        for t in (lambda: t_control(db), t_cli, t_prepare_and_capture_under_game_hold, t_cli_live_evidence, t_holder,
                  t_game_hold_reason_reaches_every_look, lambda: t_ordered(db)):
            try:
                t()
            except Exception as e:  # noqa: BLE001 - a case that raises is a red case
                case(t.__name__, False, "raised %s: %s" % (type(e).__name__, e))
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
