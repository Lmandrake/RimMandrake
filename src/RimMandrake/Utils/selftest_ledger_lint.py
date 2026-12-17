#!/usr/bin/env python3
"""Selftest for ledger_lint.py — every refusal refuses, the clean cases pass, and the
REAL ledger (worktree vs origin/main) is clean. This file is how run_selftests.py runs
the lint on every sweep (git plan §2.5 invariant 2)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ledger_lint as L                                          # noqa: E402

FAIL = []


def j(**kw):
    return json.dumps(kw, separators=(",", ":"))


A = j(seat="BENCH", event="note", id="X_Y_Z_1", text="a", ts="2026-10-02T00:00:00Z")
B = j(seat="BENCH", event="note", id="X_Y_Z_1", text="b", ts="2026-10-02T00:00:01Z")
A_EDIT = j(seat="BENCH", event="note", id="X_Y_Z_1", text="EDITED", ts="2026-10-02T00:00:00Z")
A2 = j(seat="BENCH", event="note", id="X_Y_Z_1", text="other", ts="2026-10-02T00:00:09Z")
A3 = j(seat="BENCH", event="note", id="X_Y_Z_1", text="other2", ts="2026-10-02T00:00:09Z")


def codes(data, base=None):
    return sorted({c for c, *_ in L.lint_blob("s.jsonl", data.encode(), base and base.encode())})


def check(name, got, want):
    ok = got == want
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else "  got %s want %s" % (got, want)))
    if not ok:
        FAIL.append(name)


check("clean append", codes(A + "\n" + B + "\n", A + "\n"), [])
check("identical duplicate is fine (union artifact)", codes(A + "\n" + A + "\n", A + "\n"), [])
check("malformed line", codes(A + "\n{\"seat\":\n", A + "\n"), ["MALFORMED"])
check("non-object line", codes(A + "\n[1]\n"), ["MALFORMED"])
check("missing trailing newline", codes(A + "\n" + B, A + "\n"), ["NO_NEWLINE"])
check("removed line", codes(B + "\n", A + "\n" + B + "\n"), ["NOT_APPEND"])
check("edit in place", codes(A_EDIT + "\n" + B + "\n", A + "\n" + B + "\n"),
      ["DUP_DIFFERENT", "NOT_APPEND"])
check("union of an edit: original kept + altered twin", codes(A + "\n" + A_EDIT + "\n", A + "\n"),
      ["DUP_DIFFERENT"])
check("two new same-second distinct events are legitimate", codes(A + "\n" + A2 + "\n" + A3 + "\n", A + "\n"), [])
check("empty shard", codes(""), [])
# two writers' stamps in one second (2026-11-22: a Pyrelands helper's and a GSS helper's `./game` bridge events, seat
# CONDUCTOR, same ts): distinct tsn, so distinct events; an edit in place keeps its tsn and is still caught
T1 = j(seat="CONDUCTOR", event="bridge", state="taken", purpose="one", ts="2026-11-23T07:59:34Z", tsn=1795420774376240112)
T2 = j(seat="CONDUCTOR", event="bridge", state="taken", purpose="two", ts="2026-11-23T07:59:34Z", tsn=1795420774144853679)
T1_EDIT = j(seat="CONDUCTOR", event="bridge", state="taken", purpose="EDITED", ts="2026-11-23T07:59:34Z", tsn=1795420774376240112)
check("two writers' same-second events with distinct tsn, one on the base", codes(T1 + "\n" + T2 + "\n", T1 + "\n"), [])
check("union of an edit that kept its tsn: still DUP_DIFFERENT", codes(T1 + "\n" + T1_EDIT + "\n", T1 + "\n"),
      ["DUP_DIFFERENT"])
check("a shard truncated to empty loses its base lines", codes("", A + "\n" + B + "\n"), ["NOT_APPEND"])
check("a shard gone at rev (None) loses its base lines",
      sorted({c for c, *_ in L.lint_blob("s.jsonl", None, (A + "\n").encode())}), ["NOT_APPEND"])


def _scratch_repo():
    """A throwaway git repo: base commit with a shard, a second commit that DELETES it."""
    import subprocess
    import tempfile
    root = tempfile.mkdtemp(prefix="ledger_lint_self_")
    g = lambda *a: subprocess.run(["git", "-C", root, *a], capture_output=True, check=True)  # noqa: E731
    g("init", "-q")
    g("config", "user.email", "selftest@example.invalid")
    g("config", "user.name", "selftest")
    os.makedirs(os.path.join(root, L.SHARD_DIR))
    shard = L.SHARD_DIR + "/X.jsonl"
    with open(os.path.join(root, shard), "w") as fh:
        fh.write(A + "\n")
    with open(os.path.join(root, L.FROZEN), "w") as fh:
        fh.write(A + "\n")
    g("add", shard, L.FROZEN)
    g("commit", "-q", "-m", "base")
    g("tag", "base")
    with open(os.path.join(root, L.FROZEN), "a") as fh:
        fh.write(B + "\n")
    g("add", L.FROZEN)
    g("commit", "-q", "-m", "edit frozen")
    g("tag", "frozen_edit")
    g("checkout", "-q", "base", "--", L.FROZEN)
    g("rm", "-q", shard)
    g("commit", "-q", "-m", "delete the shard")
    return root


_root = _scratch_repo()
try:
    got = sorted({f[0] for f in L.lint(_root, "HEAD", "base")[0]})
    check("a shard DELETED at rev is NOT_APPEND (it was never listed, so it passed)", got, ["NOT_APPEND"])
    check("the worktree with the shard deleted is NOT_APPEND too",
          sorted({f[0] for f in L.lint(_root, None, "base")[0]}), ["NOT_APPEND"])
    check("modifying the frozen pre-shard events.jsonl is FROZEN",
          sorted({f[0] for f in L.lint(_root, "frozen_edit", "base")[0]}), ["FROZEN"])
    check("CLI: FROZEN finding exits 1", L.main(["--root", _root, "--rev", "frozen_edit", "--base", "base"]), 1)
    check("CLI: unchanged base vs base exits 0", L.main(["--root", _root, "--rev", "base", "--base", "base"]), 0)
    _, missing_base_notes = L.lint(_root, "base", "no_such_base")
    check("missing base ref notes UNMEASURED rather than silently passing append/frozen checks",
          any("UNMEASURED" in n for n in missing_base_notes), True)
    try:
        L.lint(_root, "no_such_rev", "base")
        check("an unknown --rev cannot run (it listed no shards and read clean)", "ran", "raised")
    except RuntimeError:
        check("an unknown --rev cannot run (it listed no shards and read clean)", "raised", "raised")
    check("CLI: an unknown --rev exits 2, not 0", L.main(["--root", _root, "--rev", "no_such_rev", "--base", "base"]), 2)
    # the fresh read of 394a34d88128 (sealed): a --rev that is no commit, or an unknown --rev with no base either,
    # could not run, and says so
    check("CLI: an unknown --rev with a missing --base exits 2, not 0",
          L.main(["--root", _root, "--rev", "no_such_rev", "--base", "no_such_base"]), 2)
    check("CLI: a tree given as --rev exits 2, not 0 (the lint reads commits)",
          L.main(["--root", _root, "--rev", "base^{tree}", "--base", "base"]), 2)
finally:
    import shutil
    shutil.rmtree(_root, ignore_errors=True)


def _two_shard_repo():
    """base: shards KEEP, DROP and RENAME_SRC; tip: KEEP unchanged, DROP loses its first line,
    RENAME_SRC is `git mv`'d unchanged to RENAME_DST, and a new malformed code_review/flags shard is added."""
    import subprocess
    import tempfile
    root = tempfile.mkdtemp(prefix="ledger_lint_changed_")
    g = lambda *a: subprocess.run(["git", "-C", root, *a], capture_output=True, check=True)  # noqa: E731
    g("init", "-q")
    g("config", "user.email", "selftest@example.invalid")
    g("config", "user.name", "selftest")
    g("config", "diff.renames", "true")
    os.makedirs(os.path.join(root, L.SHARD_DIR))
    keep = L.SHARD_DIR + "/KEEP.jsonl"
    drop = L.SHARD_DIR + "/DROP.jsonl"
    rename_src = L.SHARD_DIR + "/RENAME_SRC.jsonl"
    rename_dst = L.SHARD_DIR + "/RENAME_DST.jsonl"
    new_flag = "infrastructure/state/code_review/flags/NEW.jsonl"
    for p, body in ((keep, A + "\n"), (drop, A + "\n" + B + "\n"), (rename_src, A + "\n" + B + "\n")):
        with open(os.path.join(root, p), "w") as fh:
            fh.write(body)
    g("add", keep, drop, rename_src)
    g("commit", "-q", "-m", "base")
    g("tag", "base")
    with open(os.path.join(root, drop), "w") as fh:
        fh.write(B + "\n")
    g("mv", rename_src, rename_dst)
    os.makedirs(os.path.join(root, os.path.dirname(new_flag)), exist_ok=True)
    with open(os.path.join(root, new_flag), "w") as fh:
        fh.write(A + "\n{torn\n")
    g("add", drop, new_flag)
    g("commit", "-q", "-m", "drop a line, rename a shard, add malformed flag shard")
    return root, keep, drop, rename_src, new_flag


# A push whose range leaves a shard's blob unchanged cannot drop that shard's lines, so the
# pre-push lint (rev and base given) reads only the shards that `git diff base rev` names
# (tail_profile REPORT.md: the full read cost 3.1-3.3 s per push on Archmagi).
_root, _keep, _drop, _rename_src, _new_flag = _two_shard_repo()
_read = []
_orig_content, _orig_blob_at = L.content, L.blob_at
L.content = lambda root, rev, path: (_read.append(path), _orig_content(root, rev, path))[1]
L.blob_at = lambda root, rev, path: (_read.append(path), _orig_blob_at(root, rev, path))[1]
try:
    got = L.lint(_root, "HEAD", "base")[0]
    check("rev+base: an unchanged shard is not read", _keep in _read, False)
    check("rev+base: changed, renamed, and newly added code_review/flags shards are all linted",
          sorted({(f[0], f[1]) for f in got}),
          sorted([("NOT_APPEND", _drop), ("NOT_APPEND", _rename_src), ("MALFORMED", _new_flag)]))
    _read.clear()
    L.lint(_root, None, "base")
    check("worktree lint still reads every shard", _keep in _read, True)
finally:
    L.content, L.blob_at = _orig_content, _orig_blob_at
    import shutil
    shutil.rmtree(_root, ignore_errors=True)

def _old_fault_repo():
    """base: shard OLD holds a torn (MALFORMED) line; tip: only shard NEW changes."""
    import subprocess
    import tempfile
    root = tempfile.mkdtemp(prefix="ledger_lint_oldfault_")
    g = lambda *a: subprocess.run(["git", "-C", root, *a], capture_output=True, check=True)  # noqa: E731
    g("init", "-q")
    g("config", "user.email", "selftest@example.invalid")
    g("config", "user.name", "selftest")
    os.makedirs(os.path.join(root, L.SHARD_DIR))
    old, new = L.SHARD_DIR + "/OLD.jsonl", L.SHARD_DIR + "/NEW.jsonl"
    for p, body in ((old, A + "\n{torn\n"), (new, A + "\n")):
        with open(os.path.join(root, p), "w") as fh:
            fh.write(body)
    g("add", old, new)
    g("commit", "-q", "-m", "base")
    g("tag", "base")
    with open(os.path.join(root, new), "a") as fh:
        fh.write(B + "\n")
    g("add", new)
    g("commit", "-q", "-m", "append to NEW only")
    return root, old


# RIMMANDRAKE_LINT_WHOLE_LEDGER_EACH_NIGHT_NOT_AT_PUSH: the push lint reads only changed shards (d5abff26f0), so an
# old MALFORMED or NO_NEWLINE line in an untouched shard is no longer re-reported on unrelated pushes. A push that does
# not touch a shard cannot put a fault in it; the whole-ledger lint runs in the nightly instead, as a nightly_only row.
_root, _old = _old_fault_repo()
try:
    check("an old fault in an untouched shard is not re-reported by the push lint",
          sorted({(f[0], f[1]) for f in L.lint(_root, "HEAD", "base")[0]}), [])
    check("the whole lint (worktree, every shard) still sees the old fault",
          sorted({(f[0], f[1]) for f in L.lint(_root, None, "base")[0]}), [("MALFORMED", _old)])
    check("CLI: omitting --rev (nightly whole-ledger mode) exits 1 on an old fault",
          L.main(["--root", _root, "--base", "base"]), 1)
finally:
    import shutil
    shutil.rmtree(_root, ignore_errors=True)


def _behind_repo():
    """base ("fork"): shard X holds A; "ahead" (origin/main moved on): X gains B; "dropped" (a branch off the fork that
    removes A). The checked revision sits at the fork, behind its base."""
    import subprocess
    import tempfile
    root = tempfile.mkdtemp(prefix="ledger_lint_behind_")
    g = lambda *a: subprocess.run(["git", "-C", root, *a], capture_output=True, check=True)  # noqa: E731
    g("init", "-q")
    g("config", "user.email", "selftest@example.invalid")
    g("config", "user.name", "selftest")
    os.makedirs(os.path.join(root, L.SHARD_DIR))
    shard = L.SHARD_DIR + "/X.jsonl"
    with open(os.path.join(root, shard), "w") as fh:
        fh.write(A + "\n")
    g("add", shard)
    g("commit", "-q", "-m", "fork")
    g("tag", "fork")
    with open(os.path.join(root, shard), "a") as fh:
        fh.write(B + "\n")
    g("commit", "-q", "-am", "origin appends B")
    g("tag", "ahead")
    g("checkout", "-q", "fork")
    with open(os.path.join(root, shard), "w") as fh:
        fh.write("")
    g("commit", "-q", "-am", "a branch drops A")
    g("tag", "dropped")
    g("checkout", "-q", "fork")
    return root, shard


# RIMMANDRAKE_FIX_NIGHTLY_DOOR_C00D1C47F2165: the nightly checked main 00d1c47f2165 while origin/main moved on past it,
# and the lines landed after the checked commit read as NOT_APPEND ("2 findings"). A line the checked revision never
# had was not removed by it: the lint compares against the fork point of the revision and its base.
_root, _shard = _behind_repo()
try:
    check("a worktree behind its base: lines landed on the base after it are no NOT_APPEND",
          sorted({(f[0], f[1]) for f in L.lint(_root, None, "ahead")[0]}), [])
    check("a revision behind its base: lines landed on the base after it are no NOT_APPEND",
          sorted({(f[0], f[1]) for f in L.lint(_root, "fork", "ahead")[0]}), [])
    check("a branch that removed a line of the fork is still NOT_APPEND against a base that moved on",
          sorted({(f[0], f[1]) for f in L.lint(_root, "dropped", "ahead")[0]}), [("NOT_APPEND", _shard)])
    check("CLI: a worktree behind its base exits 0", L.main(["--root", _root, "--base", "ahead"]), 0)
finally:
    import shutil
    shutil.rmtree(_root, ignore_errors=True)

_cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "publish_tree_checks.json"),
                      encoding="utf-8"))
_rows = [c for c in _cfg["checks"] if c["test"] == "src/RimMandrake/Utils/ledger_lint.py"]
check("the nightly runs ledger_lint.py over the whole ledger (one nightly_only row, no --rev)",
      [(bool(str(c.get("nightly_only") or "").strip()), "--rev" in (c.get("args") or ())) for c in _rows],
      [(True, False)])
import publish as _P                                               # noqa: E402
check("the nightly's door list holds the row", ("src/RimMandrake/Utils/ledger_lint.py", ()) in _P.nightly_door_list(
    os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))), True)
check("no door or tip-check selection takes the row (it is no per-push cost)",
      "src/RimMandrake/Utils/ledger_lint.py" in [c["test"] for c in _P.tree_selection(
          os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")), None, _cfg)],
      False)


findings, notes = L.lint()
for n in notes:
    print("note: " + n)
real = ["%s %s:%s %s" % f for f in findings]
check("real ledger is clean (worktree vs origin/main)", real, [])
print("\n%s" % ("FAILED: " + ", ".join(FAIL) if FAIL else "all passed"))
sys.exit(1 if FAIL else 0)
