#!/usr/bin/env python3
"""selftest_run_end_class.py: each ended run gets a class (quiet, or read with its reasons) beside today's delivery.

Page: design/specs/2026-12-04-run-end-class/boundary.md (each promise has a test of its name). Item:
RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN. The cases are real run ends of 2026-12-03 and 12-04
(their record words copied here).

    python3 src/RimMandrake/rimflow/selftest_run_end_class.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_end_class as R  # noqa: E402

FAILS = []


def check(ok, what, got=None):
    print("  %s %s%s" % ("PASS" if ok else "FAIL", what, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(what)


def rep(text):
    return {"status": "value", "text": text, "why": ""}


MESSENGER = ("**Landings:**\n- `41d618fa7`: the open verb.\n\n**The live Messenger window must restart to learn the verb.** "
             "It reads its role only at start ... otherwise nothing restarts it. I did not kill it.")
LANTERN = ("When you bring him the Dec 3 sheet, point him at the Megapleura row.\n\n**Not tested:** no live spawn was run.")
CLEAN = "Closed RIMMANDRAKE_X with 41d618fa7; the selftest passes; the fresh reader found nothing."


def finish(unit, st, state, closer, text, **kw):
    got = {"state": state, "rest": {"unit": closer}} if state else None
    return R.facts_of_finish({"unit": unit, "item": "ITEM_" + unit[-4:]}, st, got, kw.get("owed", ""),
                             kw.get("refused", []), kw.get("left", ""), kw.get("restart"), rep(text) if text is not None
                             else {"status": "could_not_look", "text": "", "why": "no result file"},
                             kw.get("left_open", False))


def t_an_end_that_went_well_is_quiet():
    u = "rm-detached-bench-x-1"
    k, why = R.classify(finish(u, "success (exited 0)", "done", u, CLEAN))
    check(k == R.QUIET and "closed its own item" in why[0], "success, its own close, a clean message: quiet", (k, why))
    k, why = R.classify(finish(u, "success (exited 0)", "doing", None, "LEFT OPEN: step 4 remains", left_open=True))
    check(k == R.QUIET and "left_open_continue" in why[0], "success with a LEFT OPEN note: quiet, a program goes on",
          (k, why))
    k, why = R.classify({"kind": "clone_return", "unit": u, "steps": ["sync exit 0"]})
    check(k == R.QUIET, "a clean clone return is quiet", (k, why))


def t_an_end_that_needs_reading_names_why():
    # the real killed end of 2026-12-05T02:33:14Z
    u = "rm-detached-bench-rimmandrake-fix-restart-hold-counts-mcp-1796436606"
    k, why = R.classify(finish(u, "killed: exit-code (exited 143)", "doing", None, None))
    check(k == R.READ and any("did not end well: killed" in w for w in why) and any("could not be read" in w for w in why),
          "the real killed run reads, naming the kill and the unread message", (k, why))
    # the real Messenger end of 2026-12-03: hushed by today's rule, but its change was not live
    u = "rm-detached-bench-rimmandrake-add-messenger-open-verb-he-o-1796390314"
    k, why = R.classify(finish(u, "success (exited 0)", "done", u, MESSENGER))
    check(k == R.READ and any("not live yet" in w for w in why), "the real Messenger end reads: not live yet", (k, why))
    # the real art end of 2026-12-04: something for him
    u = "rm-detached-bench-lanterndeeps-sheet-art-redo-1-1796395880"
    k, why = R.classify(finish(u, "success (exited 0)", "done", u, LANTERN))
    check(k == R.READ and any("for the owner" in w for w in why), "the real art end reads: something for him", (k, why))
    k, why = R.classify(finish(u, "success (exited 0)", "done", u, "The sheet is ready for the owner’s review."))
    check(k == R.READ and any("for the owner" in w for w in why),
          "an owner review with a typographic apostrophe reads", (k, why))
    u = "rm-detached-bench-x-2"
    k, why = R.classify(finish(u, "success (exited 0)", "doing", None,
                               "LEFT OPEN: step 4 remains. OWED: an owner decision.", left_open=True))
    check(k == R.READ and any(w.startswith("OWED:") for w in why),
          "a successful LEFT OPEN run with OWED work reads and names OWED", (k, why))
    cases = [
        (dict(owed="its item is open and it said nothing"), "OWED"),
        (dict(refused=["a filing refusal of RIMMANDRAKE_Y"]), "filing refusal"),
        (dict(left="remainder RIMMANDRAKE_Z filed"), "remainder"),
        (dict(restart="the machine rebooted at 3:00"), "machine restart"),
    ]
    for kw, word in cases:
        k, why = R.classify(finish(u, "success (exited 0)", "done", u, CLEAN, **kw))
        check(k == R.READ and any(word in w for w in why), "%s makes it read" % word, (k, why))
    k, why = R.classify(finish(u, "success (exited 0)", None, None, CLEAN))
    check(k == R.READ and any("could not be read" in w for w in why), "an unread item state reads", (k, why))
    k, why = R.classify(finish(u, "success (exited 0)", "done", "rm-other", CLEAN))
    check(k == R.READ and any("closed by rm-other" in w for w in why), "an item closed by another unit reads", (k, why))
    k, why = R.classify(finish(u, "success (exited 0)", "doing", None, CLEAN))
    check(k == R.READ and any("no LEFT OPEN" in w for w in why), "an open item with no LEFT OPEN note reads", (k, why))
    k, why = R.classify(finish(u, "success (exited 0)", "done", u, "  "))
    check(k == R.READ and any("empty" in w for w in why), "an empty last message reads", (k, why))
    k, why = R.classify({"kind": "clone_return", "unit": u, "bundle": "/b/x", "steps": ["sync FAILED: no remote"]})
    check(k == R.READ and len(why) == 2, "a bundle and a failed step each name a reason", (k, why))
    k, why = R.classify({"kind": "clone_return", "unit": u, "kept": "/clones/kept", "steps": ["sync exit 0"]})
    check(k == R.READ and any("clone was KEPT" in w and "/clones/kept" in w for w in why),
          "a kept clone alone reads and names the clone", (k, why))
    k, why = R.classify({"kind": "slender", "unit": "rm-codex-job-1", "status": "done"})
    check(k == R.READ and "clean-up" in why[-1], "a Codex or Gemini job end reads: its clean-up is the Conductor's",
          (k, why))


def t_a_relayed_end_keeps_the_host_class():
    k, why = R.classify({"kind": "relayed", "given": {"class": "quiet", "reasons": ["it ended success and closed its own "
                                                                                   "item"]}})
    check(k == R.QUIET and why, "the host's class is kept", (k, why))
    k, why = R.classify({"kind": "relayed", "status": "success (exited 0)", "report": rep(CLEAN), "item_state": None})
    check(k == R.READ, "a relayed record with no class reads (its item state is not read here)", (k, why))


def t_classing_changes_no_delivery():
    t = tempfile.mkdtemp(prefix="rec_")
    try:
        p = os.path.join(t, "c.jsonl")
        row = R.note_end(finish("u1", "success (exited 0)", "done", "u1", CLEAN), False, now=1796400000, file=p)
        check(row and row["class"] == R.QUIET and not row["delivered"], "a row is written", row)
        blocker = os.path.join(t, "a_file")
        open(blocker, "w").write("x")
        check(R.note_end(finish("u0", "success (exited 0)", "done", "u0", CLEAN), True,
                         file=os.path.join(blocker, "c.jsonl")) is None,
              "a row that cannot be written returns None and raises nothing")
        import detached_helper as DH
        os.environ["RM_RUN_END_CLASS_FILE"] = os.path.join(blocker, "c.jsonl")
        try:
            rec = {"unit": "u2", "item": "I", "out": os.path.join(t, "absent.out.json"), "at": 0}
            DH._class_end(rec, "success (exited 0)", {"state": "done"}, "", [], "", None, True)
            check("end_class" not in rec, "a hook whose file cannot be written leaves the record as it was", rec)
        finally:
            os.environ.pop("RM_RUN_END_CLASS_FILE", None)
        os.environ["RM_RUN_END_CLASS_FILE"] = p
        try:
            rec = {"unit": "u3", "item": "I", "out": os.path.join(t, "absent.out.json"), "at": 0}
            DH._class_end(rec, "killed: exit-code (exited 143)", None, "", [], "", None, True)
            check(rec.get("end_class", {}).get("class") == R.READ, "the finish hook keeps the class on the record", rec)
            import run_host
            run_host._class_relayed({"unit": "u4", "item": "J", "result": "success (exited 0)",
                                     "end_class": {"class": "quiet", "reasons": ["closed its own item"]}}, 1796400000)
        finally:
            os.environ.pop("RM_RUN_END_CLASS_FILE", None)
        rows = [json.loads(x) for x in open(p)]
        check([r["unit"] for r in rows] == ["u1", "u3", "u4"] and rows[2]["class"] == R.QUIET and rows[2]["delivered"],
              "the finish and the relay hooks each append one row", rows)
        src = open(os.path.join(HERE, "detached_helper.py")).read()
        check("_class_end(rec, st, got, owed, refused, left, restart, not hush)" in src,
              "the finish calls the hook with today's delivery (not hush)")
    finally:
        shutil.rmtree(t, ignore_errors=True)


def t_a_classifier_exception_keeps_finish_delivery():
    from unittest.mock import patch
    import detached_helper as DH

    with tempfile.TemporaryDirectory() as root:
        record = {"unit": "rm-detached-bench-class-fault", "item": "CLASS_FAULT_FIXTURE", "seat": "BENCH",
                  "clone": os.path.join(root, "absent-clone"), "out": os.path.join(root, "out.json"),
                  "err": os.path.join(root, "err"), "model": "opus", "at": 100, "status": "running"}
        env = {"SERVICE_RESULT": "timeout", "EXIT_CODE": "killed", "EXIT_STATUS": "TERM"}

        def finish_with(note_end):
            saved = {}
            wakes = []
            with patch.multiple(DH, read_record=lambda unit: dict(record), write_record=saved.update,
                                stop_scope=lambda *args: "scope stopped", restart_kill=lambda *args: ("", ""),
                                write_end_record=lambda *args, **kwargs: (None, "handoff stood in")), \
                    patch.object(R, "note_end", side_effect=note_end) as classify:
                log = os.path.join(root, "conductor.log")
                rc, detail = DH.finish(record["unit"], now=200, env=env, log_path=log,
                                       waker=lambda *args: wakes.append(args) or "test wake")
                classify.assert_called_once()
                assert rc == 0 and saved["status"] == "finished" and len(wakes) == 1, (detail, saved, wakes)
                with open(log, encoding="utf-8") as f:
                    return saved, wakes, f.read()

        control = finish_with(lambda *args: None)
        os.remove(os.path.join(root, "conductor.log"))

        def broken(*args):
            raise RuntimeError("planted classification error")

        assert finish_with(broken) == control


def t_the_report_names_the_two_cells():
    t = tempfile.mkdtemp(prefix="rec_rep_")
    try:
        p = os.path.join(t, "c.jsonl")
        code, lines = R.report(p)
        check(code == 3 and "UNMEASURED" in lines[0], "no file reads UNMEASURED, exit 3", (code, lines))
        R.note_end(finish("hidden", "success (exited 0)", "done", "hidden", MESSENGER), False, now=1796400000, file=p)
        R.note_end(finish("extra", "success (exited 0)", "done", "extra", CLEAN), True, now=1796400060, file=p)
        R.note_end(finish("plain", "killed: x", "doing", None, None), True, now=1796400120, file=p)
        with open(p, "a") as f:
            f.write("not json\n")
        code, lines = R.report(p)
        text = "\n".join(lines)
        check(code == 0 and "3 run ends" in lines[0] and "1 unreadable" in lines[0], "rows and the bad line are counted",
              lines[0])
        check("NOT delivered (today's rule hid an end that needs reading): 1" in text and "hidden" in text,
              "the hidden end that needs reading is listed", text)
        check("quiet and delivered (the window read an end that it need not): 1" in text and " extra " in text,
              "the delivered quiet end is listed", text)
        code, lines = R.report(p, R._bound("2026-12-01"), R._bound("2026-12-01", end=True))
        check(lines[0].startswith("0 run ends"), "a range with no row reads 0", lines[0])
        # budget: danger=a hung child stops the selftest; longest=under 1 s
        r = subprocess.run([sys.executable, os.path.join(HERE, "run_end_class.py"), "report", "--file", p],
                           capture_output=True, text=True, timeout=120)
        check(r.returncode == 0 and "3 run ends" in r.stdout, "the command prints the report", (r.returncode, r.stdout))
    finally:
        shutil.rmtree(t, ignore_errors=True)


def t_a_done_mod_build_end_is_quiet():
    k, why = R.classify({"kind": "slender", "unit": "rm-gemini-job-b1", "item": "ITEM_B1", "status": "done",
                         "item_state": "open", "build_mod": "UtilityCreatures", "copy_error": False})
    check(k == R.QUIET and "UtilityCreatures" in why[0],
          "a done Gemini build_mod job with no copy error on an open ticket is quiet", (k, why))
    k, why = R.classify({"kind": "slender", "unit": "rm-codex-job-b2", "item": "ITEM_B2", "status": "done",
                         "item_state": "open", "build_mod": "FlowWorks", "copy_error": False})
    check(k == R.QUIET and "FlowWorks" in why[0],
          "a done Codex build_mod job with no copy error on an open ticket is quiet", (k, why))
    for closed in ("done", "dropped", "superseded"):
        k, why = R.classify({"kind": "slender", "unit": "rm-codex-job-c1", "item": "ITEM_C1", "status": "done",
                             "item_state": closed, "copy_error": False})
        check(k == R.QUIET and closed in why[0],
              "a done slender job with no copy error on a %s ticket is quiet" % closed, (k, why))
    k, why = R.classify({"kind": "slender", "unit": "rm-gemini-job-b3", "item": "ITEM_B3", "status": "done",
                         "item_state": "open", "build_mod": "UtilityCreatures", "copy_error": True})
    check(k == R.READ and any("copied" in w for w in why),
          "a done build_mod job with a copy error reads and names the copy error", (k, why))
    for bad in ("error", "void", "stalled", "killed", "hang guard"):
        k, why = R.classify({"kind": "slender", "unit": "rm-gemini-job-b4", "item": "ITEM_B4", "status": bad,
                             "item_state": "open", "build_mod": "UtilityCreatures", "copy_error": False})
        check(k == R.READ and any("did not end well: %s" % bad in w for w in why),
              "a %s build_mod job reads and names the status" % bad, (k, why))
    k, why = R.classify({"kind": "slender", "unit": "rm-gemini-job-open", "item": "ITEM_O1", "status": "done",
                         "item_state": "open", "copy_error": False})
    check(k == R.READ and any("clean-up" in w for w in why),
          "a done slender job without build_mod on an open ticket still reads", (k, why))


def main():
    for t in (t_an_end_that_went_well_is_quiet, t_an_end_that_needs_reading_names_why,
              t_a_relayed_end_keeps_the_host_class, t_classing_changes_no_delivery, t_a_classifier_exception_keeps_finish_delivery, t_the_report_names_the_two_cells,
              t_a_done_mod_build_end_is_quiet):
        print(t.__name__)
        t()
    print("FAIL: %d check(s) failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
