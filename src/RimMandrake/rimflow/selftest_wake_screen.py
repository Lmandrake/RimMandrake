#!/usr/bin/env python3
"""selftest_wake_screen.py — the Conductor's wake screen and small judgment records (step 5 of the Conductor rebuild).
Fake sources and a temp records file; no real reader runs. Page: design/specs/2026-12-04-conductor-review/boundary_wake_screen.md.
  record    one command writes decision, reason, not read, next act, with the clock's time; a record without a
            decision or a reason is refused; a long field is cut and says so
  newest    the screen shows the newest records first, counts the older ones and names a torn line
  size      the state block is at most SCREEN_LINES lines of at most LINE_N characters, however much a source says;
            each cut names the command that prints the source whole
  four      a source that raises reads COULD NOT LOOK with its cause; an empty source reads none (looked)
  wake      the compact wake (`seat_restart.py wake`, which every fresh window runs) carries the newest records
  door      his door words are shown whole, never cut; none unread says so; a door that cannot be read says so
"""
import json
import os
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["RM_CONDUCTOR_LEDGER_DIR"] = tempfile.mkdtemp(prefix="wake-no-ledger-")   # no test reads the live ledger
import conductor_record as CR  # noqa: E402
import wake_screen as WS  # noqa: E402
# no test reads the live job watcher: a real quiet wait adds a solo line and cuts a fixture that fills its share
WS.JOB_WATCH = os.path.join(tempfile.mkdtemp(prefix="wake-no-job-watch-"), "reading.json")

FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def tmp_records():
    d = tempfile.mkdtemp(prefix="wake-screen-")
    return os.path.join(d, "sub", "records.jsonl")


def t_record_takes_the_clock_time():
    p = tmp_records()
    with patch.dict(os.environ, {"TZ": "UTC"}):
        rec = CR.add("restart now", "quiet moment", "the Ignition log", "read it", "X_Y_Z", path=p,
                     clock=lambda: 1796436000.0)
    line = json.loads(open(p).read().splitlines()[0])
    check(line["t"] == 1796436000.0 and line["at"].endswith(" PST"),
          "record: the time is the command's clock, in Pacific (%s)" % line.get("at"))
    check(line["at"] == "2026-12-04 6:00 PM PST",   # 2026-12-05 02:00 UTC
          "record: the date and the hour are the Pacific ones (%s)" % line.get("at"))
    check(line["decision"] == "restart now" and line["reason"] == "quiet moment"
          and line["not_read"] == "the Ignition log" and line["next"] == "read it",
          "record: all four parts are kept (%s)" % rec)


def t_record_refuses_without_decision_or_reason():
    p = tmp_records()
    for d, r in (("", "why"), ("what", " ")):
        try:
            CR.add(d, r, path=p)
            check(False, "record: refused without decision %r / reason %r" % (d, r))
        except ValueError:
            check(True, "record: refused without decision %r / reason %r" % (d, r))
    check(not os.path.exists(p), "record: a refused record writes nothing")


def t_long_field_is_kept_whole_and_cut_where_shown():
    p = tmp_records()
    tail = "NEXT FOR THE FRESH WINDOW: launch the worker"
    decision = "0123456789" * 500 + tail
    rec = CR.add(decision, "y", path=p)
    # harm guarded: on 2026-12-12 the cut at write dropped a window's next-steps list from the only store
    check(rec["decision"].endswith(tail) and CR.read(p)[0][0]["decision"].endswith(tail),
          "record: the store keeps a long field whole")
    shown = CR.newest(1, p)
    prefix = shown.partition(": ")[2].partition(" [cut at")[0]
    check(prefix == decision[:CR.FIELD_N], "record: the list retains exactly FIELD_N characters")
    check(len(shown) < 1000 and "[cut at" in shown and "--full" in shown and tail not in shown,
          "record: the list cuts a long field and names the command of the whole text")
    check(tail in CR.newest(1, p, full=True), "record: list --full shows the whole field")


def t_newest_first_counts_older_and_torn():
    p = tmp_records()
    for i in range(8):
        CR.add("d%d" % i, "r", path=p, clock=lambda i=i: 1796400000.0 + i * 60)
    with open(p, "a") as f:
        f.write("{torn\n")
    text = CR.newest(5, path=p).splitlines()
    check(text[0].split(": ", 1)[1].startswith("d7") and text[4].split(": ", 1)[1].startswith("d3"),
          "newest: newest first, five shown (%s)" % text[:5])
    check(any("3 older record(s)" in x for x in text) and any("1 record line(s) did not parse" in x for x in text),
          "newest: older records counted and a torn line said (%s)" % text[5:])


    with patch.object(CR, "records_path", return_value=p):
        screen = WS.screen({"records": WS._records}, unread=lambda: ([], 0), deadline_s=5)
    rows = [row.split("records: ", 1)[1] for row in screen.splitlines() if "] records: " in row]
    decisions = [row.split(": ", 1)[1].split(" | ", 1)[0] for row in rows if " | because " in row]
    check(decisions == ["d7", "d6", "d5", "d4", "d3"], "screen records: all five newest decisions in order")
    check("3 older record(s): conductor_record.py list -n 8" in screen
          and "1 record line(s) did not parse" in screen, "screen records: older count, command and torn line shown")
    check(len(rows) <= {name: n for name, n, _ in WS.CAPS}["records"]
          and all(len(row) <= WS.LINE_N for row in rows), "screen records: rows fit their allowance")


def t_screen_size_holds_however_much_a_source_says():
    flood = "\n".join("line %d " % i + "z" * 900 for i in range(500))
    srcs = {name: (lambda: flood) for name, _, _ in WS.CAPS}
    text = WS.screen(srcs, unread=lambda: ([], 0), deadline_s=10)
    block = text.split("\n\n", 1)[1].splitlines()
    check(len(block) <= WS.SCREEN_LINES, "size: %d lines <= SCREEN_LINES %d" % (len(block), WS.SCREEN_LINES))
    longest = max(map(len, block))
    check(longest <= WS.LINE_N, "size: each shown line <= LINE_N (%d)" % longest)
    check(all(any(("more line(s): %s" % whole) in x for x in block) for _, _, whole in WS.CAPS),
          "size: each cut source names its whole command")


def t_four_answers():
    def boom():
        raise RuntimeError("exit 3: disk gone")
    srcs = {"records": lambda: "", "owed": boom, "incidents": lambda: None, "runs": lambda: "r1"}
    block = WS.screen(srcs, unread=lambda: ([], 0), deadline_s=10)
    check("records: none (looked)" in block, "four: an empty source reads none (looked)")
    check("owed: COULD NOT LOOK (RuntimeError: exit 3: disk gone)" in block, "four: a raising source reads COULD NOT LOOK with its cause")
    check("incidents: COULD NOT LOOK (it returned no reading)" in block, "four: a None source reads COULD NOT LOOK")
    check("runs: r1" in block, "four: a source with an answer shows it")


def t_door_words_are_whole():
    words = "Stop the Ignition run.\n" + "word " * 2000
    recs = [{"id": 7, "at": "2026-12-04 6:00 PM PST", "who": "OWNER", "words": words}]
    text = WS.screen({}, unread=lambda: (recs, 0), deadline_s=5)
    check(words in text, "door: his words are shown byte for byte, never cut")
    check(WS.screen({}, unread=lambda: ([], 0), deadline_s=5).startswith("== HIS WORDS THROUGH THE DOOR: none unread (looked)"),
          "door: none unread says so")

    def bad():
        raise OSError("door locked")
    check("COULD NOT LOOK (OSError: door locked)" in WS.screen({}, unread=bad, deadline_s=5), "door: unreadable says COULD NOT LOOK")


def t_compact_wake_carries_the_newest_records():
    """The fresh window reads `seat_restart.py wake` (its prompt orders it): the compact wake carries the records."""
    import contextlib
    import io
    from types import SimpleNamespace
    from unittest.mock import patch
    d = tempfile.mkdtemp(prefix="wake-records-")
    os.environ.update(RM_DISPATCHER_STATE=os.path.join(d, "state"), RM_SEAT_LOG_DIR=os.path.join(d, "seat_log"),
                      RM_CONDUCTOR_RECORDS=os.path.join(d, "records.jsonl"))
    import seat_restart as SR
    cfg = {"kind": "conductor", "grace_s": 120, "goodbye_quiet_s": 600}
    for i in range(7):
        CR.add("decision %d" % i, "reason %d" % i, "not read %d" % i, "next %d" % i, clock=lambda i=i: 1796400000.0 + i)
    CR.add("a long one " + "z" * 590, "r", clock=lambda: 1796400100.0)
    word = "The owner ordered a stop."
    ww = SimpleNamespace(repeat=None, first=lambda: [], sections=lambda: [word],
                         word_blocks=lambda **k: [word], stamp=lambda: None)

    def wake(full=False):
        with patch.multiple(SR, _schedule=lambda: {}, config=lambda _: {"BENCH": cfg},
                            hard_stop_reason=lambda: None, _wake_words=lambda *args: ww, _wake_door=lambda *a: None,
                            _wake_said_lines=lambda full=True: [],
                            _read_json=lambda path: {}, _wake_direct=lambda seat: [], _compact_owed=lambda seat: ["OWED 1"],
                            _wake_log_tail=lambda *a: None, _wake_helpers=lambda *a: None,
                            _wake_clone_rows=lambda *a: [], _wake_receipts=lambda *a: None,
                            _wake_last_reply=lambda *a: None,
                            _wake_owed=lambda *a: None,
                            _wake_conductor=lambda *a, **k: None,
                            _wake_conductor_log_lines=lambda *a: ("", [], None),
                            _advance_wake_log_cursor=lambda *a: None, _stamp_words=lambda *a: None,
                            _live_jobs=lambda: ["UNIT_ONE"]), \
                patch.object(SR.doorbell, "claude_ancestor", return_value=None), \
                patch.dict(sys.modules, {"handoff": SimpleNamespace(wake=lambda **k: 0),
                                         "helper_checkpoint": SimpleNamespace(wake_lines=lambda *a: [])}), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            SR.cmd_wake(SimpleNamespace(seat="BENCH", lines=40, gen=None, again=False, full=full))
        return out.getvalue()

    def records_block(text):
        _, sep, tail = text.partition("== YOUR RECORDS")
        if not sep:
            return ""
        end = "The whole state screen: python3 src/RimMandrake/rimflow/wake_screen.py"
        body, found, _ = tail.partition(end)
        return sep + body + found

    printed = wake()
    record_block = printed.partition("== YOUR RECORDS")[2].partition("The whole state screen:")[0]
    rows = [row for row in record_block.splitlines()[1:] if row and not row.startswith("(")]
    decisions = [row.partition(": ")[2].partition(" | ")[0].split(" z", 1)[0] for row in rows]
    check(decisions == ["a long one", "decision 6", "decision 5", "decision 4", "decision 3"],
          "wake: the compact wake shows all five newest records in order (%s)" % decisions)
    check("next 6" in printed, "wake: the compact wake shows the next act")
    check(any(len(x) <= SR.WAKE_RECORD_N and "[cut: conductor_record.py list --full]" in x for x in printed.splitlines()),
          "wake: a long record is cut and names the command that prints it whole")
    check(0 <= printed.find(word) < printed.find("== YOUR RECORDS") < printed.find("OWED 1"),
          "wake: records come after his words and before the owed counts")
    check("wake_screen.py" in printed and len(printed.encode("utf-8")) <= SR.WAKE_BYTES,
          "wake: it names the whole wake screen and keeps its byte budget")
    full_printed = wake(full=True)
    check(bool(records_block(printed)) and records_block(full_printed) == records_block(printed),
          "wake: the full wake prints the same records block")
    os.unlink(os.environ["RM_CONDUCTOR_RECORDS"])
    check("== YOUR RECORDS: none (looked)" in wake(), "wake: no records says none (looked)")
    check("== YOUR RECORDS: none (looked)" in wake(full=True), "wake: full wake with no records says none (looked)")


def _ev(**kw):
    return json.dumps(kw) + "\n"


def t_ledger_decisions_are_records():
    """Part 5 of RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET. On 2026-12-05 the window
    wrote no record: the command lives in the restart card, which a window reads only at a restart. The window's own
    decisions already reach the ledger (about 130 events that day, each with its reason), so each is a record with no
    hand step: an event of the Conductor window (no role_unit) that carries a reason or his words."""
    d = tempfile.mkdtemp(prefix="wake-ledger-")
    led = os.path.join(d, "events")
    os.makedirs(led)
    with open(os.path.join(led, "BENCH.jsonl"), "w") as f:
        f.write(_ev(seat="CONDUCTOR", event="note", id="A_B_C", ts="2026-12-05T10:00:00Z", text="stopped the art run",
                    why="delegated: waste: it redrew a kept picture"))
        f.write(_ev(seat="CONDUCTOR", event="note", id="H_I_J", ts="2026-12-05T10:05:00Z", text="helper progress",
                    why="detached run", role_unit="rm-detached-x"))
        f.write(_ev(seat="CONDUCTOR", event="lease", id="A_B_C", ts="2026-12-05T10:06:00Z", action="take", why="taken"))
        f.write(_ev(seat="CONDUCTOR", event="note", id="K_L_M", ts="2026-12-05T10:07:00Z", text="clone returned",
                    why="detached run clone returned"))
        f.write("not json\n")
    with open(os.path.join(led, "OWNER.jsonl"), "w") as f:
        f.write(_ev(seat="OWNER", event="file", id="D_E_F", ts="2026-12-05T10:10:00Z", ranBy="BENCH",
                    title="Fix the red log line", ownerSaid="Fix it today"))
        f.write(_ev(seat="OWNER", event="file", id="M_N_O", ts="2026-12-05T10:11:00Z", ranBy="OPERATIONS",
                    title="Other seat filing", ownerSaid="Not Conductor"))
        f.write(_ev(seat="OWNER", event="close", id="G_H_I", ts="2026-12-05T10:12:00Z", reason="done",
                    ownerSaid="ok", role_unit="rm-detached-y", ranBy="BENCH"))
    p = tmp_records()
    CR.add("hand record", "a talk with him", clock=lambda: 1796465700.0, path=p)     # 2026-12-05T10:15:00Z
    rows, _ = CR.newest_rows(5, path=p, ledger=led)
    check(len(rows) == 3 and not any("M_N_O" in r for r in rows),
          "ledger: two window decisions and one hand record; no helper, lease, other-seat OWNER, program note or bad line (%s)" % rows)
    check(rows and rows[0].startswith("2026-12-05") and "hand record" in rows[0],
          "ledger: newest first, the hand record of 10:15 leads (%s)" % rows[:1])
    check(len(rows) > 2 and "file D_E_F" in rows[1] and "Fix it today" in rows[1] and "[ledger]" in rows[1],
          "ledger: his words travel with the decision (%s)" % rows[1:2])
    check(len(rows) > 2 and "note A_B_C" in rows[2] and "because delegated: waste" in rows[2],
          "ledger: the reason is the record's reason (%s)" % rows[2:3])
    rows, notes = CR.newest_rows(5, path=p, ledger=os.path.join(d, "missing"))
    check(len(rows) == 1 and any("COULD NOT LOOK" in x for x in notes),
          "ledger: a ledger that cannot be read says COULD NOT LOOK beside the hand records (%s %s)" % (rows, notes))
    with patch.dict(os.environ, {"RM_CONDUCTOR_LEDGER_DIR": led}):
        rows, notes = CR.newest_rows(5, path=p)
    check(len(rows) == 1 and not notes,
          "ledger: a call with its own records file reads no ledger unless asked (%s %s)" % (rows, notes))


def t_solo_reads_the_runs_needs():
    """The solo source (RIMMANDRAKE_RETUNE_CONDUCTOR_AND_MACHINERY_FOR_SOLO_RUNS): running, DONE, walk requests,
    questions, STOP, from the run folders alone; an absent folder is COULD NOT LOOK, never none."""
    import time as _t
    root = tempfile.mkdtemp(prefix="wake-solo-")
    now = _t.time()

    def run(name, files=(), age=0):
        d = os.path.join(root, "runs", name)
        os.makedirs(os.path.join(d, "outbox"), exist_ok=True)
        for f in ("LABEL",) + tuple(files):
            p = os.path.join(d, f)
            with open(p, "w") as fh:
                fh.write("x")
            os.utime(p, (now - age, now - age))
        os.utime(os.path.join(d, "outbox"), (now - age, now - age))
    run("Live-20261220T001505Z", ("PROGRESS.md",), age=60)
    run("Idle-1", ("PROGRESS.md",), age=7200)
    run("Done-1", ("DONE", "outbox/walk_request.md"), age=600)
    run("OldDone-1", ("DONE",), age=3 * 86400)
    run("Stopped-1", ("STOP", "outbox/questions.md"), age=300)
    def waits(name, at, age=0, files=()):
        run(name, ("PROGRESS.md",) + files, age=age)
        os.makedirs(os.path.join(root, "runs", name, "metrics"))
        with open(os.path.join(root, "runs", name, "metrics", "waiting.json"), "w") as fh:
            json.dump({"at": at, "line": "58 min, on its own work: sleep 1500"}, fh)
        os.utime(os.path.join(root, "runs", name, "metrics"), (now - age, now - age))
    waits("Sleeper-20261225T073953Z", now - 600, age=7200)              # it writes nothing while it waits
    waits("Woken-1", now - 7200, age=7200)
    waits("Ended-1", now - 600, age=600, files=("DONE",))
    os.makedirs(os.path.join(root, "runs", "HANSOLO_NOW.md"))           # not a run: no LABEL
    def tick(text=None, **rec):
        os.makedirs(os.path.join(root, "state"), exist_ok=True)
        with open(os.path.join(root, "state", "next_step.json"), "w") as fh:
            fh.write(json.dumps(dict({"at": now - 60, "stale_s": 1800, "stale_line": "next step: NO TICK since 5:00 AM"}, **rec)) if text is None else text)
        return WS._solo(root, now).splitlines()[0]
    check(WS._solo(root, now).splitlines()[0].startswith("next step: NO TICK on this machine"),
          "solo: no tick of the next-step program ever is said, never silence")
    check(tick(line="next step (6:52 AM PST): FAILED Pyrelands: x") == "next step (6:52 AM PST): FAILED Pyrelands: x",
          "solo: the line of the last tick stands first, as the program wrote it")
    check("NO TICK since" in tick(line="next step: nothing due", at=now - 7200), "solo: an old tick is never read as nothing due")
    check("COULD NOT LOOK" in tick(text="{half"), "solo: a tick file that does not read is COULD NOT LOOK")
    check("COULD NOT LOOK" in tick(text="{}"), "solo: a tick record without its line is COULD NOT LOOK")
    tick(line="next step: nothing due in 3 mods")
    WS.JOB_WATCH = os.path.join(root, "reading.json")
    def watch(text):
        with open(WS.JOB_WATCH, "w") as fh:
            fh.write(text)
        return [x for x in WS._solo(root, now).splitlines() if x.startswith("quiet waits")]
    quiet = {"Sleeper-20261225T073953Z": "0.4 game days in its longest stretch, last sign of work 2 min ago"}
    check(watch(json.dumps({"at": now - 60, "quiet": quiet})) == ["quiet waits on a held game 1: Sleeper (%s)" % list(quiet.values())[0]],
          "solo: a wait that the job watcher told nobody is shown with its game days")
    check(watch(json.dumps({"at": now - 7200, "quiet": quiet})) == [], "solo: an old look of the job watcher shows no wait")
    check(watch(json.dumps({"at": now - 60, "off": "x"})) == [], "solo: a job watcher that is off shows no wait")
    check("COULD NOT LOOK" in "".join(watch("{half")), "solo: a damaged look of the job watcher is COULD NOT LOOK")
    os.remove(WS.JOB_WATCH)
    out = WS._solo(root, now)
    lines = out.splitlines()[1:]
    check(lines[0] == "running 1: Live", "solo: a run that wrote just now is running, named without its stamp (%r)"
          % lines[:1])
    check(lines[1] == "WAITED MOST OF THE LAST HOUR 1: Sleeper (58 min, on its own work: sleep 1500)",
          "solo: a run that waits is named with what it waits for; an old mark and a DONE run are not (%r)" % lines[:2])
    check("DONE in the last day (next: review, fix pass or walk) 2: Done-1, Ended-1" in lines and "OldDone-1" not in out,
          "solo: DONE of the last day only (%r)" % out)
    check("walk requests waiting (WALKS_READY.md) 1: Done-1" in lines, "solo: the walk request is named")
    check("questions for him (outbox) 1: Stopped-1" in lines and "STOP set in the last day 1: Stopped-1" in lines,
          "solo: his questions and the STOP are named")
    check("Idle-1" not in out and "HANSOLO_NOW" not in out, "solo: an idle run and a folder with no LABEL are not news")
    check(len(lines) + 1 <= {n: k for n, k, _ in WS.CAPS}["solo"], "solo: fits its share of the screen")
    try:
        WS._solo(os.path.join(root, "nowhere"), now)
        check(False, "solo: no runs folder raises (COULD NOT LOOK), never reads none")
    except RuntimeError:
        check(True, "solo: no runs folder raises (COULD NOT LOOK), never reads none")
    check("solo" in WS.readers(), "solo: the wake screen reads it")


def t_solo_unreadable_entry_never_hides_the_other_runs():
    """On 2026-12-23 one link with no target (`scratch`) in one run folder made the wake print only COULD NOT LOOK and
    hid every HanSolo run."""
    import time as _t
    root = tempfile.mkdtemp(prefix="wake-solo-dead-")
    runs = os.path.join(root, "runs")
    now = _t.time()

    def run(name, files):
        d = os.path.join(runs, name)
        os.makedirs(os.path.join(d, "outbox"))
        for f in ("LABEL",) + files:
            with open(os.path.join(d, f), "w") as fh:
                fh.write("x")
        return d

    def dead_link(path, age=0):
        os.symlink(os.path.join(root, "not-on-this-machine"), path)
        os.utime(path, (now - age, now - age), follow_symlinks=False)

    def solo():
        try:
            return WS.screen({"solo": lambda: WS._solo(root, now)}, unread=lambda: ([], 0), deadline_s=10)
        except Exception as e:  # noqa: BLE001
            return "raised %r" % e
    dead_link(os.path.join(run("Linked-1", ("PROGRESS.md",)), "scratch"))
    run("Done-1", ("DONE", "outbox/walk_request.md"))
    run("Stopped-1", ("STOP", "outbox/questions.md"))
    out = solo()
    check("running 1: Linked-1" in out and "COULD NOT LOOK" not in out,
          "solo dead link: a run that holds a link with no target is read like any run (%r)" % out)
    old = run("Old-1", ())
    dead_link(os.path.join(old, "scratch"), age=7200)
    for p in ("LABEL", "outbox", "."):
        os.utime(os.path.join(old, p), (now - 7200, now - 7200))
    check("Old-1" not in solo(), "solo dead link: the time read is the link's own, so an old link does not read running")

    target = os.path.join(root, "recent-target")
    with open(target, "w") as f:
        f.write("x")
    os.utime(target, (now - 60, now - 60))
    recent_target_link = os.path.join(old, "recent-target-link")
    os.symlink(target, recent_target_link)
    os.utime(recent_target_link, (now - 7200, now - 7200), follow_symlinks=False)
    os.utime(old, (now - 7200, now - 7200))
    out = solo()
    check("running 1: Linked-1" in out and "Old-1" not in out,
          "solo link: an old link to a recent target does not make its run look active (%r)" % out)

    dead_link(os.path.join(run("BadOut-1", ()), "outbox", "questions.md"))   # its size cannot be read
    dead_link(os.path.join(runs, "Gone-1"))                                  # the run folder itself
    locked = run("Locked-1", ())
    os.chmod(locked, 0)
    try:
        out = solo()
        rows = [row.split("solo: ", 1)[1] for row in out.splitlines() if "] solo: " in row]
        named = ["BadOut-1", "Gone-1"] + (["Locked-1"] if os.geteuid() else [])
        for name in named:
            check(any(row.startswith("run %s: COULD NOT LOOK (" % name) for row in rows),
                  "solo unreadable: %s has its own run COULD NOT LOOK line (%r)" % (name, out))
    finally:
        os.chmod(locked, 0o755)
    healthy = ("running ", "Done-1", "walk requests waiting", "questions for him (outbox) 1: Stopped-1",
               "STOP set in the last day 1: Stopped-1")
    other_i = [i for i, row in enumerate(rows) if "COULD NOT LOOK" not in row]
    bad_i = [i for i, row in enumerate(rows) if "COULD NOT LOOK" in row]
    check(all(any("COULD NOT LOOK" not in row and k in row for row in rows) for k in healthy)
          and "more line(s)" not in out,
          "solo unreadable: every other run is still printed, inside the screen's share (%r)" % out)
    check(bool(other_i) and bool(bad_i) and max(other_i) < min(bad_i),
          "solo unreadable: every COULD NOT LOOK line comes after the other solo lines (%r)" % rows)


def main():
    for fn in (t_solo_unreadable_entry_never_hides_the_other_runs,
               t_solo_reads_the_runs_needs,t_compact_wake_carries_the_newest_records,
               t_record_takes_the_clock_time,
               t_record_refuses_without_decision_or_reason,
               t_long_field_is_kept_whole_and_cut_where_shown,
               t_newest_first_counts_older_and_torn,
               t_screen_size_holds_however_much_a_source_says,
               t_four_answers,
               t_door_words_are_whole,
               t_ledger_decisions_are_records):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
