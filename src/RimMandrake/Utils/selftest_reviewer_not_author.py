#!/usr/bin/env python3
"""selftest_reviewer_not_author.py -- a run never marks its own bytes clean (CODE_REVIEW_ENFORCE_REVIEWER_NOT_AUTHOR).

    python3 src/RimMandrake/Utils/selftest_reviewer_not_author.py

Page: design/specs/2026-11-29-reviewer-not-maker/boundary.md. Drives the real `code_review_status.py mark-clean` CLI
against a throwaway git repo (CODE_REVIEW_STATUS_ROOT redirect), whose commits carry the message that publish's own
`with_maker_trailers` builds. Never touches this repo's review record.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CRS_PY = os.path.join(HERE, "code_review_status.py")
TMP = tempfile.mkdtemp(prefix="rnm_selftest_")
WHO_VARS = ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_BRIDGE_SESSION_ID", "RM_ROLE_UNIT",
            "RM_DETACHED_UNIT", "CODEX_THREAD_ID", "CODEX_SESSION_ID", "ANTIGRAVITY_CONVERSATION_ID", "AGENT_SEAT", "AI_AGENT",
            "RIMFLOW_SEAT")


def base_env(**who):
    env = {k: v for k, v in os.environ.items() if k not in WHO_VARS}
    env.update(CODE_REVIEW_STATUS_ROOT=TMP, RM_CLOSE_EVIDENCE_KEY=os.path.join(TMP, "ce.key"),
               RM_CONSULT_RECEIPTS=os.path.join(TMP, "receipts.jsonl"), RIMFLOW_SEAT="BENCH",
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    env.update({k: v for k, v in who.items() if v is not None})
    return env


def git(*args, env=None):
    r = subprocess.run(["git", *args], cwd=TMP, capture_output=True, text=True, env=env or base_env())
    if r.returncode:
        raise AssertionError("git %s: %s" % (" ".join(args), r.stderr))
    return r.stdout


def land(rel, text, **who):
    """Write `rel` and commit it with the message publish builds for a run whose environment is `who`."""
    import publish
    with open(os.path.join(TMP, rel), "w", encoding="utf-8") as f:
        f.write(text)
    git("add", "--", rel)
    saved = {k: os.environ.pop(k) for k in WHO_VARS if k in os.environ}
    try:
        os.environ.update({k: v for k, v in who.items() if v is not None})
        msg = publish.with_maker_trailers(TMP, "land %s\n" % rel)
    finally:
        for k in WHO_VARS:
            os.environ.pop(k, None)
        os.environ.update(saved)
    r = subprocess.run(["git", "commit", "-q", "-F", "-", "--", rel], cwd=TMP, input=msg, capture_output=True,
                       text=True, env=base_env())
    if r.returncode:
        raise AssertionError("commit: %s" % r.stderr)
    return git("rev-parse", "--short", "HEAD").strip()


def mark(rel, *extra, **who):
    return subprocess.run([sys.executable, CRS_PY, "mark-clean", os.path.join(TMP, rel), *extra], cwd=TMP,
                          capture_output=True, text=True, env=base_env(**who))


def records(rel):
    sys.path.insert(0, HERE)
    os.environ["CODE_REVIEW_STATUS_ROOT"] = TMP
    import code_review_status as CRS
    return [r for r in CRS.read_records() if r.get("path") == rel]


def eq(got, want, what):
    if got != want:
        raise AssertionError("%s: got %r, want %r" % (what, got, want))


MAKER = dict(CLAUDE_CODE_SESSION_ID="sess-maker", RM_DETACHED_UNIT="rm-detached-maker-1")
OTHER = dict(CLAUDE_CODE_SESSION_ID="sess-reader", RM_DETACHED_UNIT="rm-detached-reader-2")


def t_publish_stamps_the_maker():
    import publish
    saved = {k: os.environ.pop(k) for k in WHO_VARS if k in os.environ}
    try:
        os.environ.update(CLAUDE_CODE_SESSION_ID="s1", RM_ROLE_UNIT="rm-role-x-1")
        msg = publish.with_maker_trailers(TMP, publish.with_skip_trailers(TMP, "subj\n\nbody\n", [("V", "why")]))
        tail = msg.rstrip("\n").split("\n\n")[-1].splitlines()
        eq(sorted(tail), sorted(["Door-skipped: V: why", "Made-in-session: s1", "Made-in-unit: rm-role-x-1"]),
           "one trailer block holds the skip and both maker marks")
        for k in WHO_VARS:
            os.environ.pop(k, None)
        eq(publish.with_maker_trailers(TMP, "subj\n"), "subj\n", "no maker in the environment: no trailer")
        os.environ["CODEX_THREAD_ID"] = "codex-reader"
        eq(publish.with_maker_trailers(TMP, "subj\n"), "subj\n\nMade-in-session: codex-reader\n",
           "a Codex reader repair names its distinct thread")
        os.environ.pop("CODEX_THREAD_ID")
        os.environ["ANTIGRAVITY_CONVERSATION_ID"] = "agy-reader"
        eq(publish.with_maker_trailers(TMP, "subj\n"), "subj\n\nMade-in-session: agy-reader\n",
           "a Gemini (agy) reader repair names its conversation id (fresh_read_gemini.repair_with_gemini sets it)")
    finally:
        for k in WHO_VARS:
            os.environ.pop(k, None)
        os.environ.update(saved)


def t_the_maker_session_mark_is_refused():
    sha = land("a.py", "print('a')\n", **MAKER)
    r = mark("a.py", CLAUDE_CODE_SESSION_ID="sess-maker", RM_DETACHED_UNIT="rm-detached-other-9")
    eq(r.returncode, 2, "the maker's session marking its own bytes: %s" % r.stderr)
    eq(records("a.py"), [], "a refused mark records nothing")
    if "fresh_reader.py read --fix %s a.py" % sha not in r.stderr:
        raise AssertionError("the refusal names no path to pass: %s" % r.stderr)


def t_the_maker_unit_mark_is_refused():
    land("b.py", "print('b')\n", **MAKER)
    r = mark("b.py", CLAUDE_CODE_SESSION_ID="sess-new", RM_DETACHED_UNIT="rm-detached-maker-1")
    eq(r.returncode, 2, "the maker's unit marking its own bytes: %s" % r.stderr)
    eq(records("b.py"), [], "a refused mark records nothing")


def t_a_named_reviewer_session_of_the_maker_is_refused():
    land("c.py", "print('c')\n", **MAKER)
    r = mark("c.py", "--reviewer-seat", "CHECK", "--reviewer-session", "sess-maker", **OTHER)
    eq(r.returncode, 2, "a named reviewer whose session made the bytes: %s" % r.stderr)
    eq(records("c.py"), [], "a refused mark records nothing")


def t_another_run_may_mark():
    land("d.py", "print('d')\n", **MAKER)
    r = mark("d.py", **OTHER)
    eq(r.returncode, 0, "another run marks: %s" % r.stderr)
    eq(len(records("d.py")), 1, "the other run's mark is recorded")
    land("e.py", "print('e')\n", **MAKER)
    r = mark("e.py", "--reviewer-seat", "BENCH", "--reviewer-agent", "rm-fixer-reader", **MAKER)
    eq(r.returncode, 0, "the maker records its subagent reader with no session: %s" % r.stderr)
    land("i.py", "print('i')\n", **MAKER)
    import review_identity as RI
    saved = {k: os.environ.get(k) for k in ("RM_CLOSE_EVIDENCE_KEY", "RM_CONSULT_RECEIPTS")}
    os.environ.update(RM_CLOSE_EVIDENCE_KEY=os.path.join(TMP, "ce.key"),
                      RM_CONSULT_RECEIPTS=os.path.join(TMP, "receipts.jsonl"))
    try:
        RI.write_receipt("job-i", "gpt-test", True, [("i.py", b"print('i')\n")])
    finally:
        for k, v in saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
    r = mark("i.py", "--gpt-job", "job-i", **MAKER)
    eq(r.returncode, 0, "the maker records a gpt_consult job that read these bytes: %s" % r.stderr)
    eq([x.get("reviewer", {}).get("kind") for x in records("i.py")], ["external"], "the GPT job is the reviewer")


def t_an_unstamped_commit_is_not_refused():
    land("f.py", "print('f')\n")
    r = mark("f.py", **MAKER)
    eq(r.returncode, 0, "no maker trailer: accepted as before: %s" % r.stderr)


def t_a_later_commit_by_another_run_names_the_maker():
    land("g.py", "print('g1')\n", **MAKER)
    land("g.py", "print('g2')\n", **OTHER)
    r = mark("g.py", **MAKER)
    eq(r.returncode, 0, "the first maker reads bytes another run wrote: %s" % r.stderr)
    r = mark("g.py", **OTHER)
    eq(r.returncode, 2, "the last maker may not: %s" % r.stderr)


def t_could_not_look_refuses():
    land("h.py", "print('h')\n", **MAKER)
    # Fail just the maker lookup, leaving the CLI's other git calls intact.
    stub = """import sys
sys.path.insert(0, sys.argv.pop(1))
import code_review_status as crs
import subprocess
real_git = crs.git
def git(args):
    if any('trailers:only' in arg for arg in args):
        return subprocess.CompletedProcess(args, 1, '', 'maker lookup timeout')
    return real_git(args)
crs.git = git
crs.main()
"""
    r = subprocess.run([sys.executable, "-c", stub, HERE, "mark-clean", os.path.join(TMP, "h.py")],
                       cwd=TMP, capture_output=True, text=True, env=base_env(**OTHER))
    eq(r.returncode, 2, "failed maker lookup refuses the mark: %s" % r.stderr)
    eq("maker lookup timeout" in r.stderr, True, "the refusal reports the git failure")
    eq(records("h.py"), [], "a failed maker lookup records nothing")
    import review_identity as RI

    class Failed:
        returncode, stdout, stderr = -1, "", "timeout"
    got = RI.maker_of("h.py", lambda args: Failed())
    eq(got[0], "could_not_look", "a git failure is could-not-look, never 'no maker'")
    eq(RI.maker_refusal(got, {"session": "x", "unit": None}, {"kind": "self"}, "h.py") is not None, True,
       "could-not-look refuses the mark")


def main():
    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "root")
    failed = 0
    tests = [t_publish_stamps_the_maker, t_the_maker_session_mark_is_refused, t_the_maker_unit_mark_is_refused,
             t_a_named_reviewer_session_of_the_maker_is_refused, t_another_run_may_mark,
             t_an_unstamped_commit_is_not_refused, t_a_later_commit_by_another_run_names_the_maker,
             t_could_not_look_refuses]
    for t in tests:
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001 - a promise whose test cannot run is a FAIL, never a crash
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:400]))
    shutil.rmtree(TMP, ignore_errors=True)
    print("FAILED %d of %d" % (failed, len(tests)) if failed else "ALL PASS (%d)" % len(tests))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
