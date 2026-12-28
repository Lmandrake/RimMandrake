#!/usr/bin/env python3
"""selftest_open_direct_lines.py - every open direct line of the Conductor is counted and listed until it is closed.

Item RIMMANDRAKE_LIST_EVERY_OPEN_DIRECT_LINE_OF_THE_CONDUCTOR_AT; page
design/specs/2026-12-14-list-open-direct-lines/boundary.md (each t_ function is one promise, by name). Offline: plain
objects and a temp run-record folder; no ledger, no systemd. Each promise has a planted fault: a line of another kind,
another mark, another seat or a closed line must not appear; a line a run finished or a done item took must close; a line
with no evidence must not.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import time
from types import SimpleNamespace as NS

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_open_direct_lines_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["AGENT_SEAT"] = "BENCH"
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import owed as O  # noqa: E402
import direct_triage as DT  # noqa: E402
import detached_helper as DH  # noqa: E402

NOW = O.model.iso_epoch("2026-12-14T20:00:00Z")


def iso(secs_ago):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - secs_ago))


def line(iid, ago=3 * 86400, mark="mine", owner="BENCH", open_=True, kind="direct", state="proposed", **kw):
    d = dict(id=iid, title="job " + iid, owner=owner, open=open_, kind=kind, state=state, caused_by=None,
             created_at=iso(ago), direct=(iso(ago), "t", mark, None), wait_until=None, wait_reason=None,
             blocked=False, blocked_reason=None)
    d.update(kw)
    return NS(**d)


def row_id(ln):
    return ln.split(" job ")[0].split()[-1]


def world(*items):
    return NS(items={i.id: i for i in items})


def t_hook_line_counts_the_mine_lines():
    w = world(line("A_OLD", 5 * 86400), line("B_NEW", 3600), line("C_OWNER", 86400, owner="OWNER", filing_seat="OWNER"),
              line("D_OPEN_MARK", mark="open"), line("E_TAKEN", mark="taken"), line("F_CLOSED", open_=False),
              line("G_OTHER_SEAT", owner="FOUNDRY"), line("H_NOT_DIRECT", kind="task", direct=None))
    out = O.banner(w, "BENCH", NOW)
    assert "3 open direct lines (mine), oldest 5d" in out, out
    assert O.banner(world(line("ONE", 7200)), "BENCH", NOW).endswith("1 open direct line (mine), oldest 2h00"), \
        O.banner(world(line("ONE", 7200)), "BENCH", NOW)
    assert "direct" not in O.banner(world(line("ONLY_OPEN", mark="open")), "BENCH", NOW), "a worker's line is not counted"
    assert O.banner(world(), "BENCH", NOW) == "OWED 0 (actionable 0, waiting 0)", "no line: the line is as it was"


def t_owner_direct_lines_use_the_filing_seat():
    def filing(iid, seat, **authority):
        return dict(event="file", id=iid, title="job " + iid, kind="direct", mark="mine",
                    ts=iso(3600), seat=seat, **{"for": "OWNER"}, **authority)

    w = O.model.replay([
        filing("OWNER_WORDS", "OWNER", ownerSaid="keep this on my list"),
        filing("OTHER_SEATS_LINE", "FOUNDRY"),
    ], strict=True)
    assert "1 open direct line (mine)" in O.banner(w, "BENCH", NOW)
    rows = O.direct_block(w, "BENCH", NOW, ({}, None))
    assert [row_id(row) for row in rows[1:]] == ["OWNER_WORDS"], rows


def t_the_owed_view_lists_oldest_first_with_run_state():
    w = world(line("NEWER", 3600), line("OLDER", 4 * 86400), line("MIDDLE", 86400))
    runs = ({"MIDDLE": ["rm-detached-bench-middle-1"]}, None)
    out = O.direct_block(w, "BENCH", NOW, runs)
    assert out[0].startswith("OPEN DIRECT LINES (3)") and "1 with a run live now, 2 with none" in out[0], out[0]
    ids = [row_id(ln) for ln in out[1:]]
    assert ids == ["OLDER", "MIDDLE", "NEWER"], ids
    assert "RUN LIVE" in out[2] and "no run" in out[1] and "no run" in out[3], out
    assert "4d" in out[1] and "1h00" in out[3], out
    assert O.direct_block(world(line("X", mark="open")), "BENCH", NOW, runs) == [], "nothing open: nothing said"


def t_unread_run_records_say_could_not_look_never_no_run():
    w = world(line("A"))
    out = O.direct_block(w, "BENCH", NOW, (None, "OSError: folder gone"))
    assert "run state: could not look (OSError: folder gone)" in out[0], out[0]
    assert " run? " in out[1] and "no run" not in out[1], out[1]
    out = O.direct_block(w, "BENCH", NOW, None)
    assert "run state not read" in out[0] and "no run" not in out[1], out


def t_a_long_list_prints_the_oldest_and_the_last_day_and_the_rest_goes_to_a_file():
    old = [line("OLD_%02d" % n, 10 * 86400 - n * 600) for n in range(40)]
    new = [line("NEW_%d" % n, 3600 * (n + 1)) for n in range(3)]
    path = os.path.join(TMP, "full", "open.txt")
    out = O.direct_block(world(*old, *new), "BENCH", NOW, ({}, None), full_path=path)
    shown = [row_id(ln) for ln in out[1:-1]]
    assert shown[:30] == ["OLD_%02d" % n for n in range(30)], shown[:30]
    assert set(shown[30:]) == {"NEW_0", "NEW_1", "NEW_2"}, "every line of the last day is printed: %s" % shown[30:]
    assert "OLD_35" not in shown and out[-1].count("10 more") == 1 and path in out[-1], out[-1]
    text = open(path, encoding="utf-8").read()
    assert text.count("\n") == 44 and "OLD_39" in text and "NEW_2" in text, "the file holds the whole list"
    bad = O.direct_block(world(*old, *new), "BENCH", NOW, ({}, None), full_path=os.path.join(path, "x", "y"))
    assert "could not be written" in bad[-1], "a failed write is said: %s" % bad[-1]
    short = O.direct_block(world(*old[:30]), "BENCH", NOW, ({}, None), full_path=path + "2")
    assert len(short) == 31 and not os.path.exists(path + "2"), "30 lines or fewer: all printed, no file"


def rec(unit, item, status, host=None, ago=3600, **kw):
    d = {"unit": unit, "item": item, "status": status, "at": time.time() - ago, "seat": "BENCH"}
    if host:
        d["host"] = host
    d.update(kw)
    return d


def t_live_runs_read_from_the_run_records():
    d = os.path.join(TMP, "state", "detached")
    os.makedirs(d, exist_ok=True)
    for r in (rec("rm-detached-a-1", "ITEM_A", "running"), rec("rm-detached-b-1", "ITEM_B", "running", host="SteveDesktop"),
              rec("rm-detached-c-1", "ITEM_C", "finished"), rec("rm-detached-d-1", "ITEM_D", "launching", ago=5),
              rec("rm-detached-e-1", "ITEM_E", "running")):
        json.dump(r, open(os.path.join(d, r["unit"] + ".json"), "w"))

    def runner(argv, **kw):          # systemctl show -p ActiveState --value <unit>
        state = "inactive" if argv[-1] == "rm-detached-e-1" else "active"
        return NS(returncode=0, stdout=state + "\n", stderr="")
    live, cause = O.read_live_runs(runner)
    assert cause is None and set(live) == {"ITEM_A", "ITEM_B", "ITEM_D"}, (live, cause)
    saved = os.environ["RM_DISPATCHER_STATE"]
    try:
        os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "no_such_state")
        live, cause = O.read_live_runs(runner)
        assert live is None and ("OSError" in cause or "FileNotFoundError" in cause), (live, cause)
    finally:
        os.environ["RM_DISPATCHER_STATE"] = saved


# ---- triage -----------------------------------------------------------------------------------------------------------

def facts_for(**by_item):
    return by_item


def fact(unit="rm-detached-x-1", status="finished", word="DONE", shas=(), live=False, at=1):
    return {"unit": unit, "status": status, "live": live, "word": word, "shas": list(shas), "at": at}


class Closer:
    def __init__(self, rc=0):
        self.calls, self.rc = [], rc

    def __call__(self, iid, said):
        self.calls.append((iid, said))
        return self.rc


def triage_run(w, events, facts, read_owed=None, dry_run=False, closer=None):
    closer = closer or Closer()
    lines = []
    kept, closed = DT.run(w, events, "BENCH", facts, closer, read_owed or (lambda root, sha: ("f" * 40, [])), "/x",
                          dry_run=dry_run, out=lines.append, now=NOW)
    return closer, kept, closed, "\n".join(lines)


def t_triage_closes_a_done_run_with_its_one_sha():
    w = world(line("DONE_ONE"), line("DONE_TWO"), line("DONE_NONE"))
    f = {"DONE_ONE": [fact(shas=["abc1234"])], "DONE_TWO": [fact(unit="rm-detached-two-1", shas=["abc1234", "def5678"])],
         "DONE_NONE": [fact(unit="rm-detached-none-1")]}
    c, kept, closed, text = triage_run(w, [], f)
    got = dict(c.calls)
    assert got["DONE_ONE"] == "abc1234", got
    assert got["DONE_TWO"].startswith("run rm-detached-two-1 ended STATUS: DONE; LANDED abc1234, def5678"), got
    assert got["DONE_NONE"] == "run rm-detached-none-1 ended STATUS: DONE; LANDED none", got
    assert sorted(closed) == ["DONE_NONE", "DONE_ONE", "DONE_TWO"] and "open before 3; closed now 3; open after 0" in text, text


def t_triage_never_closes_a_sha_that_owes_its_read_or_cannot_be_read():
    w = world(line("OWES"), line("BLIND"))
    import direct_line as DL

    def read_owed(root, sha):
        if sha == "bad0001":
            raise DL.CouldNotLook("git exited 128")
        return "f" * 40, ["src/x.py"]
    f = {"OWES": [fact(shas=["abc1234"])], "BLIND": [fact(shas=["bad0001"])]}
    c, kept, closed, text = triage_run(w, [], f, read_owed)
    assert c.calls == [] and closed == [], c.calls
    assert "READ OWED for abc1234: python3 src/RimMandrake/rimflow/fresh_reader.py read --fix abc1234 src/x.py" in text, text
    assert "COULD NOT LOOK at bad0001" in text and "STAYS OPEN" in text, text


def t_triage_closes_a_superseded_line_only_on_a_done_item_named_as_its_successor():
    done = NS(id="THE_SUCCESSOR_ITEM", state="done", caused_by=None, title="x")
    spawned = NS(id="SPAWNED_BY_THE_LINE_ITEM", state="done", caused_by="SPAWNER", title="y")
    todo = NS(id="NOT_DONE_YET_ITEM", state="doing", caused_by=None, title="z")
    half = NS(id="HALF_DONE_ITEM_OF_THE_LINE", state="doing", caused_by="HALF_LINE", title="w")
    w = world(line("SUPERSEDED"), line("SPAWNER"), line("MENTION"), line("OPEN_SUCCESSOR"), line("NO_EVIDENCE"),
              line("HALF_LINE"), done, spawned, todo, half)
    events = [{"event": "note", "id": "SUPERSEDED", "text": "This is superseded by THE_SUCCESSOR_ITEM."},
              {"event": "note", "id": "MENTION", "text": "When THE_SUCCESSOR_ITEM lands, read the result."},
              {"event": "note", "id": "OPEN_SUCCESSOR", "text": "replaced by NOT_DONE_YET_ITEM"}]
    c, kept, closed, text = triage_run(w, events, {})
    assert dict(c.calls) == {"SUPERSEDED": "superseded by THE_SUCCESSOR_ITEM (done)",
                             "SPAWNER": "superseded by SPAWNED_BY_THE_LINE_ITEM (done)"}, c.calls
    assert set(kept["NO RUN EVER"]) == {"MENTION", "OPEN_SUCCESSOR", "NO_EVIDENCE", "HALF_LINE"}, \
        "an item filed from the line that is not done yet proves nothing: %s" % kept


def t_triage_never_closes_a_live_run_a_run_not_done_or_a_line_with_no_run():
    w = world(line("LIVE"), line("LEFT_OPEN"), line("NEVER"), line("DONE_BUT_LIVE_AGAIN"))
    f = {"LIVE": [fact(status="running", word=None, live=True)],
         "LEFT_OPEN": [fact(word="LEFT OPEN", shas=["abc1234"])],
         "DONE_BUT_LIVE_AGAIN": [fact(shas=["abc1234"], at=1), fact(unit="rm-detached-again-2", status="running",
                                                                    word=None, live=True, at=2)]}
    c, kept, closed, text = triage_run(w, [], f)
    assert c.calls == [] and closed == [], c.calls
    assert sorted(kept["RUN LIVE"]) == ["DONE_BUT_LIVE_AGAIN", "LIVE"] and kept["RUN NOT DONE"] == ["LEFT_OPEN"] \
        and kept["NO RUN EVER"] == ["NEVER"], kept
    assert "open before 4; closed now 0; open after 4 (1 with no run ever)" in text, text


def t_triage_dry_run_closes_nothing_and_a_failed_close_stays_open():
    w = world(line("DONE_ONE"))
    f = {"DONE_ONE": [fact(shas=["abc1234"])]}
    c, kept, closed, text = triage_run(w, [], f, dry_run=True)
    assert c.calls == [] and "would close: abc1234" in text, text
    c, kept, closed, text = triage_run(w, [], f, closer=Closer(rc=3))
    assert closed == [] and kept["DONE"] == ["DONE_ONE"] and "STAYS OPEN: the close returned 3" in text, text


def t_run_facts_read_status_and_shas_from_the_result():
    out = os.path.join(TMP, "r.out.json")
    json.dump({"result": "RESULT: X\nSTATUS: DONE\nSUMMARY: ok\nLANDED: `5a2b9ba7982d` and `6cf6de74676d`; defaced decade\n"},
              open(out, "w"))
    recs = [rec("u-1", "ITEM", "finished", out=out),
            rec("u-2", "ITEM", "finished", conductor_text="u-2 on ITEM: success. RESULT: ITEM STATUS: LEFT OPEN SUMMARY: x"),
            rec("u-3", "ITEM", "finished"), rec("u-4", "ITEM", "running")]
    f = DT.run_facts(recs)["ITEM"]
    assert f[0]["word"] == "DONE" and f[0]["shas"] == ["5a2b9ba7982d", "6cf6de74676d"], f[0]
    assert f[1]["word"] == "LEFT OPEN" and f[2]["word"] is None and f[3]["live"] and f[3]["word"] is None, f


# ---- the fleet-launch prompt ------------------------------------------------------------------------------------------

def t_the_installed_launch_prompt_is_not_his_message():
    import seat_restart as SR
    legacy = SR.LEGACY_FIRST_PROMPTS[0]
    now = SR._W.WAKE_PROMPT["BENCH"]
    assert legacy != now, "the planted case: the template moved on from the installed text"
    for text in (legacy, now):
        r = {"type": "user", "message": {"role": "user", "content": text}, "origin": {"kind": "human"},
             "promptSource": "typed", "turnOrigin": "human"}
        assert SR._is_human_input(r, []) is False, "a fleet-launch prompt is no typed word: %r" % text[:60]
    quote = {"type": "user", "message": {"role": "user", "content": "I typed this: " + legacy}, "origin": {"kind": "human"},
             "promptSource": "typed", "turnOrigin": "human"}
    assert SR._is_human_input(quote, []) is True, "a person quoting the prompt among his words is still his message"
    typed = dict(quote, message={"role": "user", "content": "wake up and decide the lines"})
    assert SR._is_human_input(typed, []) is True


# ---- the short wake prints the count and the command ------------------------------------------------------------------

def t_the_short_wake_prints_the_count_and_the_command_beside_cut_words():
    import selftest_wake_reads_once as W
    from unittest.mock import patch
    import seat_restart as SR
    import wake_words as WW
    from rimflow import model as LM
    real = SR._wake_direct
    w = world(*[line("COUNTED_LINE_%02d" % n) for n in range(60)])
    W.fixture()
    with W.window("W-direct"), patch.object(SR, "_wake_direct", real), patch.object(LM, "read", return_value=[]), \
            patch.object(LM, "replay", return_value=w), patch.object(O.model, "epoch_now", return_value=NOW), \
            patch.object(O, "read_live_runs", return_value=({"COUNTED_LINE_07": ["rm-detached-x"]}, None)), \
            patch.object(WW.Wake, "word_blocks", lambda self, short=False: ["WORDS " + "w" * 9000]):
        out = W.restart_wake()
    got = [x for x in out.splitlines() if x.startswith("OPEN DIRECT LINES")]
    assert len(got) == 1 and "(60)" in got[0] and "oldest 3d" in got[0] and "1 with a run live now, 59 with none" in got[0], out
    assert "queue CONDUCTOR --owed" in got[0] and O.TRIAGE_CMD in got[0], "the count line names the list and its triage"
    assert "COUNTED_LINE_03" not in out, "no row of the list on the short page"
    assert "More entries in the full wake." in out, "the cap still cuts the words"
    with W.window("W-direct-2"), patch.object(SR, "_wake_direct", real), patch.object(LM, "read", return_value=[]), \
            patch.object(LM, "replay", return_value=world()), patch.object(O, "read_live_runs", return_value=({}, None)):
        assert "OPEN DIRECT LINES" not in W.restart_wake(), "no open line: nothing printed"
    with W.window("W-direct-3"), patch.object(SR, "_wake_direct", real), patch.object(LM, "read", side_effect=OSError("x")):
        assert "OPEN DIRECT LINES: COULD NOT LOOK (OSError" in W.restart_wake(), "an unread ledger is no empty list"
    blind = O.direct_count_line(w, "BENCH", runs=(None, "folder gone"))[0]
    assert "could not look (folder gone)" in blind and "with none" not in blind, blind


def t_full_wake_lists_a_line_until_closed():
    import selftest_wake_reads_once as W
    from unittest.mock import patch
    from rimflow import cli
    item = line("FULL_WAKE_DIRECT")
    w = world(item)

    def queue_lines(repo):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            cli.cmd_queue(NS(which="CONDUCTOR", owed=True, all=False), "BENCH")
        return output.getvalue().splitlines()

    W.fixture()
    with W.window("W-full-direct"), patch.object(O, "wake_lines", queue_lines), \
            patch.object(cli, "load", return_value=([], w)), patch.object(cli, "_owed", return_value=O), \
            patch.multiple(O, read_holds=lambda: ({}, None), known_mods=lambda *args: [],
                           view=lambda *args, **kwargs: ["OWED"], read_live_runs=lambda: ({}, None)):
        shown = W.restart_wake(full=True)
        assert "OPEN DIRECT LINES (1)" in shown and item.id in shown, shown
        item.open = False
        closed = W.restart_wake(full=True)
        assert "OPEN DIRECT LINES" not in closed and item.id not in closed, closed


def main():
    failed = 0
    for t in (t_hook_line_counts_the_mine_lines, t_owner_direct_lines_use_the_filing_seat, t_the_owed_view_lists_oldest_first_with_run_state,
         t_unread_run_records_say_could_not_look_never_no_run,
         t_a_long_list_prints_the_oldest_and_the_last_day_and_the_rest_goes_to_a_file,
         t_live_runs_read_from_the_run_records, t_triage_closes_a_done_run_with_its_one_sha,
         t_triage_never_closes_a_sha_that_owes_its_read_or_cannot_be_read,
         t_triage_closes_a_superseded_line_only_on_a_done_item_named_as_its_successor,
         t_triage_never_closes_a_live_run_a_run_not_done_or_a_line_with_no_run,
         t_triage_dry_run_closes_nothing_and_a_failed_close_stays_open,
         t_run_facts_read_status_and_shas_from_the_result, t_the_installed_launch_prompt_is_not_his_message,
         t_the_short_wake_prints_the_count_and_the_command_beside_cut_words, t_full_wake_lists_a_line_until_closed):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:600]))
    print("selftest_open_direct_lines: %s" % ("PASS" if not failed else "FAIL (%d)" % failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
