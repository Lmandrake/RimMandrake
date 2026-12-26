#!/usr/bin/env python3
"""Selftest of the scene library's skeleton against a fake game (scene_fake.py). No game, no bridge.

The first 22 checks are the acceptance test of RIMMANDRAKE_BUILD_SCENE_LIBRARY_TEN_NAMES_FIVE_LAYERS_TODAY; the rest are the
other promises of the pages. Pages: scene_contracts/, design/specs/2026-11-23-scene-library/boundary.md (each promise
a-b-c has the test t_a_b_c here). The plants that each must turn red: scene_library_mutants.py."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene                                        # noqa: E402
import scene_fake as F                              # noqa: E402
import scene_hands                                  # noqa: E402
import scene_world                                  # noqa: E402
c = scene.cond


def must(ok, what):
    if not ok:
        raise AssertionError(what)


def refused(name, fn, *a, **kw):
    try:
        got = fn(*a, **kw)
    except scene.Refused as e:
        must(e.name == name, "refused %s, want %s: %s" % (e.name, name, e))
        must(len(e.repair) > 10, "%s carries no repair" % name)
        return e
    raise AssertionError("%s was not refused: %r" % (name, got))


def faulted(name, fn, *a, **kw):
    try:
        got = fn(*a, **kw)
    except scene.Fault as e:
        must(e.name == name, "fault %s, want %s: %s" % (e.name, name, e))
        return e
    raise AssertionError("no fault %s: %r" % (name, got))


def world(**kw):
    scene.LAUNCH.update(mode="script", commit=None, script=None)
    scene.WORLD = F.FakeWorld(F.FakeGame(**kw))
    scene.WORLD.wanted_rows = {"FlowWorks": ("FlowWorks", "mandrake.rm.flowworks", None, {"rimmandrakeflowworks.dll": ["x"]}),
                               "Absent": ("Absent", "mandrake.rm.absent", None, {"a.dll": ["x"]}),
                               "XmlOnly": ("XmlOnly", "mandrake.rsw.swbestiary", None, {})}
    return scene.WORLD


def opened(W=None, **needs):
    W = W or world()
    return W, scene.open("ArchSmall", needs=needs or None)


def untouched(W):
    """Nothing is left of an open that refused: no lock, no calm, no session record, no load, no game session."""
    st = json.loads(W.game.env.get(scene.GAME_STATE, "{}"))
    must(W.lock is None, "the lock is still held")
    must(not W.game.calm_on, "the calm is still on")
    must(not W.game.loads, "a map was loaded: %s" % W.game.loads)
    must(not W.game.session, "the game's session is still open")
    return st.get("session")


# ------------------------------------------------------------------------------- the 22 checks of the ticket
def test_open_refuses_unknown_game():
    W = world()
    e = refused("UNKNOWN_GAME", scene.open, "ArchHuge")
    must("ArchSmall" in e.repair and "Steve2" in e.repair, "the names are not in the message")
    must(not W.game.log and untouched(W) is None, "something was asked of a game")


def test_open_takes_a_headless_game_by_its_name():
    """A headless game is outside game_names.GAMES, so that no asker for any game gets one; a caller that names it takes it.
    A game on Nomad answers with its container's name; a container's name on another game, or another game's key, is refused."""
    def ask(mach, name, letter, says):
        with patch.dict(os.environ, {"RM_HOST": mach}):
            W = world()
            W.games[letter] = F.FakeGame()
            W.games[letter].running_mods["loaded"]["gameKey"] = says
            s = scene.open(name, needs={"mods": ["FlowWorks"]})
            must(s.game == name and W.lock == letter, "%s was not taken: %r" % (name, s.opened))
            s.close()
    ask("archmagi", "NomadH6", "o", "82b2c094e1a1")
    ask("stevedesktop", "SteveH1", "h", "stevedesktop.h")
    faulted("WRONG_GAME", ask, "archmagi", "NomadH6", "o", "archmagi.b")
    faulted("WRONG_GAME", ask, "archmagi", "ArchSmall", "b", "82b2c094e1a1")


def test_open_refuses_game_held():
    W = world()
    W.lock_code = 75
    e = refused("GAME_HELD", scene.open, "archsmall")
    must("planted" in e.repair, "the holder is not named")
    W.lock_code = 0
    refused("GAME_HELD", scene.open, "Steve1")
    must(not W.game.log and untouched(W) is None, "something was asked of a game")


def test_open_refuses_owner_hold():
    W = world()
    W.lock_code = 3
    refused("OWNER_HOLD", scene.open, "ArchSmall")
    must(not W.game.log and untouched(W) is None, "something was asked of a game")


def test_open_refuses_owner_hold_under_an_inherited_take():
    W = world()
    gl = scene_world._import("game_lock", scene_world.RIMFLOW)
    control = scene_world._import("control", scene_world.RIMFLOW)
    with tempfile.TemporaryDirectory() as d:
        lock = os.path.join(d, "driver.json")
        db = os.path.join(d, "control.db")
        take = json.dumps({"identity": gl.driver_lock.my_identity(), "seat": "BENCH", "generation": 7,
                           "purpose": "window take"})
        with open(lock, "w", encoding="utf-8") as f:
            f.write(take)
        with patch.dict(os.environ, {"RM_CONTROL_DB": db}), patch.object(gl, "lock_path", return_value=lock):
            control.init(db)
            control.switch("game:b", True, "his walk", p=db)
            q = gl.query("b")
            # the stable fields only: a pid, a temp path or a clock in the FAIL line makes ./publish read a red that origin/main
            # shares as "new in this change" (Work Desktop, 2026-12-16)
            must(q["state"] == "HELD" and q["code"] == 3 and q["mine"], "wrong lock setup: state %s, code %s, mine %s" % (
                q.get("state"), q.get("code"), q.get("mine")))
            W.lock_take = scene_world.RealWorld().lock_take
            with patch.object(W, "connect", side_effect=AssertionError("scene connected during OWNER_HOLD")) as connect:
                refused("OWNER_HOLD", scene.open, "ArchSmall")
                connect.assert_not_called()
        with open(lock, encoding="utf-8") as f:
            must(f.read() == take and W.released == 0, "the inherited take was changed")


def test_open_unreadable_hold_store_does_not_inherit_a_take():
    """Codex review 2026-11-24 (blind_hold_check_inherits_lock): under an inherited take, a lock query that could not rule
    out his hold (HELD, exit 2: the hold store was unreadable) was read as "drives under the take" and the scene connected."""
    W = world()
    gl = scene_world._import("game_lock", scene_world.RIMFLOW)
    with tempfile.TemporaryDirectory() as d:
        lock = os.path.join(d, "driver.json")
        take = json.dumps({"identity": gl.driver_lock.my_identity(), "seat": "BENCH", "generation": 7,
                           "purpose": "window take"})
        with open(lock, "w", encoding="utf-8") as f:
            f.write(take)
        blind = {"state": "HELD", "code": gl.EX_BLIND, "mine": True, "line": "the hold store could not be read"}
        with patch.object(gl, "lock_path", return_value=lock), patch.object(gl, "query", return_value=blind):
            W.lock_take = scene_world.RealWorld().lock_take
            with patch.object(W, "connect", side_effect=AssertionError("scene connected with his hold unread")) as connect:
                try:
                    scene.open("ArchSmall")
                except scene.Fault as e:
                    must(e.name == "COULD_NOT_LOOK", "the wrong fault: %s" % e)
                else:
                    raise AssertionError("a scene opened with his hold unread")
                connect.assert_not_called()
        with open(lock, encoding="utf-8") as f:
            must(f.read() == take and W.released == 0, "the inherited take was changed")


def test_open_refuses_session_open():
    W = world()
    held = json.dumps({"pid": W.game.pid, "stamps": [], "session": {"id": "scn_other", "driver": {"pid": 9}, "script": "x", "calm": False}})
    W.game.env[scene.GAME_STATE] = held
    e = refused("SESSION_OPEN", scene.open, "ArchSmall")
    must("scn_other" in e.repair and "attach" in e.repair, "the session and the repair are not named")
    must((untouched(W) or {}).get("id") == "scn_other" and W.game.env[scene.GAME_STATE] == held, "the other session's record was changed")


def test_open_refuses_mod_not_loaded():
    W = world()
    e = refused("MOD_NOT_LOADED", scene.open, "ArchSmall", needs={"mods": ["FlowWorks", "Absent"]})
    must("Absent" in e.repair and "FlowWorks," not in e.repair and "./game" in e.repair, "the mod and the commands: %s" % e.repair)
    must(untouched(W) is None, "a session record was left")


def test_open_refuses_wrong_build():
    W = world()
    W.verdict = {"verdict": "WRONG_BUILD", "why": ["rimmandrakeflowworks.dll: the loaded code is not in the committed file"]}
    e = refused("WRONG_BUILD", scene.open, "ArchSmall", needs={"mods": ["FlowWorks"]})
    must("deploy_custom_mods.py --mod FlowWorks" in e.repair, "the deploy command is missing")
    must(untouched(W) is None, "a session record was left")


def test_open_refuses_canonical_save():
    W = world()
    for name in ("ASHKARR_WORLDMAP_FULL", "ashkarr_worldmap_full", "Canon_x"):
        refused("CANONICAL_SAVE", scene.open, "ArchSmall", needs={"map": name})
    must(not W.game.log and untouched(W) is None, "something was asked of a game")


def test_open_refuses_fixture_missing():
    W = world()
    e = refused("FIXTURE_MISSING", scene.open, "ArchSmall", needs={"map": "RM_TestSite_river"})
    must("cp " in e.repair and "RM_TestSite_river" in e.repair, "the copy command is missing")
    refused("FIXTURE_MISSING", scene.open, "ArchSmall", needs={"map": "fresh:moon"})
    W.game.saves += ["x%d" % i for i in range(60)] + ["RM_TestSite_river"]      # on the last page of the list
    W.game.loads = []
    with scene.open("ArchSmall", needs={"map": "rm_testsite_RIVER"}) as s:
        must(s.opened[2]["did"], "the fixture was not loaded")
    must(W.game.loads == ["rm_testsite_RIVER"] and W.lock is None, "loads %s" % W.game.loads)


def test_open_phase_report_names_refusing_phase_and_what_was_put_back():
    W = world()
    W.game.calm["verdict"] = "NOT_CALM"
    W.game.calm["controls"][14] = {"name": "mental_states", "status": "NOT_CALM", "detail": "1 found", "things": ["Human12 Berserk"]}
    e = faulted("NOT_CALM", scene.open, "ArchSmall", needs={"map": "fresh:quicktest", "calm": "standard"})
    by = {p["phase"]: p for p in e.report}
    must([p["phase"] for p in e.report] == ["lock", "identify", "load", "settle", "calm", "provision", "arm"], "seven phases in order")
    must([p["state"] for p in e.report] == ["done"] * 4 + ["refused", "not reached", "not reached"], "states %s" % [p["state"] for p in e.report])
    must(any("released the calm" in x for x in by["calm"]["put_back"]) and any("released" in x for x in by["lock"]["put_back"]), "put back: %r" % e.report)
    must(any("NOT PUT BACK" in x for x in by["load"]["put_back"]), "the load that stays is not said")
    must("Human12 Berserk" in str(e) and "calm" in str(e), "the thing is not named in the message")
    must(W.lock is None and not W.game.calm_on, "the lock or the calm was left")


def test_open_receipt_build_comes_from_game():
    W, s = opened(mods=["FlowWorks"])
    b, ld = s.receipt.build, W.game.running_mods["loaded"]
    must(b["list"] == ld["listFingerprint"] and b["version"] == ld["gameVersion"], "the list and the version")
    must(b["dlls"]["RimMandrakeFlowWorks"]["mvid"] == "1c12b538-3bb2-45f5-8b8e-8d09a7ef04b3", "the DLL is not the loaded one: %s" % b["dlls"])
    must(b["companion"]["source_hash"] == ld["companion"]["srcHash"] and "the-hash-that-the-repo-holds" not in json.dumps(b), "a hash of the repo is in the build lines")
    must(b["companion"]["is_source_at_this_commit"] is False, "the difference is not said")
    must(s.run(until=20, limit=200).receipt.build == b, "the run's receipt has other build lines")


def test_run_refuses_no_limit():
    W, s = opened()
    n = len(W.game.log)
    for bad in (None, 0, -5, True, 2.5, "100"):
        refused("NO_LIMIT", s.run, 20, limit=bad)
    must(len(W.game.log) == n, "the game was asked")


def test_run_refuses_game_running():
    W, s = opened()
    W.game.status["paused"] = False
    refused("GAME_RUNNING", s.run, 20, limit=200)
    must(W.game.starts == 0, "a run was started")


def test_run_refuses_run_active():
    W, s = opened()
    s.run(until=20, limit=200)
    W.game.run["polls"] = 99
    e = refused("RUN_ACTIVE", s.run, 20, limit=200)
    must(W.game.run["run"] in e.repair and "cancel_run" in e.repair and W.game.starts == 1, "the live run is not named")
    must(s.cancel_run() is True and s.run(until=20, limit=200).hit, "after the cancel a run starts")


def test_run_refuses_unrecorded_value():
    W, s = opened()
    n = len(W.game.log)
    refused("UNRECORDED_VALUE", s.run, {"cmp": [{"p": "pawn.mood"}, ">", 3]}, limit=9)
    refused("UNRECORDED_VALUE", s.run, c.value("Human1078", "GetLord()") == "x", limit=9)
    refused("UNRECORDED_VALUE", s.run, (c.pawn("Human1078").dead == True).optional(), limit=9)  # noqa: E712
    refused("UNRECORDED_VALUE", s.run, {"all": []}, limit=9)
    must(len(W.game.log) == n, "the game was asked")


def test_run_refuses_bad_path():
    W, s = opened()
    n = len(W.game.log)
    for of, path in (("Human1078", "TakeDamage()"), ("Human1078", ""), ("Human1078", "a..b"), ("Human 1078", "x"), ("Human1078", "x[-1]"), (None, "x")):
        refused("BAD_PATH", s.run, 20, limit=200, record=[c.track(of, path)])
    for of, path in (("Human1078", "positionInt.x\n"), ("Human1078\n", "positionInt.x")):
        refused("BAD_PATH", s.run, 20, limit=200, record=[c.track(of, path)])
    must(len(W.game.log) == n, "the game was asked")
    refused("BAD_PATH", s.run, 20, limit=200, record=[c.track("static:RimMandrake.X", "on")])   # the slice cannot read it
    must(W.game.starts == 0, "a run was started")
    for path in ("positionInt.x", "health.hediffSet.hediffs[0]._size", "comp<RM_CompX>.held", "grid[3,4]"):
        must(c.bad_path("Human1078", path) is None, "%s is in the grammar" % path)


def test_run_refuses_session_closed():
    W, s = opened()
    s.close()
    n = len(W.game.log)
    refused("SESSION_CLOSED", s.run, 20, limit=200)
    refused("SESSION_CLOSED", s.raw, "jawa/map_info")
    must(len(W.game.log) == n, "the game was asked")


def test_run_unreadable_value_stops_as_unknown():
    for state in ("unknown", "hit", "done"):        # the hand says so itself, or says hit or limit over an unreadable value
        W, s = opened()
        W.game.script = {"state": state, "ticks": 20, "tracks": {"Human1078.positionInt.x": [(0, "ok", 5), (12, "gone", None)]}}
        r = s.run(until=c.value("Human1078", "positionInt.x") > 900, limit=20)
        must(r.why == "unknown" and "Human1078.positionInt.x was gone from tick 13" in r.detail, "%s: why %s, %s" % (state, r.why, r.detail))
        faulted("CONDITION_UNKNOWN", lambda: r.hit)
        v = r.values["Human1078.positionInt.x"]
        must(v.state == "gone", "the value is %r" % v)
        faulted("VALUE_NOT_READ", lambda: v.v)
        for op in (lambda: bool(v), lambda: v == 0, lambda: v < 1, lambda: int(v)):
            try:
                op()
            except TypeError:
                continue
            raise AssertionError("a gone value was used as a number")
        must(any("gone on 9 tick(s), first on 13" in x for x in r.receipt.could_not_look), "could_not_look: %s" % r.receipt.could_not_look)


def test_run_unreadable_thing_target_stops_as_unknown():
    for of in ("Fire1", "thing:Fire1"):
        W, s = opened(world(run_until=True))
        W.game.script = {"state": "done", "ticks": 20, "tracks": {"thing:Fire1.fireSize": [(0, "ok", 1), (12, "gone", None)]}}
        r = s.run(until=(c.value(of, "fireSize") < -1) & (c.game.tick < 0), limit=20)
        must(r.why == "unknown", "%s gave %s for a gone condition value" % (of, r.why))
        faulted("CONDITION_UNKNOWN", lambda: r.hit)
        must(r.values["Fire1.fireSize"].state == "gone", "the trace lost the gone value")


def test_run_lost_reply_is_recovered_by_request_id():
    for ru in (True, False):
        W = world(run_until=ru)
        s = scene.open("ArchSmall")
        tool = scene_hands.RUN_UNTIL if ru else scene_hands.SLICE
        W.game.script = {"state": "hit", "ticks": 20, "tracks": {}}
        W.game.lose = {tool + ":start", tool + ":status"} if ru else {tool + ":start"}
        r = s.run(until=c.game.tick >= 21, limit=200)
        must(r.why == "hit" and r.tick == 21 and W.game.starts == 1, "%s: %s, %d starts" % (tool, r, W.game.starts))
        must(any("the reply to the start was lost" in x for x in r.receipt.could_not_look), "the loss is not said")
        if ru:
            sent = [a for t, a in W.game.log if t == tool]
            must(len({a["request"] for a in sent}) == 1 and sent[0]["request"] == r.request, "the id was not given before the call, or it changed")
        else:
            must(any("no request id" in x for x in r.receipt.could_not_look), "the slice's limit is not said")
    W = world(run_until=True)
    s = scene.open("ArchSmall")
    real = W.game._run_until
    W.game._run_until = lambda a: {"success": False, "refused": "UNKNOWN_REQUEST"} if a["action"] == "status" else real(a)
    W.game.lose = {scene_hands.RUN_UNTIL + ":start"}
    e = faulted("REPLY_LOST", s.run, 20, limit=200)
    must(e.request and W.game.starts == 1, "the fault carries no id, or the run was started again")


def test_run_lost_reply_passes_the_pending_guard():
    with patch.dict(os.environ, {"RIMBRIDGE_SESSION_LOG": "", "RIMBRIDGE_EVIDENCE_LOG": ""}):
        import rimbridge_client as rb

    class StubTransport(rb.RimBridge):
        def connect(self):
            self.sock = object()
            for marker in rb.outstanding_indeterminate():
                pending.append(marker["cid"])
                for name, args in ((tool, {"action": "start"}), (tool, {"action": "cancel"}), ("jawa/damage", {})):
                    try:
                        self.call(name, args, check=False)
                    except rb.IndeterminateError:
                        continue
                    raise AssertionError("%s %s bypassed the pending guard" % (name, args))

        def close(self):
            self.sock = None

        def _set_call_timeout(self, seconds):
            self.timeout = seconds

        def _request(self, method, params=None):
            if method == "tools/list":
                return {"tools": W.game.tools}
            must(method == "tools/call", "unexpected request %s" % method)
            if params["name"] == rb.JOURNAL_TOOL:
                return {"operations": []}
            try:
                return W.game.call(params["name"], params["arguments"])
            except scene.ReplyLost as e:
                raise rb.RimBridgeError(str(e))

    def connect(_letter):
        b = scene_world.RealBridge.__new__(scene_world.RealBridge)
        b.rb, b.where, b.S = rb, ("127.0.0.1", 12345, "stub"), None
        b._open()
        return b

    for run_until in (True, False):
        W = world(run_until=run_until)
        W.connect = connect
        pending = []
        tool = scene_hands.RUN_UNTIL if run_until else scene_hands.SLICE
        for desc in W.game.tools:
            if desc["name"] in (scene_hands.SESSION, scene_hands.RUN_UNTIL):
                desc["inputSchema"]["properties"] = dict.fromkeys(("action", "driver", "request", "until", "limit", "speed", "record"))
        with tempfile.TemporaryDirectory() as d, patch.object(rb, "EVIDENCE_LOG", os.path.join(d, "calls.jsonl")), \
                patch.object(rb, "RimBridge", StubTransport), patch.object(rb, "_driver_crossing", return_value=None), \
                patch.object(rb, "_deadline_left", return_value=None), patch.object(rb, "game_starts", return_value=[0]):
            s = scene.open("ArchSmall")
            W.game.lose = {tool + ":start"}
            try:
                r = s.run(until=c.game.tick >= 21, limit=200)
            except scene.Fault as e:
                pending = rb.outstanding_indeterminate()
                if e.name == "REPLY_LOST" and [p["tool"] for p in pending] == [tool] and "IndeterminateError" in e.detail:
                    raise AssertionError("%s status was blocked by the lost start marker" % tool) from e
                raise
            must(r.hit and r.tick == 21 and s._run["run"] == W.game.run["run"], "the original run was not returned")
            sent = [a for t, a in W.game.log if t == tool and a["action"] == "start"]
            must(len(sent) == W.game.starts == 1 and not rb.outstanding_indeterminate(), "the start was repeated or its marker was left")
            with open(rb.EVIDENCE_LOG, encoding="utf-8") as f:
                settled = [row for row in map(json.loads, f) if row["ev"] == "reconciled"]
            must(len(settled) == 1 and [settled[0]["cid"]] == pending and settled[0]["as"] == "applied",
                 "the original start marker was not recorded as applied")
            s.close()


def test_raw_undeclared_tool_marks_the_process_and_a_new_session_carries_it():
    W, s = opened()
    must(s.raw("jawa/map_info").receipt.stamps == [], "a declared read-only tool stamped")
    r = s.raw("jawa/damage", damageDef="Bullet", amount=1, thingId="Human1")
    must(r.receipt.stamps == ["EXPLORED"] and "does not know what it changed" in r.receipt.did[0], "no stamp: %r" % r.receipt.stamps)
    i = [t for t, _a in W.game.log].index("jawa/damage")
    must(any(a.get("method") == "SetEnvironmentVariable" and "EXPLORED" in a["args"] for _t, a in W.game.log[:i]), "the mark was not set before the call")
    must(s.run(until=20, limit=200).receipt.stamps == ["EXPLORED"], "the run carries no stamp")
    s.close()
    s2 = scene.open("ArchSmall")
    must(s2.receipt.stamps == ["EXPLORED"] and s2.run(until=20, limit=200).receipt.stamps == ["EXPLORED"], "a new session in a marked process has no stamp")
    s2.close()
    W.games["b"] = g = F.FakeGame()                     # the game was restarted; its block still holds the old text (a child inherits it)
    g.env, g.pid = dict(W.game.env), 777
    g.env[scene.GAME_STATE] = json.dumps({"pid": 39620, "stamps": ["EXPLORED"], "session": {"id": "scn_old"}})
    g.running_mods["loaded"]["pid"] = 777
    s3 = scene.open("ArchSmall")
    must(s3.receipt.stamps == [], "a new process carries the old process's mark")


_TREES = []     # the run's own dir for _tree fixtures: own_dir_for_run removes it at exit, or the next run does after a kill


def _tree(files):
    if not _TREES:      # a bare mkdtemp here left 3 repos a run, 135 a mutant pass (LIVE_RESTORE_RM_SCRATCH_REAP)
        import selftest_own_dirs
        _TREES.append(selftest_own_dirs.own_dir_for_run("scene_tree", redirect_tmp=False))
    d = tempfile.mkdtemp(dir=_TREES[0])
    for n, t in files.items():
        os.makedirs(os.path.dirname(os.path.join(d, n)), exist_ok=True)
        with open(os.path.join(d, n), "w", encoding="utf-8") as f:
            f.write(t)

    def git(*a):
        p = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", d] + list(a), capture_output=True, text=True, timeout=60)
        return p.returncode, p.stdout if p.returncode == 0 else p.stdout + p.stderr
    git("init", "-q", "-b", "main")
    git("add", "-A")
    git("commit", "-qm", "x")
    return d, git


GOOD = "import scene\nfrom scene import cond as c\nwith scene.open('ArchSmall') as s:\n    print('RAN', s.run(until=20, limit=200).receipt.commit)\n"


def test_accept_refuses_a_dirty_tree_and_an_older_layer():
    d, git = _tree({"s/good.py": GOOD, "s/old.py": "import validation_core\n", "s/old2.py": "import scene\ndef f():\n    from scenes import scenelib as S\n",
                    "s/old3.py": "import importlib\nm = importlib.import_module('rimbridge_client')\n", "s/old4.py": "import scene, mine\n",
                    "s/mine.py": "from modcheck import helpers\n", "s/near.py": "import scene, helpers\n", "s/helpers.py": "X = 1\n"})
    p = lambda n: os.path.join(d, "s", n)  # noqa: E731
    W = world()
    W.repo, W.git = d, git
    head = git("rev-parse", "HEAD")[1].strip()
    for n in ("old.py", "old2.py", "old3.py", "old4.py"):
        refused("IMPORTS_OLD_LAYER", scene.check_accept, p(n), d, git)
    must(scene.check_accept(p("near.py"), d, git) == head, "a scene's own helpers.py is no older layer")

    def unreadable_git(*args):
        if args[0] == "status":
            return 128, "index unreadable"
        return git(*args)

    faulted("COULD_NOT_LOOK", scene.check_accept, p("good.py"), d, unreadable_git)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = scene.main(["accept", p("good.py")])
    must(rc == 0 and "RAN " + head in out.getvalue(), "accept: rc %s, %s" % (rc, out.getvalue()))
    with open(p("extra.txt"), "w") as f:
        f.write("x")
    e = refused("TREE_NOT_CLEAN", scene.check_accept, p("good.py"), d, git)
    must("extra.txt" in e.repair, "the path is not named")
    refused("SCRIPT_NOT_IN_REPO", scene.check_accept, __file__, d, git)
    os.remove(p("extra.txt"))
    with open(p("good.py"), "a") as f:
        f.write("# edited\n")
    refused("TREE_NOT_CLEAN", scene.check_accept, p("good.py"), d, git)
    n = len(W.game.log)
    with contextlib.redirect_stdout(io.StringIO()):
        must(scene.main(["accept", p("good.py")]) == 3 and len(W.game.log) == n, "a refused script ran")


GAME_SAYER = "print('SCRIPT STARTED')\nimport scene\nwith scene.open('ArchSmall') as s:\n    print('GAME', s.game)\n"


def test_accept_game_names_the_free_game_over_the_script_default():
    """ExplosiveKnockback 0.2.0 visit 2: nine committed scenes name ArchSmall in their source; ArchSmall was held by another
    run while ArchBig sat free under the visit's driver, so no check could run. `accept <script> --game <name>` names the game
    at the command line (a name, never the shell's environment); without it the script's own game stands."""
    d, git = _tree({"s/say.py": GAME_SAYER})
    W = world()
    W.repo, W.git = d, git
    for argv, want in ((["accept", os.path.join(d, "s", "say.py"), "--game", "ArchBig"], "driver lock of ArchBig"),     # the fake answers as ArchSmall only
                       (["accept", os.path.join(d, "s", "say.py")], "GAME ArchSmall")):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = scene.main(argv)
        must(want in out.getvalue() and (rc == 0) == (want == "GAME ArchSmall"), "%s: rc %s, %s" % (argv[2:], rc, out.getvalue()[-300:]))
        must(scene.LAUNCH.get("game") is None, "accept left its --game in LAUNCH")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = scene.main(["accept", os.path.join(d, "s", "say.py"), "--game", "Nowhere"])
    must(rc == 3 and "SCRIPT STARTED" not in out.getvalue(),
         "an unknown --game is refused by name before the script runs: rc %s, %s" % (rc, out.getvalue()[-300:]))


def test_wsl_calls_pass_no_shell():
    """On Windows a WSL clone's git runs through `wsl.exe --exec`: the login shell (zsh here) never reads an argument, so the
    pathspec `:(top,literal)<path>` reaches git whole (live 2026-12-03: zsh globbed it, `no matches found`, and every accept
    from a WSL clone was refused SCRIPT_NOT_IN_REPO)."""
    seen = []

    def run(cmd, **kw):
        seen.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, "ok\n", "")
    spec = ":(top,literal)src/RimMandrake/Ignition/scenes/sc_breathing.py"
    with patch.object(scene_world, "REPO", "\\\\wsl.localhost\\Ubuntu\\home\\me\\clone"), \
            patch.object(scene_world.os, "name", "nt"), patch.object(scene_world.subprocess, "run", run):
        rc, _out = scene_world.RealWorld().git("ls-files", "--error-unmatch", "--", spec)
    must(rc == 0 and len(seen) == 1, "git ran %d time(s), rc %s" % (len(seen), rc))
    cmd = seen[0]
    must(cmd[:4] == ["wsl.exe", "-d", "Ubuntu", "--exec"], "the WSL call goes through the login shell: %s" % cmd[:5])
    must(cmd[4:7] == ["git", "-C", "/home/me/clone"] and cmd[-1] == spec, "git or its arguments changed on the way: %s" % cmd)
    purpose = "scene.open two words (test)"
    script = "/mnt/d/clone/src/RimMandrake/rimflow/game_lock.py"
    lock = SimpleNamespace(query=lambda *_a, **_kw: {"state": "FREE", "code": 0},
                           driver_lock=SimpleNamespace(_wsl_distro=lambda: "Ubuntu"))
    guard = SimpleNamespace(ENV_GEN="RM_SCENE_TEST_GENERATION")
    holder = SimpleNamespace(stderr=io.StringIO("held for %s (gen 12)\n" % purpose))
    with patch.object(scene_world.os, "name", "nt"), \
         patch.object(scene_world, "RIMFLOW", r"D:\clone\src\RimMandrake\rimflow"), \
         patch.object(scene_world, "_import", side_effect=[lock, guard]), \
         patch.dict(os.environ), \
         patch.object(scene_world.subprocess, "run", return_value=SimpleNamespace(stdout=script + "\n")) as convert, \
         patch.object(scene_world.subprocess, "Popen", return_value=holder) as launch:
        result = scene_world.RealWorld().lock_take("b", purpose)
    must(result["code"] == 0, "the Windows lock take did not reach the holder: %s" % result)
    must(convert.call_args.args[0][:6] == ["wsl.exe", "-d", "Ubuntu", "--exec", "wslpath", "-u"],
         "wslpath did not run directly in WSL: %s" % convert.call_args.args[0])
    must(launch.call_args.args[0] == ["wsl.exe", "-d", "Ubuntu", "--exec", "python3", script,
                                     "run", "b", "--for", purpose, "--", "cat"],
         "the lock holder did not run directly in WSL with the whole purpose: %s" % launch.call_args.args[0])


t_wsl_calls_pass_no_shell = test_wsl_calls_pass_no_shell


def test_wsl_reaches_the_bridge_through_a_relay():
    """WSL2 in NAT mode refuses the bridge's 127.0.0.1 port, so a WSL tool's calls go through one python.exe child that
    holds the socket (scene_world.RelayBridge); judge_beside's live look ended NO_GAME on Archmagi without it (2026-12-04).
    The cases are in selftest_bridge_relay.py, against a fake socket half in the relay child."""
    import selftest_bridge_relay as R
    for t in R.platform_tests():
        t()


def test_windows_scene_selftest_does_not_open_relay_pipes():
    import selftest_bridge_relay as R
    with patch.object(os, "name", "nt"), \
         patch.object(R.SW.RelayBridge, "_open", side_effect=AssertionError("Windows cannot select on relay pipes")):
        test_wsl_reaches_the_bridge_through_a_relay()


t_wsl_reaches_the_bridge_through_a_relay = test_wsl_reaches_the_bridge_through_a_relay


def test_accept_ignores_the_mod_ledger_a_lease_renews():
    """ExplosiveKnockback 0.2.0 visit 2: the live driver holds the mod ledger, and its lease program appends lease.renew to
    design/concepts/<Mod>/ledger/HOLDER.<run>.jsonl and rewrites ledger/views/ every 20 minutes, so all nine accepts were
    refused TREE_NOT_CLEAN."""
    concept = "design/concepts/WMod/"
    script = concept + "version/scene.py"
    ledger = concept + "ledger/HOLDER.run.jsonl"
    runs = concept + "version/scene_runs.jsonl"
    d, git = _tree({script: GOOD, ledger: "{}\n", runs: "{}\n"})
    head = git("rev-parse", "HEAD")[1].strip()
    for path in (ledger, runs):
        with open(os.path.join(d, path), "a") as f:
            f.write("{}\n")
    must(scene.check_accept(os.path.join(d, script), d, git) == head, "a ledger update refused accept")
    with open(os.path.join(d, script), "a") as f:
        f.write("# edited\n")
    refused("TREE_NOT_CLEAN", scene.check_accept, os.path.join(d, script), d, git)


t_accept_ignores_the_mod_ledger = test_accept_ignores_the_mod_ledger_a_lease_renews


LEDGER_WRITER = ("import os, scene\nwith scene.open('ArchSmall') as s:\n    print('RAN', s.run(until=20, limit=200).receipt.commit)\n"
                 "v = os.path.dirname(os.path.abspath(__file__))\n"
                 "os.makedirs(v, exist_ok=True)\nopen(os.path.join(v, 'scene_runs.jsonl'), 'a').write('{}\\n')\n")


def test_accept_keeps_its_identity_when_the_judge_appends_the_scene_ledger():
    # the judge appends the mod's scene ledger (scene_runs.jsonl) at the end of an accept run; the run then read
    # "THE TREE CHANGED DURING THE RUN" and the next accept was refused TREE_NOT_CLEAN (2026-11-24, ArchSmall)
    version = "design/concepts/WMod/version"
    d, git = _tree({version + "/good.py": GOOD, version + "/ledger.py": LEDGER_WRITER})
    W = world()
    W.repo, W.git = d, git
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = scene.main(["accept", os.path.join(d, version, "ledger.py")])
    must(rc == 0 and "TREE CHANGED" not in out.getvalue(), "the judge's ledger line cost the run its identity: %s" % out.getvalue()[-300:])
    head = git("rev-parse", "HEAD")[1].strip()
    must(scene.check_accept(os.path.join(d, version, "good.py"), d, git) == head, "a ledger line left by the last run refused the next accept")
    with open(os.path.join(d, version, "extra.txt"), "w") as f:
        f.write("x")
    refused("TREE_NOT_CLEAN", scene.check_accept, os.path.join(d, version, "good.py"), d, git)


def test_explore_run_is_explored():
    W = world()
    old, sys.stdin = sys.stdin, io.StringIO("r = s.run(until=20, limit=200)\nprint('STAMPS', r.receipt.stamps)\n")
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = scene.main(["explore", "ArchSmall"])
    finally:
        sys.stdin = old
        scene.LAUNCH.update(mode="script")
    must(rc == 0 and "STAMPS ['EXPLORED']" in out.getvalue(), "rc %s: %s" % (rc, out.getvalue()[-300:]))
    must(W.lock is None and untouched(W) is None, "the session was not ended")


def test_help_prints_ten_names_and_each_built_page_matches_its_signature():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        must(scene.main(["help"]) == 0, "help")
    rows = re.findall(r"^\| \d+ \| `(?:scene|s)\.(\w+)` \|", out.getvalue(), re.M)
    must(rows == list(scene.NAMES) and len(rows) == 10, "the names: %s" % rows)
    for n in scene.NAMES:
        must(os.path.isfile(os.path.join(scene.PAGES, n + ".md")) and scene.page("s." + n), "no page for %s" % n)
    for n in scene.BUILT:
        for fn, args in scene.page_arguments(n).items():
            must(sorted(args) == sorted(scene.signature(fn)), "page %s says %s takes %s; the function takes %s" % (n, fn, args, scene.signature(fn)))
    planted = scene.page("run").replace("| `speed` |", "| `pace` |")
    must("pace" in scene.page_arguments("run", planted)["run"], "the reader of the page is blind")
    try:
        scene.page_arguments("run", scene.page("run").replace("| `speed` |", "| `-speed` |"))
        must(False, "an Accepts row with no argument name was read")
    except ValueError as exc:
        must("-speed" in str(exc), "the refusal names the row: %s" % exc)
    with contextlib.redirect_stdout(io.StringIO()):
        must(scene.main(["help", "nothing"]) == 3 and scene.main(["help", "cond"]) == 0, "help of another name")


# ------------------------------------------------------------------------------- the other promises of the pages
def test_run_true_at_start_plays_no_tick():
    for run_until in (False, True):
        W, s = opened(world(run_until=run_until))
        W.game.script = {"state": "hit", "ticks": 0, "tracks": {}}
        tick = W.game.status["tick"]
        r = s.run(until=c.game.tick >= 1, limit=200)
        tool = scene_hands.RUN_UNTIL if run_until else scene_hands.SLICE
        (sent,) = [json.loads(a["until"]) for t, a in W.game.log if t == tool and a["action"] == "start"]
        must(tick == 1 and sent == {"cmp": [{"p": "game.tick"}, ">=", tick]}, "%s sent until=%s at tick %s" % (tool, sent, tick))
        must(r.hit and r.tick == r.tick_from == 1, "%r from %s" % (r, r.tick_from))


def test_fake_run_limit_before_first_track_sample():
    game = F.FakeGame(run_until=True)
    game.script = {"state": "done", "ticks": 20, "tracks": {"game.tick": [(20, "ok", 21)]}}
    result = game.call("jawa/run_until", {
        "action": "start", "request": "short", "limit": 10,
        "record": json.dumps([{"of": "game", "path": "tick"}]),
    })
    last = [r for r in game.rows if r["rec"] == "track" and r["phase"] == "last"]
    must(result["tick"] == 11 and len(last) == 1, "the short run must close with one final track sample")
    must(last[0]["st"] == "error" and last[0]["v"] is None, "the final sample must report the missing reading")


def test_run_limit_is_not_a_hit():
    W, s = opened()
    W.game.script = {"state": "done", "ticks": 0, "tracks": {}}
    r = s.run(until=c.game.tick >= 900, limit=30)
    must(r.why == "limit" and r.hit is False and r.tick == 31, "%r" % r)


def test_run_dead_member_stays_in_group_as_gone():
    """The Python half: a group member that is gone keeps its name in the values; gone_ok makes it readable."""
    W = world(run_until=True)
    s = scene.open("ArchSmall")
    W.game.script = {"state": "hit", "ticks": 20, "tracks": {"raiders[0].positionInt.x": [(0, "ok", 1)], "raiders[1].positionInt.x": [(0, "ok", 2), (5, "gone", None)]}}
    r = s.run(until=c.gone_ok("raiders[1]", "positionInt.x", c.value("raiders[1]", "positionInt.x") > 9), limit=200)
    must(r.hit and r.values["raiders[1].positionInt.x"].state == "gone" and r.values["raiders[0].positionInt.x"].v == 1, "%r %r" % (r, r.values))
    W.game.script = {"state": "hit", "ticks": 5, "tracks": {"thing:Human1078.positionInt.x": [(0, "ok", 1), (2, "gone", None)],
                                                            '{"f":"dead","p":"pawn.state","pawn":"Human1078"}': [(0, "unbound", None)]}}
    r = s.run(until=c.value("Human1078", "positionInt.x") > 3, limit=200)
    must(r.why == "unknown" and "Human1078.positionInt.x" in r.values, "the game's name of a track is not the script's: %r %r" % (r, r.values))
    r = s.run(until=c.pawn("Human1078").dead == True, limit=200)  # noqa: E712
    must(r.why == "unknown" and "pawn.state(f=dead,pawn=Human1078)" in r.detail, "%r" % r)


def test_run_stalled_clock_is_cancelled():
    W, s = opened()
    W.game.script = {"state": "hit", "ticks": 20, "tracks": {}, "polls": 10 ** 6}
    r = s.run(until=20, limit=200)
    must(r.why == "fault" and "stood still" in r.detail, "%r" % r)


def test_run_bind_refusal_is_by_name():
    W, s = opened()
    W.game.script = {"state": "hit", "ticks": 1, "tracks": {}, "bind": "$.until.cmp[0]"}
    refused("UNRECORDED_VALUE", s.run, c.value("Human1078", "noSuchField") == 3, limit=9)
    W.game.script["bind"] = "$.sample.probes.x"
    refused("BAD_PATH", s.run, 20, limit=9, record=[c.track("Human1078", "noSuchField")])


def test_raw_refuses_unknown_tool():
    W, s = opened()
    e = refused("UNKNOWN_TOOL", s.raw, "jawa/map_inf")
    must("jawa/map_info" in e.repair, "the near name is missing")


def test_raw_refuses_bad_args():
    W, s = opened()
    e = refused("BAD_ARGS", s.raw, "jawa/static_call", kind="X")
    must("kind" in e.repair and "type" in e.repair, "the argument and the schema: %s" % e.repair)


def test_raw_refuses_session_closed():
    W, s = opened()
    s.close()
    refused("SESSION_CLOSED", s.raw, "jawa/map_info")


def test_raw_refuses_life_cycle_tool():
    W, s = opened()
    n = len(W.game.log)
    for t in ("rimworld/load_game", "rimworld/load_game_ready", "rimworld/start_debug_game_ready", "rimworld/go_to_main_menu", "jawa/session"):
        refused("LIFE_CYCLE_TOOL", s.raw, t)
    must(len(W.game.log) == n, "the game was asked")


def test_raw_changing_call_stamps_explored():
    W, s = opened()
    r = s.raw("jawa/static_call", type="X", method="Y", args="")
    must(r.receipt.stamps == ["EXPLORED"] and r["success"] is True, "jawa/static_call left no stamp")


def test_raw_undeclared_tool_is_treated_as_changing():
    must(scene._read_only({"name": "jawa/a", "description": "READ ONLY. x"}), "declared")
    must(not scene._read_only({"name": "jawa/a", "description": "Read a thing"}) and not scene._read_only({"name": "jawa/a"}), "undeclared")
    must(not scene._read_only({"name": "jawa/static_call", "description": "READ ONLY."}), "jawa/static_call is never read-only")


def test_raw_call_is_in_the_trace():
    W, s = opened()
    s.raw("jawa/damage", damageDef="Bullet", amount=1, thingId="H")
    must(any("scene raw jawa/damage" in m and '"amount": 1' in m for m in W.game.marks), "the game's record: %s" % W.game.marks)


def test_raw_batch_arguments_are_in_the_trace():
    W = world()
    tool = "jawa/set_terrain_batch"
    W.game.tools.append({"name": tool, "parameters": [{"name": "ops", "required": True}]})
    s = scene.open("ArchSmall")
    args = {"ops": ";".join("PavedTile:%d,20,1,1" % x for x in range(20, 50))}
    prefix = "scene raw %s " % tool
    s.raw(tool, **args)
    (mark_at, payload), = [(i, a["why"][len(prefix):]) for i, (t, a) in enumerate(W.game.log)
                           if t == "jawa/telemetry_mark" and a["why"].startswith(prefix)]
    (call_at, sent), = [(i, a) for i, (t, a) in enumerate(W.game.log) if t == tool]
    must(mark_at < call_at and sent == args, "the marker was late or the call was changed")
    must(prefix + payload in W.game.marks, "the game's record does not hold the marker")
    try:
        marked = json.loads(payload)
    except ValueError as e:
        raise AssertionError("batch marker holds incomplete argument JSON (%d characters)" % len(payload)) from e
    must(marked == sent, "the marker arguments differ from the call")
    W.game.fail["jawa/telemetry_mark"] = "writer dropped the marker row"
    r = s.raw(tool, **args)
    must(any(tool in line and "writer dropped the marker row" in line for line in r.receipt.could_not_look),
         "the missing batch marker was not reported")


def test_raw_call_without_a_mark_is_not_made():
    W, s = opened()
    real = W.game._do
    W.game._do = lambda t, a: F.rec("env_set") if a.get("method") == "SetEnvironmentVariable" else real(t, a)      # the game drops the write
    faulted("MARK_NOT_HELD", s.raw, "jawa/damage", damageDef="B", amount=1, thingId="H")
    must(not any(t == "jawa/damage" for t, _a in W.game.log), "the call was made with no mark")


def test_lock_that_could_not_be_read_is_a_fault():
    W = world()
    W.lock_code = 2
    faulted("COULD_NOT_LOOK", scene.open, "ArchSmall")
    must(untouched(W) is None, "left")
    W = world()
    W.game.tools = []
    faulted("COULD_NOT_LOOK", scene.open, "ArchSmall")
    W = world()
    W.game.running_mods.pop("loaded")
    faulted("COULD_NOT_LOOK", scene.open, "ArchSmall", needs={"mods": ["Absent"]})
    W = world()
    W.game.deny_static = True
    faulted("COULD_NOT_LOOK", scene.open, "ArchSmall")
    W = world()
    W.game.fail = {"rimworld/list_saves": "broken"}
    faulted("COULD_NOT_LOOK", scene.open, "ArchSmall", needs={"map": "RM_TestSite_river"})
    must(W.lock is None, "left")
    W = world()
    W.game.running_mods["loaded"]["gameKey"] = "archmagi"
    faulted("WRONG_GAME", scene.open, "ArchSmall")
    W, s = opened(mods=["XmlOnly"])
    must(any("XmlOnly ships no DLL" in x for x in s.receipt.could_not_look), "a mod with no DLL reads as checked")
    W = world()
    W.repo = HERE
    W.git = lambda *a: (128, "fatal: not a git repository")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = scene.main(["accept", os.path.join(HERE, "scene.py")])
    must(rc == 2 and "COULD NOT LOOK" in out.getvalue(), "a tree that could not be read: rc %s %s" % (rc, out.getvalue()))


def test_trace_that_is_not_whole():
    for plant in ({"no_close": True}, {"gap": True}, {"dropped": 2}, {"drained": False}):
        W, s = opened()
        W.game.script = dict({"state": "hit", "ticks": 20, "tracks": {}}, **plant)
        e = faulted("TRACE_INCOMPLETE", s.run, 20, limit=200)
        must(e.request and e.receipt.did, "%s: the fault carries no id or no receipt" % plant)
    for name in ("trace_hit", "trace_limit"):
        must(scene_hands.trace_fault(F.rec(name)) is None and scene_hands.ran_on(F.rec(name)) is None, "a real trace reads as faulty")
    gap = F.rec("trace_hit")
    gap.pop(5)
    gap[-1]["rows"] -= 1
    must("gap" in (scene_hands.trace_fault(gap) or ""), "a gap that the count of rows does not show")
    lost = F.rec("trace_hit")
    lost[-1]["rows"] += 1
    must("counts" in scene_hands.trace_fault(lost), "a lost row")


def test_game_that_ran_on():
    for plant, want in (({"ran_on": 2}, "RAN_PAST_END"), ({"paused": False}, "PAUSE_REFUSED"), ({"fault": "ran_past_end"}, "RAN_PAST_END")):
        W, s = opened()
        W.game.script = dict({"state": "hit", "ticks": 20, "tracks": {}}, **plant)
        faulted(want, s.run, 20, limit=200)
    for after, want in (({"paused": False}, "PAUSE_REFUSED"), ({"tick": 40}, "RAN_PAST_END")):     # only the second reading shows it
        W, s = opened()
        real = W.game._play

        def play(*a, **k):
            W.game.after_run = after
            return real(*a, **k)
        W.game._play = play
        faulted(want, s.run, 20, limit=200)


def test_close_puts_back_also_after_an_error():
    W = world()
    try:
        with scene.open("ArchSmall", needs={"map": "fresh:quicktest", "calm": "standard"}) as s:
            must(W.game.calm_on and W.lock == "b", "open")
            raise ValueError("the script's own error")
    except ValueError:
        pass
    must(not W.game.calm_on and W.lock is None and json.loads(W.game.env[scene.GAME_STATE])["session"] is None, "left after an error")
    must(W.game.status["paused"] is True and s.closed, "paused")
    W = world()
    s = scene.open("ArchSmall", needs={"map": "fresh:quicktest", "calm": "standard"})
    W.game.fail = {"jawa/quiet_site": "broken"}
    e = faulted("CLOSE_INCOMPLETE", s.close)
    must("jawa/quiet_site" in str(e) and W.lock is None, "what was not put back is not named, or the lock was kept")
    W = world(run_until=True)
    with scene.open("ArchSmall"):
        must(W.game.session, "the game's session")
    must(W.game.session is None, "the game's session was left open")


def test_close_waits_for_the_session_writer():
    for finishes in (True, False):
        W, s = opened(world(run_until=True))
        s.run(until=20, limit=200)
        polls = []
        session = W.game._session

        def draining(a):
            if a["action"] == "close":
                W.game.session["stage"] = "closing"
                return session({"action": "state"})
            if W.game.session and W.game.session["stage"] == "closing":
                must(W.lock == "b" and W.released == 0, "the lock was released while the writer drained")
                polls.append(W.clock())
                if finishes and len(polls) == 3:
                    W.game.session["stage"] = "closed"
            return session(a)

        W.game._session = draining
        if finishes:
            s.close()
            must(W.game.session["stage"] == "closed", "close returned with the companion still closing")
            must(len(polls) == 3 and W.released == 1, "the lock was not released after the writer drained")
            W.game._session = session
            with scene.open("ArchSmall"):
                pass
        else:
            started = W.clock()
            e = faulted("CLOSE_INCOMPLETE", s.close)
            must("SESSION_NOT_CLOSED" in str(e) and "closing" in str(e), "the unfinished session is not named")
            must(polls and W.released == 1, "the close did not wait or did not release after the fault")
            must(60 <= W.clock() - started < 61, "the close did not use the companion's drain limit")


def test_session_of_another_is_lost_not_used():
    W, s = opened()
    W.game.env.clear()
    faulted("SESSION_LOST", s.run, 20, limit=200)
    must(W.game.starts == 0, "a run was started")


def test_end_session_ends_a_dead_driver_only():
    W = world()
    s = scene.open("ArchSmall", needs={"map": "fresh:quicktest", "calm": "standard"})
    W.lock = None                                       # the driver died: its lock is free at once
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        must(scene.main(["end-session", "ArchSmall"]) == 3 and W.game.calm_on, "a live driver's session was ended")
        W.dead = True
        must(scene.main(["end-session", "ArchSmall"]) == 0, out.getvalue())
    must(s.id in out.getvalue() and not W.game.calm_on and W.lock is None, out.getvalue())
    scene.open("ArchSmall").close()


def test_end_session_leaves_the_dead_drivers_calm_profile():
    # LeaningScrub walk, Steve3, 2026-12-15: a poisoned range run left jawa/calm_profile armed by its dead driver;
    # end-session ended the session, and the next run read "REFUSED: the calm profile standard/1 belongs to driver
    # 'scn_...'". Danger guarded: one crashed run refuses every run after it until someone finds the bridge call.
    W = world()
    W.game.tools.append({"name": "jawa/calm_profile", "description": "fake", "inputSchema": {"properties": {}}, "parameters": []})
    s = scene.open("ArchSmall", needs={"map": "fresh:quicktest"})
    W.game.profile = {"armed": True, "driver": s.id}
    W.lock, W.dead = None, True
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        must(scene.main(["end-session", "ArchSmall"]) == 0, out.getvalue())
    must(not W.game.profile["armed"] and "calm profile" in out.getvalue(), "the dead driver's calm profile stays armed: " + out.getvalue())
    W.game.profile = {"armed": True, "driver": "scn_someone_else"}
    W.dead = False
    s2 = scene.open("ArchSmall", needs={"map": "fresh:quicktest"})
    W.lock, W.dead = None, True
    with contextlib.redirect_stdout(io.StringIO()):
        must(scene.main(["end-session", "ArchSmall"]) == 0, "end-session refused")
    must(W.game.profile["armed"] and W.game.profile["driver"] == "scn_someone_else", "another driver's calm profile was left")


def dead_driver(**game):
    """A session whose driver died with its run live. -> (world, the dead session)."""
    W, s = opened(world(run_until=True), calm="standard")
    s.run(until=20, limit=200)
    W.game.run.update(polls=5)                          # the run is live, and the clock runs
    W.game.status["paused"] = False
    for k, v in game.items():
        setattr(W.game, k, v)
    W.lock, W.dead = None, True                         # a dead process holds no lock
    return W, s


def test_attach_refuses_no_session():
    for W in (world(), world(run_until=True)):
        refused("NO_SESSION", scene.attach, "ArchSmall")
        must(W.lock is None, "the lock is still held")


def test_attach_refuses_driver_alive():
    W, s = dead_driver()
    W.dead = False
    e = refused("DRIVER_ALIVE", scene.attach, "ArchSmall")
    must(s.id in e.repair and "4242" in e.repair, "the driver is not named: %s" % e.repair)
    must(W.lock is None and W.game.calm_on and W.game.run["polls"] == 5 and W.game.session["driver"] == s.id, "something was changed")
    W.alive = lambda ident: None                        # could not look is not dead
    refused("DRIVER_ALIVE", scene.attach, "ArchSmall")
    W.game.env.clear()                                  # the game's session has no record of a process: only its lease can say
    refused("DRIVER_ALIVE", scene.attach, "ArchSmall")
    W.game.session["leaseEnded"] = True
    scene.attach("ArchSmall").close()


def test_attach_refuses_owner_hold():
    W, _s = dead_driver()
    W.lock_code = 3
    refused("OWNER_HOLD", scene.attach, "ArchSmall")
    W.lock_code = 75
    refused("GAME_HELD", scene.attach, "ArchSmall")


def test_attach_refuses_unknown_game():
    world()
    e = refused("UNKNOWN_GAME", scene.attach, "ArchHuge")
    must("ArchSmall" in e.repair and "Steve2" in e.repair, "the names are not in the message")


def test_attach_pauses_a_running_game():
    W, old = dead_driver(open_act="act_7")
    s = scene.attach("ArchSmall")
    must(W.game.status["paused"] is True and W.game.session["driver"] == s.id, "%s" % W.game.session)
    st = s.state
    must(st.paused is True and st.open_act == "act_7" and st.last_run["why"] == "cancelled" and st.last_run["stage"] == "closed", "%r" % st)
    must(st.last_run["trace"] == "whole", "%r" % st.last_run)
    must(any("took the session %s" % old.id in x and "dead" in x for x in s.receipt.did), "%s" % s.receipt.did)
    s.close()
    must(not W.game.calm_on and W.lock is None and W.game.session is None, "what the dead driver left was not put back")
    W, _old = dead_driver()                             # a run with no closing record
    W.game.rows = [r for r in W.game.rows if r["rec"] != "close"]
    s = scene.attach("ArchSmall")
    must("not whole" in s.state.last_run["trace"] and any("not whole" in x for x in s.receipt.could_not_look), "%r" % s.state.last_run)
    W, s = opened()                                     # the older hand, with no session of its own
    s.run(until=20, limit=200)
    W.game.run.update(polls=500)
    W.lock, W.dead = None, True
    s2 = scene.attach("ArchSmall")
    must(W.game.run["state"] == "cancelled" and s2.state.last_run["run"] == W.game.run["run"], "the run of the older hand plays on")
    s2.close()


def test_attach_then_run_is_refused():
    W, _old = dead_driver()
    s = scene.attach("ArchSmall")
    n = W.game.starts
    refused("TAKEN_OVER", s.run, until=20, limit=200)
    refused("TAKEN_OVER", s.raw, "jawa/static_call", type="T", method="M", args="")
    must(W.game.starts == n and scene.EXPLORED not in s.state.stamps, "the new driver went on with the scene")
    s.raw("jawa/map_info")                              # a read is allowed
    s.close()
    W.dead = False
    with scene.open("ArchSmall") as t:
        t.run(until=20, limit=200)                      # the next session is its own


def test_abort_writes_closing_record():
    W, _old = dead_driver()
    s = scene.attach("ArchSmall")
    s.abort()
    must([a["action"] for t, a in W.game.log if t == "jawa/session"][-1] == "abort" and W.game.session is None, "the game's session was not aborted")
    must(W.lock is None and json.loads(W.game.env[scene.GAME_STATE])["session"] is None, "the lock or the record is left")
    must(W.game.calm_on and any("calm" in x for x in s.closed_report.could_not_look), "abort changes nothing else, and says what it leaves")
    refused("SESSION_CLOSED", s.run, until=20, limit=200)
    W, _old = dead_driver()                             # a driver that dies while it attaches leaves the session for the next one
    W.game.fail = {"rimbridge/get_bridge_status": "broken"}
    faulted("COULD_NOT_LOOK", scene.attach, "ArchSmall")
    must(W.lock is None and W.game.session, "a half attach closed the session, or kept the lock")
    W.game.fail = {}
    scene.attach("ArchSmall").abort()


def test_names_not_built_say_so():
    """0.3.0: all ten names are built; a verb or a piece that is not built refuses NOT_BUILT and names the ticket that builds it."""
    W, s = opened()
    must(sorted(scene.BUILT) == sorted(scene.NAMES) and callable(scene.contract), "the ten names")
    for verb in ("reload", "order"):
        e = refused("NOT_BUILT", getattr, s.act, verb)
        must("RIMMANDRAKE_" in e.repair, "no ticket for %s" % verb)
    must(not hasattr(s.act, "reload") and not hasattr(s, "nothing"), "hasattr")


def test_tools_and_raw_census():
    got = scene.tools("power net")
    must(0 < len(got) <= 10 and any(t.name == "jawa/get_power_nets_batch" for t in got), "%s" % got)
    must(scene.tools("zzqqxx") == [], "looked and found none is []")
    must([t for t in scene.tools("map_info") if t.name == "jawa/map_info"][0].read_only is True, "declared")
    with tempfile.TemporaryDirectory() as d:
        for n, t in (("a.py", "import scene\ns.raw('jawa/static_call', type='T', method='A')\ns.raw('jawa/x')\n"),
                     ("b.py", "from scene import cond\ns.raw('jawa/static_call', type='T', method='B')\ns.raw('jawa/x')\n"), ("c.py", "import other\ns.raw('jawa/x')\n"),
                     ("d.py", "import scene\ndef(\n")):
            with open(os.path.join(d, n), "w") as f:
                f.write(t)
        ops, looked, blind = scene.raw_census([os.path.join(d, n) for n in ("a.py", "b.py", "c.py", "d.py")])
    must({k: len(v) for k, v in ops.items()} == {"jawa/static_call T.A": 1, "jawa/static_call T.B": 1, "jawa/x": 2}, "%s" % ops)
    must(looked == 2 and len(blind) == 1, "%s looked, %s blind" % (looked, blind))


def row_scenes_without_checks(paths):
    """-> the scene scripts that print their own check rows (a module-level `def row`, or a 'failing row' summary) and call
    scene.judge without checks=: their verdict would read SUCCESS whatever their rows say."""
    import ast
    bad = []
    for path in paths:
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
            # a file that cannot match is not parsed: the lint needs a judge call and printed rows (every tracked .py
            # parsed was 26 s; item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)
            if "judge" not in text or not ("failing row" in text or re.search(r"\bdef\s+row\b", text)):
                continue
            tree = ast.parse(text)
        except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
            continue
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "judge"
                 and isinstance(n.func.value, ast.Name) and n.func.value.id == "scene"]
        prints_rows = "failing row" in text or any(isinstance(n, ast.FunctionDef) and n.name == "row" for n in tree.body)
        if prints_rows and any(not any(k.arg == "checks" for k in n.keywords) for n in calls):
            bad.append(path)
    return bad


def judge_naming_python(repo):
    """-> the tracked .py files of `repo`, selftests left out, whose text names "judge": the lint's first test, done by one
    `git grep` instead of a read of every tracked file (4,384 files, 66 MB, to parse 80; waste read 190, 2026-12-16)."""
    import time_budget
    listed = subprocess.run(["git", "-C", repo, "grep", "-l", "-z", "-F", "-e", "judge", "--", "*.py"], capture_output=True,
                            text=True, timeout=time_budget.CALL_S)
    if listed.returncode not in (0, 1):                   # 1: no file names it
        raise subprocess.CalledProcessError(listed.returncode, listed.args, listed.stdout, listed.stderr)
    return [os.path.join(repo, x) for x in listed.stdout.split("\0") if x and "selftest" not in os.path.basename(x)]


def t_the_row_lint_reads_only_files_that_name_the_judge():
    """The repo-wide row lint opens only the files whose text names "judge"; a file that cannot match is not read."""
    d, _git = _tree({"s/judged.py": "import scene\nprint(scene.judge(folder))\n", "s/plain.py": "X = 1\n",
                     "s/selftest_x.py": "import scene\nscene.judge(f)\n", "s/notes.txt": "judge\n"})
    got = sorted(os.path.relpath(p, d) for p in judge_naming_python(d))
    must(got == [os.path.join("s", "judged.py")], "the lint would read %s" % got)


def test_row_scenes_hand_their_rows_to_the_judge():
    with tempfile.TemporaryDirectory() as d:          # the lint itself, both ways
        for n, t in (("bare.py", "import scene\ndef row(ok, i, t):\n    print(i)\nprint(scene.judge(folder))\n"),
                     ("kept.py", "import scene\nCHECKS = []\ndef row(ok, i, t):\n    CHECKS.append(i)\nprint(scene.judge(folder, checks=CHECKS))\n"),
                     ("none.py", "import scene\nprint(scene.judge(folder))\n")):
            with open(os.path.join(d, n), "w") as f:
                f.write(t)
        got = row_scenes_without_checks([os.path.join(d, n) for n in ("bare.py", "kept.py", "none.py")])
        must([os.path.basename(x) for x in got] == ["bare.py"], "the lint read %s" % got)
    # through rimflow's real path: scene_library_mutants runs this file in a copy whose src/RimMandrake/<dir> link to the clone
    repo = os.path.abspath(os.path.join(os.path.realpath(os.path.join(HERE, "..", "rimflow")), "..", "..", ".."))
    paths = judge_naming_python(repo)
    must(len(paths) > 100, "git listed %d python files" % len(paths))
    bad = row_scenes_without_checks(paths)
    must(not bad, "%d scene(s) print check rows but judge without checks=: %s" % (len(bad), [os.path.relpath(x, repo) for x in bad]))


def t_a_refusal_changes_nothing():
    """The eight refusals above each end in untouched(); here the order: no changing call was made before the refusal."""
    for needs, name in (({"mods": ["Absent"]}, "MOD_NOT_LOADED"), ({"map": "RM_none"}, "FIXTURE_MISSING")):
        W = world()
        refused(name, scene.open, "ArchSmall", needs=needs)
        changed = [t for t, a in W.game.log if t in ("jawa/quiet_site", "rimworld/load_game_ready", "rimworld/pause_game", "jawa/telemetry_mark") or a.get("method") == "SetEnvironmentVariable"]
        must(not changed, "changed before the refusal: %s" % changed)
    refused("BAD_ARGS", scene.open, "ArchSmall", needs={"moods": 1})
    refused("BAD_ARGS", scene.open, "ArchSmall", needs={"mods": ["NoSuchMod"]})
    refused("BAD_ARGS", scene.open, "ArchSmall", needs={"calm": "loud"})


t_build_lines_come_from_the_game = test_open_receipt_build_comes_from_game
t_owner_hold_refuses_a_new_scene = test_open_refuses_owner_hold_under_an_inherited_take
t_could_not_look_is_not_a_refusal_and_not_clean = test_lock_that_could_not_be_read_is_a_fault
t_unreadable_is_never_false = test_run_unreadable_value_stops_as_unknown
t_a_lost_reply_is_found_by_its_id = test_run_lost_reply_is_recovered_by_request_id
t_true_at_start_plays_no_tick = test_run_true_at_start_plays_no_tick
t_a_trace_that_is_not_whole_is_a_fault = test_trace_that_is_not_whole
t_a_game_that_ran_on_is_a_fault = test_game_that_ran_on
t_the_game_holds_the_mark = test_raw_undeclared_tool_marks_the_process_and_a_new_session_carries_it
t_raw_arguments_are_recorded_before_the_call = test_raw_batch_arguments_are_in_the_trace
t_an_undeclared_tool_is_changing = test_raw_undeclared_tool_is_treated_as_changing
t_accept_needs_one_identity = test_accept_refuses_a_dirty_tree_and_an_older_layer
t_explore_is_stamped = test_explore_run_is_explored
t_close_puts_back = test_close_puts_back_also_after_an_error
t_a_name_not_built_says_so = test_names_not_built_say_so
t_help_equals_the_code = test_help_prints_ten_names_and_each_built_page_matches_its_signature
t_accept_game_names_the_free_game = test_accept_game_names_the_free_game_over_the_script_default


def t_with_owner_passes_the_pipe_hold():
    """The real lock path on a throwaway control store with pipe off game:ArchBig (selftest_scene_lock_with_owner.py)."""
    import time_budget
    r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_scene_lock_with_owner.py")], capture_output=True,
                       text=True, timeout=time_budget.CALL_S)
    must(r.returncode == 0, "selftest_scene_lock_with_owner.py: %s" % (r.stdout[-900:] + r.stderr[-300:]))


def _station_worlds():
    """-> (world, station, needs) for both forms a station takes: a rect on any map, and a request to a made stage's allocator
    (the form the Ignition scenes use)."""
    import scene_stations as ST
    W = world()
    yield W, (5, 5, 8, 8), None
    scene.LAUNCH.update(mode="script", commit=None, script=None, plant=None)
    g = F.FakeGame(run_until=True)
    g.saves.append(STAGE_SAVE)
    g.map_size = (60, 60)
    W = F.FakeWorld(g)
    W.stage_made(STAGE_SAVE, ST.Stage(STAGE_SAVE, "settlement", (60, 60)).to_json())
    scene.WORLD = W
    yield W, dict(size=(10, 8)), {"map": STAGE_SAVE}


def t_a_thing_may_be_staged_unowned():
    """A thing spec may carry faction= ("player" stays the default; "none" stages it unowned; the companion's grammar,
    JawaBenchMapInfoTools.ResolveFactionAliasOrDef). A wall the player owns is a roof holder: vanilla's AutoBuildRoofAreaSetter
    marks the closed room it bounds for roofing and free colonists roof it (live pass 3 dn_calm_air, 2026-12-03: lane 0 of
    sc_breathing became one sealed room near +2820 and its refuge read harm 8.6). The companion wants no faction back for "none",
    so the library reads the made row itself: an unowned thing that comes back owned is a STAGING_FAULT."""
    for W, station, needs in _station_worlds():
        with scene.open("ArchSmall", needs=needs) as s:
            n = len(W.game.log)
            got = s.stage(things={"rock": dict(thing="Granite", at=(1, 1), faction="none"), "wall": dict(thing="Granite", at=(2, 1))},
                          station=station)
            sent = sorted((a["ops"], a.get("faction")) for t, a in W.game.log[n:] if t == "jawa/build_batch")
            must([f for _o, f in sent] == ["none", "player"], "the build calls carried %s, want one 'none' and one 'player'" % sent)
            must(got.rock.id and got.wall.id, "a thing was not made: %s" % dict(got))
    W = world()
    with scene.open("ArchSmall") as s:
        for bad in (3, "", None):
            refused("BAD_ARGS", s.stage, things={"rock": dict(thing="Granite", at=(1, 1), faction=bad)}, station=(5, 5, 8, 8))
    W = world()
    W.game.faction_made = {"none": "PlayerColony"}          # planted: a game that makes the rock the player's anyway
    with scene.open("ArchSmall") as s:
        e = faulted("STAGING_FAULT", s.stage, things={"rock": dict(thing="Granite", at=(1, 1), faction="none")}, station=(5, 5, 8, 8))
        must("PlayerColony" in e.detail and "rock" in e.detail, "the fault does not name the owner it read: %s" % e)


def t_a_station_leaves_the_roof_areas():
    """After the clean and before anything is staged, s.stage takes every station cell out of the map's BuildRoof and NoRoof
    areas (jawa/paint_area area=roof / noroof, value=false); the tool reads every cell back, and fewer cleared cells than the
    station holds is NO_CLEAN_STATION. A BuildRoof cell that an earlier staging or vanilla's auto-roof left sends the scene's own
    colonists to roof the station mid-run (live pass 3 dn_calm_air, 2026-12-03: sc_breathing's colonists took BuildRoof jobs on
    its station from tick 4); a NoRoof cell sends them to take a roof off."""
    for W, station, needs in _station_worlds():
        with scene.open("ArchSmall", needs=needs) as s:
            n = len(W.game.log)
            got = s.stage(cast={"d": dict(kind="Colonist", at=(1, 1))}, station=station)
            log = W.game.log[n:]
            tools = [t for t, _a in log]
            roof = next(a for t, a in log if t == "jawa/set_roof_batch")
            rect = roof["ops"].split(":", 1)[1]
            for area in ("roof", "noroof"):
                must(("jawa/paint_area", {"area": area, "ops": rect, "value": False}) in log,
                     "the station %s stayed in the %s area: %s" % (rect, area, [x for x in log if x[0] == "jawa/paint_area"]))
            last = max(i for i, t in enumerate(tools) if t == "jawa/paint_area")
            must(tools.index("jawa/destroy_batch") < tools.index("jawa/paint_area") and last < tools.index("jawa/spawn_pawn"),
                 "the areas were cleared out of order: %s" % tools)
            did = " ".join(got.receipt.did)
            must(all("out of the %s area" % a in did for a in ("roof", "noroof")), "the receipt does not say both areas were cleared: %s" % did)
    for plant in ({"roof": 3}, {"noroof": 1}):
        W = world()
        W.game.area_stuck = plant                           # planted: cells that stay in the area after the clear
        with scene.open("ArchSmall") as s:
            e = faulted("NO_CLEAN_STATION", s.stage, cast={"d": dict(kind="Colonist", at=(1, 1))}, station=(5, 5, 8, 8))
            must("the %s area" % list(plant)[0] in e.detail, "the fault does not name the area: %s" % e)
            must("jawa/spawn_pawn" not in [t for t, _a in W.game.log], "a pawn was staged over a station still in the area")


def run(tests):
    good = 0
    for t in tests:
        try:
            t()
            good += 1
            print("ok    " + t.__name__)
        except Exception as e:  # noqa: BLE001 - a test that dies is a failure with its cause, never a skip
            print("FAIL  %s: %s: %s" % (t.__name__, type(e).__name__, e))
    return good


FACTION_DIALOG = {"type": "VEF.Factions.Dialog_NewFactionSpawning", "forcePause": True, "buttons": ["Spawn", "Do nothing", "Don't ask for this faction again"]}


def test_load_answers_the_known_load_windows_only():
    """A save made before a mod's factions existed opens VEF's Dialog_NewFactionSpawning once per missing faction (live on ArchBig
    2026-11-25: the storeroom-pit fixture under the Knockback small list; the calm then refused NOT_CALM force_pause_windows). The load
    gives each one its approved answer, "Don't ask for this faction again" (the answer the save keeps), and says so; a window with no approved answer stays open for the calm to refuse.
    The windows open a few frames after the load returns (live: the first answer, made at the load's return, found none)."""
    W = world()
    W.game.saves.append("RM_TestSite_river")
    W.game.load_windows = [dict(FACTION_DIALOG, ID=7), dict(FACTION_DIALOG, ID=8)]
    with scene.open("ArchSmall", needs={"map": "RM_TestSite_river"}) as s:
        did = s.opened[3]["did"]
    must(W.game.windows == [] and getattr(W.game, "clicked", []) == ["Don't ask for this faction again"] * 2, "windows %s clicked %s" % (
        W.game.windows, getattr(W.game, "clicked", None)))
    must(any("answered 2 load window" in x and "Don't ask for this faction again" in x for x in did), "the settle does not say what it answered: %s" % did)
    W = world()                                     # VEF's own order: the next window opens only as one is answered
    W.game.saves.append("RM_TestSite_river")
    W.game.load_windows = [dict(FACTION_DIALOG, ID=7), dict(FACTION_DIALOG, ID=8), dict(FACTION_DIALOG, ID=11)]
    W.game.load_windows_one_at_a_time = True
    with scene.open("ArchSmall", needs={"map": "RM_TestSite_river"}) as s:
        did = s.opened[3]["did"]
    must(W.game.windows == [] and getattr(W.game, "clicked", []) == ["Don't ask for this faction again"] * 3, "one at a time: windows %s clicked %s" % (
        W.game.windows, getattr(W.game, "clicked", None)))
    must(any("answered 3 load window" in x for x in did), "one at a time: the settle says %s" % did)
    W = world()
    W.game.saves.append("RM_TestSite_river")
    W.game.load_windows = [{"ID": 9, "type": "Dialog_MessageBox", "forcePause": True, "buttons": ["OK"]}]
    with scene.open("ArchSmall", needs={"map": "RM_TestSite_river"}) as s:
        pass
    must([w["ID"] for w in W.game.windows] == [9] and not getattr(W.game, "clicked", None), "an unknown window was touched")


def test_lock_child_env_names_no_dropped_variable():
    """A Windows driver takes the lock through a WSL child. A variable it drops must leave WSLENV too: WSL passes a name that WSLENV
    lists and the parent lacks as an EMPTY value, and an empty RIMFLOW_DRIVER_LOCK reads as "no lock path" for ArchBig (seen live
    2026-11-24: scene.open on ArchBig refused COULD_NOT_LOOK while ArchSmall took its lock)."""
    env = {"WSLENV": "RM_GAME_INSTANCE:RM_GAME_USERDATA/p:GABP_TOKEN:RIMFLOW_DRIVER_LOCK/p:RM_INSTANCES_ROOT/p", "RIMFLOW_DRIVER_LOCK": "x",
           "RM_GAME_INSTANCE": "b", "RM_INSTANCES_ROOT": "D:\\i", "RM_SCENE_GEN": "4", "PATH": "p"}
    out = scene_world.lock_child_env(env, "RM_SCENE_GEN")
    assert "RIMFLOW_DRIVER_LOCK" not in out and "RM_GAME_INSTANCE" not in out and "RM_SCENE_GEN" not in out, out
    names = [w.split("/")[0] for w in out["WSLENV"].split(":") if w]
    assert "RIMFLOW_DRIVER_LOCK" not in names and "RM_GAME_INSTANCE" not in names, names
    assert "RM_INSTANCES_ROOT" in names and "GABP_TOKEN" in names and out["PATH"] == "p", out


def test_review_scene_open_lost_reply_keeps_cleanup():
    W = world(run_until=True)
    hand = W.game._session

    def lost(args):
        result = hand(args)
        if args["action"] == "open":
            raise scene.ReplyLost("reply lost after opening")
        return result

    W.game._session = lost
    faulted("COULD_NOT_LOOK", scene.open, "ArchSmall")
    must(untouched(W) is None, "the orphaned session record is still present")


def test_review_cleanup_continues_after_station_refusal():
    W, s = opened(world(run_until=True), calm="standard")
    s._stations = ["removed"]
    with patch.object(scene.names, "put_back_stations", side_effect=ValueError("replaced plan")):
        faulted("CLOSE_INCOMPLETE", s.close)
    must(untouched(W) is None and s.bridge.closed, "station cleanup stopped the other cleanup")


def test_review_run_transport_fault_has_receipt():
    W, s = opened(world(run_until=True))
    W.game.fail["jawa/session"] = "status did not answer"
    e = faulted("COULD_NOT_LOOK", s.run, 20, limit=200)
    must(e.receipt.entry["name"] == "s.run", "the failed run has no receipt")


def test_review_receipt_write_failure_releases_open_and_attach():
    for connect in (scene.open, scene.attach):
        W = world(run_until=True) if connect is scene.open else dead_driver()[0]
        with patch.object(W, "save", side_effect=OSError("disk full")):
            try:
                connect("ArchSmall")
            except OSError:
                pass
            else:
                raise AssertionError("expected the receipt write to fail")
        must(untouched(W) is None, "the missing receipt orphaned the session")


def test_review_end_session_recovers_unmarked_session_and_drains():
    W, _ = dead_driver()
    W.game.env.clear()
    hand = W.game._session
    polls = 0

    def draining(args):
        nonlocal polls
        if args["action"] == "abort":
            W.game.session["stage"] = "closing"
        if W.game.session and W.game.session["stage"] == "closing":
            polls += 1
            if polls >= 3:
                W.game.session["stage"] = "aborted"
        return hand({"action": "state"})

    W.game.session["leaseEnded"] = True
    W.game._session = draining
    must(scene.end_session("ArchSmall") == 0 and polls >= 3 and W.lock is None,
         "an unmarked companion session was not drained")


# ------------------------------------------------------------------ the marks the scene verdict ledger reads (scene_judge.MARKS)
# a green run's deviation record as the real companion wrote it on every s.run receipt (Ignition pass 6, 2026-12-04,
# run 20261204T063151_dn_turn_north_ArchSmall_32152): before the marks, every accept run of every mod read NOT COUNTED
GREEN_RECORD = {"clean": True, "differsFromDefault": [], "entries": [], "overlay": "none", "processDirty": False,
                "saveDirty": False, "spoiled": False, "stationDirty": False, "tainted": False}
STAGE_SAVE = "RM_Stage_ArchSmall_settlement"


def marked_run(speed="Normal", record=GREEN_RECORD, stage="settlement", dlls=True):
    """-> (the s.run receipt as saved in receipts.jsonl, its Receipt) of one run on a fake game whose companion gives `record`,
    on the save STAGE_SAVE made by stage_map.py as a `stage` map (None: a save that no stage file names)."""
    import scene_stations as ST
    W = world(run_until=True)
    W.game.companion_deviation = None if record is None else dict(record)
    W.game.saves.append(STAGE_SAVE)
    if stage:
        W.stage_made(STAGE_SAVE, ST.Stage(STAGE_SAVE, stage, (250, 250)).to_json())
    if not dlls:        # the mod's source folder gave no readable DLL list: its loaded code was not compared
        W.wanted_rows["FlowWorks"] = ("FlowWorks", "mandrake.rm.flowworks", None, None)
    s = scene.open("ArchSmall", needs={"mods": ["FlowWorks"], "map": STAGE_SAVE})
    rec = s.run(until=20, limit=200, speed=speed).receipt
    saved = [json.loads(x) for p, t in W.files.items() if p.endswith("receipts.jsonl") for x in t.splitlines() if x.strip()]
    runs = [x for x in saved if x["entry"]["name"] == "s.run"]
    must(len(runs) == 1, "one s.run receipt is saved, not %d" % len(runs))
    return runs[0], rec


def _verdicts():
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "rimflow"))
    import scene_verdicts
    return scene_verdicts


def t_a_run_receipt_carries_the_marks_it_measured():
    line, rec = marked_run()
    want = {"overlay": "none", "tainted": False, "arm": "reference", "build_kind": "RELEASE", "map_kind": "settlement"}
    for k, v in want.items():
        must(line.get(k) == v, "the saved s.run receipt reads %s=%r, want %r: %s" % (k, line.get(k), v, sorted(line)))
        must(rec.as_dict().get(k) == v, "the returned receipt reads %s=%r, want %r" % (k, rec.as_dict().get(k), v))
    must("compared" not in line, "a run that no comparison read carries compared=%r" % line.get("compared"))
    SV = _verdicts()
    # what scene_judge.ledger_append copies onto the ledger line: the marks at the receipt's top level, and its stamps
    copied = dict({k: line[k] for k in ("overlay", "tainted", "arm", "compared", "build_kind", "map_kind") if k in line},
                  stamps=line["stamps"])
    must(SV.bar_refusal(copied) is None, "a clean green run's marks are refused: %s" % SV.bar_refusal(copied))


def t_a_mark_nobody_measured_is_left_out():
    SV = _verdicts()
    line, _ = marked_run(speed="Fast")
    must(line.get("arm") == "fast", "a Fast run's arm reads %r" % line.get("arm"))
    must(str(SV.bar_refusal(dict(line, stamps=[]))).startswith("NOT COUNTED: arm fast"), "an uncompared Fast run counts")
    line, _ = marked_run(record=None)
    must("overlay" not in line and "tainted" not in line, "a companion with no record still gave overlay/tainted: %s" % sorted(line))
    line, _ = marked_run(dlls=False)
    must("build_kind" not in line, "a run whose loaded code was not compared reads build_kind %r" % line.get("build_kind"))
    line, _ = marked_run(stage=None)
    must("map_kind" not in line, "a save that no stage file names reads map_kind %r" % line.get("map_kind"))
    line, _ = marked_run(stage="pocket")
    must(line.get("map_kind") == "pocket", "a pocket stage reads map_kind %r" % line.get("map_kind"))
    line, _ = marked_run(record=dict(GREEN_RECORD, tainted=True, clean=False))
    must(line.get("tainted") is True and "TUNED" in line["stamps"], "a tainted record reads tainted=%r stamps %s" % (
        line.get("tainted"), line["stamps"]))


def t_an_absent_stage_record_leaves_no_diagnostic():
    line, _ = marked_run(stage=None)
    must("map_kind" not in line, "an absent stage record gave a map kind")
    must(not any("stage file" in msg for msg in line["could_not_look"]),
         "an absent stage record was reported unreadable")


def t_an_unreadable_stage_record_is_reported():
    for reading in (PermissionError("stage file access denied"), "", "null", '{"schema": -1}'):
        reader = scene_world.RealWorld()
        effect = reading if isinstance(reading, PermissionError) else None
        contents = None if effect is not None else io.StringIO(reading)
        with patch.object(F.FakeWorld, "stage_state", reader.stage_state), \
                patch.object(reader, "_stage_path", return_value="live-stage.json"), \
                patch.object(scene_world, "open", create=True, side_effect=effect, return_value=contents):
            line, _ = marked_run()
        must("map_kind" not in line, "an unreadable stage record gave a map kind")
        receipts = [json.loads(row) for path, data in scene.WORLD.files.items()
                    if path.endswith("receipts.jsonl") for row in data.splitlines() if row.strip()]
        opened = next(row for row in receipts if row["entry"]["name"] == "scene.open")
        for row in (opened, line):
            must(any("stage file" in msg and "could not be read" in msg for msg in row["could_not_look"]),
                 "%s did not report the stage read failure for %r" % (row["entry"]["name"], reading))


def trace_line(run, seq):
    return json.dumps(dict(kind="scene", run=run, seq=seq), separators=(",", ":")) + "\n"


def t_trace_append_does_not_read_completed_history_again():
    from pathlib import Path

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "tps_stamp_writer_1.jsonl"
        path.write_text("".join(trace_line("old", seq) for seq in range(100)), encoding="utf-8")
        world = scene_world.RealWorld()
        must(len(world.read_trace(folder, "writer", "old")) == 100, "old trace is incomplete")
        with path.open("a", encoding="utf-8") as stream:
            stream.write(trace_line("new", 0))
        with patch.object(scene_world.json, "loads", wraps=json.loads) as parse:
            rows = world.read_trace(folder, "writer", "new")
            must([row["seq"] for row in rows] == [0], "new trace is incomplete")
            must(parse.call_count <= 1, "completed trace history was parsed again")
            must(world.read_trace(folder, "writer", "new") == rows, "polling changed the trace")
            must(parse.call_count <= 1, "polling parsed rows that had already been read")
        must(len(world.read_trace(folder, "writer", "old")) == 100, "old trace could not be replayed")


class _RefusingDrive:
    """open() of scene_world, with the drive's refusal planted: the n-th read or write of the files it opens raises
    OSError ENOMEM, as a 9p read or write of /mnt/c and /mnt/d does while the kernel cannot hand out its 64 kB buffer
    ('page allocation failure: order:4' in p9_fcall_init: 22 python reads, writes and listings in 2.7 h on Archmagi,
    2026-12-13; a range visit lost a check to 'jawa/safe_advance: OSError: [Errno 12] Cannot allocate memory')."""

    def __init__(self, refuse_at, times=1, err=12, half_write=False):
        self.refuse_at, self.times, self.err, self.half_write = set(refuse_at), times, err, half_write
        self.ops, self.refused = 0, 0

    def _op(self):
        self.ops += 1
        if self.ops in self.refuse_at or (self.refused and self.refused < self.times):
            self.refused += 1
            raise OSError(self.err, os.strerror(self.err))

    def __call__(self, path, mode="r", **kw):
        drive, real = self, open(path, mode, **kw)

        class Stream:
            def __enter__(self): return self
            def __exit__(self, *a): real.close()
            def seek(self, *a): return real.seek(*a)
            def read(self, *a):
                drive._op()
                return real.read(*a)
            def __iter__(self):
                for line in real:
                    drive._op()
                    yield line
            def write(self, text):
                if drive.half_write and drive.ops + 1 in drive.refuse_at:
                    real.write(text[:len(text) // 2]); real.flush()
                drive._op()
                return real.write(text)
        return Stream()


def t_a_drive_refusal_is_waited_out():
    _a_trace_read_that_the_drive_refuses_once_is_read_again_whole()
    _a_file_write_that_the_drive_refuses_once_is_written_again_whole()


def _a_trace_read_that_the_drive_refuses_once_is_read_again_whole():
    from pathlib import Path

    def world_of(folder):
        path = Path(folder) / "tps_stamp_writer_1.jsonl"
        path.write_text("".join(trace_line("old", seq) for seq in range(40)) + "".join(trace_line("new", seq) for seq in range(40, 60)),
                        encoding="utf-8")
        return scene_world.RealWorld(), path

    waits = []
    with patch.object(scene_world.time, "sleep", waits.append):
        # a first read of the file, refused at each of its lines in turn
        for at in (1, 2, 17, 41, 60):
            with tempfile.TemporaryDirectory() as folder:
                world, _ = world_of(folder)
                with patch.object(scene_world, "open", _RefusingDrive([at]), create=True):
                    rows = world.read_trace(folder, "writer", "new")
                must([r["seq"] for r in rows] == list(range(40, 60)), "a read refused at line %d gave %s" % (at, [r["seq"] for r in rows]))
                must([r["seq"] for r in world.read_trace(folder, "writer", "old")] == list(range(40)), "after a refusal at line %d the other run is not whole" % at)
        # a read of an indexed run (the span read), and of rows appended since, each refused once
        for at in (1, 2, 3):
            with tempfile.TemporaryDirectory() as folder:
                world, path = world_of(folder)
                must(len(world.read_trace(folder, "writer", "old")) == 40, "the first read is not whole")
                with path.open("a", encoding="utf-8") as stream:
                    stream.write("".join(trace_line("new", seq) for seq in range(60, 65)))
                with patch.object(scene_world, "open", _RefusingDrive([at]), create=True):
                    rows = world.read_trace(folder, "writer", "new")
                must([r["seq"] for r in rows] == list(range(40, 65)), "an indexed run refused at read %d gave %s" % (at, [r["seq"] for r in rows]))
        must(waits and all(w > 0 for w in waits), "a refused read was not waited out: %s" % waits)
        # a drive that goes on refusing is could-not-look, by name; another error of the drive is not waited out
        with tempfile.TemporaryDirectory() as folder:
            world, _ = world_of(folder)
            with patch.object(scene_world, "open", _RefusingDrive([1], times=10 ** 6), create=True):
                try:
                    world.read_trace(folder, "writer", "new")
                    must(False, "a drive that refuses every read gave rows")
                except scene.Fault as e:
                    must(e.name == "COULD_NOT_LOOK" and "ENOMEM" in str(e.detail), "a drive that refuses every read: %s %s" % (e.name, e.detail))
            n = len(waits)
            with patch.object(scene_world, "open", _RefusingDrive([1], err=5), create=True):
                try:
                    world.read_trace(folder, "writer", "new")
                    must(False, "an input/output error gave rows")
                except OSError as e:
                    must(e.errno == 5 and len(waits) == n, "an input/output error was waited out or renamed: %s" % e)


def _a_file_write_that_the_drive_refuses_once_is_written_again_whole():
    waits = []
    with patch.object(scene_world.time, "sleep", waits.append), tempfile.TemporaryDirectory() as folder:
        world = scene_world.RealWorld()
        whole = os.path.join(folder, "trace.jsonl")
        with patch.object(scene_world, "open", _RefusingDrive([1], half_write=True), create=True):
            world.save(whole, "one\ntwo\n")
        must(open(whole).read() == "one\ntwo\n", "a refused whole write left %r" % open(whole).read())
        book = os.path.join(folder, "receipts.jsonl")
        world.save(book, '{"n": 1}\n', append=True)
        with patch.object(scene_world, "open", _RefusingDrive([1], half_write=True), create=True):
            world.save(book, '{"n": 2}\n', append=True)
        must(open(book).read() == '{"n": 1}\n{"n": 2}\n', "a refused append left %r" % open(book).read())
        must(len(waits) == 2, "the two refused writes were waited out %d time(s)" % len(waits))
        with patch.object(scene_world, "open", _RefusingDrive([1], times=10 ** 6), create=True):
            try:
                world.save(book, '{"n": 3}\n', append=True)
                must(False, "a drive that refuses every write wrote")
            except OSError as e:
                must(e.errno == 12, "a drive that refuses every write: %s" % e)
        must(open(book).read() == '{"n": 1}\n{"n": 2}\n', "a write that never passed left a part: %r" % open(book).read())


def t_trace_scene_breach_keeps_its_payload_kind():
    from pathlib import Path

    # The writer envelopes scene rows with kind=scene, then a breach carries
    # its own kind field. The breach is part of the contiguous scene trace.
    breach = '{"kind":"scene","run":"run","seq":2,"rec":"breach","kind":"mental_held"}\n'
    with tempfile.TemporaryDirectory() as folder:
        p = Path(folder) / "tps_stamp_writer_1.jsonl"
        p.write_text(trace_line("run", 1) + breach + trace_line("run", 3), encoding="utf-8")
        world = scene_world.RealWorld()
        rows = world.read_trace(folder, "writer", "run")
        must([row["seq"] for row in rows] == [1, 2, 3], "the breach left a gap in the trace")
        must(rows[1]["kind"] == "mental_held", "the breach lost its payload kind")


def t_trace_poll_keeps_partial_rows_and_follows_rotation():
    from pathlib import Path

    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as other:
        path = Path(folder) / "tps_stamp_writer_1.jsonl"
        rolled = Path(folder) / "tps_stamp_writer_2.jsonl"
        partial = trace_line("run", 3)
        path.write_text(trace_line("run", 1) + partial[:24], encoding="utf-8")
        world = scene_world.RealWorld()

        def seqs(folder=folder, writer="writer"):
            return [row["seq"] for row in world.read_trace(folder, writer, "run")]

        must(seqs() == [1], "a partial scene line was reported")
        with path.open("a", encoding="utf-8") as stream:
            stream.write(partial[24:] + '{"kind":"scene",malformed}\n')
        rolled.write_text(trace_line("run", 2), encoding="utf-8")
        must(seqs() == [1, 2, 3], "the completed line or the new segment was lost")
        (Path(folder) / "tps_stamp_second_1.jsonl").write_text(trace_line("run", 9), encoding="utf-8")
        (Path(other) / path.name).write_text(trace_line("run", 10), encoding="utf-8")
        must(seqs(writer="second") == [9] and seqs(other) == [10], "trace readers mixed writers or folders")
        path.write_text(trace_line("run", 4), encoding="utf-8")
        must(seqs() == [2, 4], "truncating a segment retained old rows")
        replacement = Path(folder) / "replacement"
        replacement.write_text(trace_line("run", 5) + trace_line("run", 6), encoding="utf-8")
        replacement.replace(path)
        must(seqs() == [2, 5, 6], "replacing a segment retained old rows")
        path.write_text("".join(trace_line("run", seq) for seq in [7, 8, 9]), encoding="utf-8")
        must(seqs() == [2, 7, 8, 9], "rewrite and grow was mistaken for an append")
        rolled.unlink()
        must(seqs() == [7, 8, 9], "removed segments contributed rows")


def t_act_explode_sends_explosion_at():
    """s.act.explode sends jawa/explosion_at inside jawa/act_batch with no EXPLORED stamp and refuses invalid arguments."""
    W, s = opened(world(run_until=True))
    e = s.act.explode((10, 12), radius=2.9, kind="Bomb", amount=1, weapon="Gun_Revolver", projectile="Bullet_Revolver", name="boom")
    must(e.accepted and e.verb == "explode" and e.name == "boom", "explode effect: %r" % (e,))
    must("EXPLORED" not in e.receipt.stamps, "explode must not stamp EXPLORED: %s" % e.receipt.stamps)
    batch = [json.loads(a["acts"]) for t, a in W.game.log if t == "jawa/act_batch"][-1]
    must(len(batch) == 1 and batch[0]["tool"] == "jawa/explosion_at", "tool: %s" % batch)
    args = batch[0]["args"]
    must(args["at"] == "10,12" and args["radius"] == 2.9 and args["damType"] == "Bomb" and args["damAmount"] == 1
         and args["weapon"] == "Gun_Revolver" and args["projectile"] == "Bullet_Revolver", "args: %s" % args)
    refused("BAD_ARGS", s.act.explode, "10,12", 2.9)
    refused("BAD_ARGS", s.act.explode, (10, 12), 0)
    refused("BAD_ARGS", s.act.explode, (10, 12), 2.9, kind="")


def t_act_tune_writes_settings_and_extensions():
    """s.act.tune writes a mod setting or a DefModExtension as the session's driver through jawa/act_batch with no EXPLORED stamp."""
    W, s = opened(world(run_until=True))
    e1 = s.act.tune("setting:RimMandrake.ExplosiveKnockback.RimMandrakeExplosiveKnockbackSettings.showFireAndFlash", False)
    e2 = s.act.tune("ext:ThingDef/Gun_Revolver/RimMandrake.ExplosiveKnockback.RM_KnockbackExtension", {"force": 2.5})
    e3 = s.act.tune("ext:ThingDef/Gun_Revolver/RimMandrake.ExplosiveKnockback.RM_KnockbackExtension", None)
    must(e1.accepted and e2.accepted and e3.accepted, "tune effects: %r %r %r" % (e1, e2, e3))
    must(all("EXPLORED" not in e.receipt.stamps for e in (e1, e2, e3)), "tune must not stamp EXPLORED")
    batches = [json.loads(a["acts"])[0] for t, a in W.game.log if t == "jawa/act_batch"][-3:]
    must(batches[0]["tool"] == "jawa/mod_settings_field"
         and batches[0]["args"] == {"typeName": "RimMandrake.ExplosiveKnockback.RimMandrakeExplosiveKnockbackSettings",
                                    "action": "set", "field": "showFireAndFlash", "value": "False", "driver": s.id},
         "setting args: %s" % batches[0])
    must(batches[1]["tool"] == "jawa/def_mod_extension"
         and batches[1]["args"] == {"defType": "ThingDef", "defName": "Gun_Revolver", "action": "add",
                                    "typeName": "RimMandrake.ExplosiveKnockback.RM_KnockbackExtension",
                                    "fields": '{"force": 2.5}', "driver": s.id},
         "ext add args: %s" % batches[1])
    must(batches[2]["tool"] == "jawa/def_mod_extension"
         and batches[2]["args"] == {"defType": "ThingDef", "defName": "Gun_Revolver", "action": "remove",
                                    "typeName": "RimMandrake.ExplosiveKnockback.RM_KnockbackExtension",
                                    "driver": s.id},
         "ext remove args: %s" % batches[2])
    refused("BAD_ARGS", s.act.tune, "plain.field", True)
    refused("BAD_ARGS", s.act.tune, "setting:NoDot", True)
    refused("BAD_ARGS", s.act.tune, "ext:ThingDef/Gun_Revolver/RM_Ext", 123)


def t_a_humanlike_cast_is_the_fixed_cast():
    """s.stage gives each humanlike cast pawn the fixed cast (scene_cast.py: two backstories that disable no work, age 30,
    read back), never a random colonist whose backstory or age disables the work the scene orders (LeaningScrub visit 1,
    Steve1 2026-12-13: ChildStar74 disabled Hauling; a cast teenager). story='random' keeps the generated pawn; an animal
    gets no backstory; a work type that stays disabled is a staging fault."""
    import scene_cast
    W, s = opened(world(run_until=True))
    with s:
        n = len(W.game.log)
        s.stage(cast={"w": dict(kind="Colonist", at=(5, 5)), "r": dict(kind="Colonist", at=(6, 5), story="random"),
                      "m": dict(kind="Muffalo", at=(7, 5), faction="none")}, station=(2, 2, 10, 10))
        log = W.game.log[n:]
        stories = [a for t, a in log if t == "jawa/set_pawn_backstory"]
        must(len(stories) == 1 and stories[0].get("childhood") == scene_cast.KNOWN_GOOD["childhood"]
             and stories[0].get("adulthood") == scene_cast.KNOWN_GOOD["adulthood"],
             "the humanlike cast did not get the fixed backstory once (random and animal none): %s" % stories)
        ages = [a for t, a in log if t == "jawa/set_pawn_age"]
        must(len(ages) == 1 and ages[0].get("biologicalYears") == float(scene_cast.AGE_YEARS), "no fixed age: %s" % ages)
        refused("BAD_ARGS", s.stage, cast={"x": dict(kind="Colonist", at=(8, 8), story="any")}, station=(2, 2, 10, 10))
    W, s = opened(world(run_until=True))
    real = W.game._do

    def stuck(tool, a):
        if tool == "jawa/set_pawn_backstory":
            return {"success": True, "disabledWorkTypes": ["Hauling"]}
        if tool == "jawa/pawn_traits":
            return {"success": True, "traits": []}
        return real(tool, a)
    W.game._do = stuck
    with s:
        e = faulted("STAGING_FAULT", s.stage, cast={"w": dict(kind="Colonist", at=(5, 5))}, station=(2, 2, 10, 10))
        must("still has disabled work types ['Hauling']" in str(e), "a stuck disabled work type was not a staging fault: %s" % e)


def t_act_draft_fire_excavate_vent_gas_and_counts():
    """s.act.draft, fire, excavate, vent_gas, job(count=) and place(count=) route through jawa/act_batch with no EXPLORED stamp."""
    W, s = opened(world(run_until=True))
    s.stage(cast={"p": dict(kind="Colonist", at=(5, 5))}, station=(2, 2, 10, 10))
    e_draft = s.act.draft("p", drafted=True)
    e_fire = s.act.fire("extinguish", (20, 20, 10, 10))
    e_exc = s.act.excavate((28, 26), deepen=4, water_m=-1)
    e_seed = s.act.vent_gas("seed", at=(25, 26), radius=2, amount=250)
    e_clr = s.act.vent_gas("clear")
    e_job = s.act.job("p", "HaulToCell", target="thing:Steel1", cell=(28, 32), count=20)
    e_plc = s.act.place("Steel", at=(28, 26), count=20)
    for e in (e_draft, e_fire, e_exc, e_seed, e_clr, e_job, e_plc):
        must(e.accepted and "EXPLORED" not in e.receipt.stamps, "act failed or explored: %r %s" % (e, e.receipt.stamps))
    batches = [json.loads(a["acts"])[0] for t, a in W.game.log if t == "jawa/act_batch"][-7:]
    must(batches[0]["tool"] == "jawa/set_draft" and batches[0]["args"]["drafted"] is True, "draft: %s" % batches[0])
    must(batches[1]["tool"] == "jawa/map_fire" and batches[1]["args"] == {"action": "extinguish", "rect": "20,20,10,10", "fireSize": 0.5},
         "fire: %s" % batches[1])
    must(batches[2]["tool"] == "jawa/flowworks_excavation_drive"
         and batches[2]["args"] == {"x": 28, "z": 26, "deepenLevels": 4, "fillInLevels": 0, "setBodyWaterM": -1.0},
         "excavate: %s" % batches[2])
    must(batches[3]["tool"] == "jawa/static_call"
         and batches[3]["args"] == {"type": "RimMandrake.Cauldron.RM_MapComponent_VentGas", "method": "SeedCloud", "args": "current|25,0,26|2|250"},
         "vent_gas seed: %s" % batches[3])
    must(batches[4]["tool"] == "jawa/static_call"
         and batches[4]["args"] == {"type": "RimMandrake.Cauldron.RM_MapComponent_VentGas", "method": "ClearOf", "args": "current"},
         "vent_gas clear: %s" % batches[4])
    must(batches[5]["tool"] == "jawa/ordered_job" and batches[5]["args"]["count"] == 20 and batches[5]["args"]["targetAId"] == "Steel1",
         "job count: %s" % batches[5])
    must(batches[6]["tool"] == "jawa/spawn_batch" and batches[6]["args"]["ops"] == "Steel:28,26,20",
         "place count: %s" % batches[6])
    refused("BAD_ARGS", s.act.draft, "p", drafted="yes")
    refused("BAD_ARGS", s.act.fire, "burn", (20, 20, 10, 10))
    refused("BAD_ARGS", s.act.excavate, (28, 26), deepen=-1)
    refused("BAD_ARGS", s.act.vent_gas, "seed")
    refused("BAD_ARGS", s.act.job, "p", "HaulToCell", target="thing:Steel1", cell=(28, 32), count=0)
    refused("BAD_ARGS", s.act.place, "Steel", at=(28, 26), count=0)


def t_act_damage_allows_explicit_player_target():
    """s.act.damage targets one explicit thingId and sends allowColonists=True so player animals/pawns are not skipped."""
    W, s = opened(world(run_until=True))
    s.stage(cast={"muff": dict(kind="Muffalo", at=(28, 26), faction="player")})
    s.act.damage("muff", 1000, kind="ExecutionCut")
    batches = [json.loads(a["acts"])[0] for t, a in W.game.log if t == "jawa/act_batch"]
    dmg = [b for b in batches if b["tool"] == "jawa/damage"]
    must(len(dmg) == 1 and dmg[0]["args"].get("allowColonists") is True and dmg[0]["args"].get("damageDef") == "ExecutionCut",
         "damage act: %s" % dmg)


def t_focus_and_screen_shot_capture_without_explored():
    """s.focus jumps the camera and s.shot(..., screen=True) captures the game screen without stamping EXPLORED."""
    from PIL import Image
    W, s = opened()
    rec = s.focus((30, 26))
    must("EXPLORED" not in rec.stamps and W.game.camera == (30, 26), "focus: %s cam=%s" % (rec.stamps, W.game.camera))
    refused("BAD_ARGS", s.focus, "bad")
    with tempfile.TemporaryDirectory() as d:
        raw_path = os.path.join(d, "raw_screen.png")
        W.game.screen_path = raw_path
        W.game.make_screen = lambda path=raw_path: Image.new("RGB", (640, 480), (12, 34, 56)).save(path)
        W.picture_path = lambda run_dir, name, d=d: os.path.join(d, name + ".png")
        W.file_stamp = lambda p: (os.path.getsize(p), os.path.getmtime(p)) if os.path.isfile(p) else None
        sh = s.shot((26, 22, 9, 9), "pad_screen", screen=True)
        must(sh.fresh and os.path.isfile(sh.path) and "EXPLORED" not in sh.receipt.stamps, "screen shot: %r %s" % (sh, sh.receipt.stamps))
        must(not os.path.isfile(raw_path), "raw screenshot must be removed after crop")


def t_screen_shot_saves_its_crop_from_wsl():
    """On WSL the picture path is the game's Windows spelling (W.picture_path runs wslpath -w). The screen capture saved its
    crop with os.makedirs(os.path.dirname(path)), which is makedirs('') for 'D:\\...\\x.png' on Linux: Ignition's play-zoom
    hearth pictures read unread "FileNotFoundError: [Errno 2] No such file or directory: ''" (ArchBig 2026-12-15).
    The crop is saved at the local spelling of the same path; the Shot keeps the game's spelling, as an off-screen one does."""
    from PIL import Image
    import game_paths
    W, s = opened()
    with tempfile.TemporaryDirectory() as d:
        raw_path = os.path.join(d, "raw_screen.png")
        W.game.screen_path = raw_path
        W.game.make_screen = lambda path=raw_path: Image.new("RGB", (640, 480), (12, 34, 56)).save(path)
        local = lambda p, d=d: os.path.join(d, "pics", p.split("\\")[-1]) if p.startswith("Z:\\") else p
        W.picture_path = lambda run_dir, name: "Z:\\run\\" + name + ".png"
        W.file_stamp = lambda p: (os.path.getsize(local(p)), os.path.getmtime(local(p))) if os.path.isfile(local(p)) else None
        W.save = lambda p, text, **k: None
        with patch.object(game_paths, "win_to_wsl", local), patch.object(os, "name", "posix"):
            sh = s.shot((26, 22, 9, 9), "pad_screen_wsl", screen=True)
        must(sh.fresh and os.path.isfile(local(sh.path)) and sh.path.startswith("Z:\\"), "screen shot from WSL: %r" % (sh,))


def t_screen_shot_reads_a_raw_file_still_being_written():
    """The game writes its screenshot on its own thread; read from WSL mid-write, the raw file raised OSError [Errno 61]
    No data available, and Ignition's play-zoom hearth pictures read unread although the full picture landed a moment
    later (ArchBig 2026-12-15 11:48). The raw file is read again until it reads whole, inside SCREEN_WAIT."""
    from PIL import Image
    import builtins
    W, s = opened()
    with tempfile.TemporaryDirectory() as d:
        raw_path = os.path.join(d, "raw_screen.png")
        W.game.screen_path = raw_path
        W.game.make_screen = lambda path=raw_path: Image.new("RGB", (640, 480), (12, 34, 56)).save(path)
        W.picture_path = lambda run_dir, name, d=d: os.path.join(d, name + ".png")
        W.file_stamp = lambda p: (os.path.getsize(p), os.path.getmtime(p)) if os.path.isfile(p) else None
        real_open, failed = builtins.open, []

        def flaky_open(path, *a, **k):
            mode = a[0] if a else k.get("mode", "r")
            if str(path) == raw_path and "r" in mode and len(failed) < 2:
                failed.append(path)
                raise OSError(61, "No data available")
            return real_open(path, *a, **k)

        with patch.object(builtins, "open", flaky_open):
            sh = s.shot((26, 22, 9, 9), "pad_screen_mid_write", screen=True)
        must(len(failed) == 2 and sh.fresh and os.path.isfile(sh.path), "screen shot read mid-write: %r failed=%d" % (sh, len(failed)))


def t_a_short_run_is_read_soon():
    """A run of 30 ticks closes in about 50 ms at Superfast. The first status read of a run waited POLL_S (0.3 s), so the
    game stood paused 0.3 s for each of DirectSun's 690 herd-watch runs (208 s of 856 s, ArchBig 2026-12-14). The wait
    starts short and doubles up to POLL_S; a run that stays live is polled at POLL_S as before."""
    W, s = opened()
    W.game.script = {"state": "hit", "ticks": 20, "tracks": {}, "polls": 6}
    waits, sleep = [], W.sleep
    W.sleep = lambda t: (waits.append(t), sleep(t))
    r = s.run(until=20, limit=200)
    must(r.hit, "%r" % r)
    must(waits and waits[0] <= 0.05, "the first status read waited %s s" % (waits[:1],))
    must(max(waits) <= scene.POLL_S, "a wait over POLL_S: %s" % waits)
    must(waits[:4] == sorted(waits[:4]), "the waits do not grow: %s" % waits)


def t_a_run_reads_the_paused_game_once_before_it_starts():
    """Each s.run read the bridge status twice before its start: once in _begin (the receipt's tick_before) and again in _play
    (paused?, the start tick), with only a read of the live run between them, so the second answer could not differ. DirectSun's
    herd watch makes about 690 runs of 30 ticks in one rehearsal (2026-12-14), each with the game paused. The run reads the
    status once before its start, and still refuses a game that is not paused."""
    W, s = opened()
    W.game.script = {"state": "hit", "ticks": 20, "tracks": {}, "polls": 1}
    mark = len(W.game.log)
    r = s.run(until=20, limit=200)
    must(r.hit, "%r" % r)
    before = []
    for tool, a in W.game.log[mark:]:
        if tool in (scene_hands.RUN_UNTIL, scene_hands.SLICE) and a.get("action") == "start":
            break
        before.append(tool)
    n = before.count("rimbridge/get_bridge_status")
    must(n == 1, "the run read the bridge status %d times before its start: %s" % (n, before))


def t_scene_open_accepts_declared_interferers():
    """scene.open accepts needs['declared'] (site_watch declarations), validates its entries, and carries them to
    site.json so a scene that legitimately stages fires or its own game condition is not turned into ENVIRONMENT FAULT."""
    decl = [{"kind": "fire", "why": "the scene stages active grass fires for the walk"},
            {"kind": "condition", "def": "RM_SmokySky", "why": "the scene raises Ignition's smoky sky condition"}]
    W, s = opened(declared=decl)
    must(s._declared == decl, "s._declared not stored: %r" % (s._declared,))
    s.close()
    must(s.site_reading and s.site_reading.get("declared") == decl, "site_reading missing declared: %r" % (s.site_reading,))
    refused("BAD_ARGS", scene.open, "ArchSmall", needs={"declared": [{"kind": "fire", "why": "short"}]})
    refused("BAD_ARGS", scene.open, "ArchSmall", needs={"declared": "not-a-list"})


def t_calm_open_excludes_pre_calm_load_reading():
    """When scene.open applies a calm profile, site_watch's journal window starts after calm establishes the quiet site:
    a pre-calm rimworld/load_game_ready reading (where DebugSettings.enableStoryteller is still on before jawa/quiet_site
    calm runs) must not turn a quiet calmed session into BREACH (Steve1 Ignition walk rebuild Run 10, 2026-12-16).
    Guards: a post-calm breach, a breach in the verdict census, and a breach on a session opened without calm still read
    BREACH."""
    import site_watch as SW

    def wire_journal(W, port, skew=0.0):
        """Mirror RimBridge.call -> site_watch.after_call for load/pause/clock calls into this test's journal."""
        real_call = W.game.call

        def wrapped(tool, args):
            out = real_call(tool, args)
            if tool in SW.LOAD_TOOLS or tool in SW.REALTIME_TOOLS or tool in SW.CLOCK_TOOLS:
                rd = SW.census(lambda t, p: real_call(t, p), trigger=tool)
                if skew:
                    rd["at"] = rd["at"] + skew
                SW.append(port, rd)
            return out
        W.game.call = wrapped

    port = SW.port_of("ArchSmall")
    def reset_journal():
        jp = SW.journal_path(port)
        if os.path.exists(jp):
            os.remove(jp)

    # 1. Calmed open with a pre-calm load reading (storyteller=True before _calm, even with +0.5s clock skew) -> QUIET,
    #    and a subsequent post-calm reading on the same skewed clock is still included.
    W = world()
    reset_journal()
    save_name = W.game.saves[0]
    wire_journal(W, port, skew=0.5)
    s = scene.open("ArchSmall", needs={"map": save_name, "calm": "standard"})
    post = SW.census(lambda t, p: W.game.call(t, p), trigger="jawa/run_until")
    post["at"] = post["at"] + 0.5
    SW.append(port, post)
    s.close()
    must(s.site_reading and s.site_reading["state"] == SW.QUIET and not s.site_reading["breaches"]
         and s.site_reading["readings"] >= 2 and post["at"] >= s._site_since,
         "pre-calm load reading spoiled a quiet calmed session or dropped post-calm reading: %r" % (s.site_reading,))

    # 2. Stays green: a post-calm breach (storyteller turning back on during a run) still reads BREACH.
    W2 = world()
    reset_journal()
    wire_journal(W2, port)
    s2 = scene.open("ArchSmall", needs={"map": save_name, "calm": "standard"})
    W2.game.calm_on = False
    SW.append(port, SW.census(lambda t, p: W2.game.call(t, p), trigger="jawa/run_until"))
    W2.game.calm_on = True
    s2.close()
    must(s2.site_reading and s2.site_reading["state"] == SW.BREACH
         and any(b.get("kind") == "storyteller" and b.get("trigger") == "jawa/run_until"
                 for b in s2.site_reading["breaches"]),
         "post-calm storyteller breach was missed: %r" % (s2.site_reading,))

    # 3. Stays green: an uncalmed session (calm=None) still breaches on storyteller=True from its _load reading.
    W3 = world()
    reset_journal()
    wire_journal(W3, port)
    s3 = scene.open("ArchSmall", needs={"map": save_name})
    s3.close()
    must(s3.site_reading and s3.site_reading["state"] == SW.BREACH
         and any(b.get("kind") == "storyteller" and b.get("trigger") == "rimworld/load_game_ready"
                 for b in s3.site_reading["breaches"]),
         "uncalmed session missed storyteller breach at load: %r" % (s3.site_reading,))


def main():
    ticket = [test_open_refuses_unknown_game, test_open_refuses_game_held, test_open_refuses_owner_hold, test_open_refuses_session_open,
              test_open_refuses_mod_not_loaded, test_open_refuses_wrong_build, test_open_refuses_canonical_save, test_open_refuses_fixture_missing,
              test_open_phase_report_names_refusing_phase_and_what_was_put_back, test_open_receipt_build_comes_from_game,
              test_run_refuses_no_limit, test_run_refuses_game_running, test_run_refuses_run_active, test_run_refuses_unrecorded_value,
              test_run_refuses_bad_path, test_run_refuses_session_closed, test_run_unreadable_value_stops_as_unknown,
              test_run_lost_reply_is_recovered_by_request_id, test_raw_undeclared_tool_marks_the_process_and_a_new_session_carries_it,
              test_accept_refuses_a_dirty_tree_and_an_older_layer, test_explore_run_is_explored,
              test_help_prints_ten_names_and_each_built_page_matches_its_signature]
    more = [t_wsl_calls_pass_no_shell, t_wsl_reaches_the_bridge_through_a_relay, test_windows_scene_selftest_does_not_open_relay_pipes,
            test_open_unreadable_hold_store_does_not_inherit_a_take, t_a_refusal_changes_nothing, t_accept_game_names_the_free_game, t_accept_ignores_the_mod_ledger, test_open_refuses_owner_hold_under_an_inherited_take,
            test_run_unreadable_thing_target_stops_as_unknown, test_run_lost_reply_passes_the_pending_guard,
            test_run_true_at_start_plays_no_tick, test_run_limit_is_not_a_hit, test_fake_run_limit_before_first_track_sample, test_run_dead_member_stays_in_group_as_gone,
            test_run_stalled_clock_is_cancelled, test_run_bind_refusal_is_by_name, test_raw_refuses_unknown_tool, test_raw_refuses_bad_args,
            test_raw_refuses_session_closed, test_raw_refuses_life_cycle_tool, test_raw_changing_call_stamps_explored,
            test_raw_undeclared_tool_is_treated_as_changing, test_raw_call_is_in_the_trace, test_raw_batch_arguments_are_in_the_trace,
            test_raw_call_without_a_mark_is_not_made,
            test_lock_that_could_not_be_read_is_a_fault, test_trace_that_is_not_whole, test_game_that_ran_on, test_close_puts_back_also_after_an_error,
            test_close_waits_for_the_session_writer, test_session_of_another_is_lost_not_used, test_end_session_ends_a_dead_driver_only,
            test_end_session_leaves_the_dead_drivers_calm_profile,
            test_attach_refuses_no_session, test_attach_refuses_driver_alive, test_attach_refuses_owner_hold, test_attach_refuses_unknown_game,
            test_attach_pauses_a_running_game, test_attach_then_run_is_refused, test_abort_writes_closing_record,
            test_open_takes_a_headless_game_by_its_name,
            test_names_not_built_say_so, test_tools_and_raw_census, test_lock_child_env_names_no_dropped_variable,
            test_load_answers_the_known_load_windows_only,
            test_accept_keeps_its_identity_when_the_judge_appends_the_scene_ledger, test_row_scenes_hand_their_rows_to_the_judge, t_the_row_lint_reads_only_files_that_name_the_judge,
            t_with_owner_passes_the_pipe_hold, test_review_scene_open_lost_reply_keeps_cleanup,
            test_review_cleanup_continues_after_station_refusal, test_review_run_transport_fault_has_receipt,
            test_review_receipt_write_failure_releases_open_and_attach, test_review_end_session_recovers_unmarked_session_and_drains,
            t_a_thing_may_be_staged_unowned, t_a_station_leaves_the_roof_areas,
            t_a_run_receipt_carries_the_marks_it_measured, t_a_mark_nobody_measured_is_left_out,
            t_an_absent_stage_record_leaves_no_diagnostic, t_an_unreadable_stage_record_is_reported,
            t_trace_append_does_not_read_completed_history_again, t_trace_poll_keeps_partial_rows_and_follows_rotation,
            t_trace_scene_breach_keeps_its_payload_kind,
            t_a_drive_refusal_is_waited_out,
            t_act_explode_sends_explosion_at, t_act_tune_writes_settings_and_extensions,
            t_act_draft_fire_excavate_vent_gas_and_counts, t_act_damage_allows_explicit_player_target,
            t_a_humanlike_cast_is_the_fixed_cast,
            t_focus_and_screen_shot_capture_without_explored, t_screen_shot_saves_its_crop_from_wsl, t_screen_shot_reads_a_raw_file_still_being_written, t_a_short_run_is_read_soon, t_a_run_reads_the_paused_game_once_before_it_starts, t_scene_open_accepts_declared_interferers, t_calm_open_excludes_pre_calm_load_reading]
    a = run(ticket)
    print("scene library: %d of %d checks passed" % (a, len(ticket)))
    b = run(more)
    print("other promises of the pages: %d of %d passed" % (b, len(more)))
    return 0 if a == len(ticket) == 22 and b == len(more) else 1


if __name__ == "__main__":
    sys.exit(main())
