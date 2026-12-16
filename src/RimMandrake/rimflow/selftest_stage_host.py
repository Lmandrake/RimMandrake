#!/usr/bin/env python3
"""selftest_stage_host: the promises of design/specs/2026-11-29-stage-host/boundary.md, one test per promise, each named as
the promise is. Item RIMMANDRAKE_PLACE_OFFLINE_MOD_STAGES_ON_STEVEDESKTOP_HE_RELEASED: SteveDesktop sat under half its
slots while Archmagi was over its load line, because the Maturation tick started every mod run on Archmagi. The ticks
here are real (MD.tick) on a fake clock, with Archmagi's load, its cores and the host's facts stood in (fx stage_host).
No game, no network, no real unit."""
import json
import os
import shlex
import shutil
import sys
import tempfile
from functools import partial

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
TMP = tempfile.mkdtemp(prefix="stage_host_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "_dispatcher")
os.environ["RM_DETACHED_POOL"] = os.path.join(TMP, "runs")
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(TMP, "state")
os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(TMP, "state", "voids.jsonl")
os.environ["MATURATION_BRIEF_DIR"] = os.path.join(TMP, "briefs")
os.environ["RM_OWNER_HOLD_FILE"] = os.path.join(TMP, "mod_owner_hold.json")
os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "control", "control.db")
os.environ["RM_HOST_SWITCH_FILE"] = os.path.join(TMP, "host_work_switch.json")
os.environ["RM_ROUTE_JOURNAL"] = os.path.join(TMP, "route_journal.jsonl")
os.environ.pop("RM_MODLEDGER_WRITER", None)
os.environ["RM_HOST"] = "archmagi"      # the tick runs on Archmagi: Steve1 and Steve2 are games of another machine
for _d in ("_dispatcher", "state", "briefs", "control"):
    os.makedirs(os.path.join(TMP, _d))
with open(os.environ["RM_HOST_SWITCH_FILE"], "w") as _fh:
    json.dump({"switches": [], "lifted": []}, _fh)
import argparse                     # noqa: E402
import control                      # noqa: E402
import detached_helper as DH        # noqa: E402
import maturation as M              # noqa: E402
import maturation_autonomy as AUT   # noqa: E402
import maturation_dispatch as MD    # noqa: E402
import maturation_now as MN         # noqa: E402
import modledger as ML              # noqa: E402
import run_host                     # noqa: E402
import stage_host as SH             # noqa: E402

control.init()

MOD = "ExplosiveKnockback"
NOW = 1795464297.0
CFG = {"enabled": True, "advancing": [MOD], "cap_tokens": 3_750_000, "max_live": 4, "settle_s": 180, "blind_enabled": True,
       "blind_cap_tokens": 5_000_000, "blind_auto_cycles_per_visit": 3, "ingame_enabled": True, "ingame_cap_tokens": 7_500_000,
       "ingame_auto_runs_per_visit": 1, "steward_cap_tokens": 1_250_000, "fix_cap_tokens": 2_500_000, "steward_model": "opus",
       "launch_tries": 3, "stalled_min": 10, "seat": "BENCH", "model": "opus", "game_instances": ["a"]}
LANE = {"hosts": {"SteveDesktop": {"max_live": 6, "min_left_pct": 5}}, "machine_load_per_core": 2}
ROOM = {"SteveDesktop": {"live": 1, "left": 60.0, "gate": True, "gate_why": "ok", "pool_more": 4}}
FULL = {"SteveDesktop": {"live": 6, "left": 60.0, "gate": True, "gate_why": "ok", "pool_more": 4}}
AT_LINE, UNDER = 28.0, 12.0     # 2 per core on 14 cores is 28


class Patch:
    def __init__(self, *trips):
        self.trips, self.old = trips, []

    def __enter__(self):
        for obj, name, val in self.trips:
            self.old.append((obj, name, getattr(obj, name)))
            setattr(obj, name, val)

    def __exit__(self, *a):
        for obj, name, val in reversed(self.old):
            setattr(obj, name, val)


def reading(load, hosts=ROOM, cores=14):
    return {"lane": LANE, "load": load, "cores": cores, "hosts": hosts}


class World:
    """One mod at `stage` owing its run; every launch is recorded with its keywords, as the tick handed them."""

    def __init__(self, stage, load, hosts=ROOM):
        self.stage, self.read = stage, reading(load, hosts)
        self.root = tempfile.mkdtemp(prefix="root_", dir=TMP)
        os.makedirs(os.path.join(self.root, "design", "concepts", MOD, "ledger"))
        ML.append(self.root, MOD, "DISPATCH", "version.open", "version", body={"version": "0.1.0"}, version="0.1.0")
        self.launched = []
        SH._placed.clear()
        d = os.environ["RM_MATURATION_DISPATCH_DIR"]
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        with open(os.path.join(d, "state.json"), "w") as fh:
            json.dump({"mods": {MOD: {}}}, fh)

    def facts(self):
        offline = self.stage == "offline_build"
        return {MOD: {"mod": MOD, "stage": self.stage, "version": "0.1.0", "visit": 4, "cycle": 2,
                      "owed": "build" if offline else "cycle" if self.stage == "blind_challenge" else "run",
                      "refused_bars": ["unbuilt"] if offline else [], "refused": 1 if offline else 0,
                      "refused_ids": ["unbuilt"] if offline else [], "live_units": [], "last_end": None,
                      "ingame_live": [], "ingame_runs": [], "ended_runs": [], "blind_runs": [],
                      "opened": "2026-11-23T01:00:00-08:00", "blocked": [], "exit": None}}

    def launch(self, mod, cap, item, **kw):
        unit = "rm-detached-bench-x-%d" % len(self.launched)
        self.launched.append(dict(kw, item=item))
        return 0, "DETACHED %s" % unit, unit

    def tick(self, now=NOW):
        fx = {"facts": self.facts, "account": lambda: (True, "ok"), "bridge": lambda p, **k: (True, "free"),
              "record": lambda u: None, "known": lambda: set(), "launch": self.launch,
              "launch_brief": lambda item, text, model, cap, seat="BENCH", env=None, **kw: self.launch(MOD, cap, item, **kw),
              "file": lambda item, title, why, **k: (True, "filed"), "publish": lambda item: (True, "pushed"),
              "open_items": lambda ids, **kw: [], "item_live": lambda i: None,
              "designer_state": lambda m: None, "designer_unit": lambda m: None, "designer_chain": lambda m: None,
              "version_locked": lambda m: True, "version_evidence": lambda m: [], "discovered": lambda: [],
              "seed": lambda root, mod: "x", "card": lambda *a: None, "pilot": lambda root, mod: False,
              "repair_launch": lambda *a, **k: (True, "fixture", None), "land_ledger": lambda paths: "landed",
              "adopt_walk": lambda *a: None, "endings": lambda *a, **k: [], "clone": lambda: (0, 0),
              "convergence": lambda root, rd: None, "hands": {}, "rescue": {}, "pause": lambda n: {},
              "pins": lambda: {}, "stage_host": self.read}
        with Patch((MD, "pilot_ledger", lambda root, mod: False), (MD, "land_ledger", lambda *a, **k: "landed"),
                   (MD, "record_spend", lambda *a, **k: None), (MD, "slow_chores", lambda *a, **k: None),
                   (M, "ledger_needs", lambda root, ids: {}), (MD.PP, "expire", lambda n: []),
                   (MD.PP, "state", lambda n=None: {}), (MD.PP, "reason", lambda pz, mod=None: None),
                   (MD.PP, "summary", lambda pz: {"said": []}), (MD.PC, "state", lambda: {}),
                   (MD.PC, "off", lambda **k: None), (MD.OH, "load", lambda: {}),
                   (control, "queue_apply", lambda a: a), (control, "heartbeat", lambda *a: None),
                   (control, "game_held", lambda g: None)):
            rd = MD.tick(self.root, dict(CFG), True, fx=fx, now=now)
        return rd["mods"].get(MOD) or {}


def said(w, row):
    return "launched %s; row %s: %s" % (w.launched, row.get("decision"), str(row.get("why"))[:300])


def t_an_offline_stage_goes_to_a_host_when_archmagi_is_at_its_line():
    out = []
    for stage in ("offline_build", "blind_challenge"):
        w = World(stage, AT_LINE)
        row = w.tick()
        out.append((stage, len(w.launched) == 1 and w.launched[0].get("host") == "SteveDesktop", said(w, row)))
    return all(x[1] for x in out), out


def t_a_stage_that_needs_a_game_stays_on_archmagi():
    w = World("in_game", AT_LINE)
    row = w.tick()
    tick_ok = len(w.launched) == 1 and not w.launched[0].get("host") and w.launched[0].get("game")
    pure = [SH.where(CFG, MOD, game="b", fx={"stage_host": reading(AT_LINE)})[0],
            SH.where(CFG, MOD, live=True, fx={"stage_host": reading(AT_LINE)})[0],
            SH.where(CFG, MOD, pilot=True, fx={"stage_host": reading(AT_LINE)})[0]]
    return bool(tick_ok) and pure == [None, None, None], (said(w, row), pure)


def t_archmagi_under_its_line_keeps_the_run():
    read_hosts = []     # the tick reads the host's facts (ssh) only at the line: a callable that counts its calls
    w = World("offline_build", UNDER, lambda: read_hosts.append(1) or ROOM)
    row = w.tick()
    asked = []
    host, why = SH.place(LANE, MOD, UNDER, 14, lambda: asked.append(1) or ROOM)
    return (len(w.launched) == 1 and not w.launched[0].get("host") and host is None and "under its line" in why
            and not asked and not read_hosts), (said(w, row), host, why, asked, read_hosts)


def t_no_room_or_no_reading_keeps_the_run_here():
    def boom():
        raise OSError("ssh: connect to host stevedesktop-wsl: timed out")
    cases = {"full": SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE, FULL)}),
             "load unread": SH.where(CFG, MOD, fx={"stage_host": reading(None)}),
             "cores unread": SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE, cores=None)}),
             "hosts unread": SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE, boom)}),
             "account unread": SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE, {"SteveDesktop": dict(
                 ROOM["SteveDesktop"], left=None)})}),
             "reading raised": SH.where(CFG, MOD, fx={"stage_host": boom}),
             "rule off": SH.where(dict(CFG, stage_hosts=False), MOD, fx={"stage_host": reading(AT_LINE)}),
             "mod not for a host": SH.where(dict(CFG, stage_hosts_not_for={MOD: "needs VFE Factory"}), MOD,
                                            fx={"stage_host": reading(AT_LINE)}),
             "account gate refuses": SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE, {"SteveDesktop": dict(
                 ROOM["SteveDesktop"], gate=False, gate_why="account hold")})}),
             "account gate unread": SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE, {"SteveDesktop": dict(
                 ROOM["SteveDesktop"], gate=None, gate_why="no reading")})}),
             "account under its line": SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE, {"SteveDesktop": dict(
                 ROOM["SteveDesktop"], left=3.0)})}),
             "disk holds no clone": SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE, {"SteveDesktop": dict(
                 ROOM["SteveDesktop"], pool_more=0)})}),
             "no fx in a test": SH.where(CFG, MOD)}
    with open(os.environ["RM_HOST_SWITCH_FILE"], "w") as fh:
        json.dump({"switches": [{"host": "SteveDesktop", "mode": "pipeline", "date": "2026-11-24", "said": "x"}]}, fh)
    try:
        cases["switched"] = SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE)})
    finally:
        with open(os.environ["RM_HOST_SWITCH_FILE"], "w") as fh:
            json.dump({"switches": [], "lifted": []}, fh)
    room = SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE)})
    bad = {k: v for k, v in cases.items() if v[0] is not None or not v[1]}
    # this tick's own placements count in the host's room: five live of six, one left; once it is placed, none
    SH._placed.clear()
    five = {"SteveDesktop": dict(ROOM["SteveDesktop"], live=5)}
    one = SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE, five)})
    SH.booked("SteveDesktop")
    none = SH.where(CFG, MOD, fx={"stage_host": reading(AT_LINE, five)})
    SH._placed.clear()
    return (not bad and room[0] == "SteveDesktop" and one[0] == "SteveDesktop" and none[0] is None), (bad, room, one, none)


def t_a_resumed_session_stays_here():
    seen = []

    def runner(argv, **kw):
        seen.append(argv)
        return argparse.Namespace(returncode=0, stdout="DETACHED rm-detached-bench-r\n", stderr="")
    AUT.launch_brief("RIMMANDRAKE_X_ITEM", "brief", "opus", 5, runner=runner, session="sess-1", host="SteveDesktop")
    AUT.launch_brief("RIMMANDRAKE_X_ITEM", "brief", "opus", 5, runner=runner, host="SteveDesktop")
    AUT.launch_brief("RIMMANDRAKE_X_ITEM", "brief", "opus", 5, runner=runner, host=KEPT)
    pure = SH.where(CFG, MOD, session="sess-1", fx={"stage_host": reading(AT_LINE)})
    return ("--host" not in seen[0] and seen[1][seen[1].index("--host") + 1] == "SteveDesktop"
            and seen[1][seen[1].index("--by-program") + 1] == "maturation"
            and "--host" in seen[2] and seen[2][seen[2].index("--host") + 1] == "local"
            and pure[0] is None and "session" in pure[1]), (seen, pure)


def t_a_steward_run_goes_to_a_host_too():
    got = []

    def launch_brief(item, text, model, cap, seat="BENCH", env=None, host=None, **kw):
        got.append({"item": item, "host": host, "env": dict(env or {})})
        return 0, "DETACHED rm-detached-bench-s", "rm-detached-bench-s"
    out = []
    for aut, pilot, want in (("steward", False, "SteveDesktop"), ("fixer", False, "SteveDesktop"),
                             ("fixer", True, KEPT)):
        got.clear()
        SH._placed.clear()
        st = {"mods": {MOD: {}}}
        row = {"mod": MOD, "aut": aut, "stage": "blind_challenge", "steward_key": "k", "steward_kind": "exit_not_met",
               "cap": 10, "why": "x", "fix_item": "RIMMANDRAKE_FIX_ONE_THING_BROKE", "fix_for": "exit", "pilot": pilot}
        with Patch((AUT, "steward_brief", lambda root, mod, row: "# steward %(item)s"),
                   (AUT, "item_name", lambda row, known: "RIMMANDRAKE_STEWARD_ONE_RUN_NOW"),
                   (AUT, "advance_checks", lambda row: None), (AUT, "fixer_brief", lambda *a, **k: "# fixer"),
                   (AUT, "pilot_brief", lambda *a, **k: "# pilot"), (AUT, "pilot_run_model", lambda r, m: m),
                   (AUT, "open_road_back", lambda *a, **k: {}), (MD, "pilot_ledger", lambda root, mod: False),
                   (M, "game_takeable", lambda stage: False)):
            AUT._execute_one(TMP, CFG, st, row, NOW, lambda *a, **k: (True, "filed"), launch_brief, set(),
                             lambda item: (True, "pushed"), fx={"stage_host": reading(AT_LINE)})
        out.append((aut, pilot, got[0]["host"] if got else "no launch", row.get("decision"), row.get("host_why")))
    return [x[2] for x in out] == ["SteveDesktop", "SteveDesktop", KEPT], out


def t_a_fixer_on_an_in_game_item_stays_with_its_game():
    """RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_ELEVEN: Pyrelands' road-back fixer took its in-game visit
    item (not a ledger pilot mod, so its needs were never read), was placed on SteveDesktop, and the launcher pinned game
    ArchBig by the item's name: REFUSED pinned game ArchBig runs on Archmagi, not pinned machine SteveDesktop. The
    placement reads the game the launcher pins (detached_helper.run_game), so the run stays with its game."""
    got = []

    def launch_brief(item, text, model, cap, seat="BENCH", env=None, host=None, **kw):
        got.append(host)
        return 0, "DETACHED rm-detached-bench-f", "rm-detached-bench-f"
    out = {}
    for item in ("RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO", "RIMMANDRAKE_FIX_ONE_THING_BROKE"):
        got.clear()
        SH._placed.clear()
        row = {"mod": MOD, "aut": "fixer", "stage": "in_game", "cap": 10, "why": "x", "fix_item": item,
               "fix_for": "exit"}
        with Patch((AUT, "fixer_brief", lambda *a, **k: "# fixer"), (AUT, "open_road_back", lambda *a, **k: {}),
                   (MD, "pilot_ledger", lambda root, mod: False)):
            AUT._execute_one(TMP, CFG, {"mods": {MOD: {}}}, row, NOW, lambda *a, **k: (True, "filed"), launch_brief,
                             set(), lambda item: (True, "pushed"), fx={"stage_host": reading(AT_LINE)})
        out[item] = (got[0] if got else "no launch", row.get("host_why"))
    return ([v[0] for v in out.values()] == [None, "SteveDesktop"]
            and "drives" in str(out["RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO"][1])), out


def t_a_remote_run_keeps_its_mod_and_stage():
    env = {"RM_CONTROL_MOD": MOD, "RM_CONTROL_STAGE": "offline_build", "RM_MODLEDGER_WRITER": "HOLDER.run-1"}
    args = argparse.Namespace(host="SteveDesktop", item="RIMMANDRAKE_AUTOBUILD_EXPLOSIVEKNOCKBACK_ONE_BARS_LEFT",
                              model="opus", budget_usd=20.0, seat="bench", next_act_owner=None, effort=None,
                              by_program="maturation")
    facts = {"reachable": True, "claude": True, "account": "steven", "picked_account": "steven", "push": True,
             "launcher": True, "clone": "~/rm/bench", "free_gb": 100}
    seen = []

    def runner(argv, **kw):
        seen.append(argv)
        return argparse.Namespace(returncode=0, stdout="DETACHED rm-detached-bench-remote-1\n", stderr="")
    with Patch((run_host, "record", partial(run_host.record, now=NOW))):
        rc = DH.launch_on_host(args, "# brief", env, runner=runner, reader=lambda *a: facts)
    rec = DH.read_record("rm-detached-bench-remote-1") or {}
    runs = MN.runs_for_mods([MOD], [dict(rec, live_state="running")], [], {}, NOW + 60,
                            spend=lambda r: (1.0, None, False))[MOD]
    remote_cmd = seen[0][-1] if seen else ""
    remote_words = shlex.split(remote_cmd)
    remote_env = {value for flag, value in zip(remote_words, remote_words[1:]) if flag == "--env"}
    # The router adds attempt and account metadata. This promise guards the steering keys from the caller.
    recorded_env = rec.get("env") or {}
    return (rc == 0 and rec.get("host") == "SteveDesktop"
            and all(recorded_env.get(k) == v for k, v in env.items()) and len(runs) == 1
            and runs[0].get("live") and runs[0].get("stages") == ["3"] and runs[0].get("wall_s") == 60
            and "--by-program" in remote_words and {f"{k}={v}" for k, v in env.items()} <= remote_env
            ), (rc, rec, runs, remote_cmd[-400:])


def t_a_remote_holder_brief_asks_for_lease_renewal():
    root = tempfile.mkdtemp(prefix="lease_", dir=TMP)
    os.makedirs(os.path.join(root, "design", "concepts", MOD, "ledger"))
    ML.append(root, MOD, "DISPATCH", "version.open", "version", body={"version": "0.1.0"}, version="0.1.0")
    import run_alive
    out = {}
    with Patch((run_alive, "timer_live", lambda *a, **k: True), (MD, "land_ledger", lambda *a, **k: "landed")):
        out["here"] = MD.ledger_open(root, MOD, "holder", "", stage="offline_build", now=NOW)
        ML.end_run(root, MOD, out["here"]["run"], "ended")
        out["host"] = MD.ledger_open(root, MOD, "holder", "", stage="offline_build", now=NOW + 60, remote=True)
    line = "Your lease lapses after"      # renew_line's own words
    own = line not in out["here"]["brief"] and line in out["host"]["brief"]
    # the seams: the tick's stage launch and a steward or fixer launch ask ledger_open for remote when placed on a host
    seen = []

    def opened(root, mod, role, brief, **k):
        seen.append(bool(k.get("remote")))
        return {"brief": brief, "env": {"RM_MODLEDGER_WRITER": "HOLDER.r"}, "run": "r", "stage": "offline_build",
                "packet": ""}
    with Patch((MD, "ledger_open", opened), (MD, "pilot_ledger", lambda root, mod: True),
               (MD, "ledger_after", lambda *a, **k: "ledger"), (M, "load", lambda root, mod: {"stage": "offline_build"})):
        for kw in ({"host": "SteveDesktop"}, {}):
            MD.launch_stage(root, CFG, {"mods": {}}, MOD, 10, "RIMMANDRAKE_X_ITEM", now=NOW,
                            launch=lambda *a, **k: (0, "DETACHED u", "u"), **kw)
        stage_seam = seen == [True, False]
        seen.clear()
        for pilot in (False, True):
            SH._placed.clear()
            row = {"mod": MOD, "aut": "steward" if not pilot else "fixer", "stage": "blind_challenge",
                   "steward_key": "k", "steward_kind": "exit_not_met", "cap": 10, "why": "x", "pilot": pilot,
                   "fix_item": "RIMMANDRAKE_FIX_ONE_THING_BROKE", "fix_for": "exit"}
            with Patch((AUT, "steward_brief", lambda root, mod, row: "# steward %(item)s"),
                       (AUT, "item_name", lambda row, known: "RIMMANDRAKE_STEWARD_ONE_RUN_NOW"),
                       (AUT, "advance_checks", lambda row: None), (AUT, "fixer_brief", lambda *a, **k: "# fixer"),
                       (AUT, "pilot_brief", lambda *a, **k: "# pilot"), (AUT, "pilot_run_model", lambda r, m: m),
                       (AUT, "open_road_back", lambda *a, **k: {}), (M, "game_takeable", lambda stage: False)):
                AUT._execute_one(TMP, CFG, {"mods": {MOD: {}}}, row, NOW, lambda *a, **k: (True, "filed"),
                                 lambda *a, **k: (0, "DETACHED u", "u"), set(), lambda item: (True, "pushed"),
                                 fx={"stage_host": reading(AT_LINE)})
        steward_seam = seen == [True, False]
    SH._placed.clear()
    return own and stage_seam and steward_seam, ({k: v["brief"][-300:] for k, v in out.items()}, stage_seam,
                                                 steward_seam, seen)


def t_a_remote_blind_judge_reads_its_sealed_file_on_the_host():
    import selftest_maturation as SM
    keys = ("MATURATION_DETACHED_HELPER", "FAKE_DH_LOG", "MATURATION_BRIEF_DIR", "MATURATION_CLOCK")
    was = {k: os.environ.get(k) for k in keys}
    root = tempfile.mkdtemp(prefix="seal_host_", dir=TMP)
    out = []
    try:
        was.update(SM.isolate(tempfile.mkdtemp(prefix="seal_host_iso_", dir=TMP)))
        SM.copy_blind(root)
        fake, log = os.path.join(root, "fake_dh.py"), os.path.join(root, "fake_dh.log")
        with open(fake, "w") as f:
            f.write(SM.FAKE_DH)
        os.environ.update(MATURATION_DETACHED_HELPER=fake, FAKE_DH_LOG=log, MATURATION_CLOCK=str(SM.BLIND_CLOCK),
                          MATURATION_BRIEF_DIR=os.path.join(root, "briefs"))
        for n, (put, want_host) in enumerate(((lambda h, name, t: ("/home/mandrake/rm/list_briefs/" + name, None), True),
                                              (lambda h, name, t: (None, "ssh: timed out"), False))):
            open(log, "w").close()
            sent = []

            def put_file(h, name, t, _p=put):
                sent.append((h, name, t))
                return _p(h, name, t)
            rc, text, unit = SM.M.launch_mod(root, "GimmeSomeSlack", 20, SM.ITEM + ("_TWO" if n else ""),
                                             host="SteveDesktop", put_file=put_file)
            with open(log) as f:
                c = [json.loads(x) for x in f if x.strip()]
            argv = c[0] if c else []
            bf = argv[argv.index("--brief-file") + 1] if "--brief-file" in argv else None
            handed = open(bf).read() if bf else ""
            hp = "/home/mandrake/rm/list_briefs/" + os.path.basename(bf or "") + ".sealed.md"
            if want_host:
                ok = (rc == 0 and argv[argv.index("--host") + 1] == "SteveDesktop" and hp in handed and sent
                      and "Steward's decisions" in sent[0][2] and not os.path.exists((bf or "") + ".sealed.md"))
            else:
                ok = (rc == 0 and "--host" not in argv and os.path.exists((bf or "x") + ".sealed.md")
                      and (bf or "x") + ".sealed.md" in handed and "could not be written" in text)
            out.append((want_host, ok, rc, text[:200], argv[-6:]))
    finally:
        SM.restore(was)
    return all(x[1] for x in out), out


def t_a_router_route_places_the_run_with_its_account():
    """RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_NINE: the router routed FlowWorks 0.2.0 to SteveDesktop on
    account steven; the Stage 3 launch kept the account but started on Archmagi (under its line), whose login is
    system, and detached_helper refused it: "live account system is not the picked account steven". The route's
    machine places the run (unless a game or a session keeps it here), and its account goes only with its machine."""
    takes_host = lambda mod, cap, item, host=None, **k: None
    steve = {"provider": "Claude", "machine": "SteveDesktop", "account": "steven", "model": "opus"}
    arch = {"provider": "Claude", "machine": "Archmagi", "account": "system", "model": "opus"}
    SH._placed.clear()
    placed = {
        "steve_under_line": MD.placed_kw(CFG, MOD, {}, {"router_route": steve}, {"stage_host": reading(UNDER)},
                                         takes_host).get("host"),
        "arch_at_line": MD.placed_kw(CFG, MOD, {}, {"router_route": arch}, {"stage_host": reading(AT_LINE)},
                                     takes_host).get("host"),
        "steve_session_here": MD.placed_kw(CFG, MOD, {"session": "s1"}, {"router_route": steve},
                                           {"stage_host": reading(AT_LINE)}, takes_host).get("host"),
        "steve_game_kw_here": MD.placed_kw(CFG, MOD, {"game": "a"}, {"router_route": steve},
                                           {"stage_host": reading(AT_LINE)}, takes_host).get("host"),
        "steve_game_arg_here": MD.placed_kw(CFG, MOD, {}, {"router_route": steve},
                                            {"stage_host": reading(AT_LINE)}, takes_host, game="a").get("host"),
        "no_route_at_line": MD.placed_kw(CFG, MOD, {}, {}, {"stage_host": reading(AT_LINE)}, takes_host).get("host"),
    }
    # the rule's own off switch and its not-for list keep the run here, route or none
    placed.update({
        "steve_not_for_mod": MD.placed_kw(dict(CFG, stage_hosts_not_for={MOD: "a tool on Archmagi only"}), MOD, {},
                                          {"router_route": steve}, {"stage_host": reading(AT_LINE)}, takes_host).get("host"),
        "steve_rule_off": MD.placed_kw(dict(CFG, stage_hosts=False), MOD, {}, {"router_route": steve},
                                       {"stage_host": reading(AT_LINE)}, takes_host).get("host"),
    })
    SH._placed.clear()
    want_placed = {"steve_under_line": "SteveDesktop", "arch_at_line": None, "steve_session_here": None,
                   "steve_game_kw_here": None, "steve_game_arg_here": None, "no_route_at_line": "SteveDesktop"}
    picked = {}
    with Patch((M, "load", lambda root, mod: {"stage": "offline_build"}), (MD, "pilot_ledger", lambda root, mod: False)):
        for name, route, kw in (("steve_on_steve", steve, {"host": "SteveDesktop"}), ("steve_here", steve, {}),
                                ("arch_here", arch, {}), ("arch_on_steve", arch, {"host": "SteveDesktop"})):
            seen = []
            MD.launch_stage(TMP, CFG, {"mods": {}}, MOD, 10, "RIMMANDRAKE_X_ITEM", now=NOW, router_route=route,
                            launch=lambda *a, **k: (seen.append(k), (0, "DETACHED u", "u"))[1], **kw)
            picked[name] = ((seen[0].get("env") or {}).get("RM_PICKED_ACCOUNT") if seen else "no launch")
    want_picked = {"steve_on_steve": "steven", "steve_here": None, "arch_here": "system", "arch_on_steve": None}
    want_placed.update(steve_not_for_mod=None, steve_rule_off=None)
    return placed == want_placed and picked == want_picked, (placed, picked)


def t_a_reused_route_binds_the_machines_live_login():
    """RIMMANDRAKE_REPAIR_DIRECTSUN_FORM_REFUSAL_AT_THE_GATE: DirectSun 0.1.0's route was chosen at visit 1 on Archmagi
    with its login then, system, and reused about ten hours later for in-game visit 2; the account plan had switched
    Archmagi's login to steven meanwhile, and detached_helper refused the launch: "live account steven is not the
    picked account system". A reused route's account is a login of the past: the run binds the machine's live login.
    A fresh route's account (read moments ago) is still pinned."""
    import run_host
    arch = {"provider": "Claude", "machine": "Archmagi", "account": "system", "model": "opus"}
    picked, bound = {}, {}
    with Patch((M, "load", lambda root, mod: {"stage": "in_game"}), (MD, "pilot_ledger", lambda root, mod: False)):
        for name, route in (("fresh", dict(arch, bound=True, reused=False)), ("reused", dict(arch, bound=True, reused=True))):
            seen = []
            MD.launch_stage(TMP, CFG, {"mods": {}}, MOD, 10, "RIMMANDRAKE_X_ITEM", now=NOW, router_route=route,
                            launch=lambda *a, **k: (seen.append(k), (0, "DETACHED u", "u"))[1])
            pick = (seen[0].get("env") or {}).get("RM_PICKED_ACCOUNT") if seen else "no launch"
            picked[name] = pick
            bound[name] = run_host.bind_account(pick, lambda: "steven")
    want_picked = {"fresh": "system", "reused": None}
    return (picked == want_picked and bound["reused"] == ("steven", None) and bound["fresh"][0] is None,
            (picked, bound))


LIVE_ITEMS = ["RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO", "RIMMANDRAKE_WORD_FIRE_START_MARK_SHOWS_RAW_CAUSE_IDS"]
CLOSED = "pinned machine Archmagi is closed: Archmagi: no free Claude slots"
STEVE_CFG = dict(CFG, host_games=["Steve1", "Steve2"], game_instances=["a", "b"])


def live_fixer(arch_route, bridge, steve_route=None, pilot=False, cfg=STEVE_CFG, routes=None, refused=None,
               ledger=True, load=UNDER, items=None):
    """One live road-back fixer (an item that needs game-up; the mod's ledger is a pilot ledger) through the real
    `_execute_one`, with the work router's answer for Archmagi and for the host, and each game's lock, stood in.
    -> (what the launcher got, the row)."""
    got = {}
    fix_items = list(items if items is not None else LIVE_ITEMS)

    def launch_brief(item, text, model, cap, seat="BENCH", env=None, host=None, **kw):
        got.update(item=item, text=text, env=dict(env or {}), host=host)
        if refused:
            return 1, "REFUSED: " + refused, None
        return 0, "DETACHED rm-detached-bench-l", "rm-detached-bench-l"

    def hand_route(item, model, env, host=None):
        (routes if routes is not None else []).append((host, env.get("RM_GAME_INSTANCE")))
        return (steve_route if host else arch_route)

    def ledger_open(root, mod, aut, brief, **k):
        got["remote"] = bool(k.get("remote"))
        return {"brief": brief, "env": {}, "remote": k.get("remote")}

    SH._placed.clear()
    row = {"mod": MOD, "aut": "fixer", "stage": "in_game", "cap": 10, "why": "x", "fix_item": fix_items[0],
           "fix_items": fix_items, "fix_for": "exit", "pilot": pilot}
    with Patch((AUT, "fixer_brief", lambda *a, **k: "# fixer"), (AUT, "pilot_brief", lambda *a, **k: "# pilot"),
               (AUT, "pilot_run_model", lambda r, m: m), (AUT, "open_road_back", lambda *a, **k: {}),
               (MD, "pilot_ledger", lambda root, mod: ledger),
               (MD, "ledger_open", ledger_open),
               (MD, "ledger_after", lambda *a, **k: "ledger"),
               (M, "ledger_needs", lambda root, ids: {i: "game-up" for i in ids}),
               (M, "game_takeable", lambda stage: True)):
        AUT._execute_one(TMP, cfg, {"mods": {MOD: {}}}, row, NOW, lambda *a, **k: (True, "filed"), launch_brief, set(),
                         lambda item: (True, "pushed"), fx={"stage_host": reading(load), "hand_route": hand_route,
                                                            "bridge": lambda p, game="a": bridge[game]})
    return got, row


FREE, HELD = (True, "TAKEABLE"), (False, "NOT TAKEABLE  held")
# a run on a game that Archmagi keeps starts pinned to Archmagi (`--host local`): with no pin the work router read it as
# offline work and started DirectSun's game-up fixer on SteveDesktop with no game, 2026-12-16 20:34Z
# (RIMMANDRAKE_FIX_LAUNCHER_SENDS_GAME_UP_ITEM_TO_OFFLINE_BRIEF)
KEPT = "local"
ARCH_OK, ARCH_CLOSED, STEVE_OK = {"ok": True, "route": {"machine": "Archmagi"}}, {"ok": False, "why": CLOSED}, {"ok": True, "route": {"machine": "SteveDesktop"}}


def t_a_live_fixer_goes_to_a_free_steve_game_when_archmagi_cannot_take_it():
    """RIMMANDRAKE_FIND_OUT_WHETHER_A_LIVE_FIXER_MUST_STAY_ON (2026-12-13): Pyrelands' road-back fixer (an item that
    needs game-up) read launch_wait for 315 minutes, "pinned machine Archmagi is closed: Archmagi: no free Claude
    slots", while SteveDesktop had 3 free Claude slots and a free game. A live fixer starts on a free SteveDesktop game
    when Archmagi has no Claude slot for it, or no free game."""
    out = {}
    for name, arch, bridge, want in (
            ("no-slot-steve1-free", ARCH_CLOSED, {"a": FREE, "b": FREE, "stevedesktop": FREE, "stevedesktop.b": FREE}, ("stevedesktop", "a")),
            ("no-slot-steve2-free", ARCH_CLOSED, {"a": FREE, "b": FREE, "stevedesktop": HELD, "stevedesktop.b": FREE}, ("stevedesktop", "b")),
            ("no-arch-game-free", ARCH_OK, {"a": HELD, "b": HELD, "stevedesktop": HELD, "stevedesktop.b": FREE}, ("stevedesktop", "b"))):
        routes = []
        got, row = live_fixer(arch, bridge, STEVE_OK, routes=routes)
        out[name] = (got.get("host"), got.get("env", {}).get("RM_GAME_INSTANCE"), routes, got.get("remote"), row.get("host_why"))
        if (out[name][0], out[name][1]) != want or not routes or routes[-1] != want or got.get("remote") is not True:
            return False, out
        game = {"a": "Steve1", "b": "Steve2"}[want[1]]
        repair = f"game-repair {MOD} --game {game} "
        if f"## Your game: {game}" not in got["text"].splitlines() or repair not in got["text"]:
            return False, ("the brief does not name its Steve game and its game-repair", name, got["text"][:400])
    return True, out


def t_a_live_fixer_stays_on_archmagi_while_it_has_a_slot_and_a_game():
    got, row = live_fixer(ARCH_OK, {"a": FREE, "b": HELD, "stevedesktop": FREE, "stevedesktop.b": FREE}, STEVE_OK)
    got2, row2 = live_fixer(None, {"a": HELD, "b": HELD, "stevedesktop": FREE, "stevedesktop.b": FREE}, None)
    got3, row3 = live_fixer(ARCH_CLOSED, {"a": FREE, "b": FREE, "stevedesktop": FREE, "stevedesktop.b": FREE}, None)
    return (got.get("host") == KEPT and got2.get("host") == KEPT and got3.get("host") == KEPT
            and not got.get("remote") and not got2.get("remote") and not got3.get("remote")
            and "RM_GAME_INSTANCE" not in got["env"] and "RM_GAME_INSTANCE" not in got2["env"]
            and "RM_GAME_INSTANCE" not in got3["env"]
            and "Archmagi keeps it" in str(row.get("host_why"))
            and "no router reading" in str(row2.get("host_why"))
            and "no router reading" in str(row3.get("host_why"))), (
        got, row.get("host_why"), got2, row2.get("host_why"), got3, row3.get("host_why"))


def t_a_live_fixer_waits_when_no_steve_game_or_route_is_open():
    """No SteveDesktop game free, SteveDesktop's own route refused, the rule off, the mod named in stage_hosts_not_for, a
    refusal that is no capacity wait (a hold on the mod): the fixer is launched where it was, so the refusal stands."""
    free = {"a": FREE, "b": FREE, "stevedesktop": FREE, "stevedesktop.b": FREE}
    held = {"a": FREE, "b": FREE, "stevedesktop": HELD, "stevedesktop.b": HELD}
    cases = {"both-steve-games-held": (ARCH_CLOSED, held, STEVE_OK, STEVE_CFG),
             "steve-route-refused": (ARCH_CLOSED, free, {"ok": False, "why": "SteveDesktop: no free Claude slots"}, STEVE_CFG),
             "rule-off": (ARCH_CLOSED, free, STEVE_OK, dict(STEVE_CFG, stage_hosts=False)),
             "mod-not-for-a-host": (ARCH_CLOSED, free, STEVE_OK, dict(STEVE_CFG, stage_hosts_not_for={MOD: "no tool"})),
             "no-steve-games-named": (ARCH_CLOSED, free, STEVE_OK, dict(STEVE_CFG, host_games=[])),
             "a-hold-is-no-wait": ({"ok": False, "why": "%s is held: his hold" % MOD}, free, STEVE_OK, STEVE_CFG)}
    out = {}
    for name, (arch, bridge, steve, cfg) in cases.items():
        got, row = live_fixer(arch, bridge, steve, cfg=cfg)
        out[name] = (got.get("item"), got.get("host"), "RM_GAME_INSTANCE" in got.get("env", {}), row.get("host_why"))
    return all(v[:3] == (LIVE_ITEMS[0], KEPT, False) for v in out.values()), out


def t_a_live_fixer_of_a_mod_with_no_pilot_ledger_goes_too():
    """2026-12-13 7:24 AM PST: with the placement code live, Pyrelands' line read "placement: Archmagi keeps it: it
    drives a, a game of Archmagi". Pyrelands is no pilot-ledger mod, so `_execute_one` read its fixer as not live and
    never asked for a SteveDesktop game, while `_gate` (fixer_needs_game) and the launcher (the game pinned from the
    item's name) both treated it as a run on a game. One fact, one answer: a fixer whose items need the game is placed
    by the live rule, with a pilot ledger or without, even when Archmagi is at its load line and the item name carries
    no IN_GAME_VISIT token."""
    free = {"a": FREE, "b": FREE, "stevedesktop": FREE, "stevedesktop.b": FREE}
    held = {"a": FREE, "b": FREE, "stevedesktop": HELD, "stevedesktop.b": HELD}
    plain = ["RIMMANDRAKE_RUN_PYRE_FIRE_CATCHES_THIRD_ON_RAIN_BUILD"]
    got, row = live_fixer(ARCH_CLOSED, free, STEVE_OK, ledger=False)
    got2, row2 = live_fixer(ARCH_OK, free, STEVE_OK, ledger=False)
    got3, row3 = live_fixer(ARCH_CLOSED, free, STEVE_OK, ledger=False, load=AT_LINE, items=plain)
    got4, row4 = live_fixer(ARCH_OK, free, STEVE_OK, ledger=False, load=AT_LINE, items=plain)
    got5, row5 = live_fixer(ARCH_CLOSED, held, STEVE_OK, ledger=False, load=AT_LINE, items=plain)
    return ((got.get("host"), got.get("env", {}).get("RM_GAME_INSTANCE")) == ("stevedesktop", "a")
            and got2.get("host") == KEPT and "RM_GAME_INSTANCE" not in got2.get("env", {})
            and (got3.get("host"), got3.get("env", {}).get("RM_GAME_INSTANCE")) == ("stevedesktop", "a")
            and "## Your game: Steve1" in got3.get("text", "").splitlines()
            and got4.get("host") == KEPT and "RM_GAME_INSTANCE" not in got4.get("env", {})
            and got5.get("host") == KEPT and "RM_GAME_INSTANCE" not in got5.get("env", {})), (
        got.get("host"), got.get("env"), row.get("host_why"),
        got2.get("host"), row2.get("host_why"),
        got3.get("host"), got3.get("env"), row3.get("host_why"),
        got4.get("host"), row4.get("host_why"),
        got5.get("host"), row5.get("host_why"))


def t_the_router_reads_a_far_games_lock_over_its_door():
    """2026-12-13 8:40 AM PST: Steve2 was free, the tick placed Pyrelands' fixer beside it, and the work router refused:
    "pinned game Steve2 waits: COULD NOT LOOK: game lock for Steve2: Steve2 is a game on stevedesktop, not on this
    machine (archmagi ...)". The router's start check read a pinned game's lock on this machine only. A game of another
    machine is read over its door, as the tick reads it: free gives no wait, held gives the holder's line, and a reading
    that fails is could not look, never free."""
    import work_router as WR

    def boom(g):
        raise OSError("door closed")
    free = WR._check_start_game_lock("Steve2", far_idle=lambda g: (True, "TAKEABLE  Steve2: FREE"), mach="archmagi")
    held = WR._check_start_game_lock("Steve2", far_idle=lambda g: (False, "NOT TAKEABLE  Steve2: HELD by RUNNER"),
                                     mach="archmagi")
    blind = WR._check_start_game_lock("Steve2", far_idle=boom, mach="archmagi")
    return (free is None and "HELD by RUNNER" in str(held) and "door closed" in str(blind)
            and "not on this machine" not in str(held) + str(blind)), (free, held, blind)


def t_a_waiting_live_fixer_says_why_it_was_not_placed():
    """2026-12-13 7:10 AM PST: with the placement code live and both SteveDesktop games held, the tick's line for
    Pyrelands still read only "pinned machine Archmagi is closed: Archmagi: no free Claude slots": nobody could tell
    from the screen whether the placement was tried. The wait line carries the placement's reason."""
    held = {"a": FREE, "b": FREE, "stevedesktop": HELD, "stevedesktop.b": HELD}
    got, row = live_fixer(ARCH_CLOSED, held, STEVE_OK, refused=CLOSED)
    return (row.get("decision") == "launch_wait" and CLOSED in str(row.get("why"))
            and "no SteveDesktop game is free" in str(row.get("why"))), (row.get("decision"), row.get("why"))


def t_a_test_pilot_sitting_stays_on_archmagi():
    """A Test Pilot sitting keeps this machine's games (stage-host page): never placed, even when Archmagi refuses it."""
    routes = []
    got, row = live_fixer(ARCH_CLOSED, {"a": FREE, "b": FREE, "stevedesktop": FREE, "stevedesktop.b": FREE}, STEVE_OK,
                          pilot=True, routes=routes)
    return got.get("host") == KEPT and "RM_GAME_INSTANCE" not in got["env"] and not routes, (got, routes)


def t_a_hand_route_names_the_steve_game_of_its_host():
    """The launcher's router read a bare game letter as Archmagi's game: a run given --host stevedesktop and
    RM_GAME_INSTANCE=b was refused "pinned game ArchBig runs on Archmagi, not pinned machine SteveDesktop" (the item's
    IN_GAME_VISIT name also pins game a). With a host and an explicit game, the letter is that host's game; with no host
    the letter stays as it was. With --host local on a plain item and empty env (Archmagi-kept game fixer, 0.2.1),
    the router request pins machine Archmagi."""
    seen = []
    out = {}
    for host, letter, want in (("stevedesktop", "b", "Steve2"), ("stevedesktop", "a", "Steve1"), (None, "b", "b")):
        seen.clear()
        args = argparse.Namespace(host=host, item=LIVE_ITEMS[0], resume=None, model="opus", effort=None, despite_off=None,
                                  ordered_fix=None, despite_load=None, by_program="maturation")
        DH.route_hand_launch(args, {"RM_GAME_INSTANCE": letter}, model_stated=True,
                             router_fx={"router_binds": True, "router_route": lambda req: (seen.append(req), {"provider": "Claude"})[1]})
        out[(host, letter)] = (seen[0]["pins"].get("game") if seen else "no request", want)
    seen.clear()
    local_args = argparse.Namespace(host=KEPT, item="RIMMANDRAKE_REBUILD_DIRECTSUN_WALK_SAVE_AND_VERIFY_LOOK_READY",
                                    resume=None, model="opus", effort=None, despite_off=None,
                                    ordered_fix=None, despite_load=None, by_program="maturation")
    DH.route_hand_launch(local_args, {}, model_stated=True,
                         router_fx={"router_binds": True, "router_route": lambda req: (seen.append(req), {"provider": "Claude"})[1]})
    out[(KEPT, None)] = (seen[0]["pins"].get("machine") if seen else "no request", "Archmagi")
    return all(a == b for a, b in out.values()), out


def mutants():
    """Plant each fault in turn: the test named must go red, or the test would pass on a broken placement (exit 1)."""
    import game_names as GN
    import list_dispatch as LD
    show, host_room, place = GN.show, LD.host_room, SH.place

    def room_blind_to(**blind):     # the real host_room, reading a host whose facts say `blind` instead of the truth
        return lambda cfg, hosts, new=0: host_room(cfg, {h: dict(f, **blind) for h, f in (hosts or {}).items()}, new)

    def place_reading_eagerly(lane, mod, load, cores, hosts, placed=None, not_for=None):
        facts = hosts() if callable(hosts) else hosts       # the ssh reading, whatever the load
        return place(lane, mod, load, cores, facts, placed, not_for)
    planted = (
        ("a-live-fixer-never-placed", t_a_live_fixer_goes_to_a_free_steve_game_when_archmagi_cannot_take_it,
         (AUT, "live_fixer_elsewhere", lambda *a, **k: (None, "planted"))),
        ("a-hold-read-as-a-wait", t_a_live_fixer_waits_when_no_steve_game_or_route_is_open,
         (AUT, "wait_refusal", lambda text: True)),
        ("steve-games-read-as-archmagis", t_a_hand_route_names_the_steve_game_of_its_host,
         (GN, "show", lambda g, mach=None: show(g))),
        ("pilot-placed-too", t_a_test_pilot_sitting_stays_on_archmagi,
         (AUT, "live_fixer_elsewhere", lambda *a, **k: ({"host": "stevedesktop", "game": "stevedesktop", "letter": "a"}, "planted"))),
        ("room-ignores-the-account-gate", t_no_room_or_no_reading_keeps_the_run_here,
         (LD, "host_room", room_blind_to(gate=True, gate_why="ok"))),
        ("room-ignores-the-account-line", t_no_room_or_no_reading_keeps_the_run_here,
         (LD, "host_room", room_blind_to(left=60.0))),
        ("room-ignores-the-disk", t_no_room_or_no_reading_keeps_the_run_here,
         (LD, "host_room", room_blind_to(pool_more=None))),
        ("host-facts-read-under-the-line", t_archmagi_under_its_line_keeps_the_run, (SH, "place", place_reading_eagerly)),
    )
    bad = 0
    for name, test, trip in planted:
        patch = Patch(trip)
        try:
            patch.__enter__()
        except AttributeError as e:     # a planted target that is gone plants no fault: the harness is broken, not red
            print("ERROR planted target missing, no fault planted: %s (%s)" % (name, e))
            bad += 1
            continue
        try:
            ok, _why = test()
        except Exception:   # noqa: BLE001  a crash is red as well
            ok = False
        finally:
            patch.__exit__()
        print("%s %s" % ("RED (as planted)" if not ok else "STILL GREEN: the test misses the fault", name))
        bad += bool(ok)
    return 1 if bad else 0


def main():
    try:
        if "--mutants" in sys.argv[1:]:
            return mutants()
        tests = [t_an_offline_stage_goes_to_a_host_when_archmagi_is_at_its_line, t_a_stage_that_needs_a_game_stays_on_archmagi,
                 t_archmagi_under_its_line_keeps_the_run, t_no_room_or_no_reading_keeps_the_run_here,
                 t_a_resumed_session_stays_here, t_a_steward_run_goes_to_a_host_too,
                 t_a_fixer_on_an_in_game_item_stays_with_its_game, t_a_remote_run_keeps_its_mod_and_stage,
                 t_a_remote_holder_brief_asks_for_lease_renewal, t_a_remote_blind_judge_reads_its_sealed_file_on_the_host,
                 t_a_router_route_places_the_run_with_its_account, t_a_reused_route_binds_the_machines_live_login,
                 t_a_live_fixer_goes_to_a_free_steve_game_when_archmagi_cannot_take_it,
                 t_a_live_fixer_stays_on_archmagi_while_it_has_a_slot_and_a_game,
                 t_a_live_fixer_waits_when_no_steve_game_or_route_is_open, t_a_waiting_live_fixer_says_why_it_was_not_placed,
                 t_the_router_reads_a_far_games_lock_over_its_door,
                 t_a_live_fixer_of_a_mod_with_no_pilot_ledger_goes_too,
                 t_a_test_pilot_sitting_stays_on_archmagi,
                 t_a_hand_route_names_the_steve_game_of_its_host]
        bad = 0
        for t in tests:
            try:
                ok, why = t()
            except Exception as e:  # noqa: BLE001  a crash is a FAIL with its cause
                import traceback
                ok, why = False, "%s: %s %s" % (type(e).__name__, e, traceback.format_exc()[-900:])
            bad += not ok
            print("%s %s%s" % ("PASS" if ok else "FAIL", t.__name__[2:].replace("_", "-"), "" if ok else ": %s" % (why,)))
        print("ALL PASS" if not bad else "%d of %d FAIL" % (bad, len(tests)))
        return 1 if bad else 0
    finally:
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
