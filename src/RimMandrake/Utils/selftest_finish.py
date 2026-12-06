#!/usr/bin/env python3
"""Finish promises, with no access to a live ledger or remote."""
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import finish
import publish

SHA = "1" * 40
OTHER = "2" * 40
ITEM = "ITEM_X"
CLI = "src/RimMandrake/rimflow/cli.py"


class Runner:
    def __init__(self, *, published=(0, f"PUBLISHED {SHA}"), outcome=(0, "holds"),
                 close=(0, "closed"), commit=SHA, head_on_main=True, proved_on_main=True):
        self.published = published
        self.outcome = outcome
        self.close = close
        self.commit = commit
        self.head_on_main = head_on_main
        self.proved_on_main = proved_on_main
        self.calls = []

    def __call__(self, argv):
        self.calls.append(argv)
        if argv[0] == "./publish":
            if argv[1:3] == ["-m", "ledger: ITEM_X close"]:
                return 0, f"PUBLISHED {OTHER}"
            return self.published
        if argv[1].endswith("list_effect.py"):
            return self.outcome
        if argv[1:3] == [CLI, "close"]:
            return self.close
        if argv[0] == "git":
            if "merge-base" in argv and "--is-ancestor" in argv:
                rev = argv[argv.index("--is-ancestor") + 1]
                if rev == "HEAD":
                    return (0 if self.head_on_main else 1), ""
                return (0 if self.proved_on_main else 1), ""
            return 0, self.commit
        return 0, "ok"

    def ledger(self, verb):
        return [call for call in self.calls if call[1:3] == [CLI, verb]]

    def result(self, **kwargs):
        args = dict(item=ITEM, paths=["src/a.py"], subject="change", evidence="test PASS", effect="cmd:check")
        args.update(kwargs)
        return finish.finish(**args, run=self)


check = unittest.TestCase()


def t_explicit_paths_only():
    run = Runner()
    with check.assertRaises(ValueError):
        run.result(paths=[])
    check.assertEqual(run.calls, [])
    run.result(paths=["./src/a.py", "src/a.py", "-named.py"])
    publish_call = next(call for call in run.calls if call[0] == "./publish")
    check.assertEqual(publish_call, ["./publish", "-m", "change", "--", "src/a.py", "-named.py"])
    odd = Runner()
    odd.result(subject="-change")
    publish_call = next(call for call in odd.calls if call[0] == "./publish")
    check.assertEqual(publish_call, ["./publish", "-m=-change", "--", "src/a.py"])
    ahead = Runner(head_on_main=False)
    ahead_result = ahead.result()
    check.assertEqual(ahead_result["status"], "stopped")
    check.assertIn("unpublished commits", ahead_result["why"])
    check.assertEqual(sum(call[0] == "./publish" for call in ahead.calls), 0)
    check.assertEqual(ahead.ledger("close"), [])
    for bad_path, snippet in (("src", "individually"), ("../outside.py", "inside this clone")):
        bad = Runner()
        bad_result = bad.result(paths=[bad_path])
        check.assertEqual(bad_result["status"], "stopped")
        check.assertIn(snippet, bad_result["why"])
        check.assertEqual(sum(call[0] == "./publish" for call in bad.calls), 0)


def t_literal_publish_staging():
    with tempfile.TemporaryDirectory() as directory:
        top = Path(directory)
        subprocess.run(["git", "init", "-q", str(top)], check=True)
        for key, value in [("user.email", "test@example.invalid"), ("user.name", "test")]:
            subprocess.run(["git", "-C", str(top), "config", key, value], check=True)
        (top / "a[b].txt").write_text("named\n")
        (top / "ab.txt").write_text("unrelated\n")
        publish.commit(str(top), ["a[b].txt"], "literal path")
        staged = subprocess.check_output(["git", "-C", str(top), "diff", "--cached", "--name-only"], text=True)
        tracked = subprocess.check_output(["git", "-C", str(top), "ls-files"], text=True)
        check.assertEqual((staged, tracked), ("", "a[b].txt\n"))


def t_already_on_main_names_the_work():
    with tempfile.TemporaryDirectory() as directory:
        top = Path(directory)
        subprocess.run(["git", "init", "-q", str(top)], check=True)
        for key, value in [("user.email", "test@example.invalid"), ("user.name", "test")]:
            subprocess.run(["git", "-C", str(top), "config", key, value], check=True)
        (top / "named.txt").write_text("work\n")
        sha = publish.commit(str(top), ["named.txt"], "Land [a] (fix)")
        (top / "other.txt").write_text("peer\n")
        peer = publish.commit(str(top), ["other.txt"], "A later unrelated change")
        subprocess.run(["git", "-C", str(top), "update-ref", finish.MAIN, peer], check=True)

        def git(argv):
            return finish.command(argv, top)

        check.assertEqual(finish.prove_commit(git, "Land [a] (fix)", ["named.txt"]), sha)
        (top / "named.txt").write_text("different work\n")
        with check.assertRaisesRegex(finish.NoReading, "differ from origin/main"):
            finish.prove_commit(git, "Land [a] (fix)", ["named.txt"])

def t_the_landed_sha_is_proven():
    run = Runner(commit="")
    check.assertEqual(run.result()["status"], "could_not_look")
    check.assertEqual(run.ledger("close"), [])
    run = Runner(published=(0, f"PUBLISHED {OTHER}"))
    check.assertEqual(run.result()["sha"], SHA)
    check.assertIn(SHA, run.ledger("close")[0])
    check.assertNotIn(OTHER, run.ledger("close")[0])
    actions = [argv[2] for argv in run.calls if argv[0] == "git"]
    check.assertLess(actions.index("fetch"), actions.index("merge-base"))
    unpushed = Runner(proved_on_main=False)
    unpushed_result = unpushed.result()
    check.assertEqual(unpushed_result["status"], "could_not_look")
    check.assertIn("not on origin/main", unpushed_result["why"])
    check.assertEqual(unpushed.ledger("close"), [])

def t_the_outcome_check_stands_in_the_path():
    run = Runner(outcome=(1, "fails\nmissing evidence"))
    result = run.result()
    check.assertEqual(result["status"], "landed_open")
    check.assertIn("missing evidence", result["line"])
    check.assertEqual(run.ledger("note") + run.ledger("close"), [])
    unchecked = Runner().result(effect=None)
    check.assertIn("no outcome check", unchecked["line"])

def t_a_red_check_stops():
    run = Runner(published=(2, "origin moved (attempt 1)\nREFUSED: tree check red: non-fast-forward.py"))
    result = run.result()
    check.assertEqual(result["status"], "stopped")
    check.assertEqual(result["why"], "REFUSED: tree check red: non-fast-forward.py")
    check.assertEqual(sum(call[0] == "./publish" for call in run.calls), 1)
    check.assertEqual(run.ledger("close"), [])

def t_could_not_look_never_closes():
    for run in (Runner(published=(0, "")), Runner(published=(None, "")),
                Runner(outcome=(None, "")), Runner(outcome=(2, "unmeasured"))):
        with check.subTest(published=run.published, outcome=run.outcome):
            check.assertEqual(run.result()["status"], "could_not_look")
            check.assertEqual(run.ledger("close"), [])
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        with check.assertRaises(SystemExit) as empty:
            finish.main([])
        with patch.object(finish, "finish", return_value=finish.result(ITEM, "could_not_look", why="no reading")):
            unreadable = finish.main([ITEM, "-m", "change", "--evidence", "test PASS", "src/a.py"])
    check.assertNotEqual(unreadable, empty.exception.code)

def t_the_ledger_close_must_land():
    refused = Runner(close=(1, "refused: owed criterion"))
    check.assertEqual(refused.result()["status"], "landed_open")
    unlanded = Runner(close=(4, "written, not landed"))
    check.assertEqual(unlanded.result()["status"], "close_unlanded")
    check.assertEqual(len(unlanded.ledger("close")), 1)
    repair = "WRITTEN, NOT PUBLISHED: no room; to pass, run in /repo: " \
             "./publish -m 'ledger: ITEM_X close' infrastructure/state/ledger/events/BENCH.jsonl"
    run = Runner(close=(4, repair))
    with patch.object(finish, "ROOT", Path("/repo")):
        result = run.result(live="once: checked")
    check.assertEqual(result["status"], "closed")
    check.assertNotIn("\n", result["line"])
    check.assertEqual(len(run.ledger("close")), 1)
    check.assertIn("once: checked", run.ledger("close")[0])
    check.assertEqual(len(run.ledger("note")), 1)
    check.assertIn("test PASS", run.ledger("note")[0])




def t_real_runner():
    rc, out = finish.command(["git", "rev-parse", "--show-toplevel"])
    check.assertEqual((rc, out), (0, str(finish.ROOT)))


def main():
    cases = (t_explicit_paths_only, t_literal_publish_staging, t_already_on_main_names_the_work, t_the_landed_sha_is_proven,
             t_the_outcome_check_stands_in_the_path, t_a_red_check_stops, t_could_not_look_never_closes,
             t_the_ledger_close_must_land, t_real_runner)
    for case in cases:
        case()
    print(f"PASS {len(cases)}/{len(cases)} finish promises")


if __name__ == "__main__":
    main()
