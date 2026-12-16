#!/usr/bin/env python3
"""Exercise door form with real throwaway remotes and check processes."""
import contextlib
import json
from pathlib import Path
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publish as P  # noqa: E402
import test_budget as TB  # noqa: E402
import selftest_publish as SP  # noqa: E402  (its import points the push lock at a temp root)
import run_selftests as RS  # noqa: E402

FAILS_IF = """import os, sys
if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), %r)):
    print("FAIL planted check")
    sys.exit(1)
"""


def door(a, *checks):
    """Install checks named by (file, trigger file, remedy, classification)."""
    entries = []
    for test, fails_if, fix, form in checks:
        entries.append(dict(test=test, fix=fix, **({"form": form} if isinstance(form, bool) else {"form_diagnostic": form})))
        SP.write(a, test, FAILS_IF % fails_if)
    SP.write(a, P.TREE_CHECKS, json.dumps({"timeout_s": 20, "checks": entries}))
    SP.quiet(P.publish, a, [P.TREE_CHECKS, *(c["test"] for c in entries)], "install checks")


def t_form_advises(a, b):
    door(a, ("could_not_look_lint.py", "bad.txt", "remove bad.txt", True),
         ("selftest_gen_current.py", "stale.flag", "regenerate gen.txt", True))
    before = SP.sh(a, "rev-parse", "HEAD")
    SP.write(a, "bad.txt", "bad\n")
    SP.write(a, "src.txt", "two\n")
    SP.write(a, "stale.flag", "")
    SP.write(a, "peer.txt", "leave these bytes alone\n")

    def regenerate(top, output):
        SP.write(top, "gen.txt", Path(top, "src.txt").read_text().upper())
        os.remove(os.path.join(top, "stale.flag"))
        return ["gen.txt", "stale.flag"]

    # A new form red caused by this commit is handed back with the commit kept on HEAD.
    with patch.dict(P.MECHANICAL, {"selftest_gen_current.py": regenerate}):
        why = SP.refused(P.publish, a, ["bad.txt", "src.txt", "stale.flag"], "mine")
    assert why and "could_not_look_lint.py" in why and "remove bad.txt" in why and "a fault of form" in why, why
    assert SP.sh(a, "rev-parse", "HEAD") != before, "a form-fault refusal must keep the commit on HEAD"
    assert SP.sh(a, "rev-parse", "origin/main") == before, "a new form red must not land"

    # Once bad.txt is already on origin/main (pre-existing form red), an unrelated commit advises FORM and repairs mechanical reds.
    SP.sh(a, "reset", "-q", "--hard", before)
    SP.sh(b, "fetch", "-q", "origin")
    SP.sh(b, "reset", "--keep", "origin/main")
    SP.write(b, "bad.txt", "bad\n")
    P.commit(b, ["bad.txt"], "pre-existing form red on origin")
    SP.sh(b, "push", "-q", "origin", "HEAD:main")
    SP.sh(a, "fetch", "-q", "origin")
    SP.sh(a, "reset", "--keep", "origin/main")
    SP.write(a, "src.txt", "two\n")
    SP.write(a, "stale.flag", "")
    SP.write(a, "peer.txt", "leave these bytes alone\n")
    with patch.dict(P.MECHANICAL, {"selftest_gen_current.py": regenerate}):
        sha, log = SP.quiet(P.publish, a, ["src.txt", "stale.flag"], "mine")
    assert "PUBLISHED %s" % sha in log and "FORM REPAIRED" in log, log
    notes = [line for line in log.splitlines() if line.startswith("FORM:")]
    assert len(notes) == 1 and "remove bad.txt" in notes[0], log
    assert SP.show(a, "gen.txt") == "TWO\n" and SP.show(a, "bad.txt") == "bad\n"
    assert os.path.isfile(os.path.join(a, "peer.txt")), "a repair deleted a peer's file"
    assert "peer.txt" not in SP.sh(a, "ls-tree", "-r", "--name-only", sha).split()


def t_generated_repair_follows_the_pushed_tree(a, b):
    test = "selftest_gen_current.py"
    door(a, (test, "mine.txt", "regenerate gen.txt", True))
    SP.write(a, "gen.txt", "base\n")
    SP.quiet(P.publish, a, ["gen.txt"], "generated base")
    SP.sh(b, "fetch", "-q", "origin")
    SP.sh(b, "reset", "--keep", "origin/main")
    checked = Path(a).parent / "checked.jsonl"
    SP.write(a, test, """import json
from pathlib import Path
root = Path(__file__).parent
if (root / "mine.txt").exists():
    generated = (root / "gen.txt").read_text()
    if generated != (root / "peer.txt").read_text() + "mine\\n":
        print("FAIL stale generated output")
        raise SystemExit(1)
    with Path(%r).open("a") as log:
        log.write(json.dumps(generated) + "\\n")
""" % str(checked))
    SP.write(a, "mine.txt", "mine\n")
    SP.write(b, "peer.txt", "first peer\n")
    SP.write(b, "gen.txt", "first peer\n")
    P.commit(b, ["peer.txt", "gen.txt"], "peer data and output")
    SP.sh(b, "push", "-q", "origin", "HEAD:main")

    def regenerate(top, _):
        SP.write(top, "gen.txt", Path(top, "peer.txt").read_text() + Path(top, "mine.txt").read_text())
        return ["gen.txt"]

    def race(attempt):
        expected = "first peer\nmine\n" if attempt == 0 else "second peer\nmine\n"
        observed = [json.loads(line) for line in checked.read_text().splitlines()] if checked.exists() else []
        assert expected in observed, ("repaired output was not checked before the push", expected, observed)
        if attempt == 0:
            SP.write(b, "peer.txt", "second peer\n")
            SP.write(b, "gen.txt", "second peer\n")
            P.commit(b, ["peer.txt", "gen.txt"], "new peer data and output")
            SP.sh(b, "push", "-q", "origin", "HEAD:main")

    with patch.dict(P.MECHANICAL, {test: regenerate}), patch.object(P, "before_push", side_effect=race):
        sha, log = SP.quiet(P.publish, a, [test, "mine.txt"], "mine")
    assert "PUBLISHED " + sha in log and "FORM REPAIRED" in log, log
    assert SP.show(a, "gen.txt") == "second peer\nmine\n"
    assert not SP.sh(a, "status", "--porcelain"), "repair leaked local index or working tree edits"


def t_new_form_does_not_make_an_old_behaviour_red_new(a, b):
    test = "mixed_probe.py"
    door(a, (test, "bad.txt", "fix the form", "^FAIL form"))
    SP.write(a, test, """from pathlib import Path
if Path("bad.txt").exists():
    print("FAIL form on this change")
print("FAIL bad behaviour on the base")
raise SystemExit(1)
""")
    P.commit(a, [test], "the base already has a behaviour failure")
    SP.sh(a, "push", "-q", "origin", "HEAD:main")
    before = SP.sh(a, "rev-parse", "HEAD")
    SP.write(a, "bad.txt", "form\n")
    buf = __import__("io").StringIO()
    why = None
    with contextlib.redirect_stdout(buf):
        try:
            P.publish(a, ["bad.txt"], "change with form only")
        except P.Refuse as e:
            why = str(e)
    out = buf.getvalue()
    assert why and "FAIL form on this change" in why and "a fault of form" in why and "bad behaviour" not in why, (why, out)
    assert "PRE-EXISTING RED" in out, out
    assert SP.sh(a, "rev-parse", "HEAD") != before, "a new form fault must not turn an old behaviour red into a commit-undoing refusal"
    assert SP.sh(a, "rev-parse", "origin/main") == before

    # When both the form red and the behaviour red are pre-existing on origin, an unrelated commit lands with both notices.
    SP.sh(a, "push", "-q", "origin", "HEAD:main")
    SP.write(a, "other.txt", "ok\n")
    sha, log = SP.quiet(P.publish, a, ["other.txt"], "unrelated change")
    assert "PUBLISHED " + sha in log and "FORM:" in log and "PRE-EXISTING RED" in log, log


def t_behaviour_refuses(a, b):
    door(a, ("could_not_look_lint.py", "bad.txt", "remove bad.txt", True),
         ("selftest_some_behaviour.py", "bad.txt", "fix the behaviour", False))
    before = SP.sh(a, "rev-parse", "HEAD")
    SP.write(a, "bad.txt", "bad\n")
    why = SP.refused(P.publish, a, ["bad.txt"], "mine")
    assert why and "selftest_some_behaviour.py" in why and "fault of form" not in why, why
    assert SP.sh(a, "rev-parse", "HEAD") == before
    assert SP.sh(a, "rev-parse", "origin/main") == before
    assert Path(a, "bad.txt").read_text() == "bad\n"


def t_a_failed_repair_advises(a, b):
    door(a, ("selftest_gen_current.py", "stale.flag", "regenerate gen.txt", True))
    before = SP.sh(a, "rev-parse", "HEAD")
    SP.write(a, "stale.flag", "")
    with patch.dict(P.MECHANICAL, {"selftest_gen_current.py": lambda top, output: []}):
        why = SP.refused(P.publish, a, ["stale.flag"], "mine")
    assert why and "selftest_gen_current.py" in why and "regenerate gen.txt" in why and "a fault of form" in why, why
    assert SP.sh(a, "rev-parse", "HEAD") != before, "an unrepaired new form fault must keep the commit on HEAD"
    assert SP.sh(a, "rev-parse", "origin/main") == before

    # When stale.flag is already on origin/main (pre-existing), a failed repair advises FORM and lets an unrelated change land.
    SP.sh(a, "push", "-q", "origin", "HEAD:main")
    SP.write(a, "other.txt", "ok\n")
    with patch.dict(P.MECHANICAL, {"selftest_gen_current.py": lambda top, output: []}):
        sha, log = SP.quiet(P.publish, a, ["other.txt"], "unrelated")
    assert "PUBLISHED %s" % sha in log and "FORM:" in log, log


def t_nightly_checks_all(a, b):
    retired = "selftest_retired_word_gone.py"
    behaviour = "selftest_some_behaviour.py"
    pipeline = "selftest_pipeline_only.py"
    door(a, (retired, "bad.txt", "rename it", True),
         (behaviour, "bad.txt", "fix the behaviour", False))
    SP.write(a, "bad.txt", "bad\n")
    marker = Path(a, "calls")
    Path(a, retired).write_text(Path(a, retired).read_text().replace(
        "if os.path.exists", "open(%r, 'a').write('retired ran\\n')\nif os.path.exists" % str(marker)))
    SP.write(a, pipeline, FAILS_IF % "bad.txt")
    sha = P.commit(a, ["bad.txt", retired, pipeline], "plant three failures")
    SP.sh(a, "push", "-q", "origin", "HEAD:main")
    def mod_summary(_args):
        assert not alarm.called, "the alarm write must wait until the main tests finish"
        assert marker.read_text().splitlines() == ["retired ran"]
        print("RESULT: GREEN (fixture mod summary)")
        return 0

    with patch.object(RS, "REPO_ROOT", Path(a)), \
            patch.object(RS, "suite_lock", side_effect=contextlib.nullcontext), \
            patch.object(RS, "_suite", side_effect=mod_summary), \
            patch.dict(os.environ, {"RM_SELFTEST_NESTED": "", "RM_SELFTEST_SKIP_DISK_GUARD": "1"}), \
            patch.object(P, "pipeline_cfg", return_value={"tests": [{"test": retired}, {"test": pipeline}]}), \
            patch.object(P, "nightly_red_alarm") as alarm, \
            patch.object(TB, "workers_now", return_value=(6, "fixture: no live load read")):
        code, log = SP.quiet(RS.main, ["--nightly"])
    assert code == 1 and alarm.call_count == 1, (code, log, alarm.call_args_list)
    tested_sha, reds = alarm.call_args.args[1:3]
    assert tested_sha == sha and sorted(reds) == sorted([retired, behaviour, pipeline]), (tested_sha, reds)
    assert log.splitlines()[-1].startswith("RESULT: RED (nightly publish door red"), log


def t_retry_preserves_writers(a, b):
    SP.write(a, "shared.txt", "base\n")
    SP.quiet(P.publish, a, ["shared.txt"], "parent")
    SP.sh(b, "fetch", "-q", "origin")
    SP.sh(b, "reset", "--keep", "origin/main")
    SP.write(a, "shared.txt", "mine\n")
    SP.write(b, "shared.txt", "peer\n")
    P.commit(b, ["shared.txt"], "peer conflicted")
    SP.sh(b, "push", "-q", "origin", "HEAD:main")
    attempts = []

    def peer_resolves(top, up, head, **kwargs):
        attempts.append(up)
        if len(attempts) == 1:
            SP.write(b, "shared.txt", "base\n")
            SP.write(b, "peer.txt", "peer\n")
            P.commit(b, ["shared.txt", "peer.txt"], "move peer contribution")
            SP.sh(b, "push", "-q", "origin", "HEAD:main")
        return replay(top, up, head, **kwargs)

    replay = P.replay
    with patch.object(P, "replay", side_effect=peer_resolves):
        sha, log = SP.quiet(P.publish, a, ["shared.txt"], "mine")
    assert len(set(attempts)) == 2, attempts
    assert "PUBLISHED %s" % sha in log
    assert SP.show(a, "shared.txt") == "mine\n" and SP.show(a, "peer.txt") == "peer\n"


def t_persistent_conflict_preserves_both_writers(a, b):
    path = "g.txt"  # Both writers replace the same line from SP.world().
    upstream = SP.peer_push(b, path, "peer\n")
    SP.write(a, path, "mine\n")

    why = SP.refused(P.publish, a, [path], "my conflicting change")

    assert why and path in why, "refusal did not name %s: %s" % (path, why)
    assert SP.show(a, path, "HEAD") == "mine\n", "publisher's commit lost its edit"
    assert SP.show(a, path) == "peer\n", "remote lost the peer's edit"
    assert SP.sh(a, "rev-parse", "origin/main") == upstream, "refusal moved the remote tip"


def t_a_mixed_check_keeps_its_behaviour_result(a, b):
    path = "infrastructure/state/judge_calibration/fixture.json"
    row = {"brief": ["file.py"], "free_check": ["probe.py"], "status": "UNTESTED",
           "hash": "stale", "last_run": {"cases": "old"}}
    SP.write(a, path, json.dumps(row))
    note = "FAIL fixture's file carries no generated field"
    wrong = "FAIL fixture reads CALIBRATED from its free check now"
    config = {"form_diagnostic": "^FAIL .+ file carries no generated field"}
    assert P.form_diagnostics(config, note) == (note, False)
    assert P.form_diagnostics(config, note + "\n" + wrong) == (note, True)
    assert P.form_diagnostics(config, note + "\nFAILS: 1") == (note, False)
    assert P.form_diagnostics(config, note + "\nTraceback (most recent call last):\nValueError: bad") == (note, True)
    assert P._repair_calibration(a, note) == [path]
    assert json.loads(Path(a, path).read_text()) == {"brief": ["file.py"], "free_check": ["probe.py"]}


def t_the_ledger_view_repair_reads_only_stale_or_missing_views(a, b):
    out = ("FAIL  VIEW_STALE src/x/ledger/views/state.md:0 built from shards a (reducer 1), the ledger is now b "
           "(reducer 2): modledger.py views --mod Graffiti\n"
           "FAIL  VIEW_MISSING src/y/ledger/views/history.md:0 regenerate: modledger.py views --mod FlowWorks\n"
           "FAIL  VIEW_EDITED src/z/ledger/views/state.md:0 the view was edited by hand; a view is printed from the "
           "ledger, never written. Append the fact as an event, then: modledger.py views --mod Pyrelands\n")
    assert P.stale_view_mods(out) == ["FlowWorks", "Graffiti"], P.stale_view_mods(out)
    assert P.stale_view_mods("FAIL  STALE_TOKEN x:1 why\n") == []


def t_the_nightly_alarm_files_with_a_verb_its_seat_may_use(a, b):
    """The alarm is written as RUNNER, so its verb must be one the ledger lets RUNNER write (2026-12-02 3:46 AM PST:
    `file` was refused, rc 2, and the red door reached nobody). Its parent is the ops alarm parent of the rules file."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow"))
    import model as LM
    SP.write(a, "src/RimMandrake/Utils/ops_watch_rules.json", json.dumps({"alarm": {"parent": "FIXTURE_ALARM_PARENT"}}))
    calls = []

    class Done:
        returncode, stdout, stderr = 0, "", ""

    with patch.object(P.subprocess, "run", side_effect=lambda argv, **kw: calls.append((argv, kw)) or Done()):
        P.nightly_red_alarm(a, "52319848d05b83f37ee1807858b823ad8a84dae7", ["selftest_x.py"], {})
    assert len(calls) == 1, calls
    argv, kw = calls[0]
    verb = argv[2]
    assert kw["env"]["RIMFLOW_SEAT"] == "RUNNER", kw["env"].get("RIMFLOW_SEAT")
    assert verb in LM.RUNNER_VERBS, "RUNNER may not %r (it may %s)" % (verb, ", ".join(LM.RUNNER_VERBS))
    assert verb != "spawn" or argv[argv.index("--from") + 1] == "FIXTURE_ALARM_PARENT", argv
    assert "RIMMANDRAKE_FIX_NIGHTLY_DOOR_C52319848D05B" in argv, argv

# These read no git history: each gets a plain folder, not SP.world()'s 6-git-call bare remote and two clones.
NO_REPO = ("t_a_mixed_check_keeps_its_behaviour_result", "t_the_ledger_view_repair_reads_only_stale_or_missing_views",
           "t_the_nightly_alarm_files_with_a_verb_its_seat_may_use", "t_pure_checks_build_no_git_world")


def fixture(t):
    """-> (folder to remove, a, b): a git world for a test that publishes, a plain folder for one in NO_REPO."""
    if t.__name__ in NO_REPO:
        os.makedirs(SP.ROOT, exist_ok=True)
        d = tempfile.mkdtemp(dir=SP.ROOT)
        return d, d, d
    return SP.world()


def t_pure_checks_build_no_git_world(a, b):
    """The NO_REPO tests pass in a plain folder, and fixture() builds no git world for them."""
    def refuse():
        raise AssertionError("a NO_REPO test built a git world")
    for name in NO_REPO[:-1]:
        with patch.object(SP, "world", side_effect=refuse):
            d, x, y = fixture(globals()[name])
        try:
            assert not os.path.isdir(os.path.join(x, ".git")), name
            globals()[name](x, y)
        finally:
            shutil.rmtree(d, ignore_errors=True)


def main():
    tests = (t_form_advises, t_behaviour_refuses, t_a_failed_repair_advises, t_nightly_checks_all,
             t_retry_preserves_writers, t_persistent_conflict_preserves_both_writers,
             t_a_mixed_check_keeps_its_behaviour_result,
             t_generated_repair_follows_the_pushed_tree, t_new_form_does_not_make_an_old_behaviour_red_new,
             t_the_ledger_view_repair_reads_only_stale_or_missing_views,
             t_the_nightly_alarm_files_with_a_verb_its_seat_may_use, t_pure_checks_build_no_git_world)
    ok = 0
    for t in tests:
        d, a, b = fixture(t)
        try:
            t(a, b)
            ok += 1
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, e))
        finally:
            shutil.rmtree(d, ignore_errors=True)
    print("%d/%d passed" % (ok, len(tests)))
    return 0 if ok == len(tests) else 1


if __name__ == "__main__":
    sys.exit(main())
