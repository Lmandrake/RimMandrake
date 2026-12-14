#!/usr/bin/env python3
"""selftest_batch_fix: the promises of design/specs/2026-12-05-batch-fix-before-counted-pass/boundary.md, one test per
promise, each named as the promise is. The owner's order of 2026-12-05: gather the open faults of a mod at Stage 6 and fix
them ALL in one run before the next counted pass. No game, no network, no real ledger; every file is in a temp root."""
import json
import os
import re
import shutil
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
import selftest_wrong_check_fixed_in_sitting as S  # noqa: E402  its temp roots, rows and stubbed build match
import early_look as EL  # noqa: E402
import maturation_autonomy as MA  # noqa: E402
import maturation_dispatch as MD  # noqa: E402
import mod_built as MB  # noqa: E402
import visit_fix_reads as VFR  # noqa: E402

M, MOD, row, put, lines = S.M, S.MOD, S.row, S.put, S.lines
M.BM.RR.relate = lambda root, mod, tests, last, **k: {"rows": {t: {"state": "untouched"} for t in tests}, "new": S.SHA}
M.BM.source_sha = lambda root, mod: None
C = "design/concepts/%s/" % MOD
DRIVE1 = "RIMMANDRAKE_DRIVE_WMOD_IN_GAME_ACCEPTANCE_VISIT_ONE"
ROUTE1 = "RIMMANDRAKE_ROUTE_WMOD_VISIT_ONE_FAILURES_BACK"
N = [0]
RESULTS = []


def tree(visits=1, rows1=None, reviews=None, look=None, events=()):
    """-> a temp root with WMod at in_game on its visit `visits`; visit 1 holds rows1 (all PASS by default) when
    visits > 1; look: the early-look record; events: ledger events (BENCH shard)."""
    N[0] += 1
    name = "bf%d" % N[0]
    root = S.visit(name, rows1 if rows1 is not None else S.ALL_PASS, reviews=reviews)
    if visits == 1:
        shutil.rmtree(os.path.join(root, C + "version/in_game/visit_1"))
    moves = []
    for k in range(visits):
        moves.append({"from": "blind_challenge", "to": "in_game", "at": "2026-11-2%dT10:00:00Z" % k})
        if k < visits - 1:
            moves.append({"from": "in_game", "to": "blind_challenge", "at": "2026-11-2%dT12:00:00Z" % k})
    put(root, C + "version/stage_record.json", {"mod": MOD, "version": "0.1.0", "stage": "in_game", "moves": moves})
    if look is not None:
        put(root, C + EL.RECORD, look if isinstance(look, str) else dict({"version": "0.1.0"}, **look))
    put(root, "infrastructure/state/ledger/events/BENCH.jsonl", lines(
        [dict(e, tsn=str(i + 1), ts="2026-12-01T00:00:%02dZ" % i) for i, e in enumerate(events)]))
    return root


def facts(root):
    return M.ingame_facts(root, MOD)


def filed(i, cause=None, needs="offline"):
    e = {"event": "file", "id": i, "title": i.lower(), "needs": needs}
    if cause:
        e["caused_by"] = cause
    return e


def blocks(f):
    return [x["ref"] for x in (f.get("open_set") or {}).get("blocking") or []]


def t_an_empty_open_set_lets_the_visit_run():
    """No owed read, no unresolved look, no open ticket: the visit is owed as before (visit 1 and visit 2)."""
    fs = [facts(tree()), facts(tree(visits=2))]
    return all(f.get("owed") == "run" and blocks(f) == [] for f in fs), [(f.get("owed"), blocks(f)) for f in fs]


LOOKED = {"looked": {"at": "2026-12-04T13:42:05Z", "by": "CONDUCTOR", "said": "the plume is grey downwind"}}


def t_an_unresolved_look_holds_the_counted_pass():
    """His early-look findings with no resolve after them: the next act is the batch fix, not the counted pass. A
    resolve after the look lets the visit run; a resolve older than a newer look holds again."""
    held = facts(tree(look=LOOKED))
    done = facts(tree(look=dict(LOOKED, resolved={"at": "2026-12-05T10:00:00Z", "sha": "abc1234def", "why": "fixed"})))
    stale = facts(tree(look=dict(LOOKED, resolved={"at": "2026-12-01T10:00:00Z", "sha": "abc1234def", "why": "x"})))
    ok = (held.get("owed") == "fix" and blocks(held) == ["early look fault 1"] and "plume" in held.get("batch_fix", "")
          and done.get("owed") == "run" and blocks(done) == [] and stale.get("owed") == "fix")
    return ok, (held.get("owed"), blocks(held), done.get("owed"), stale.get("owed"))


def t_a_ready_or_skipped_look_holds_nothing():
    """The standing ruling of the opportunistic look stands for every look he did not give findings on: an absent
    record, a ready save, a skip and a look with no words hold nothing."""
    looks = [None, {"save": "C:/x.rws", "at": "2026-12-01T00:00:00Z"}, {"skipped": {"at": "2026-12-01T00:00:00Z"}},
             {"looked": {"at": "2026-12-01T00:00:00Z", "said": " "}}, dict(LOOKED, version="0.0.9")]
    fs = [facts(tree(look=lk)) for lk in looks]
    return all(f.get("owed") == "run" and blocks(f) == [] for f in fs), [(f.get("owed"), blocks(f)) for f in fs]


def t_an_open_fix_ticket_holds_the_counted_pass():
    """An open item filed by the mod's last visit (its driver or its route steward) holds the counted pass; one whose
    window is `owner` (or the live game: a-game-only-ticket-goes-to-the-visit) is listed and holds nothing; the visit items themselves, a share, a closed item and another
    mod's item are not open fixes."""
    ev = [filed("RIMMANDRAKE_FIX_WMOD_FLOW_ZERO", DRIVE1), filed("RIMMANDRAKE_FIX_WMOD_PIPE_LEAK", ROUTE1, "game-up"),
          filed("RIMMANDRAKE_PICK_WMOD_PIPE_COLOUR", DRIVE1, "owner"), filed("RIMMANDRAKE_FIX_WMOD_DONE_ONE", DRIVE1),
          {"event": "close", "id": "RIMMANDRAKE_FIX_WMOD_DONE_ONE", "sha": "abc1234"},
          filed(DRIVE1, None, "bridge"), filed("RIMMANDRAKE_DRIVE_WMOD_IN_GAME_VISIT_ONE_SHARE", DRIVE1, "bridge"),
          filed("RIMMANDRAKE_FIX_OTHER_THING", "RIMMANDRAKE_DRIVE_OTHERMOD_IN_GAME_ACCEPTANCE_VISIT_ONE")]
    f = facts(tree(visits=2, events=ev))
    listed = sorted(x["ref"] for x in f["open_set"]["items"])
    want = sorted(["RIMMANDRAKE_FIX_WMOD_FLOW_ZERO", "RIMMANDRAKE_FIX_WMOD_PIPE_LEAK", "RIMMANDRAKE_PICK_WMOD_PIPE_COLOUR"])
    his = facts(tree(visits=2, events=[filed("RIMMANDRAKE_PICK_WMOD_PIPE_COLOUR", DRIVE1, "owner")]))
    ok = (f.get("owed") == "fix" and listed == want and sorted(blocks(f)) == want[:1]
          and his.get("owed") == "run" and blocks(his) == [])
    return ok, (f.get("owed"), listed, blocks(f), his.get("owed"))


def t_a_game_only_ticket_goes_to_the_visit():
    """An open item of the mod's visit whose window is the live game (needs game-up or bridge) is listed and holds
    nothing: the batch fix is an offline run that may not take a game, so only the visit's own driver can close it
    (AUT._road_back hands it to that driver as game_items). Holding the visit on it held it for good (DirectSun visit 2,
    2026-12-12: RIMMANDRAKE_SHOW_DIRECTSUN_REPAIRED_SCENES_BOTH_WAYS_LIVE). An offline item beside it still holds."""
    live = [filed("RIMMANDRAKE_SHOW_WMOD_SCENES_BOTH_WAYS", ROUTE1, "game-up"),
            filed("RIMMANDRAKE_HUNT_WMOD_FLICKER_LIVE", DRIVE1, "bridge")]
    alone = facts(tree(visits=2, events=live))
    mixed = facts(tree(visits=2, events=live + [filed("RIMMANDRAKE_FIX_WMOD_FLOW_ZERO", DRIVE1)]))
    listed = sorted(x["ref"] for x in alone["open_set"]["items"])
    ids = [x["id"] for x in live]
    # The offline fixer has had its try. The owed driver now carries the remaining live-game work.
    state = {"road_back": {"caused_by": ROUTE1, "at": 1, "from": "in_game"}, "steward": {},
             "fixers": {item: {"unit": "u-fixer"} for item in ids}}
    driver = {"mod": MOD, "stage": "in_game", "decision": "launch"}
    held = MA._road_back(state, driver, lambda _: live)
    ok = (alone.get("owed") == "run" and blocks(alone) == [] and listed == sorted(ids)
          and all("live game" in x["what"] for x in alone["open_set"]["items"])
          and mixed.get("owed") == "fix" and blocks(mixed) == ["RIMMANDRAKE_FIX_WMOD_FLOW_ZERO"]
          and held is False and driver["decision"] == "launch" and sorted(driver.get("game_items") or []) == sorted(ids))
    return ok, (alone.get("owed"), blocks(alone), listed, mixed.get("owed"), blocks(mixed), held, driver)


def t_a_cited_old_item_holds():
    """An item filed long before the visit, with no caused_by, that a failed line of the last visit cites, holds."""
    old = "RIMMANDRAKE_BUILD_WMOD_OLD_FLOW_FOIL"
    rows = [row("c1", "FAIL", filed=old), row("c2"), row("c3")]
    f = facts(tree(visits=2, rows1=rows, events=[filed(old)]))
    return f.get("owed") == "fix" and blocks(f) == [old], (f.get("owed"), blocks(f))


def t_an_owed_fresh_read_holds_only_the_pass_tag():
    """A pending read stays in the open set but permits the next visit; the pass tag checks the read."""
    pending = tree(visits=2, rows1=S.mod_fixed())
    reviewed = tree(visits=2, rows1=S.mod_fixed(), reviews=S.review())
    owed, read = facts(pending), facts(reviewed)
    exits = [M.read_ingame_exit(root, MOD, 1)["state"] for root in (pending, reviewed)]
    # Model a source fix and a current census. The temp roots cannot publish a tag.
    with patch.object(VFR, "changed_paths", return_value=["code.py"]), \
         patch.object(MB, "read", return_value={"state": MB.BUILT}):
        held = M.tag_pass(pending, MOD, "0.1.0")["untagged"]
        cleared = M.tag_pass(reviewed, MOD, "0.1.0")["untagged"]
    ok = (owed.get("owed") == "run" and blocks(owed) == []
          and any(i.get("source") == "fresh_read" and not i.get("blocks") for i in owed["open_set"]["items"])
          and read.get("owed") == "run" and blocks(read) == []
          and exits == ["met", "met"]
          and held["step"] == "paperwork" and S.MOD_FIX["commit"] in held["why"]
          and cleared["step"] == "land")
    return ok, (owed.get("owed"), blocks(owed), read.get("owed"), blocks(read), exits, held, cleared)


def t_an_unreadable_source_holds():
    """A source that cannot be read is never an empty set: the early-look record not JSON holds the pass, said."""
    f = facts(tree(look="{not json"))
    un = (f.get("open_set") or {}).get("unread") or []
    return f.get("owed") == "fix" and un and "early_look" in un[0], (f.get("owed"), un)


def t_a_later_early_row_counts_for_the_newest_visit():
    """Rows count across visits and games: an early row stamped for a later visit than the newest (Ignition's 17 rows on
    RimWorld 1.7, before_visit 3, while visit 2 is the newest) is the newest run of its check and counts; its check
    does not run again. Without it, c1's FAIL of visit 1 would send c1 back."""
    root = tree(visits=2, rows1=[row("c1", "FAIL"), row("c2"), row("c3")])
    put(root, C + "version/in_game/early_rows.jsonl", lines([row("c1", before_visit=3, at="2026-12-04T00:00:00Z")]))
    f = facts(root)
    bare = facts(tree(visits=2, rows1=[row("c1", "FAIL"), row("c2"), row("c3")]))
    # A recorded exit exercises the exit reader as well as the run selector.
    failed, fixed, c2, c3 = S.mod_fixed()
    recorded = S.visit("bf_early_exit", [failed, c2, c3], claims={"c1": "pass"}, reviews=S.review())
    before = M.read_ingame_exit(recorded, MOD, 1)
    put(recorded, C + "version/in_game/early_rows.jsonl",
        lines([dict(fixed, before_visit=3, at="2026-12-04T00:00:00Z")]))
    after = M.read_ingame_exit(recorded, MOD, 1)
    counts = [e["lines"]["c1"]["count"] for e in (before, after)]
    return ("c1" not in (f.get("to_run") or []) and "c1" in (bare.get("to_run") or [])
            and before["rows"]["c1"] == "FAIL" and after["rows"]["c1"] == "PASS" and counts[1] == "pass",
            (f.get("to_run"), bare.get("to_run"), before["rows"], after["rows"], counts))



def t_an_open_visits_newer_row_outranks_an_older_early_row():
    """An early row stamped for a later visit is read after the open visit's own rows only when it was made after them.
    Pyrelands, 2026-12-13: a Test Pilot sitting inside open visit 2 recorded sc_burn_line_walks UNMEASURED (HARNESS) at
    2026-12-12 22:10 with before_visit 3 (visit 2's folder already held evidence); the visit 2 driver's PASS at
    2026-12-13 17:02, on the repaired harness, was then read as older, and the exit refused the check. While the newest
    visit is open, its rows and the later-stamped early rows are read in the order they were recorded (`at`). An
    unreadable timestamp keeps the old order."""
    root = tree(visits=2, rows1=[row("c1"), row("c2"), row("c3")])
    put(root, C + "version/in_game/early_rows.jsonl", lines([
        # The early row looks newer as text, but is seven hours older.
        row("c1", "FAIL", before_visit=3, at="2026-12-13T18:02:06Z"),
        row("c2", "FAIL", before_visit=3, at="2026-12-13T18:00:00-08:00")]))
    put(root, C + "version/in_game/visit_2/rows.jsonl", lines([
        row("c1", at="2026-12-13T17:02:06-08:00", outcome="SUCCESS"),
        row("c2", at="2026-12-13T17:03:00-08:00", outcome="SUCCESS")]))
    save = os.path.join(root, "saves/w.rws")
    put(root, C + "version/in_game/visit_2/SUMMARY.md",
        "# visit 2\n\n## Exit\n```\ningame_rows: {c1: pass, c2: pass, c3: pass}\nstrange_open: 0\nsavegame: %s\n"
        "exit_met: true\n```\n" % save)
    put(root, C + "version/in_game/visit_2/strange.jsonl", "")
    # The exit reads visit 2 (carried_rows and read_ingame_exit), while the UNRUN reader reads the latest visit.
    got = {n: {t: r["verdict"] for t, r in M.BM.carried_rows(root, MOD, n).items()} for n in (2, None)}
    put(root, C + "version/in_game/early_rows.jsonl", lines([
        row("c1", "FAIL", before_visit=3, at="2026-12-13T18:02:06Z", **{"class": "HARNESS"}),
        row("c2", "FAIL", before_visit=3, at="2026-12-13T18:00:00-08:00")]))
    put(root, C + "version/in_game/visit_2/rows.jsonl", lines([
        row("c1", at="2026-12-13T17:02:06-08:00"),
        row("c2", at="2026-12-13T17:03:00-08:00")]))
    ex_timed = M.read_ingame_exit(root, MOD, 2)
    put(root, C + "version/in_game/early_rows.jsonl", lines([
        row("c1", "FAIL", before_visit=3, at="unreadable")]))
    fallback = {n: M.BM.carried_rows(root, MOD, n)["c1"]["verdict"] for n in (2, None)}
    ex_fb = (M.read_ingame_exit(root, MOD, 2).get("rows") or {}).get("c1")
    return (all(g["c1"] == "PASS" and g["c2"] == "FAIL" for g in got.values())
            and (ex_timed.get("rows") or {}).get("c1") == "PASS"
            and (ex_timed.get("lines") or {}).get("c1", {}).get("count") == "pass"
            and (ex_timed.get("rows") or {}).get("c2") == "FAIL"
            and all(v == "FAIL" for v in fallback.values()) and ex_fb == "FAIL",
            (got, ex_timed.get("rows"), ex_timed.get("lines"), fallback, ex_fb))


def t_an_older_early_row_never_asks_the_next_visits_block_to_list_the_check():
    """Visit 3's driver lists only the checks it ran. A check whose newest row is visit 2's PASS, beside an early row
    stamped before_visit 3 but recorded before that PASS, is carried like any untouched check: the block need not list
    it. Pyrelands visit 3, 2026-12-13: the Test Pilot's sc_burn_line_walks row of 12-12 22:10 sat under visit 2's PASS of
    12-13 17:02, the PASS was read as newest, and the exit still refused "sc_burn_line_walks reads nothing (left out)"."""
    root = tree(visits=3, rows1=[row("c1"), row("c2"), row("c3")])
    put(root, C + "version/in_game/visit_2/rows.jsonl", lines([
        row("c1", at="2026-12-13T17:02:06-08:00", outcome="SUCCESS"),
        row("c2", at="2026-12-13T17:03:00-08:00", outcome="SUCCESS"),
        row("c3", at="2026-12-13T17:04:00-08:00", outcome="SUCCESS")]))
    put(root, C + "version/in_game/early_rows.jsonl", lines([
        row("c1", "UNMEASURED", before_visit=3, at="2026-12-12T22:10:08-08:00", outcome="APPARATUS FAULT",
            **{"class": "HARNESS"})]))
    put(root, C + "version/in_game/visit_3/rows.jsonl", lines([
        row("c3", at="2026-12-13T20:37:42-08:00", outcome="SUCCESS")]))
    save = os.path.join(root, "saves/w.rws")
    put(root, C + "version/in_game/visit_3/SUMMARY.md",
        "# visit 3\n\n## Exit\n```\ningame_rows: {c3: pass}\nstrange_open: 0\nsavegame: %s\nexit_met: true\n```\n" % save)
    put(root, C + "version/in_game/visit_3/strange.jsonl", "")
    ex = M.read_ingame_exit(root, MOD, 3)
    left = [w for w in ex.get("why", []) if "c1" in w]
    ok = ex.get("rows", {}).get("c1") == "PASS" and not left
    return ok, (ex.get("state"), ex.get("rows"), left)


def t_a_closed_visits_newer_row_keeps_outranking_an_older_early_row():
    """Closing a visit (moving to pre_human) or opening the next visit never flips recorded time order: an early row
    stamped before_visit=3 while visit 2 was open stays older than visit 2's later PASS after visit 2 closes and after
    visit 3 opens, while a genuinely newer early row still wins. Also, a pre-visit-2 early row alone never opens visit
    3's builder_rows exit, and beside a real newer early row it never hides visit 2's newer PASS in read_ingame_exit.
    Pyrelands, 2026-12-13: closing visit 2 to pre_human (f87f3d93d5) turned visit_open(2) False, flipping sc_burn_line_walks
    back to the 12-12 22:10 early row and triggering a false autovisit rollback to Stage 6 (ed360d75c2)."""
    root = tree(visits=2, rows1=[row("c1"), row("c2"), row("c3")])
    put(root, C + "version/in_game/visit_2/rows.jsonl", lines([
        row("c1", at="2026-12-13T17:02:06-08:00", outcome="SUCCESS"),
        row("c2", at="2026-12-13T17:03:00-08:00", outcome="SUCCESS"),
        row("c3", at="2026-12-13T17:04:00-08:00", outcome="SUCCESS")]))
    older_c1 = row("c1", "FAIL", before_visit=3, at="2026-12-13T18:02:06Z")        # 10:02 PST (older than visit 2)
    newer_c2 = row("c2", "FAIL", before_visit=3, at="2026-12-13T18:00:00-08:00")    # 18:00 PST (newer than visit 2)
    put(root, C + "version/in_game/early_rows.jsonl", lines([older_c1, newer_c2]))
    # 1. Close visit 2 -> pre_human (visit_open(2) is now False).
    rec_path = os.path.join(root, C + "version/stage_record.json")
    rec = json.load(open(rec_path, encoding="utf-8"))
    rec["stage"] = "pre_human"
    rec["moves"].append({"from": "in_game", "to": "pre_human", "at": "2026-12-13T19:21:18-08:00"})
    put(root, C + "version/stage_record.json", rec)
    at_pre = {t: r["verdict"] for t, r in M.BM.carried_rows(root, MOD, None).items() if t}
    # 2. Open visit 3 (visit_3/ absent).
    rec["stage"] = "in_game"
    rec["moves"].append({"from": "pre_human", "to": "in_game", "at": "2026-12-13T19:32:43-08:00"})
    put(root, C + "version/stage_record.json", rec)
    at_v3 = {n: {t: r["verdict"] for t, r in M.BM.carried_rows(root, MOD, n).items() if t} for n in (3, None)}
    rb_v3 = {t: r["verdict"] for t, r in M.BM.rows_before(root, MOD, 3)[0].items() if t}
    ex_v3_both = M.read_ingame_exit(root, MOD, 3)
    # 3. With ONLY the older pre-visit-2 early row, visit 3 has no new builder row -> exit state absent.
    put(root, C + "version/in_game/early_rows.jsonl", lines([older_c1]))
    ex_v3_old_only = M.read_ingame_exit(root, MOD, 3)
    # 4. Unreadable timestamp keeps the old order.
    put(root, C + "version/in_game/early_rows.jsonl", lines([row("c1", "FAIL", before_visit=3, at="unreadable")]))
    fb = M.BM.carried_rows(root, MOD, None)["c1"]["verdict"]
    ex_v3_fb = (M.read_ingame_exit(root, MOD, 3).get("rows") or {}).get("c1")
    ok = (at_pre["c1"] == "PASS" and at_pre["c2"] == "FAIL"
          and all(g["c1"] == "PASS" and g["c2"] == "FAIL" for g in at_v3.values())
          and rb_v3["c1"] == "PASS" and rb_v3["c2"] == "FAIL"
          and ex_v3_both.get("rows", {}).get("c1") == "PASS"
          and ex_v3_both.get("rows", {}).get("c2") == "FAIL"
          and ex_v3_old_only.get("state") == "absent"
          and fb == "FAIL" and ex_v3_fb == "FAIL")
    return ok, (at_pre, at_v3, rb_v3, ex_v3_both.get("rows"), ex_v3_old_only.get("state"), fb, ex_v3_fb)


def t_a_met_exit_waits_on_the_open_set():
    """Every check counted (exit met) with his early look unresolved: the version does not go on to his walk past his
    own findings; the batch fix comes first. With no open set the exit stays met."""
    root = S.visit("bf_met", S.ALL_PASS)
    met = facts(root)
    put(root, C + EL.RECORD, dict({"version": "0.1.0"}, **LOOKED))
    held = facts(root)
    return (met.get("owed") == "exit met" and held.get("owed") == "fix" and blocks(held) == ["early look fault 1"],
            (met.get("owed"), held.get("owed"), blocks(held)))


def t_dispatch_batch_fix_launches_no_visit():
    """owed fix: the Dispatch reads batch_fix and launches no live driver."""
    said = []
    f = {"mod": MOD, "visit": 2, "version": "0.1.0", "owed": "fix", "live_units": [], "exit": {"state": "absent"},
         "batch_fix": "fix the open set: early_look"}
    r = {}
    go = MD.decide_ingame({"ingame_enabled": True}, {}, f, r, lambda d, *w: said.append((d,) + w), 0.0, None, 0, [], None)
    return go is False and [x[0] for x in said] == ["batch_fix"], (go, said)


def t_a_look_fault_beside_a_live_driver_starts_the_fix():
    """His card of 10:55 PM PST 2026-12-04 ("Same-day fix, no hold"; item
    RIMMANDRAKE_START_EARLY_LOOK_FAULT_FIX_THE_SAME_DAY_NO_HOLD): an early-look fault that he names while the visit's
    in-game driver is live starts the batch fix beside that driver at once, not after the driver's pass ends (on
    2026-12-04 the fix started 14.5 h after the look). The driver's pass goes on. No share starts on the faulty build.
    A look with no fault, an open ticket alone, and any other writer already live start nothing more."""
    look = {"source": "early_look", "ref": "early look fault 1", "blocks": True, "what": "the smoke is grey"}
    tick = {"source": "ticket", "ref": "RIMMANDRAKE_FIX_WMOD_FLOW_ZERO", "blocks": True, "what": "open item"}
    cfg = {"ingame_enabled": True, "ingame_share": True, "ingame_cap_tokens": 1, "max_live": 3}

    def tick_(blocking, live=("rm-drive",)):
        said, r = [], {}
        f = {"mod": MOD, "visit": 1, "version": "0.1.0", "owed": "no exit block", "live_units": list(live),
             "ingame_live": ["rm-drive"], "exit": {"state": "no_exit_block"},
             "open_set": {"items": blocking, "blocking": blocking, "unread": []},
             "batch_fix": "fix the whole open set in one run before visit 1's counted pass"}
        go = MD.decide_ingame(cfg, {}, f, r, lambda d, *w: said.append((d,) + w), 0.0, (True, "acct"), 1, ["rm-drive"],
                              None)
        return go, [x[0] for x in said], r, said
    go, ds, r, said = tick_([look, tick])
    beside = (go is False and ds == ["batch_fix"] and r.get("open_set") == ["early look fault 1",
                                                                          "RIMMANDRAKE_FIX_WMOD_FLOW_ZERO"]
              and "rm-drive" in said[0][1] and "do not deploy" in said[0][-1])
    nothing = [tick_([])[1], tick_([tick])[1],
               tick_([look], live=("rm-drive", "rm-batch-fix"))[1],
               tick_([look], live=("rm-drive", "rm-route-steward"))[1]]
    quiet = all("batch_fix" not in d for d in nothing)
    return beside and quiet, (go, ds, r.get("open_set"), said[:1], nothing)


def t_dispatch_exit_not_met_names_the_open_set():
    """A visit that ended not met while the open set holds: the steward's need names the open set, so the road back's
    one fixer takes it with the visit's lines."""
    said = []
    f = {"mod": MOD, "visit": 2, "version": "0.1.0", "owed": "exit not met", "live_units": [],
         "exit": {"state": "not_met", "why": ["c1 failed"]},
         "open_set": {"blocking": [{"ref": "early_look"}, {"ref": "RIMMANDRAKE_FIX_WMOD_FLOW_ZERO"}]}}
    MD.decide_ingame({"ingame_enabled": True}, {}, f, {}, lambda d, *w: said.append((d,) + w), 0.0, None, 0, [], None)
    long = said[0][-1] if said else ""
    return (said and said[0][0] == "exit_not_met" and "early_look" in long
            and "RIMMANDRAKE_FIX_WMOD_FLOW_ZERO" in long), said


def t_batch_fix_steward_kind_and_name():
    """The batch fix is one steward run: its kind is routed, its name fits the grammar and names the visit it comes
    before, and its brief asks for every open item in this one run, the fresh reads, the look's resolve and the
    tickets' closes."""
    r = {"mod": MOD, "stage": "in_game", "visit": 2, "steward_kind": "batch_fix", "why": "x",
         "steward_need": "early_look; RIMMANDRAKE_FIX_WMOD_FLOW_ZERO"}
    name = MA.item_name(r, set())
    later = MA.item_name(r, {name})
    brief = MA.steward_brief(S.TMP, MOD, r)
    pins = ("ALL", "one run", "fresh_reader.py read --fix", "early_look.py resolve", "close", "build_match")
    ok = ("batch_fix" in MA.STEWARD_ON and name == "RIMMANDRAKE_FIX_WMOD_OPEN_SET_BEFORE_VISIT_TWO"
          and later == "RIMMANDRAKE_FIX_WMOD_OPEN_BEFORE_VISIT_TWO_RUN_TWO"
          and all(p in brief for p in pins))
    return ok, (name, later, [p for p in pins if p not in brief])


def t_road_back_from_in_game_one_fixer_takes_all():
    """A road back from an in-game visit with three open items gets ONE fixer run that takes all three; a blind
    cycle's road back keeps one fixer per item."""
    its = [{"id": "A_ITEM", "needs": "offline"}, {"id": "B_ITEM", "needs": "game-up"}, {"id": "C_ITEM", "needs": "offline"}]
    s = {"road_back": {"caused_by": "STEW_ITEM", "at": 1, "from": "in_game"}, "steward": {}, "fixers": {}}
    r = {"mod": MOD, "stage": "in_game"}
    MA._road_back(s, r, lambda ids: its)
    sb = {"road_back": {"caused_by": "STEW_ITEM", "at": 1, "from": "blind_challenge"}, "steward": {}, "fixers": {}}
    rb_ = {"mod": MOD, "stage": "blind_challenge"}
    MA._road_back(sb, rb_, lambda ids: its)
    brief = MA.fixer_brief("A_ITEM", MOD, 1, group=r.get("fix_items"))
    ok = (r.get("decision") == "fixer" and r.get("fix_items") == ["A_ITEM", "B_ITEM", "C_ITEM"]
          and "B_ITEM" in brief and "C_ITEM" in brief and rb_.get("fix_items") is None)
    return ok, (r.get("decision"), r.get("fix_items"), rb_.get("fix_items"))


def t_one_fixer_books_every_item():
    """The one batch fixer's launch is booked under every item it takes, so no second fixer starts on any of them."""
    root = tree()
    st = {"mods": {MOD: {}}}
    r = {"mod": MOD, "aut": "fixer", "fix_item": "A_ITEM", "fix_items": ["A_ITEM", "B_ITEM"], "cap": 1, "stage": "in_game"}
    MA._execute_one(root, {"seat": "BENCH"}, st, r, 5.0, None, lambda *a, **k: (0, "launched u1", "u1"), set())
    book = st["mods"][MOD].get("fixers") or {}
    ok = sorted(book) == ["A_ITEM", "B_ITEM"] and all(v.get("unit") == "u1" for v in book.values())
    return ok, (sorted(book), r.get("decision"), r.get("why"))


def t_resolve_records_the_fix():
    """`early_look.py resolve` writes resolved {at, sha, why, by} on the version's record, and the look then holds
    nothing."""
    root = tree(look=LOOKED)
    ready = tree(look={"save": "C:/x.rws", "at": "2026-12-01T00:00:00Z"})
    args = ["resolve", MOD, "--sha", "abc1234def", "--why", "plume glows now"]
    keep = os.environ.get("RM_EARLY_LOOK_ROOT")
    os.environ["RM_EARLY_LOOK_ROOT"] = root
    try:
        rc = EL.main(args)
        os.environ["RM_EARLY_LOOK_ROOT"] = ready
        try:
            refused = EL.main(args) != 0
        except ValueError as exc:
            refused = "no early look with findings to resolve" in str(exc)
    finally:
        os.environ.pop("RM_EARLY_LOOK_ROOT", None) if keep is None else os.environ.update(RM_EARLY_LOOK_ROOT=keep)
    with open(os.path.join(root, C + EL.RECORD), encoding="utf-8") as fh:
        r = json.load(fh)
    with open(os.path.join(ready, C + EL.RECORD), encoding="utf-8") as fh:
        ready_record = json.load(fh)
    rs = r.get("resolved") or {}
    f = facts(root)
    ok = (rc == 0 and rs.get("sha") == "abc1234def" and rs.get("why") == "plume glows now" and rs.get("at")
          and rs.get("by") and f.get("owed") == "run" and refused and "resolved" not in ready_record)
    return ok, (rc, rs, f.get("owed"), refused, ready_record)


def t_the_gate_names_the_open_set():
    """`maturation.py next` (gate_step) names the batch fix and each open item while the set is open."""
    root = tree(look=LOOKED, visits=2, events=[filed("RIMMANDRAKE_FIX_WMOD_FLOW_ZERO", DRIVE1)])
    nx = M.gate_step(root, MOD).get("next") or ""
    ok = ("RIMMANDRAKE_FIX_WMOD_OPEN_SET_BEFORE_VISIT_TWO" in nx
          and "early look fault 1" in nx and "RIMMANDRAKE_FIX_WMOD_FLOW_ZERO" in nx)
    return ok, nx[:400]




def t_pipe_why_names_each_scene_and_its_reason():
    """After a fix, the visit runs only the scenes the change touches, and `./pipe why <Mod>` (control.to_run_text)
    names each scene it runs with its reason: sc_a ran green before a C# change it reads (touched: A.cs), sc_c never
    ran (no earlier row); sc_b ran green on the change and keeps its PASS, so it is not named as a run. It runs in a
    fresh interpreter: this file's other tests stub the build match (selftest_wrong_check_fixed_in_sitting)."""
    import subprocess
    code = r"""
import json, shutil, sys
sys.path.insert(0, %r)
import selftest_live_checks_in_builder_run as L, maturation as M, control as CT
try:
    tr = L.Tree(stage="in_game", moves=[L.IN_GAME_MOVE], cs=True)
    tr.early("sc_a", tr.c0)
    tr.early("sc_b", tr.c1)
    why = {}
    run, counted = M.ingame_to_run(tr.root, L.MOD, 1, {"tests": tr.tests}, reasons=why)
    print(json.dumps([run, counted, why, CT.to_run_text(L.MOD, tr.root)]))
finally:
    shutil.rmtree(L.TMP, ignore_errors=True)
""" % HERE
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    try:
        run, counted, why, text = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return False, "rc=%s %s" % (p.returncode, (p.stdout + p.stderr)[-600:])
    tail = text.split("runs 2 of 3", 1)[-1]
    ok = (run == ["sc_a", "sc_c"] and counted == ["sc_b"] and "A.cs" in why.get("sc_a", "")
          and "no earlier row" in why.get("sc_c", "") and "sc_b" not in why
          and "runs 2 of 3" in text and re.search(r"\bsc_a \([^)]*A\.cs[^)]*\)", tail)
          and re.search(r"\bsc_c \([^)]*no earlier row[^)]*\)", tail) and "sc_b" not in tail)
    return ok, (run, counted, why, text)


def main():
    bad = 0
    TESTS = [
        t_an_empty_open_set_lets_the_visit_run,
        t_an_unresolved_look_holds_the_counted_pass,
        t_a_ready_or_skipped_look_holds_nothing,
        t_an_open_fix_ticket_holds_the_counted_pass,
        t_a_game_only_ticket_goes_to_the_visit,
        t_a_cited_old_item_holds,
        t_an_owed_fresh_read_holds_only_the_pass_tag,
        t_an_unreadable_source_holds,
        t_a_later_early_row_counts_for_the_newest_visit,
        t_an_open_visits_newer_row_outranks_an_older_early_row,
        t_an_older_early_row_never_asks_the_next_visits_block_to_list_the_check,
        t_a_closed_visits_newer_row_keeps_outranking_an_older_early_row,
        t_a_met_exit_waits_on_the_open_set,
        t_dispatch_batch_fix_launches_no_visit,
        t_dispatch_exit_not_met_names_the_open_set,
        t_a_look_fault_beside_a_live_driver_starts_the_fix,
        t_batch_fix_steward_kind_and_name,
        t_road_back_from_in_game_one_fixer_takes_all,
        t_one_fixer_books_every_item,
        t_resolve_records_the_fix,
        t_the_gate_names_the_open_set,
        t_pipe_why_names_each_scene_and_its_reason,
    ]
    for t in TESTS:
        try:
            ok, detail = t()
        except (Exception, SystemExit) as e:      # noqa: BLE001  a raise is a FAIL with its cause
            ok, detail = False, "%s: %s" % (type(e).__name__, e)
        bad += not ok
        print("%s %s%s" % ("PASS" if ok else "FAIL", t.__name__[2:].replace("_", "-"),
                           "" if ok else "  " + str(detail)[:600]))
    print("selftest_batch_fix: %d of %d promises hold (worst: %d failing; limit 0 failing)" % (
        len(TESTS) - bad, len(TESTS), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
