#!/usr/bin/env python3
"""selftest_visit_share.py -- the promises of design/specs/2026-11-28-visit-share-free-game/boundary.md, by name.

Item RIMMANDRAKE_SPREAD_VISIT_CHECKS_THREE_GAMES_IDLE_ONE_DRIVES_FORTY. Measured 2026-11-28, 5:46 to 8:11 PM PST: FlowWorks
in-game visit 14 ran its checks one by one on ArchBig while ArchSmall was FREE; the Dispatch tick read decision `live`
("rm-detached-...-1795922373 is live on it (in-game visit 14)") and gave the free game nothing, because a visit had one
driver and nothing else. The fixture below is that reading: a visit with undecided checks, its driver live on ArchBig,
ArchSmall free.

Fixtures only: a stand-in bridge, a stand-in launch, a temp dispatch state; no real unit, game, lock or state.json.

    python3 src/RimMandrake/rimflow/selftest_visit_share.py      exit 0: every check passes
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
ROOT = tempfile.mkdtemp(prefix="visit_share_")
os.environ.update(RM_CONTROL_DB=os.path.join(ROOT, "control.db"), RM_MATURATION_DISPATCH_DIR=os.path.join(ROOT, "state"),
                  RM_RUN_VOIDS_FILE=os.path.join(ROOT, "voids.json"))
import selftest_maturation as SM                # noqa: E402
import selftest_maturation_dispatch as SD       # noqa: E402
import control                                  # noqa: E402
import maturation as M                          # noqa: E402
import maturation_dispatch as MD                # noqa: E402

control.init(os.environ["RM_CONTROL_DB"])
SM.isolate(ROOT)
FAILS = []
F = "FlowWorks"
DRIVER = "rm-detached-bench-rimmandrake-drive-flowworks-in-game-acce-1795922373"
TO_RUN = ["sc_dig_and_read", "sc_fill_front", "sc_canal_fire", "sc_ways_out", "sc_river", "sc_pit_crowd",
          "OL_OWNER_LOOK_READS", "PIT_LOOK_1114_LIVE", "WATER_ONE_SURFACE_LIVE", "sc_ladder_weight", "sc_walk"]
DECIDED = ["sc_dig_and_read", "sc_fill_front"]      # PASS rows of this visit (Steve1's lane rows, the driver's)


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def facts(**kw):
    """The measured reading of 8:11 PM PST: visit 14 open (its record says exit not met), its driver live on ArchBig."""
    f = {"mod": F, "version": "0.1.0", "visit": 14, "stage": "in_game", "owed": "exit not met",
         "exit": {"state": "not_met", "why": ["the driver's block says exit_met false"]},
         "live_units": [DRIVER], "ingame_live": [DRIVER], "ingame_games": {DRIVER: "a"}, "to_run": list(TO_RUN),
         "visit_decided": list(DECIDED), "lane_scripts": ["sc_fill_front"], "full_list": ["sc_walk"],
         "box_runs": {}, "run_tokens": {}}
    f.update(kw)
    return f


def cfg(**kw):
    c = dict(SD.load_cfg(), advancing=[F], ingame_enabled=True, ingame_share=True, max_live=4, game_instances=["a", "b"])
    c.update(kw)
    return c


def free(purpose, game="a"):
    return (True, "free (stand-in)") if game == "b" else (False, "held by the visit's driver (stand-in)")


def decide(f=None, c=None, s=None, drivers=None, games_of=None, bridge=free, live_total=1):
    s = {} if s is None else s
    row, puts = {"mod": F}, []

    def put(d, why, need=None):
        row["decision"], row["why"] = d, why
        puts.append(d)
    f = f or facts()
    go = MD.decide_ingame(c or cfg(), s, f, row, put, 1000.0, (True, "test account"), live_total,
                          [DRIVER] if drivers is None else drivers, bridge, ([], 0),
                          {DRIVER: "a"} if games_of is None else games_of)
    return go, row, s


def t_a_free_game_takes_undecided_checks():
    """The measured case: visit 14 has undecided checks, its driver is live on ArchBig, ArchSmall is free -> one share
    run is decided for ArchSmall, holding the last half of the undecided checks the free game can run."""
    go, row, _ = decide()
    sh = row.get("share") or {}
    want = ["OL_OWNER_LOOK_READS", "PIT_LOOK_1114_LIVE", "WATER_ONE_SURFACE_LIVE", "sc_ladder_weight"]
    check(go is True and sh.get("game") == "b" and sh.get("checks") == want and row.get("game") == "b",
          "a-free-game-takes-undecided-checks: the tick decides a share run on ArchSmall for %s (got go=%s, decision "
          "%s, share %s, why %s)" % (want, go, row.get("decision"), sh, row.get("why")))
    check(DRIVER in (sh.get("beside") or []), "a-free-game-takes-undecided-checks: the share names the driver beside it")


def t_no_free_game_no_share():
    go, row, _ = decide(bridge=lambda p, game="a": (False, "held (stand-in)"))
    check(go is False and row.get("decision") == "live" and not row.get("share") and "share" in (row.get("why") or ""),
          "no-free-game-no-share: every game busy -> the row stays live and says why no share (%s)" % row.get("why"))


def t_decided_checks_never_shared():
    go, row, _ = decide(f=facts(visit_decided=TO_RUN[:-2]))
    check(go is False and not row.get("share"),
          "decided-checks-never-shared: one undecided check left stays with the driver (%s)" % row.get("why"))
    _, row, _ = decide()
    sh = (row.get("share") or {}).get("checks") or []
    check(not set(sh) & (set(DECIDED) | {"sc_fill_front", "sc_walk"}),
          "decided-checks-never-shared: no decided, lane or full-list check is shared to ArchSmall (%s)" % sh)


def t_decided_checks_never_shared_from_the_visit_rows():
    """The facts half of decided-checks-never-shared: add_share_facts reads a PASS and a FAIL row of this visit as
    decided, a spoiled row and an earlier visit's carried row as not, and a testq check as the lane's; the share then
    holds none of the decided or lane checks. A test table that cannot be read leaves visit_decided unset (no share)."""
    import json
    root = tempfile.mkdtemp(prefix="visit_share_rows_", dir=ROOT)
    vd = os.path.join(M.mod_dir(root, F), M.INGAME_DIR)
    for k, rows in ((13, [{"test": "sc_old", "verdict": "PASS"}]),
                    (14, [{"test": "sc_pass", "verdict": "PASS"}, {"test": "sc_fail", "verdict": "FAIL"},
                          {"test": "sc_spoiled", "verdict": "FAIL", "outcome": "APPARATUS FAULT"}])):
        os.makedirs(os.path.join(vd, "visit_%d" % k))
        with open(os.path.join(vd, "visit_%d" % k, "rows.jsonl"), "w") as fh:
            fh.write("".join(json.dumps(r) + "\n" for r in rows))
    f = MD.add_share_facts(root, F, {"visit": 14})
    check(f.get("visit_decided") is None and f.get("share_facts_error"),
          "decided-checks-never-shared: no readable test table -> visit_decided unset, the error said (%s)" % f)
    with open(os.path.join(M.mod_dir(root, F), "version", "test_table.json"), "w") as fh:
        json.dump({"tests": {"sc_lane": {"testq": {"check": {"script": "x"}}}, "sc_box": {"testq": {}}}}, fh)
    f = MD.add_share_facts(root, F, {"visit": 14})
    check(f.get("visit_decided") == ["sc_fail", "sc_pass"] and f.get("lane_scripts") == ["sc_lane"],
          "decided-checks-never-shared: a PASS and a FAIL row of this visit are decided, a spoiled or earlier-visit row "
          "is not, a testq check is the lane's (%s, %s)" % (f.get("visit_decided"), f.get("lane_scripts")))
    run = ["sc_pass", "sc_fail", "sc_lane", "sc_old", "sc_spoiled", "sc_box", "sc_x", "sc_y"]
    _, row, _ = decide(f=facts(to_run=run, visit_decided=f.get("visit_decided"), lane_scripts=f.get("lane_scripts"),
                               full_list=[]))
    sh = (row.get("share") or {}).get("checks") or []
    check(sh and not set(sh) & {"sc_pass", "sc_fail", "sc_lane"},
          "decided-checks-never-shared: the share from those facts holds no decided or lane check (%s)" % sh)


def t_one_share_per_game_per_visit():
    s = {"ingame_share": [{"visit_id": "0.1.0#14", "visit": 14, "game": "b", "unit": "rm-share-1", "item": "X",
                           "checks": ["sc_ladder_weight"]}]}
    go, row, _ = decide(s=s)
    check(go is False and not row.get("share"),
          "one-share-per-game-per-visit: a share already run on ArchSmall for this visit -> no second (%s)" % row.get("why"))
    s2 = {"ingame_share": [dict(s["ingame_share"][0], visit_id="0.1.0#13", visit=13)]}
    go, row, _ = decide(s=s2)
    check(go is True and (row.get("share") or {}).get("game") == "b",
          "one-share-per-game-per-visit: a share of an earlier visit does not hold this one")
    import run_void as RV
    st = {"mods": {F: {"ingame_share": [dict(s["ingame_share"][0], at=900.0)]}}}
    RV.sync_dispatch(st, {"rm-share-1": {"act": "void", "unit": "rm-share-1", "id": "void-test", "why": "killed"}})
    go, row, _ = decide(s=st["mods"][F])
    check(go is True and (row.get("share") or {}).get("game") == "b" and not st["mods"][F].get("ingame_share"),
          "one-share-per-game-per-visit: a voided share leaves the book, so ArchSmall takes a share again (%s)" %
          row.get("why"))
    # the execute half of that relaunch: the first share's item is in the ledger (known), so the new share needs a
    # fresh name that still fits the grammar and the RUNNER guard. 2026-11-29 blind review: the 8-word base plus
    # RUN_<K> made 10 words, fit_name returned None, and the relaunch failed "no free item name" and blocked ArchSmall
    first = MD.share_item_id(F, 14, set())
    got = []
    fx = {"known": lambda: {first}, "file": lambda it, title, why, **k: (True, "filed %s" % it),
          "publish": lambda it: (True, "published"),
          "launch": lambda mod, cap, item, **kw: (got.append(item), (0, "DETACHED rm-share-2", "rm-share-2"))[1]}
    MD.execute(ROOT, dict(cfg(), _deploy_unit=False), st, [row], [F], 1000.0, fx)
    import model
    name = got[0] if got else None
    check(row.get("decision") == "launched" and name and name != first and MD._is_share_item(name)
          and MD._is_ingame_item(name) and model.RUNNER_INGAME_NAME.match(name) and len(name) <= MD.NAME_MAX_LEN
          and len(name.split("_")) <= MD.NAME_MAX_WORDS,
          "one-share-per-game-per-visit: the relaunch after a void files a fresh share name (%s; %s, %s)" % (
              name, row.get("decision"), row.get("why")))


def t_off_switch_and_writers():
    go, row, _ = decide(c=cfg(ingame_share=False))
    check(go is False and row.get("decision") == "live", "off-switch-and-writers: ingame_share false -> no share")
    go, row, _ = decide(f=facts(live_units=[DRIVER, "rm-detached-bench-fixer-1"]))
    check(go is False and not row.get("share"),
          "off-switch-and-writers: a run that is not an in-game driver live on the mod -> no share (%s)" % row.get("why"))
    go, row, _ = decide(f=facts(share_live=[DRIVER]))
    check(go is False and not row.get("share") and "only share runs" in (row.get("why") or ""),
          "off-switch-and-writers: only a share live (the driver ended) -> no second share (%s)" % row.get("why"))
    go, row, _ = decide(f=facts(owed="run"))
    check(go is False and not row.get("share"),
          "off-switch-and-writers: a visit with no record yet (owed run) -> no share (%s)" % row.get("why"))
    go, row, _ = decide(f=facts(visit_decided=None))
    check(go is False and not row.get("share") and "could not" in (row.get("why") or ""),
          "off-switch-and-writers: the visit's rows unread -> no share, said (%s)" % row.get("why"))


def t_the_share_launches_with_its_checks():
    """The execute half: the share is filed, launched on its game with its checks, and booked in ingame_share."""
    st = {"mods": {F: {}}}
    go, row, s = decide(s=st["mods"][F])
    got = []

    def launch(mod, cap, item, **kw):
        got.append((mod, item, kw))
        return 0, "DETACHED rm-share-unit", "rm-share-unit"
    fx = {"known": lambda: set(), "launch": launch, "file": lambda it, title, why, **k: (True, "filed %s" % it),
          "publish": lambda it: (True, "published")}
    c = dict(cfg(), _deploy_unit=False)
    MD.execute(ROOT, c, st, [row], [F], 1000.0, fx)
    kw = got[0][2] if got else {}
    book = st["mods"][F].get("ingame_share") or []
    check(go and len(got) == 1 and kw.get("game") == "b" and (kw.get("share") or {}).get("checks") == row["share"]["checks"]
          and MD._is_share_item(got[0][1]) and MD._is_ingame_item(got[0][1]),
          "the-share-launches-with-its-checks: one launch on ArchSmall, its checks, an in-game share item (%s)" % (got,))
    check(len(book) == 1 and book[0].get("game") == "b" and book[0].get("unit") == "rm-share-unit"
          and row.get("decision") == "launched",
          "the-share-launches-with-its-checks: booked in ingame_share with its game and unit (%s, %s)" % (
              book, row.get("decision")))
    check(not st["mods"][F].get("ingame_auto"), "the-share-launches-with-its-checks: the visit's own run book untouched")


def t_the_share_deploys_its_game_first():
    """With _deploy_unit (the live tick), the share's game copy is deployed in its own unit first, booked kind share,
    and the unit is asked for a deploy that maturation.py game-repair accepts (its --kind choices)."""
    import subprocess
    st = {"mods": {F: {}}}
    c = dict(cfg(), _deploy_unit=True)
    go, row, _ = decide(c=c, s=st["mods"][F])
    asked = []

    def unit(mod, game, kind, purpose, seat="BENCH"):
        asked.append((mod, game, kind))
        return 0, "STARTED", "rm-game-deploy-share-1"
    fx = {"known": lambda: set(), "launch": lambda *a, **k: (2, "no launch in this test", None), "game_deploy": unit,
          "file": lambda it, title, why, **k: (True, "filed"), "publish": lambda it: (True, "published")}
    MD.execute(ROOT, c, st, [row], [F], 1000.0, fx)
    gd = st["mods"][F].get("game_deploy") or {}
    check(go and row.get("game_deploy_start") and len(asked) == 1 and asked[0][1] == "b" and gd.get("kind") == "share"
          and gd.get("key") == "0.1.0#14@b",
          "the-share-deploys-its-game-first: one deploy unit on ArchSmall, booked kind share (%s, %s)" % (asked, gd))
    kind = asked[0][2] if asked else "?"
    check(kind == "visit", "the-share-deploys-its-game-first: deploys the mod copy and companion with kind visit "
                           "(got %r)" % kind)
    r = subprocess.run([sys.executable, os.path.join(HERE, "maturation.py"), "game-repair", F, "--game", "b", "--kind",
                        kind, "--purpose", "x", "--help"], capture_output=True, text=True, timeout=120)
    check(r.returncode == 0, "the-share-deploys-its-game-first: maturation.py game-repair accepts the unit's kind %r "
                             "(exit %s: %s)" % (kind, r.returncode, (r.stderr or "").strip()[-160:]))


def t_the_share_brief_bounds_the_run():
    lines = "\n".join(M.share_lines(F, 14, ["sc_river", "sc_ladder_weight"], "b", [DRIVER]))
    import game_names as GN
    game = GN.show("b")     # letter b is ArchSmall on Archmagi and Steve2 on SteveDesktop: the brief names this machine's
    check("sc_river" in lines and "sc_ladder_weight" in lines and game in lines and "SUMMARY.md" in lines
          and "exit block" in lines and "Never write" in lines,
          "the-share-brief-bounds-the-run: names its checks and game, forbids SUMMARY.md and the exit block")
    check(DRIVER in lines and "rows.jsonl" in lines,
          "the-share-brief-bounds-the-run: names the driver beside it and the rows file it appends to")


def t_launch_mod_runs_the_share_beside_its_driver():
    """launch_mod(share=): an open visit (exit not met) launches, the driver beside it is no twin, the brief opens with
    the share block; a share of a visit with no record, or a twin with its own item, refuses."""
    os.environ["MATURATION_BRIEF_DIR"] = os.path.join(ROOT, "briefs")
    real = M.brief_text
    argv = []

    class R:
        returncode, stderr = 0, ""
        stdout = "DETACHED rm-share-unit\n"

    def runner(a, **kw):
        argv.append(a)
        return R()

    def launch(owed, twin_item="RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_ACCEPTANCE_VISIT_FOURTEEN", share=True):
        M.brief_text = lambda root, mod, cap, bars=None: ("# In-game acceptance (Stage 6): %s\n\nbody" % mod, {
            "stage": "in_game", "visit": 14, "owed": owed, "full_list": []})
        try:
            return M.launch_mod(ROOT, F, 5, "RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_FOURTEEN_SHARE", runner=runner,
                                bridge=lambda p, s, game="a": (True, "free (stand-in)"), game="b",
                                repaired={"state": "ok"},
                                twins=lambda mod, stage, item: ([{"unit": DRIVER, "stage": "in_game", "item": twin_item}],
                                                                None),
                                share={"checks": ["sc_river", "sc_ladder_weight"], "beside": [DRIVER]} if share else None)
        finally:
            M.brief_text = real
    rc, text, unit = launch("exit not met")
    brief = ""
    if argv and "--brief-file" in argv[-1]:
        brief = open(argv[-1][argv[-1].index("--brief-file") + 1]).read()
    check(rc == 0 and unit == "rm-share-unit" and "You are a SHARE run of in-game visit 14" in brief
          and brief.index("SHARE run") < brief.index("body") and "RM_GAME_INSTANCE=b" in " ".join(argv[-1]),
          "launch-mod-runs-the-share-beside-its-driver: launched on ArchSmall, the share block first (%s, %s)" % (
              rc, text[-200:]))
    rc, text, _ = launch("run", share=False)
    check(rc == 2 and "already has a live run" in text,
          "launch-mod-runs-the-share-beside-its-driver: without share, a launch beside the driver twins it and refuses "
          "(%s)" % text[-120:])
    rc, text, _ = launch("run")
    check(rc == 2 and "owes no in-game visit" in text,
          "launch-mod-runs-the-share-beside-its-driver: a visit with no record refuses a share (%s)" % text[-120:])
    rc, text, _ = launch("no exit block", twin_item="RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_FOURTEEN_SHARE")
    check(rc == 2 and "already has a live run" in text,
          "launch-mod-runs-the-share-beside-its-driver: a live twin with the share's own item refuses (%s)" % text[-120:])


def t_the_driver_skips_what_another_game_decided():
    """The visit brief itself (maturation.ingame_brief_text) carries the skip rule, not only the constant: a brief that
    dropped SHARE_SKIP_RULE would send the driver over the checks a share or the lane already decided."""
    brief = " ".join(M.ingame_brief_text(ROOT, F)[0].split())
    rule = " ".join(M.SHARE_SKIP_RULE.split())
    check("another game" in rule and "rows.jsonl" in rule and "skip a check" in rule and rule in brief,
          "the-driver-skips-what-another-game-decided: the visit brief tells the driver to skip a check already decided "
          "in this visit by another run, and to read rows.jsonl again before the exit block (rule in brief: %s)" % (
              rule in brief))


def t_a_share_is_no_hand_run():
    runs = [{"unit": "rm-share-unit", "item": "RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_FOURTEEN_SHARE", "live": True,
             "at": 10 ** 10, "state": "running"}]
    f = {"stage": "offline_build"}
    MD.add_ingame(ROOT, F, f, runs)
    check(f["ingame_live"] == ["rm-share-unit"], "a-share-is-no-hand-run: a live share is an in-game driver (holds its game)")
    check(MD._is_share_item(runs[0]["item"]) and not MD._is_share_item("RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_ACCEPTANCE_VISIT_"
                                                                        "FOURTEEN"),
          "a-share-is-no-hand-run: a share item is told from the visit's own driver item")
    name = MD.share_item_id(F, 14, set())
    import model
    check(bool(name) and model.RUNNER_INGAME_NAME.match(name) and len(name) <= MD.NAME_MAX_LEN,
          "a-share-is-no-hand-run: the share item's name passes the RUNNER in-game spawn guard (%s)" % name)
    # at in-game acceptance a share that ran since the visit opened is not in ingame_runs (the runs the hand_run_seen
    # stop reads), while the visit's own driver item is; the visit's readers are stand-ins (no real mod folder here)
    stand = {"ingame_facts": (M, lambda root, mod, **k: {"opened": "2026-11-28T18:00:00-08:00"}),
             "certificate": (M, lambda *a, **k: {}), "known_red": (MD, lambda *a: {}),
             "rerun_result": (MD, lambda *a: None), "rerun_landed": (MD, lambda *a: None),
             "add_share_facts": (MD, lambda root, mod, f: f)}
    real = {k: getattr(o, k) for k, (o, _) in stand.items()}
    for k, (o, fn) in stand.items():
        setattr(o, k, fn)
    try:
        t = MD._ts("2026-11-28T18:00:00-08:00") + 60
        runs = [dict(runs[0], at=t, live=False, state="done"),
                {"unit": "rm-own-driver", "item": "RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_ACCEPTANCE_VISIT_FOURTEEN",
                 "live": False, "at": t, "state": "done"}]
        f = MD.add_ingame(ROOT, F, {"stage": "in_game"}, runs)
    finally:
        for k, (o, _) in stand.items():
            setattr(o, k, real[k])
    check(f.get("ingame_runs") == ["rm-own-driver"],
          "a-share-is-no-hand-run: a share that ran in the visit is not one of its hand-run units, the driver is (%s)"
          % f.get("ingame_runs"))


def t_no_share_deploy_at_the_load_line():
    """2026-12-13: LeaningScrub's share deployed to ArchBig three times in 14 min; each launch after a deploy was
    refused by Archmagi's load line (1.29 per CPU, line 1.25). A share is decided only under the load line."""
    c = dict(cfg(), _deploy_unit=True, load_cfg={"machine_load_per_core": 1.25})
    go, row, _ = decide(c=c, f=facts(machine_load={"load1": 18.07, "load5": 17.9, "load15": 17.0, "cores": 14}))
    check(go is False and not row.get("share") and not row.get("game_deploy_start") and "load" in (row.get("why") or ""),
          "no-share-deploy-at-the-load-line: at the line the tick decides no share and starts no deploy (go=%s, why %s)"
          % (go, row.get("why")))
    go, row, _ = decide(c=c, f=facts(machine_load={"load1": 9.0, "load5": 9.5, "load15": 9.0, "cores": 14}))
    check(go is True and row.get("game_deploy_start"),
          "no-share-deploy-at-the-load-line: under the line the share's deploy starts (go=%s, why %s)" % (go, row.get("why")))
    go, row, _ = decide(c=c, f=facts(machine_load={"could_not_look": "no reading"}))
    check(go is True, "no-share-deploy-at-the-load-line: a load that could not be read decides nothing; the launch's own "
                      "gate still stands (go=%s)" % go)
    go, row, _ = decide(c=c, f=facts(machine_load={"load1": 30.0}))
    check(go is True, "no-share-deploy-at-the-load-line: a reading with a field missing decides nothing and raises "
                      "nothing (go=%s)" % go)


def t_range_visits_share_only_on_the_range_game():
    """A check whose command is a saved-range visit (`range_live.py visit`) runs only on the game that holds the
    range's COMPLETE rehearsal: the visit reads that game's original save bytes. Measured 2026-12-13 8:45 PM PST:
    LeaningScrub visit 1's range was INCOMPLETE on Steve1, and a share on ArchBig was launched and deployed for
    sc_wind_audio and sc_working_wind; both refused at once (range_live visit rc 2, UNRUN), the share spent a launch
    and a deploy for two COULD NOT LOOK rows. add_share_facts reads the range checks and the range's host;
    share_checks gives a range check only to that host."""
    import json
    root = tempfile.mkdtemp(prefix="visit_share_range_", dir=ROOT)
    os.makedirs(os.path.join(M.mod_dir(root, F), M.INGAME_DIR, "visit_14"))
    open(os.path.join(M.mod_dir(root, F), M.INGAME_DIR, "visit_14", "rows.jsonl"), "w").close()
    rv = "python3 src/RimMandrake/Utils/range_live.py visit %s --game <free-game> --scene s" % F
    with open(os.path.join(M.mod_dir(root, F), "version", "test_table.json"), "w") as fh:
        json.dump({"tests": {"sc_r1": {"command": rv}, "sc_r2": {"command": rv}, "sc_x": {"command": "python3 x.py"}}},
                  fh)
    f = MD.add_share_facts(root, F, {"visit": 14})
    check(f.get("range_visit") == ["sc_r1", "sc_r2"] and f.get("range_host") is None,
          "range-visits-share-only-on-the-range-game: no range record -> the range checks are read, no host (%s, %s)"
          % (f.get("range_visit"), f.get("range_host")))
    rr = os.path.join(M.mod_dir(root, F), "version", "range_rehearsal.json")
    for state, game, want in (("INCOMPLETE", "ArchSmall", None), ("COMPLETE", "Steve1", "Steve1"),
                              ("COMPLETE", "ArchSmall", "ArchSmall")):
        with open(rr, "w") as fh:
            json.dump({"state": state, "game": game}, fh)
        got = MD.add_share_facts(root, F, {"visit": 14}).get("range_host")
        check(got == want, "range-visits-share-only-on-the-range-game: a %s range on %s -> host %s (got %s)"
              % (state, game, want, got))
    run = ["sc_a", "sc_b", "sc_r1", "sc_r2"]
    for host, want in ((None, None), ("Steve1", None), ("ArchSmall", ["sc_r1", "sc_r2"])):
        go, row, _ = decide(f=facts(to_run=run, visit_decided=[], lane_scripts=[], full_list=[],
                                    range_visit=["sc_r1", "sc_r2"], range_host=host))
        sh = (row.get("share") or {}).get("checks")
        if want is None:
            check(not set(sh or []) & {"sc_r1", "sc_r2"} and (sh or "range" in (row.get("why") or "")),
                  "range-visits-share-only-on-the-range-game: range on %s -> ArchSmall's share holds no range check "
                  "(go=%s, %s, why %s)" % (host, go, sh, row.get("why")))
        else:
            check(go is True and sh == want, "range-visits-share-only-on-the-range-game: range COMPLETE on ArchSmall "
                  "-> its share takes the range checks (go=%s, %s, why %s)" % (go, sh, row.get("why")))


def main():
    for t in (t_a_free_game_takes_undecided_checks, t_no_free_game_no_share, t_decided_checks_never_shared,
              t_decided_checks_never_shared_from_the_visit_rows, t_one_share_per_game_per_visit,
              t_off_switch_and_writers, t_the_share_launches_with_its_checks, t_the_share_deploys_its_game_first,
              t_the_share_brief_bounds_the_run, t_launch_mod_runs_the_share_beside_its_driver,
              t_the_driver_skips_what_another_game_decided, t_a_share_is_no_hand_run,
              t_no_share_deploy_at_the_load_line, t_range_visits_share_only_on_the_range_game):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a raise is that promise's FAIL, the others still run
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
