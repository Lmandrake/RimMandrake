#!/usr/bin/env python3
"""selftest_code_review_tagged_commit.py — parallel helpers commit only their own tagged code-review lines.

    python3 src/RimMandrake/Utils/selftest_code_review_tagged_commit.py

Page: design/specs/2026-12-07-code-review-tagged-commit/boundary.md.
Item: RIMMANDRAKE_SHARD_CODE_REVIEW_MARKS_SO_HELPERS_STOP_COLLIDING.

Drives the real `code_review_status.py` CLI and `ledger_lint.py` against throwaway git repos
(via CODE_REVIEW_STATUS_ROOT); never touches this repo's shards or git history.
"""
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CRS_PY = os.path.join(HERE, "code_review_status.py")
LINT_PY = os.path.join(HERE, "ledger_lint.py")
TMP = tempfile.mkdtemp(prefix="crs_tagged_commit_")
atexit.register(shutil.rmtree, TMP, True)

WHO_VARS = (
    "CLAUDE_SESSION_ID",
    "CLAUDE_CODE_SESSION_ID",
    "CLAUDE_CODE_BRIDGE_SESSION_ID",
    "RM_ROLE_UNIT",
    "RM_DETACHED_UNIT",
    "CODEX_THREAD_ID",
    "CODEX_SESSION_ID",
    "AGENT_SEAT",
    "AI_AGENT",
    "RIMFLOW_SEAT",
    "CODE_REVIEW_TAG",
)


def base_env(repo, **extra):
    env = {k: v for k, v in os.environ.items() if k not in WHO_VARS}
    env.update(
        CODE_REVIEW_STATUS_ROOT=repo,
        RM_CLOSE_EVIDENCE_KEY=os.path.join(TMP, ".ce.key"),
        RM_CONSULT_RECEIPTS=os.path.join(TMP, ".receipts.jsonl"),
        RIMFLOW_SEAT="BENCH",
        GIT_AUTHOR_NAME="selftest",
        GIT_AUTHOR_EMAIL="selftest@example.com",
        GIT_COMMITTER_NAME="selftest",
        GIT_COMMITTER_EMAIL="selftest@example.com",
    )
    for k, v in extra.items():
        if v is None:
            env.pop(k, None)
        else:
            env[k] = v
    return env


def git(repo, *args, check=True, env=None):
    r = subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env or base_env(repo),
        timeout=60,
    )
    if check and r.returncode != 0:
        raise AssertionError("git %s failed (%d): %s%s" % (" ".join(args), r.returncode, r.stdout, r.stderr))
    return r


def crs(repo, *args, env_extra=None, inp=None):
    return subprocess.run(
        [sys.executable, CRS_PY, *args],
        cwd=repo,
        input=inp,
        capture_output=True,
        text=True,
        env=base_env(repo, **(env_extra or {})),
        timeout=60,
    )


def lint_rev(repo, rev, base):
    r = subprocess.run(
        [sys.executable, LINT_PY, "--root", repo, "--rev", rev, "--base", base],
        cwd=repo,
        capture_output=True,
        text=True,
        env=base_env(repo),
        timeout=60,
    )
    if r.returncode != 0:
        raise AssertionError("ledger_lint %s vs %s failed:\n%s%s" % (rev, base, r.stdout, r.stderr))


def write_file(repo, rel, text):
    p = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def make_repo(name, files=("base.py", "a.py", "b.py")):
    repo = os.path.join(TMP, name)
    shutil.rmtree(repo, ignore_errors=True)
    os.makedirs(repo, exist_ok=True)
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "selftest@example.com")
    git(repo, "config", "user.name", "selftest")
    for rel in files:
        write_file(repo, rel, "# %s\n" % rel)
    write_file(repo, ".gitignore", "infrastructure/state/code_review/.lock\n")
    git(repo, "add", "--", ".gitignore", *files)
    git(repo, "commit", "-q", "-m", "initial files")
    # Seed BENCH.jsonl with one committed baseline record so commits append to an existing shard.
    r = crs(repo, "mark-clean", os.path.join(repo, files[0]))
    if r.returncode != 0:
        raise AssertionError("seed mark-clean failed: %s%s" % (r.stdout, r.stderr))
    shard = "infrastructure/state/code_review/BENCH.jsonl"
    git(repo, "add", "--", shard)
    git(repo, "commit", "-q", "-m", "seed BENCH.jsonl", "--", shard)
    return repo, git(repo, "rev-parse", "HEAD").stdout.strip()


def added_lines(repo, rev):
    """-> list of added diff lines (without leading '+') from `git show --unified=0 <rev>`."""
    out = git(repo, "show", "--format=", "--unified=0", rev).stdout
    lines = []
    for ln in out.splitlines():
        if ln.startswith("+") and not ln.startswith("+++"):
            lines.append(ln[1:])
    return lines


def eq(got, want, what):
    if got != want:
        raise AssertionError("%s: got %r, want %r" % (what, got, want))


def t_parallel_helpers_commit_only_own_marks():
    repo, base = make_repo("parallel_own", ("base.py", "a1.py", "a2.py", "b1.py", "b2.py"))
    for rel, tag in (("a1.py", "helper-a"), ("b1.py", "helper-b"), ("a2.py", "helper-a"), ("b2.py", "helper-b")):
        r = crs(repo, "mark-clean", os.path.join(repo, rel), "--tag", tag)
        eq(r.returncode, 0, "mark-clean %s (%s): %s%s" % (rel, tag, r.stdout, r.stderr))

    r_a = crs(repo, "commit", "--tag", "helper-a", "-m", "helper-a review marks")
    eq(r_a.returncode, 0, "commit helper-a: %s%s" % (r_a.stdout, r_a.stderr))
    sha_a = git(repo, "rev-parse", "HEAD").stdout.strip()

    r_b = crs(repo, "commit", "--tag", "helper-b", "-m", "helper-b review marks")
    eq(r_b.returncode, 0, "commit helper-b: %s%s" % (r_b.stdout, r_b.stderr))
    sha_b = git(repo, "rev-parse", "HEAD").stdout.strip()

    eq(sha_a != sha_b, True, "two distinct commits created")
    # Inspect git show of each commit
    show_a = git(repo, "show", "--unified=0", sha_a).stdout
    show_b = git(repo, "show", "--unified=0", sha_b).stdout
    recs_a = [json.loads(l) for l in added_lines(repo, sha_a)]
    recs_b = [json.loads(l) for l in added_lines(repo, sha_b)]
    eq([r["path"] for r in recs_a], ["a1.py", "a2.py"], "commit A holds only helper-a paths")
    eq([r["path"] for r in recs_b], ["b1.py", "b2.py"], "commit B holds only helper-b paths")
    eq(all(r.get("tag") == "helper-a" for r in recs_a), True, "commit A records carry tag helper-a")
    eq(all(r.get("tag") == "helper-b" for r in recs_b), True, "commit B records carry tag helper-b")
    eq("helper-b" in show_a or "b1.py" in show_a or "b2.py" in show_a, False, "git show A has none of helper-b")
    eq("helper-a" in show_b or "a1.py" in show_b or "a2.py" in show_b, False, "git show B has none of helper-a")
    eq(git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", sha_a).stdout.splitlines(),
       ["infrastructure/state/code_review/BENCH.jsonl"], "commit A touches only BENCH.jsonl")
    eq(git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", sha_b).stdout.splitlines(),
       ["infrastructure/state/code_review/BENCH.jsonl"], "commit B touches only BENCH.jsonl")
    eq(git(repo, "status", "--porcelain").stdout.strip(), "", "working tree and index clean after both commit")

    lint_rev(repo, sha_a, base)
    lint_rev(repo, sha_b, base)
    lint_rev(repo, sha_b, sha_a)

    # check --record and review_identity.identity verify on the tagged records
    chk = crs(repo, "check", "--record", os.path.join(repo, "a1.py"), os.path.join(repo, "b1.py"))
    eq(chk.returncode, 0, "check --record passes on committed tagged marks: %s%s" % (chk.stdout, chk.stderr))
    import review_identity as RI
    key = open(os.path.join(TMP, ".ce.key"), "rb").read().strip()
    eq(RI.identity(recs_a[0], key)[0], "self", "review_mac verifies on tagged record A")
    eq(RI.identity(recs_b[0], key)[0], "self", "review_mac verifies on tagged record B")


def t_out_of_order_commits_stay_clean():
    repo, base = make_repo("out_of_order", ("base.py", "first.py", "second.py"))
    eq(crs(repo, "mark-clean", os.path.join(repo, "first.py"), "--tag", "helper-1").returncode, 0, "mark first")
    eq(crs(repo, "mark-clean", os.path.join(repo, "second.py"), "--tag", "helper-2").returncode, 0, "mark second")

    # Second helper commits BEFORE first helper
    r2 = crs(repo, "commit", "--tag", "helper-2", "-m", "helper-2 commits first")
    eq(r2.returncode, 0, "commit helper-2 first: %s%s" % (r2.stdout, r2.stderr))
    sha2 = git(repo, "rev-parse", "HEAD").stdout.strip()
    recs2 = [json.loads(l) for l in added_lines(repo, sha2)]
    eq([r["path"] for r in recs2], ["second.py"], "first commit holds only second helper's line")
    eq("first.py" in git(repo, "show", "--unified=0", sha2).stdout, False, "first commit has none of helper-1")
    # Index is clean vs HEAD; only helper-1's line remains uncommitted in worktree
    eq(git(repo, "diff", "--cached").stdout, "", "index matches HEAD after out-of-order commit")
    wt_diff = git(repo, "diff", "--unified=0").stdout
    eq("first.py" in wt_diff and "second.py" not in wt_diff, True,
       "working tree diff holds only helper-1's still-uncommitted line: %r" % wt_diff)

    # First helper commits second
    r1 = crs(repo, "commit", "--tag", "helper-1", "-m", "helper-1 commits second")
    eq(r1.returncode, 0, "commit helper-1 second: %s%s" % (r1.stdout, r1.stderr))
    sha1 = git(repo, "rev-parse", "HEAD").stdout.strip()
    recs1 = [json.loads(l) for l in added_lines(repo, sha1)]
    eq([r["path"] for r in recs1], ["first.py"], "second commit holds only first helper's line")
    eq("second.py" in git(repo, "show", "--unified=0", sha1).stdout, False, "second commit has none of helper-2")
    eq(git(repo, "status", "--porcelain").stdout.strip(), "", "working tree and index clean after out-of-order commits")
    lint_rev(repo, sha2, base)
    lint_rev(repo, sha1, base)
    lint_rev(repo, sha1, sha2)


def t_shared_index_stays_untouched():
    repo, _base = make_repo("shared_index", ("base.py", "mine.py", "other.py"))
    # Another helper stages an edit to other.py in the shared index
    write_file(repo, "other.py", "# edited and staged by peer\n")
    git(repo, "add", "--", "other.py")
    eq(git(repo, "diff", "--cached", "--name-only").stdout.splitlines(), ["other.py"], "other.py staged before commit")

    eq(crs(repo, "mark-clean", os.path.join(repo, "mine.py"), "--tag", "helper-m").returncode, 0, "mark mine.py")
    r = crs(repo, "commit", "--tag", "helper-m", "-m", "commit mine only")
    eq(r.returncode, 0, "commit with foreign staged file: %s%s" % (r.stdout, r.stderr))
    sha = git(repo, "rev-parse", "HEAD").stdout.strip()
    eq(git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", sha).stdout.splitlines(),
       ["infrastructure/state/code_review/BENCH.jsonl"], "foreign staged file did not enter commit")
    eq(git(repo, "diff", "--cached", "--name-only").stdout.splitlines(),
       ["other.py"], "foreign staged file remained staged in shared index")


def t_env_tag_marks_and_commits():
    repo, base = make_repo("env_tag", ("base.py", "env_a.py", "override.py", "plain.py"))
    # CODE_REVIEW_TAG tags mark-clean when --tag is omitted
    r = crs(repo, "mark-clean", os.path.join(repo, "env_a.py"), env_extra={"CODE_REVIEW_TAG": "from-env"})
    eq(r.returncode, 0, "mark-clean with CODE_REVIEW_TAG: %s%s" % (r.stdout, r.stderr))
    # Explicit --tag overrides CODE_REVIEW_TAG
    r = crs(repo, "mark-clean", os.path.join(repo, "override.py"), "--tag", "explicit-tag",
            env_extra={"CODE_REVIEW_TAG": "from-env"})
    eq(r.returncode, 0, "mark-clean with explicit --tag overriding env: %s%s" % (r.stdout, r.stderr))
    # Plain call with neither writes no "tag" field
    r = crs(repo, "mark-clean", os.path.join(repo, "plain.py"))
    eq(r.returncode, 0, "plain mark-clean: %s%s" % (r.stdout, r.stderr))

    shard = os.path.join(repo, "infrastructure/state/code_review/BENCH.jsonl")
    recs = [json.loads(l) for l in open(shard, encoding="utf-8").read().splitlines()]
    by_path = {rec["path"]: rec for rec in recs}
    eq(by_path["env_a.py"].get("tag"), "from-env", "env var stamped tag")
    eq(by_path["override.py"].get("tag"), "explicit-tag", "CLI --tag overrode env var")
    eq("tag" in by_path["plain.py"], False, "plain mark-clean writes no tag key")

    # commit uses CODE_REVIEW_TAG when --tag is omitted (and accepts -F - stdin)
    rc = crs(repo, "commit", "-F", "-", inp="commit via env tag\n", env_extra={"CODE_REVIEW_TAG": "from-env"})
    eq(rc.returncode, 0, "commit via CODE_REVIEW_TAG and -F -: %s%s" % (rc.stdout, rc.stderr))
    sha = git(repo, "rev-parse", "HEAD").stdout.strip()
    committed = [json.loads(l) for l in added_lines(repo, sha)]
    eq([rec["path"] for rec in committed], ["env_a.py"], "env-tag commit picked only env_a.py")
    lint_rev(repo, sha, base)

    # Exercise the other write verbs after the mark-clean-only commit.
    flag_shard = os.path.join(repo, "infrastructure/state/code_review/flags/BENCH.jsonl")
    target = os.path.join(repo, "env_a.py")
    for verb, reason_opt, record_shard in (
        ("reopen", "--reason", shard),
        ("flag", "--why", flag_shard),
        ("unflag", "--why", flag_shard),
    ):
        offset = os.path.getsize(record_shard) if os.path.exists(record_shard) else 0
        r = crs(repo, verb, target, reason_opt, "env tag test", env_extra={"CODE_REVIEW_TAG": "from-env"})
        eq(r.returncode, 0, "%s with CODE_REVIEW_TAG: %s%s" % (verb, r.stdout, r.stderr))
        with open(record_shard, "rb") as f:
            f.seek(offset)
            appended = [json.loads(line) for line in f]
        eq([(rec["path"], rec.get("tag")) for rec in appended], [("env_a.py", "from-env")],
           "%s stamped the env tag on its new record" % verb)


def t_flags_and_reopen_commit_by_tag():
    repo, base = make_repo("flags_reopen", ("base.py", "clean_a.py", "flag_a.py", "flag_b.py", "clean_b.py"))
    # Helper A: mark-clean, reopen, flag, unflag
    eq(crs(repo, "mark-clean", os.path.join(repo, "clean_a.py"), "--tag", "ha").returncode, 0, "ha mark-clean")
    eq(crs(repo, "reopen", os.path.join(repo, "clean_a.py"), "--reason", "recheck", "--tag", "ha").returncode, 0,
       "ha reopen")
    eq(crs(repo, "flag", os.path.join(repo, "flag_a.py"), "--why", "second read fix", "--tag", "ha").returncode, 0,
       "ha flag")
    eq(crs(repo, "unflag", os.path.join(repo, "flag_a.py"), "--why", "exam cleared", "--tag", "ha").returncode, 0,
       "ha unflag")
    # Helper B: mark-clean and flag
    eq(crs(repo, "mark-clean", os.path.join(repo, "clean_b.py"), "--tag", "hb").returncode, 0, "hb mark-clean")
    eq(crs(repo, "flag", os.path.join(repo, "flag_b.py"), "--why", "b finding", "--tag", "hb").returncode, 0, "hb flag")

    ra = crs(repo, "commit", "--tag", "ha", "-m", "helper A marks and flags")
    eq(ra.returncode, 0, "commit ha across both shards: %s%s" % (ra.stdout, ra.stderr))
    sha_a = git(repo, "rev-parse", "HEAD").stdout.strip()
    touched_a = sorted(git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", sha_a).stdout.splitlines())
    eq(touched_a, [
        "infrastructure/state/code_review/BENCH.jsonl",
        "infrastructure/state/code_review/flags/BENCH.jsonl",
    ], "commit ha touched both record and flag shards")
    recs_a = [json.loads(l) for l in added_lines(repo, sha_a)]
    eq(all(rec.get("tag") == "ha" for rec in recs_a), True, "every committed line in ha has tag ha")
    eq(len(recs_a), 4, "ha committed mark-clean + reopen + flag + unflag")
    eq("hb" in git(repo, "show", "--unified=0", sha_a).stdout, False, "ha commit has none of hb")

    rb = crs(repo, "commit", "--tag", "hb", "-m", "helper B marks and flags")
    eq(rb.returncode, 0, "commit hb across both shards: %s%s" % (rb.stdout, rb.stderr))
    sha_b = git(repo, "rev-parse", "HEAD").stdout.strip()
    recs_b = [json.loads(l) for l in added_lines(repo, sha_b)]
    eq(all(rec.get("tag") == "hb" for rec in recs_b), True, "every committed line in hb has tag hb")
    eq(len(recs_b), 2, "hb committed mark-clean + flag")
    eq(git(repo, "status", "--porcelain").stdout.strip(), "", "both shards clean after both commit")
    lint_rev(repo, sha_a, base)
    lint_rev(repo, sha_b, base)


def t_refuses_missing_empty_or_torn_commit():
    repo, base = make_repo("refusals", ("base.py", "x.py"))
    # Blank --tag on write verbs refused without writing
    shard = os.path.join(repo, "infrastructure/state/code_review/BENCH.jsonl")
    flag_shard = os.path.join(repo, "infrastructure/state/code_review/flags/BENCH.jsonl")
    seed = crs(repo, "flag", os.path.join(repo, "base.py"), "--why", "seed for blank unflag")
    eq(seed.returncode, 0, "seed flag: %s%s" % (seed.stdout, seed.stderr))
    with open(shard, "rb") as f:
        before = f.read()
    with open(flag_shard, "rb") as f:
        flags_before = f.read()
    for cmd in (
        ("mark-clean", os.path.join(repo, "x.py"), "--tag", "   "),
        ("reopen", os.path.join(repo, "base.py"), "--reason", "r", "--tag", ""),
        ("flag", os.path.join(repo, "x.py"), "--why", "w", "--tag", "  "),
        ("unflag", os.path.join(repo, "base.py"), "--why", "w", "--tag", "  "),
    ):
        r = crs(repo, *cmd)
        eq(r.returncode, 2, "blank --tag refused on %s: %s%s" % (cmd[0], r.stdout, r.stderr))
        with open(shard, "rb") as f:
            eq(f.read(), before, "blank --tag on %s left the review shard unchanged" % cmd[0])
        with open(flag_shard, "rb") as f:
            eq(f.read(), flags_before, "blank --tag on %s left the flag shard unchanged" % cmd[0])

    # Missing tag on commit -> exit 2, no commit
    r = crs(repo, "commit", "-m", "no tag")
    eq(r.returncode, 2, "commit without --tag/CODE_REVIEW_TAG refused")
    eq(git(repo, "rev-parse", "HEAD").stdout.strip(), base, "no commit on missing tag")

    # No uncommitted records matching tag -> exit 2, no commit
    r = crs(repo, "commit", "--tag", "nobody", "-m", "nothing there")
    eq(r.returncode, 2, "commit with unmatched tag refused")
    eq(git(repo, "rev-parse", "HEAD").stdout.strip(), base, "no commit on unmatched tag")

    # Empty message -> exit 2, no commit
    eq(crs(repo, "mark-clean", os.path.join(repo, "x.py"), "--tag", "hx").returncode, 0, "mark x.py")
    r = crs(repo, "commit", "--tag", "hx", "-m", "   ")
    eq(r.returncode, 2, "commit with blank -m refused")
    eq(git(repo, "rev-parse", "HEAD").stdout.strip(), base, "no commit on blank -m")

    # Torn last line (missing trailing newline) -> exit 2, no commit
    good_bytes = open(shard, "rb").read()
    with open(shard, "wb") as f:
        f.write(good_bytes.rstrip(b"\n"))
    r = crs(repo, "commit", "--tag", "hx", "-m", "torn shard")
    eq(r.returncode, 2, "commit refuses torn shard missing trailing newline")
    eq(git(repo, "rev-parse", "HEAD").stdout.strip(), base, "no commit on torn shard")

    # Restore trailing newline, commit once, then re-commit same tag -> exit 2
    with open(shard, "wb") as f:
        f.write(good_bytes)
    r = crs(repo, "commit", "--tag", "hx", "-m", "first hx commit")
    eq(r.returncode, 0, "first commit succeeds after restoring newline: %s%s" % (r.stdout, r.stderr))
    after_first = git(repo, "rev-parse", "HEAD").stdout.strip()
    r2 = crs(repo, "commit", "--tag", "hx", "-m", "second hx commit")
    eq(r2.returncode, 2, "re-committing already-committed tag refused")
    eq(git(repo, "rev-parse", "HEAD").stdout.strip(), after_first, "no empty commit on re-commit")


def main():
    tests = (
        t_parallel_helpers_commit_only_own_marks,
        t_out_of_order_commits_stay_clean,
        t_shared_index_stays_untouched,
        t_env_tag_marks_and_commits,
        t_flags_and_reopen_commit_by_tag,
        t_refuses_missing_empty_or_torn_commit,
    )
    fails = []
    for fn in tests:
        try:
            fn()
        except AssertionError as e:
            fails.append("%s: %s" % (fn.__name__, e))
    if fails:
        print("FAIL selftest_code_review_tagged_commit.py")
        for f in fails:
            print("  " + f)
        return 1
    print("ok  selftest_code_review_tagged_commit.py (%d/%d promises)" % (len(tests), len(tests)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
