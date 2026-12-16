#!/usr/bin/env python3
"""selftest_site_watch.py - the quiet reading that the bridge client takes and site_watch judges (line
RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED; page design/RimMandrake/quiet_enforcement_2026-12-14.md §3).

The danger: a dormant mechanoid cluster stood in 35 keeper saves of ExplosiveKnockback, and hostile lords stood on unread
maps of Ignition's and LeaningScrub's range saves, while their scenes read PASS. Each test plants one interferer on a fake
game behind a real rimbridge_client.RimBridge (only the socket is faked) and checks that a would-be PASS becomes SITE.

    python3 src/RimMandrake/Utils/selftest_site_watch.py        exit 0 all pass, 1 a failure
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(SRC, "rimflow"))

JOURNAL = tempfile.mkdtemp(prefix="selftest_site_watch_")
os.environ["RM_SITE_WATCH_DIR"] = JOURNAL          # the journal of this test only, never a real game's
os.environ["RM_STEP_PATH"] = "slow"                # a literal step call: the hook is what is tested, not tickburst

import rimbridge_client as RC  # noqa: E402
import site_watch as SW        # noqa: E402
import live_kinds as LK        # noqa: E402

FAILS = []
PORT = 59991


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, (": " + str(detail)[:400]) if not ok or detail else ""))
    if not ok:
        FAILS.append(name)


def empty_map(mid=0, current=True):
    return {"id": mid, "index": mid, "current": current, "size": "250x250", "hostiles": [], "hostilesTotal": 0,
            "lords": [], "threats": [], "colonists": [], "fires": 0, "fireCells": [], "conditions": []}


class FakeGame(RC.RimBridge):
    """A real RimBridge whose socket is a dict: call() and its site_watch hook run as on a live game."""

    def __init__(self, maps=None, census=True, storyteller=False, queued=0):
        RC.RimBridge.__init__(self, host="127.0.0.1", port=PORT)
        self.maps = maps or [empty_map()]
        self.has_census, self.storyteller, self.queued = census, storyteller, queued
        self.sent = []
        self.tick = 100
        self.quiet_read = None      # the fallback's jawa/quiet_site read reply
        self.pawns = []

    def _call_one(self, tool, params=None, check=True):
        self.sent.append(tool)
        p = params or {}
        if tool == SW.CENSUS_TOOL:
            if not self.has_census:
                return {"success": False, "message": "unknown tool jawa/site_census"}
            return {"success": True, "ticksGame": self.tick, "currentMap": 0, "storyteller": self.storyteller,
                    "queued": self.queued, "calm": not self.storyteller, "readErrors": [], "maps": json.loads(json.dumps(self.maps))}
        if tool in SW.CLOCK_TOOLS:
            self.tick += p.get("ticks") or 600
            return {"success": True, "ticksGame": self.tick}
        if tool == "rimworld/load_game":
            return {"success": p.get("saveName") != "missing", "message": "loaded"}
        if tool == "jawa/quiet_site":
            return self.quiet_read
        if tool == "jawa/list_pawns":
            return {"success": True, "pawns": self.pawns}
        if tool == "rimworld/get_game_info":
            return {"success": True, "mapCount": len(self.maps)}
        return {"success": True}


def hostile(id_, def_, faction="Mechanoid", x=163, z=180, **kw):
    return dict({"id": id_, "def": def_, "kind": def_, "faction": faction, "x": x, "z": z, "downed": False,
                 "dormant": False, "fogged": False, "mental": None, "lord": None}, **kw)


def planted(name):
    """One interferer of each kind the brief names, as jawa/site_census reports it."""
    m = empty_map()
    if name == "dormant cluster":
        m["hostiles"] = [hostile("Mech_Cyclops2803", "Mech_Cyclops", x=162, z=187, dormant=True, fogged=True,
                                 lord="LordJob_SleepThenAssaultColony")]
        m["lords"] = [{"job": "LordJob_SleepThenAssaultColony", "faction": "Mechanoid", "pawns": 3}]
        m["hostilesTotal"] = 1
    elif name == "dormant mech, no lord":
        m["hostiles"] = [hostile("Mech_Scyther7", "Mech_Scyther", x=150, z=160, dormant=True)]
        m["hostilesTotal"] = 1
    elif name == "fogged hostile":
        m["hostiles"] = [hostile("Fingerspike4431", "Fingerspike", faction="Entities", x=24, z=230, fogged=True)]
        m["hostilesTotal"] = 1
    elif name == "raid lord":
        m["lords"] = [{"job": "LordJob_AssaultColony", "faction": "Pirates", "pawns": 4}]
    elif name == "manhunter":
        m["hostiles"] = [hostile("Thrumbo77", "Thrumbo", faction=None, x=40, z=41, mental="ManhunterPermanent")]
        m["hostilesTotal"] = 1
    elif name == "fire":
        m["fires"], m["fireCells"] = 2, ["10,12", "11,12"]
    elif name == "downed colonist":
        m["colonists"] = [{"id": "Jawa12", "x": 5, "z": 6, "downed": True, "mental": None}]
    return [m]


def run_on(game, steps=(("rimworld/load_game", {"saveName": "RM_Stage"}), ("jawa/run_until", {"condition": "x"}))):
    for tool, params in steps:
        game.call(tool, params)


def pass_row(since, declared=None):
    row = {"test": "T_KNOCKBACK", "verdict": "PASS", "game": "Steve1", "run_started": since}
    if declared:
        row["declared"] = declared
    return row


def reader_of(port):
    return lambda game, since, until: SW.window(port, since, until)


def fresh_journal():
    for f in os.listdir(JOURNAL):
        os.remove(os.path.join(JOURNAL, f))


# ------------------------------------------------------------------------------------------------ planted faults
def t_each_planted_interferer_turns_a_pass_into_site():
    for name in ("dormant cluster", "dormant mech, no lord", "fogged hostile", "raid lord", "manhunter", "fire", "downed colonist"):
        fresh_journal()
        since = SW.time.time() - 1
        g = FakeGame(maps=planted(name))
        run_on(g)
        row, refusal = SW.gate_row(pass_row(since), reader=reader_of(PORT))
        judged = SW.judge(SW.window(PORT, since))
        outcome, why = SW.gate("PASS", judged)
        check("planted %s: a would-be PASS becomes SITE, the interferer named and placed" % name,
              refusal is None and row["verdict"] == "UNMEASURED" and row.get("class") == "SITE" and row.get("site_breach")
              and outcome == "SITE" and "map 0" in why,
              {"row": {k: row.get(k) for k in ("verdict", "class", "site_breach")}, "outcome": outcome, "why": why})


def t_interferer_on_non_current_map_turns_a_pass_into_site():
    fresh_journal()
    since = SW.time.time() - 1
    second = dict(planted("raid lord")[0], id=1, index=1, current=False)
    g = FakeGame(maps=[empty_map(0, True), second])
    run_on(g)
    row, refusal = SW.gate_row(pass_row(since), reader=reader_of(PORT))
    judged = SW.judge(SW.window(PORT, since))
    outcome, why = SW.gate("PASS", judged)
    check("planted raid lord on non-current map 1: a would-be PASS becomes SITE and names map 1",
          refusal is None and row["verdict"] == "UNMEASURED" and row.get("class") == "SITE" and row.get("site_breach")
          and outcome == "SITE" and "map 1" in why,
          {"row": {k: row.get(k) for k in ("verdict", "class", "site_breach")}, "outcome": outcome, "why": why})


def t_site_breach_carries_its_cause_to_the_live_outcome():
    fresh_journal()
    since = SW.time.time() - 1
    run_on(FakeGame(maps=planted("dormant cluster")))
    row, refusal = SW.gate_row(pass_row(since), reader=reader_of(PORT))
    word, why = LK.outcome(row)
    check("a site breach remains ENVIRONMENT FAULT rather than holding later valid runs as UNRESOLVED",
          refusal is None and word == LK.ENVIRONMENT and row.get("spoiled_by")
          and "site" in row["spoiled_by"] and "map 0" in row["spoiled_by"],
          {"word": word, "why": why, "row": row})


def t_storyteller_on_and_a_queued_incident_are_breaches():
    for label, kw in (("storyteller on", {"storyteller": True}), ("incident queued", {"queued": 1})):
        fresh_journal()
        since = SW.time.time() - 1
        run_on(FakeGame(**kw))
        outcome, why = SW.gate("PASS", SW.judge(SW.window(PORT, since)))
        check("%s: a would-be PASS becomes SITE" % label, outcome == "SITE", why)


def t_a_quiet_site_keeps_its_pass():
    fresh_journal()
    since = SW.time.time() - 1
    g = FakeGame()
    run_on(g)
    row, refusal = SW.gate_row(pass_row(since), reader=reader_of(PORT))
    check("a quiet site: PASS stands, site_checked, readings after the load and after the clock",
          refusal is None and row["verdict"] == "PASS" and row["site_checked"] and row["site"]["state"] == "QUIET"
          and g.sent.count(SW.CENSUS_TOOL) == 2, {"row": row, "sent": g.sent})


def t_a_declared_hostile_is_excused_and_nothing_else():
    decl = [{"kind": "hostile", "def": "Mech_Cyclops", "why": "the knockback hits one live mechanoid"}]
    fresh_journal()
    since = SW.time.time() - 1
    run_on(FakeGame(maps=planted("dormant cluster")))
    row, _ = SW.gate_row(pass_row(since, decl), reader=reader_of(PORT))
    check("a declared hostile (and its lord) is excused: PASS stands", row["verdict"] == "PASS" and row["site"]["excused"],
          row["site"])
    maps = planted("dormant cluster")
    maps[0]["hostiles"].append(hostile("Mech_Lancer9", "Mech_Lancer", x=1, z=2))
    maps[0]["hostilesTotal"] = 2
    fresh_journal()
    run_on(FakeGame(maps=maps))
    row, _ = SW.gate_row(pass_row(since, decl), reader=reader_of(PORT))
    check("a declared hostile excuses only itself: an undeclared one beside it is SITE",
          row["verdict"] == "UNMEASURED" and row.get("class") == "SITE" and any("Mech_Lancer9" in b for b in row["site"]["breaches"]),
          row["site"])
    check("a declaration with no why is refused", SW.check_declared([{"kind": "hostile", "why": "needed"}]) != []
          and SW.check_declared([{"kind": "goblin", "why": "a goblin is needed here"}]) != [])


def t_no_reading_is_could_not_look_never_pass():
    row, refusal = SW.gate_row(pass_row(SW.time.time()), reader=lambda g, a, b: [])
    check("no reading in the window: UNMEASURED, COULD NOT LOOK, site_checked false",
          refusal is None and row["verdict"] == "UNMEASURED" and row["outcome"] == "COULD NOT LOOK" and not row["site_checked"],
          row)
    row, refusal = SW.gate_row({"test": "T", "verdict": "PASS", "game": "Steve1"})
    check("a PASS row with no run_started is refused, with its path", refusal and "run_started" in refusal, refusal)
    row, refusal = SW.gate_row({"test": "T", "verdict": "UNMEASURED", "game": "Steve1"})
    check("a row that does not claim PASS or FAIL is not read", refusal is None and "site" not in row, row)


def t_the_fallback_reads_the_current_map_and_names_the_others_unread():
    g = FakeGame(maps=[empty_map(), empty_map(1, False)], census=False)
    g.quiet_read = {"success": True, "mapId": 0, "ticksGame": 7, "calm": True, "controls": [
        {"name": "storyteller", "status": "HELD"},
        {"name": "incident_queue", "status": "CALM", "detail": "0 queued"},
        {"name": "hostiles", "status": "NOT_CALM", "things": ["Mech_Cyclops2803 Mech_Cyclops (Mechanoid) at 162,187"]},
        {"name": "fires", "status": "CALM", "things": []},
        {"name": "game_conditions", "status": "CALM", "things": []},
        {"name": "threat_structures", "status": "CALM", "things": []}]}
    g.pawns = [{"id": "Jawa1", "intelligence": "Humanlike", "downed": False, "mentalState": None}]
    r = SW.census(lambda t, p: g._call_one(t, p))
    j = SW.judge([r])
    check("fallback: the current map's hostile is a breach at its cell",
          j["state"] == "BREACH" and j["breaches"][0]["x"] == 162 and j["breaches"][0]["z"] == 187, j)
    check("fallback: the other map is named unread", any("1 other map" in u for u in j["unread"]), j["unread"])
    g.quiet_read["controls"][2] = {"name": "hostiles", "status": "CALM", "things": []}
    j = SW.judge([SW.census(lambda t, p: g._call_one(t, p))])
    check("fallback on a two-map game with no hostile in sight: UNREAD, never QUIET", j["state"] == "UNREAD", j)
    g.maps = [empty_map()]
    j = SW.judge([SW.census(g._call_one)])
    check("fallback: a verified zero queue on one quiet map permits PASS", SW.gate("PASS", j)[0] == "PASS", j)
    g.quiet_read["controls"][1] = {"name": "incident_queue", "status": "COULD_NOT_READ", "detail": "no queue"}
    j = SW.judge([SW.census(g._call_one)])
    check("fallback: an unread incident queue blocks PASS on one quiet map",
          j["state"] == SW.UNREAD and SW.gate("PASS", j)[0] == "UNMEASURED"
          and any("queue" in u for u in j["unread"]), j)
    g.quiet_read = {"success": False, "message": "no game"}
    j = SW.judge([SW.census(lambda t, p: g._call_one(t, p))])
    check("fallback that reads nothing: UNREAD", j["state"] == "UNREAD", j)


def t_the_hook_fires_on_loads_and_clock_advances_only():
    fresh_journal()
    g = FakeGame()
    g.call("jawa/list_pawns", {})
    g.call("rimworld/get_game_info", {})
    a = g.sent.count(SW.CENSUS_TOOL)
    g.call("rimworld/load_game", {"saveName": "missing"})
    b = g.sent.count(SW.CENSUS_TOOL)
    g.call("rimworld/load_game", {"saveName": "RM_Stage"})
    c = g.sent.count(SW.CENSUS_TOOL)
    g.call("jawa/step_game_ticks", {"ticks": 30})
    d = g.sent.count(SW.CENSUS_TOOL)
    g.call("jawa/step_game_ticks", {"ticks": 30})
    e = g.sent.count(SW.CENSUS_TOOL)
    g.call("rimworld/pause_game", {})
    f = g.sent.count(SW.CENSUS_TOOL)
    check("no reading after a read, none after a failed load, one after a load, none under %d ticks, one at %d, one at a "
          "pause" % (SW.SAMPLE_TICKS, SW.SAMPLE_TICKS), (a, b, c, d, e, f) == (0, 0, 1, 1, 2, 3), (a, b, c, d, e, f))
    check("each reading is journalled for the client's port", len(SW.window(PORT)) == 3, len(SW.window(PORT)))

    class Broken(FakeGame):
        def _call_one(self, tool, params=None, check=True):
            if tool == SW.CENSUS_TOOL or tool == "jawa/quiet_site":
                raise RC.RimBridgeError("socket gone")
            return FakeGame._call_one(self, tool, params, check)
    out = Broken().call("rimworld/load_game", {"saveName": "RM_Stage"})
    check("a census that raises never breaks the call that worked", out.get("success") is True, out)


def t_the_triggers_are_one_list():
    check("rimbridge_client._SITE_TRIGGERS == site_watch's load, clock and real-time tools",
          RC._SITE_TRIGGERS == frozenset(SW.LOAD_TOOLS + SW.CLOCK_TOOLS + SW.REALTIME_TOOLS),
          set(RC._SITE_TRIGGERS) ^ set(SW.LOAD_TOOLS + SW.CLOCK_TOOLS + SW.REALTIME_TOOLS))
    check("jawa/site_census is a read-only tool to the client", "jawa/site_census" in RC.READ_ONLY_TOOLS)


def t_the_journal_is_off_where_no_game_is_reached():
    saved = os.environ.pop("RM_SITE_WATCH_DIR")
    try:
        check("on WSL with no RM_SITE_WATCH_DIR the journal is off (a fake bridge never writes a real game's journal)",
              SW.journal_on() is (os.name == "nt"))
    finally:
        os.environ["RM_SITE_WATCH_DIR"] = saved
    fresh_journal()
    for at in (10.0, 20.0, 30.0):
        SW.append(PORT, dict(SW.quiet_fixture(at=at)))
    check("the window holds the readings with since <= at <= until", [r["at"] for r in SW.window(PORT, 15, 30)] == [20.0, 30.0])


# ------------------------------------------------------------------------------------------------ the routes
# Every route reaches a game through RimBridge.call. A module that sends a bridge request any other way skips the quiet
# reading; it is listed here with the reason it may, or this test fails and names it.
BYPASS_ALLOWED = {
    "src/RimMandrake/Utils/northstar_driver/transport.py": "read-only call_many batches (refused for any write tool)",
    "src/RimMandrake/Utils/site_watch.py": "the census itself (a read)",
    "src/RimMandrake/Utils/first_light.py": "tools/list only",
    "src/RimMandrake/bridgetools/prove_world_cache_audit.py": "tools/list only",
}


def t_no_route_reaches_a_game_around_the_hook():
    root = os.path.dirname(os.path.dirname(SRC))
    out = subprocess.run(["git", "-C", root, "grep", "-nE", r"\._call_one\(|\._call_routed\(|_send\(\{|_request\(", "--",
                          "src/*.py", "skills/*.py"], capture_output=True, text=True)
    check("git grep of the routes ran", out.returncode in (0, 1), out.stderr)
    bad = []
    for line in out.stdout.splitlines():
        path, _, text = line.partition(":")
        if "selftest" in path or path.endswith("rimbridge_client.py") or path in BYPASS_ALLOWED:
            continue
        if re.search(r"\._call_one\(|\._call_routed\(", text) or re.search(r"_send\(\{.*request", text) or \
                re.search(r"_request\(\"tools/call\"", text):
            bad.append(line[:200])
    check("no module outside rimbridge_client sends a bridge call around RimBridge.call (allowed: %s)"
          % ", ".join(sorted(BYPASS_ALLOWED)), not bad, bad)
    import inspect
    src = inspect.getsource(RC.RimBridge.call)
    check("RimBridge.call runs site_watch.after_call", "site_watch.after_call(self" in src)


# ------------------------------------------------------------------------------------------------ the readers of it
def t_scene_judge_makes_a_breach_environment_and_a_missing_reading_no_look():
    import scene_judge as SJ
    import live_kinds as LK
    d = tempfile.mkdtemp(prefix="selftest_site_watch_sj_")
    try:
        base = SJ.Verdict(LK.SUCCESS, 1, None, {}, True, {})
        run = {"site_watch": 1}
        r = SJ.site_gate(d, run, base)
        check("scene_judge: a run with no site.json is COULD NOT LOOK", r.outcome == LK.NO_LOOK and not r.counts_for_bar, r)
        g = SW.judge([{"at": 1, "tick": 5, "trigger": "verdict", "storyteller": False, "queued": 0, "unread": [],
                       "maps": planted("dormant cluster")}])
        with open(os.path.join(d, "site.json"), "w") as f:
            json.dump(g, f)
        r = SJ.site_gate(d, run, base)
        check("scene_judge: site.json BREACH makes ENVIRONMENT, no trial spent, interferer named and placed",
              r.outcome == LK.ENVIRONMENT and not r.counts_for_bar and r.evidence.get("site_breach")
              and "162,187" in json.dumps(r.first_failed, default=str), r)
        r = SJ.site_gate(d, {}, base)
        check("scene_judge: a run made before the reading existed stands", r.outcome == LK.SUCCESS, r)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_a_breach_spends_no_trial():
    import live_kinds as LK
    spec = {"test_kind": "B", "tag_evidence": "colonists leave for food; needs frozen and the door locked", "budget": 3}

    def row(breach):
        r = {"test": "c1", "verdict": "UNMEASURED", "outcome": LK.ENVIRONMENT, "spoiled_by": "a lord at 163,180",
             "mod_hash": "h", "game_build": "g", "class": "SITE"}
        if breach:
            r["site_breach"] = True
        return r
    kept = LK.reading(spec, [(1, row(True)) for _ in range(3)])
    spent = LK.reading(spec, [(1, row(False)) for _ in range(3)])
    check("live_kinds: three SITE breaches leave the kind B budget whole; three other spoils spend it",
          "3 of 3 budgeted run(s) left" in " ".join(kept["why"]) and spent["count"] == "inconclusive",
          (kept["why"], spent["why"]))


def t_a_live_look_with_an_undeclared_breach_is_site_before_any_judge():
    import judge_beside as JB

    class Look(object):
        def __init__(self, maps, census=True):
            self.maps, self.census, self.captured = maps, census, []

        def pause(self):
            return None

        def read_tick(self):
            return 500

        def scene_fingerprint(self):
            return "fp"

        def take_capture(self, name):
            self.captured.append(name)
            return {"path": "/captures/%s.png" % name}

        def read_state(self, name):
            return {"ok": True}

    def with_census(maps):
        b = Look(maps)
        b.site_census = lambda: dict(SW.quiet_fixture(tick=500), maps=maps)
        return b
    contract = {"captures": ["station"], "state_reads": ["station"]}
    for name in ("dormant cluster", "fogged hostile", "raid lord", "manhunter", "fire", "downed colonist"):
        b = with_census(planted(name))
        try:
            JB.gather_live_evidence(contract, b, "build1")
            got = "no refusal"
        except JB.SiteBreach as e:
            got = str(e)
        check("judge_beside: planted %s refuses the look as SITE before any capture or judge" % name,
              got.startswith("SITE:") and "map 0" in got and b.captured == [], got)
    decl = dict(contract, declared=[{"kind": "hostile", "def": "Mech_Cyclops", "why": "the scene shows one mechanoid"}])
    ev = JB.gather_live_evidence(decl, with_census(planted("dormant cluster")), "build1")
    check("judge_beside: a declared hostile is excused, and the packet's evidence carries the reading",
          ev["site"]["state"] == "QUIET" and ev["site"]["excused"] and ev["captures"], ev.get("site"))
    try:
        JB.gather_live_evidence(contract, Look([empty_map()]), "build1")
        got = "no refusal"
    except JB.CouldNotLook as e:
        got = str(e)
    check("judge_beside: a bridge that takes no quiet reading cannot look", "quiet reading" in got, got)


def t_a_walk_look_with_an_undeclared_breach_is_site_before_any_judge():
    import walk_look as WL
    doc = {"stations": [{"key": "s1"}], "site": dict(SW.quiet_fixture(), storyteller=True, maps=planted("dormant cluster"))}
    s = WL.site_check(doc)
    check("walk_look: a dormant cluster on the walk's site is a breach; its storyteller is the walk's declared own",
          s["state"] == "BREACH" and not any("storyteller" in b for b in s["breaches"])
          and any("storyteller" in x for x in s["excused"]), s)
    check("walk_look: a capture folder with no reading is UNREAD", WL.site_check({"stations": []})["state"] == "UNREAD")
    d = tempfile.mkdtemp(prefix="selftest_site_watch_walk_")
    try:
        with open(os.path.join(d, WL.STATIONS_FILE), "w") as f:
            json.dump(dict(doc, stations=[{"key": "s1", "n": 1, "name": "s1", "rect": [1, 1, 2, 2], "tiles": []}]), f)
        started = []
        rec = WL.judge(d, mod="Fixture", launch=lambda *a, **k: started.append(a), route=lambda *a, **k: started.append(a),
                       passes=1, last=None)
        check("walk_look: the look is refused as SITE and no judge or route is started",
              rec["state"] == WL.NOT_READY and rec.get("site_breach") and rec["why"].startswith("SITE:") and not started,
              {k: rec.get(k) for k in ("state", "why", "site_breach")})
    finally:
        shutil.rmtree(d, ignore_errors=True)


class RunGame(FakeGame):
    """A FakeGame whose jawa/run_until answers as the companion does: a start reply of a live run, then status replies
    until it closes, each with the game's tick; and whose jawa/site_census is absent as on an old companion (ArchBig and
    ArchSmall, 2026-12-14: "Tool 'jawa/site_census' not found"). The fallback's jawa/quiet_site read is refused while a
    run is live, as the companion refuses it (RUN_ACTIVE, 690 times in DirectSun's range rehearse on ArchBig)."""

    def __init__(self, **kw):
        FakeGame.__init__(self, census=False, **kw)
        self.live = None
        self.quiet_read = {"success": True, "mapId": 0, "ticksGame": 0, "calm": True, "controls": [
            {"name": "storyteller", "status": "HELD"}, {"name": "incident_queue", "status": "CALM", "detail": "0 queued"},
            {"name": "hostiles", "status": "CALM", "things": []}, {"name": "fires", "status": "CALM", "things": []},
            {"name": "game_conditions", "status": "CALM", "things": []},
            {"name": "threat_structures", "status": "CALM", "things": []}]}

    def _call_one(self, tool, params=None, check=True):
        p = params or {}
        if tool == SW.CENSUS_TOOL:
            self.sent.append(tool)
            raise RC.RimBridgeError("tools/call failed: Tool 'jawa/site_census' not found")
        if tool == "jawa/quiet_site" and self.live:
            self.sent.append(tool)
            return {"success": False, "message": "REFUSED: RUN_ACTIVE. Run %s is live" % self.live["run"]}
        if tool == "jawa/quiet_site":
            self.sent.append(tool)
            return dict(self.quiet_read, ticksGame=self.tick)
        if tool == "jawa/run_until" and p.get("action") == "start":
            self.sent.append(tool)
            self.live = {"run": "r%d" % len(self.sent), "from": self.tick, "to": self.tick + p["ticks_"], "polls": 0}
            # the companion writes a run's ticks as doubles (JawaBenchHandsCore.cs: (double)run.EndTick)
            return {"success": True, "run": self.live["run"], "stage": "running", "tick": float(self.tick),
                    "tickFrom": float(self.tick)}
        if tool == "jawa/run_until":
            self.sent.append(tool)
            if self.live is None:
                return {"success": True, "run": self.last_run, "stage": "closed", "tick": float(self.tick),
                        "tickFrom": float(self.tick)}
            self.live["polls"] += 1
            if self.live["polls"] == 1:     # the first poll finds the run live, half way
                return {"success": True, "run": self.live["run"], "stage": "running", "tick": float(self.tick + 15),
                        "tickFrom": float(self.tick)}
            self.tick = self.live["to"]
            self.last_run, self.live = self.live["run"], None
            return {"success": True, "run": self.last_run, "stage": "closed", "tick": float(self.tick),
                    "tickFrom": float(self.tick - 30)}
        return FakeGame._call_one(self, tool, params, check)


def t_an_absent_census_tool_is_asked_once_per_client():
    """An old companion has no jawa/site_census: DirectSun's range rehearse asked for it 1,275 times on ArchBig
    (2026-12-14), each refused. The client asks once; each later reading goes to the fallback and still says why."""
    fresh_journal()
    g = RunGame()
    for _ in range(3):
        g.call("rimworld/load_game", {"saveName": "RM_Stage"})
    asked = g.sent.count(SW.CENSUS_TOOL)
    rows = SW.window(PORT)
    check("site_census asked once in three readings of one client", asked == 1, asked)
    check("every reading after it is the fallback and names the absent tool",
          len(rows) == 3 and all(r.get("source") == "fallback" and "not found" in str(r.get("census_refused")) for r in rows),
          [(r.get("source"), r.get("census_refused")) for r in rows])
    other = RunGame()
    other.call("rimworld/load_game", {"saveName": "RM_Stage"})
    check("a new client (a new connection: the companion may be new) asks again", other.sent.count(SW.CENSUS_TOOL) == 1,
          other.sent.count(SW.CENSUS_TOOL))


def t_a_live_run_on_a_companion_without_census_takes_no_reading():
    """The fallback's jawa/quiet_site read is refused while a run is live (RUN_ACTIVE): a reading after a run's start or a
    status poll of a live run read nothing (695 failed reads in DirectSun's range rehearse). A run is read when it has
    closed, at most once each SAMPLE_TICKS ticks, and the closing reply of one run is read once."""
    fresh_journal()
    g = RunGame()
    g.call("rimworld/load_game", {"saveName": "RM_Stage"})
    base = len(SW.window(PORT))
    for _ in range(4):                       # four 30-tick runs: start, one poll of the live run, one poll that closes
        before = len(g.sent)
        g.call("jawa/run_until", {"action": "start", "ticks_": 30})
        g.call("jawa/run_until", {"action": "status"})      # the run is live
        live_calls = g.sent[before:]
        check("start and live poll skip the refused fallback", "jawa/quiet_site" not in live_calls, live_calls)
        g.call("jawa/run_until", {"action": "status"})      # the run has closed
        g.call("jawa/run_until", {"action": "status"})      # the closed run read again
    rows = SW.window(PORT)[base:]
    refused = [u for r in rows for u in r.get("unread") or [] if "RUN_ACTIVE" in u]
    check("no reading of a live run where its census is refused", not refused, refused[:2])
    check("one reading each %d ticks of closed runs (120 ticks: two)" % SW.SAMPLE_TICKS, len(rows) == 2,
          [(r.get("trigger"), r.get("tick")) for r in rows])
    fresh_journal()
    g = FakeGame()                            # a companion with jawa/site_census reads a live run as before
    g.call("rimworld/load_game", {"saveName": "RM_Stage"})
    g.call("jawa/run_until", {"condition": "x"})
    check("a run tool whose reply names no stage still takes its reading", len(SW.window(PORT)) == 2, len(SW.window(PORT)))


def main():
    try:
        for name, fn in sorted(globals().items()):
            if name.startswith("t_") and callable(fn):
                try:
                    fn()
                except Exception as e:  # noqa: BLE001
                    import traceback
                    traceback.print_exc()
                    check(name, False, "%s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(JOURNAL, ignore_errors=True)
    print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
