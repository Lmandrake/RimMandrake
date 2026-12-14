#!/usr/bin/env python3
"""selftest_held_game_use.py - the promises of design/specs/2026-12-13-held-game-use/boundary.md, one test each.

Line RIMMANDRAKE_A_RUN_GIVES_ITS_GAME_BACK_WHILE_IT_REPAIRS (2026-12-13): run holds were idle 40.4 h in three days,
21.9 h of it while a run kept its game through an offline repair (measurement.md beside the page). The give-back and
take-back commands run as the real `game_lock.py` against throwaway locks (RIMFLOW_DRIVER_LOCK for game a,
RM_INSTANCES_ROOT for game b), with real sleeping processes as holders (RM_DRIVER_PID). The held reading runs in this
process against throwaway locks and a throwaway bridge call journal.
"""
import atexit
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

TMP = tempfile.mkdtemp(prefix="st_held_game_use_")
atexit.register(shutil.rmtree, TMP, True)
for _k in ("RM_GAME_INSTANCE", "RM_GAME_USERDATA", "RM_GAME_LOGDIR", "RM_HOST_GUARD_GEN", "RM_HOST_GUARD_GAME",
           "RM_DRIVER_PID", "RM_ROLE_UNIT", "GABP_SERVER_PORT", "GABP_TOKEN", "RM_CONTROL_MOD", "RM_GAME_INSTANCES"):
    os.environ.pop(_k, None)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
GL = os.path.join(HERE, "game_lock.py")
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
FAILS = []
SLEEPERS = []
BASE_PORT = 5174


def check(cond, msg, detail=""):
    print(("ok   " if cond else "FAIL ") + msg + ("" if cond else "  %s" % (detail,))[:900])
    if not cond:
        FAILS.append(msg)
    return bool(cond)


class Box:
    """One throwaway world: game a's lock, game b's lock, a ledger, a control store, a bridge call journal."""
    n = 0

    def __init__(self):
        Box.n += 1
        self.d = os.path.join(TMP, "box%d" % Box.n)
        os.makedirs(os.path.join(self.d, "items"))
        os.makedirs(os.path.join(self.d, "instances", "b"))
        self.a = os.path.join(self.d, "DRIVER_LOCK.json")
        self.b = os.path.join(self.d, "instances", "b", "DRIVER_LOCK.json")
        self.journal = os.path.join(self.d, "bridge_calls.jsonl")
        keep = {k: v for k, v in os.environ.items() if k not in (
            "RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID", "RIMFLOW_BRIDGE_SEAT", "RM_GAME_INSTANCE",
            "RM_HOST_GUARD_GEN", "RM_DRIVER_PID", "RM_ROLE_UNIT", "MATURATION_BRIDGE_IDLE", "RM_CONTROL_MOD")}
        keep.update(RIMFLOW_DRIVER_LOCK=self.a, RM_INSTANCES_ROOT=os.path.join(self.d, "instances"),
                    RIMFLOW_LEDGER=os.path.join(self.d, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(self.d, "items"),
                    RM_CONTROL_DB=os.path.join(self.d, "control.db"),
                    RIMFLOW_OWNER_ACT_STAMP=os.path.join(self.d, "stamp.json"), RIMFLOW_PROBE="no-reading",
                    RIMFLOW_BRIDGE_LOCK=os.path.join(self.d, "bridge.lock"), RIMFLOW_SEAT="BENCH", RM_HOST="archmagi")
        self.env = keep

    def gl(self, *args, pid=None, mod=None, **env):
        e = dict(self.env, **env)
        if pid:
            e["RM_DRIVER_PID"] = str(pid)
        if mod:
            e["RM_CONTROL_MOD"] = mod
        return subprocess.run([sys.executable, GL] + list(args), env=e, capture_output=True, text=True, timeout=120)

    def lock(self, path=None):
        try:
            with open(path or self.b, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def kept(self, path=None):
        try:
            with open((path or self.b) + ".reserved", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    @contextlib.contextmanager
    def inside(self):
        """This process's environment is the box's for the block (game_lock reads its paths at call time)."""
        old = dict(os.environ)
        os.environ.clear()
        os.environ.update(self.env)
        try:
            yield
        finally:
            os.environ.clear()
            os.environ.update(old)

    def call(self, game, tool, ago, path=None):
        """One call start row of game letter `game`, `ago` seconds before now, appended to the journal."""
        port = BASE_PORT + ord(game) - ord("a")
        t = time.time() - ago
        with open(path or self.journal, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ev": "start", "cid": "c%d" % int(t * 1000), "endpoint": "127.0.0.1:%d" % port,
                                "tool": tool, "sent_after": t,
                                "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))}) + "\n")
            f.write(json.dumps({"ev": "end", "cid": "c%d" % int(t * 1000), "ms": 3, "t": time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))}) + "\n")


def sleeper():
    p = subprocess.Popen(["sleep", "600"])
    SLEEPERS.append(p)
    return p


def ident_of(pid):
    import driver_lock as D
    return {"pid": pid, "start": D._proc_start(pid), "boot_id": D.current_boot_id(), "platform": "wsl",
            "host": __import__("socket").gethostname()}


def write_lock(path, seat, pid, purpose="planted", ago=0):
    t = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - ago))
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"seat": seat, "purpose": purpose, "identity": ident_of(pid), "acquired": t, "heartbeat": t,
                   "generation": 7}, f)


def write_look(path, pid, mod="ModA", scene="sc_one"):
    with open(path + ".look", "w", encoding="utf-8") as f:
        json.dump({"mod": mod, "scene": scene, "at": time.time(), "identity": ident_of(pid)}, f)


def kill(p):
    p.kill()
    p.wait()


# --- the give-back and the take-back ------------------------------------------------------------------------------
def t_give_back_releases_and_keeps_the_game_for_its_mod():
    bx = Box()
    s = sleeper()
    r0 = bx.gl("claim", "b", "--for", "ModA visit 1", pid=s.pid, mod="ModA")
    t0 = time.time()
    r = bx.gl("give-back", "b", "--mod", "ModA", "--why", "repair batch of rows 3 and 7", pid=s.pid, mod="ModA")
    kept = bx.kept() or {}
    hist = [json.loads(x) for x in open(bx.b + ".holds.jsonl")] if os.path.exists(bx.b + ".holds.jsonl") else []
    q = bx.gl("query", "b")
    check(r0.returncode == 0 and r.returncode == 0, "give-back by the holder exits 0", r0.stdout + r.stdout + r.stderr)
    check(bx.lock() is None, "give-back removes the lock", bx.lock())
    check(kept.get("mod") == "ModA" and "give-back: repair batch of rows 3 and 7" == kept.get("purpose")
          and abs(kept.get("until", 0) - (t0 + 1800)) < 60, "the reservation keeps it for ModA, RESERVE_S from now", kept)
    check([x.get("event") for x in hist] == ["take", "release"], "the hold history gets the release line", hist)
    check(q.returncode == 0 and "FREE" in q.stdout and "kept for ModA" in q.stdout, "query reads FREE, kept for ModA",
          q.stdout)
    check("take-back" in r.stdout, "the give-back line names the take-back command", r.stdout)

    import game_lock as G
    bx = Box()
    claim = bx.gl("claim", "b", "--for", "ModA visit 1", pid=s.pid, mod="ModA")
    if check(claim.returncode == 0, "the release probe starts with a ModA hold", claim.stdout + claim.stderr):
        release = G.release
        reservations = []

        def observe_release(*args, **kwargs):
            reservations.append(bx.kept())
            return release(*args, **kwargs)

        with bx.inside(), patch.dict(os.environ, RM_DRIVER_PID=str(s.pid)), patch.object(G, "release", observe_release):
            result = G.give_back("b", mod="ModA", why="repair", path=bx.b)
        check(result["ok"] and len(reservations) == 1 and (reservations[0] or {}).get("mod") == "ModA",
              "ModA's reservation exists when release begins", reservations)
    kill(s)


def t_the_same_run_takes_it_back_first_and_another_mod_waits():
    bx = Box()
    s, o = sleeper(), sleeper()
    bx.gl("claim", "b", "--for", "ModA visit", pid=s.pid, mod="ModA")
    bx.gl("give-back", "b", "--mod", "ModA", "--why", "repairs", pid=s.pid, mod="ModA")
    other = bx.gl("claim", "b", "--for", "ModB visit", pid=o.pid, mod="ModB")
    check(other.returncode == 75 and "ModA" in other.stdout and bx.lock() is None,
          "a claim by a run of another mod exits 75 and names the mod it is kept for", other.stdout + other.stderr)
    back = bx.gl("take-back", "b", "--mod", "ModA", "--for", "rerun of rows 3 and 7", pid=s.pid)
    lk = bx.lock() or {}
    check(back.returncode == 0 and lk.get("identity", {}).get("pid") == s.pid
          and lk.get("purpose") == "rerun of rows 3 and 7", "take-back by the run exits 0 and holds the lock",
          back.stdout + back.stderr)
    check(bx.kept() is None, "the take-back ends the reservation", bx.kept())
    kill(s)
    kill(o)


def t_a_waiting_run_takes_the_game_when_the_reservation_lapses():
    bx = Box()
    s, o = sleeper(), sleeper()
    bx.gl("claim", "b", "--for", "ModA visit", pid=s.pid, mod="ModA")
    bx.gl("give-back", "b", "--mod", "ModA", "--why", "repairs", pid=s.pid, mod="ModA")
    rec = bx.kept()
    rec["until"] = time.time() - 1
    with open(bx.b + ".reserved", "w") as f:
        json.dump(rec, f)
    other = bx.gl("claim", "b", "--for", "ModB visit", pid=o.pid, mod="ModB")
    check(other.returncode == 0 and (bx.lock() or {}).get("identity", {}).get("pid") == o.pid,
          "after the reservation lapses a run of another mod takes the game", other.stdout + other.stderr)
    back = bx.gl("take-back", "b", "--mod", "ModA", "--for", "rerun", pid=s.pid)
    check(back.returncode == 75 and "query all" in back.stdout, "a later take-back exits 75 and names query all",
          back.stdout + back.stderr)
    kill(s)
    kill(o)


def t_a_staged_judge_look_is_not_given_back():
    bx = Box()
    s, looker = sleeper(), sleeper()
    bx.gl("claim", "b", "--for", "ModA visit", pid=s.pid, mod="ModA")
    before = open(bx.b).read()
    write_look(bx.b, looker.pid)
    r = bx.gl("give-back", "b", "--mod", "ModA", "--why", "repairs", pid=s.pid)
    check(r.returncode == 75 and "judge look" in r.stdout and "sc_one" in r.stdout,
          "give-back exits 75 and names the look in flight", r.stdout + r.stderr)
    check(open(bx.b).read() == before and bx.kept() is None, "the lock and the reservation are as they were")
    kill(looker)
    r2 = bx.gl("give-back", "b", "--mod", "ModA", "--why", "repairs", pid=s.pid)
    check(r2.returncode == 0 and bx.lock() is None, "a look marker whose process is gone does not refuse",
          r2.stdout + r2.stderr)
    kill(s)


def t_give_back_touches_only_this_runs_hold():
    bx = Box()
    s, o = sleeper(), sleeper()
    bx.gl("claim", "b", "--for", "ModB visit", pid=o.pid, mod="ModB")
    before = open(bx.b).read()
    r = bx.gl("give-back", "b", "--mod", "ModA", "--why", "x", pid=s.pid)
    check(r.returncode == 75 and open(bx.b).read() == before and bx.kept() is None,
          "give-back of another live process's hold exits 75 and changes nothing", r.stdout + r.stderr)
    free = bx.gl("give-back", "a", "--mod", "ModA", "--why", "x", pid=s.pid)
    check(free.returncode == 0 and bx.kept(bx.a) is None, "give-back of a free game exits 0 and reserves nothing",
          free.stdout + free.stderr)
    bx.gl("release", "b", pid=o.pid)
    bx.gl("claim", "b", "--for", "no mod", pid=s.pid)
    held = open(bx.b).read()
    nomod = bx.gl("give-back", "b", "--why", "x", pid=s.pid)
    check(nomod.returncode == 2 and open(bx.b).read() == held and bx.kept() is None,
          "give-back with no mod exits 2 and changes nothing", nomod.stdout + nomod.stderr)
    kill(s)
    kill(o)


def t_a_live_look_marks_its_game():
    bx = Box()
    import judge_beside as JB
    import scene_world
    seen = {}

    class FakeBridge:
        def close(self):
            seen["closed"] = True

    def runner_probe(*_a, **_k):
        import driver_lock as D
        seen["during"] = D.look_reading(bx.b)
        raise RuntimeError("stop here: the probe saw the marker")

    saved = (JB._held_game, JB.scene_contract_at, JB.look_store, JB.card_launch_runner, scene_world.bridge)
    try:
        JB._held_game = lambda game: ("b", "Steve2")
        JB.scene_contract_at = lambda root, mod, pin, scene: {"bars": []}
        JB.look_store = lambda: os.path.join(bx.d, "looks")
        JB.card_launch_runner = runner_probe
        scene_world.bridge = lambda g: FakeBridge()
        with bx.inside():
            try:
                JB.live_look(REPO, "ModA", "0" * 40, "opus", None, "b", "sc_two")
            except RuntimeError:
                pass
            import driver_lock as D
            after = D.look_reading(bx.b)
    finally:
        JB._held_game, JB.scene_contract_at, JB.look_store, JB.card_launch_runner, scene_world.bridge = saved
    during = seen.get("during") or {}
    check(during.get("mod") == "ModA" and during.get("scene") == "sc_two",
          "live_look holds its game's look marker while it runs", seen)
    check(after is None and not os.path.exists(bx.b + ".look"), "the marker is removed when the look ends in error")


# --- the held reading ---------------------------------------------------------------------------------------------
def _reading(bx, journals=None):
    import held_idle as H
    with bx.inside():
        return {r["game"]: r for r in H.reading(journals=journals or [bx.journal, bx.journal + ".1"])}


def t_the_held_reading_tells_working_idle_and_undecided_holds():
    import held_idle as H
    s = sleeper()
    out = {}
    for name, ago in (("two", 120), ("twentythree", 23 * 60), ("forty", 40 * 60)):
        bx = Box()
        write_lock(bx.b, "BENCH", s.pid, purpose="ModA visit 1", ago=3 * 3600)
        bx.call("b", "jawa/map_info", ago)
        bx.call("b", "rimbridge/get_bridge_status", 5)       # a status poll: not a call
        bx.call("a", "jawa/map_info", 10)                    # game a's port: not game b's call
        out[name] = _reading(bx).get("b", {}).get("state")
    check(out == {"two": "WORKING", "twentythree": "UNDECIDED", "forty": "IDLE"},
          "silent 2 min WORKING, 23 min UNDECIDED, 40 min IDLE (status polls and game a's calls not counted)", out)
    bx = Box()
    write_lock(bx.b, "BENCH", s.pid, purpose="ModA visit 1", ago=40 * 60)
    bx.call("b", "jawa/map_info", 3 * 3600)                 # a call before the take
    r = _reading(bx).get("b", {})
    check(r.get("state") == "IDLE" and 39 <= r.get("silent_min", 0) <= 41,
          "a hold taken 40 min ago with no call since reads IDLE, silent from the take", r)
    bx = Box()
    write_lock(bx.b, "BENCH", s.pid, purpose="ModA visit 1", ago=3 * 3600)
    bx.call("b", "jawa/map_info", 5 * 60, path=bx.journal + ".1")
    with open(bx.journal, "w"):
        pass
    bx.call("a", "jawa/map_info", 60)
    r = _reading(bx).get("b", {})
    check(r.get("state") == "WORKING", "a call before the rotation (.1) is found", r)
    bx = Box()
    write_lock(bx.b, "BENCH", s.pid, purpose="ModA visit 1", ago=60 * 60)
    bx.call("b", "jawa/map_info", 2 * 60)
    bx.call("b", "jawa/map_info", 40 * 60)
    r = _reading(bx).get("b", {})
    check(r.get("state") == "WORKING" and 1 <= r.get("silent_min", 0) <= 3,
          "the newest timestamp wins when call starts are appended out of order", r)
    bx = Box()
    write_lock(bx.b, "BENCH", s.pid, purpose="ModA visit 1", ago=60 * 60)
    bx.call("b", "jawa/map_info", 2 * 60)                    # written before a row older than the take: never reached
    bx.call("a", "jawa/map_info", 3 * 3600)
    bx.call("b", "jawa/map_info", 40 * 60)
    r = _reading(bx).get("b", {})
    check(r.get("state") == "IDLE" and H.DISORDER_S == 60,
          "the scan stops at a row older than the take by more than DISORDER_S (60 s)", r)
    check(H.WORKS_MIN == 10 and H.IDLE_MIN == 36, "the two readings are the page's: 10 and 36 min",
          (H.WORKS_MIN, H.IDLE_MIN))
    kill(s)


def t_job_phases_judge_looks_and_his_holds_are_never_idle():
    s, looker = sleeper(), sleeper()
    cases = {}
    for name, seat, purpose, look in (("lane", "RUNNER", "testq J20261214T034841Z-e579ec.a1", False),
                                      ("lane_by_purpose", "BENCH", "testq J1.a1", False),
                                      ("deploy", "BENCH", "deploy r49 batch e951752d0c before rehearsal 50", False),
                                      ("look", "BENCH", "ModA visit 1", True),
                                      ("his", "OWNER", "his walk", False)):
        bx = Box()
        write_lock(bx.b, seat, s.pid, purpose=purpose, ago=3 * 3600)
        if look:
            write_look(bx.b, looker.pid)
        bx.call("b", "jawa/map_info", 2 * 3600)
        cases[name] = _reading(bx).get("b", {}).get("state")
    check(cases == {"lane": "JOB", "lane_by_purpose": "JOB", "deploy": "JOB", "look": "JUDGE LOOK", "his": "HIS"},
          "lane jobs and deploys read JOB, a live look JUDGE LOOK, his hold HIS; none IDLE after 2 h of silence", cases)
    kill(s)
    kill(looker)


def t_the_held_reading_could_not_look_is_its_own_answer():
    import held_idle as H
    s = sleeper()
    bx = Box()
    write_lock(bx.b, "BENCH", s.pid, purpose="ModA visit 1", ago=3600)
    missing = [os.path.join(bx.d, "nope.jsonl"), os.path.join(bx.d, "nope.jsonl.1")]
    r = _reading(bx, journals=missing).get("b", {})
    check(r.get("state") == "COULD NOT LOOK" and "nope.jsonl" in r.get("line", ""),
          "with no journal readable a held game reads COULD NOT LOOK with the cause", r)
    with bx.inside():
        rc = H.main(["read"], journals=missing)
    check(rc == 2, "the command exits 2 when a held game could not be looked at", rc)
    with open(bx.b, "w") as f:
        f.write("{garbled")
    r = _reading(bx).get("b", {})
    check(r.get("state") == "COULD NOT LOOK", "a lock that cannot be read reads COULD NOT LOOK", r)
    bx2 = Box()
    with bx2.inside():
        rc0 = H.main(["read"], journals=[bx2.journal])
        lines = H.lines(journals=[bx2.journal])
    check(rc0 == 0 and lines == [], "with no game held the reading is empty and exits 0", (rc0, lines))
    kill(s)


def t_the_held_reading_ends_no_hold():
    s, looker = sleeper(), sleeper()
    bx = Box()
    write_lock(bx.b, "BENCH", s.pid, purpose="ModA visit 1", ago=3 * 3600)
    write_lock(bx.a, "BENCH", looker.pid, purpose="ModB visit 1", ago=3 * 3600)
    import driver_lock as D
    D.reserve(bx.b, "ModA", "kept")
    files = [bx.a, bx.b, bx.b + ".reserved"]
    before = [open(p, "rb").read() for p in files]
    bx.call("b", "jawa/map_info", 40 * 60)
    r = _reading(bx).get("b", {})
    check(r.get("state") == "IDLE", "the no-mutation check reads a live hold as IDLE", r)
    missing = [p for p in files if not os.path.exists(p)]
    check(not missing and [open(p, "rb").read() for p in files] == before
          and not os.path.exists(bx.b + ".holds.jsonl"),
          "after a reading every lock and reservation is byte for byte as before", missing)
    kill(s)
    kill(looker)


def t_now_and_the_idle_assets_record_carry_the_held_reading():
    import now as N
    import idle_assets_check as IA
    check("held games" in N.readers(), "./now has the reader `held games`", list(N.readers()))
    root = os.path.join(TMP, "ia")
    os.environ["RM_IDLE_ASSETS_DIR"] = root
    try:
        held = "held games: Steve1 IDLE 47 min (BENCH for: LeaningScrub visit 1)"
        base = {"account": (True, "ok"), "assets": [], "switches": [], "world": None, "pauses": {}, "lane": None,
                "maturation": None, "whole_jobs": {"runs": [], "errors": {}}}
        rc, lines = IA.tick(sources=dict(base, held=held), now=1797222000.0, root=root)
        last = IA.load_state(root).get("last") or {}
        check(held in lines and lines.index(held) < len(lines) - 1 and held in (last.get("lines") or [])
              and last.get("verdict") == lines[-1], "tick prints the held line before the verdict and keeps it", lines)
        rc2, lines2 = IA.tick(sources=dict(base), now=1797222100.0, root=root)
        check(not any(x.startswith("held games:") for x in lines2), "without the held source no such line", lines2)
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            IA.main(["read"], sources=dict(base, held=held), now=1797222200.0)
        out = buf.getvalue().splitlines()
        check(held in out and out.index(held) < len(out) - 1, "read prints the held line before the verdict", out)
    finally:
        os.environ.pop("RM_IDLE_ASSETS_DIR", None)


def t_the_briefs_carry_give_back_and_take_back():
    import maturation as M
    lacks = []
    rule = " ".join(M.FIX_IN_SITTING_RULE.split())
    builder = " ".join(open(os.path.join(HERE, "roles", "builder.md"), encoding="utf-8").read().split())
    for name, text in (("FIX_IN_SITTING_RULE", rule), ("builder.md", builder)):
        for w in ("game_lock.py give-back", "game_lock.py take-back", "judge"):
            if w not in text:
                lacks.append("%s lacks %r" % (name, w))
    check(not lacks, "the rule and builder.md name both commands and the judge's staged scene", lacks)
    src = open(os.path.join(HERE, "maturation.py"), encoding="utf-8").read()
    body = src[src.index("def ingame_brief_text"):]
    body = body[:body.index("\ndef ", 10)]
    check("FIX_IN_SITTING_RULE" in body, "the in-game driver's brief renders FIX_IN_SITTING_RULE")


def t_query_all_names_the_other_machines_games():
    bx = Box()
    on_steve = bx.gl("query", "all", RM_HOST="stevedesktop")
    on_arch = bx.gl("query", "all", RM_HOST="archmagi")
    tail_s = on_steve.stdout.strip().splitlines()[-1] if on_steve.stdout.strip() else ""
    tail_a = on_arch.stdout.strip().splitlines()[-1] if on_arch.stdout.strip() else ""
    check("ArchBig" in tail_s and "ArchSmall" in tail_s and "Steve1" not in tail_s,
          "on SteveDesktop query all names ArchBig and ArchSmall as not read from here", on_steve.stdout)
    check("Steve1" in tail_a and "Steve3" in tail_a and "ArchBig" not in tail_a,
          "on Archmagi query all names the Steve games as not read from here", on_arch.stdout)


def main():
    tests = [t_give_back_releases_and_keeps_the_game_for_its_mod,
             t_the_same_run_takes_it_back_first_and_another_mod_waits,
             t_a_waiting_run_takes_the_game_when_the_reservation_lapses,
             t_a_staged_judge_look_is_not_given_back,
             t_give_back_touches_only_this_runs_hold,
             t_a_live_look_marks_its_game,
             t_the_held_reading_tells_working_idle_and_undecided_holds,
             t_job_phases_judge_looks_and_his_holds_are_never_idle,
             t_the_held_reading_could_not_look_is_its_own_answer,
             t_the_held_reading_ends_no_hold,
             t_now_and_the_idle_assets_record_carry_the_held_reading,
             t_the_briefs_carry_give_back_and_take_back,
             t_query_all_names_the_other_machines_games]
    for t in tests:
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a test that raises is a FAIL with its cause, and the rest still run
            check(False, "%s raised" % t.__name__, "%s: %s" % (type(e).__name__, e))
    for p in SLEEPERS:
        if p.poll() is None:
            p.kill()
    print("\n%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
