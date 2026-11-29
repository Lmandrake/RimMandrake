#!/usr/bin/env python3
"""Acceptance check of RIMMANDRAKE_NARROW_DOOR_UNSEEN_READS_SIXTY_EIGHT_RECORDS_TWENTY_KINDS: a test whose record holds
a plain `git ls-files` in the tree is left out by the door when the change only edits files, and runs when the change
adds, deletes or renames a path. Exit 0 holds, 1 fails. It runs the real door_reads.relation and publish.narrow_by_reads
on a scratch git repo; the promise's own test is t_a_listing_is_touched_only_by_a_path_it_gains_or_loses in
src/RimMandrake/Utils/selftest_door_reads.py (page: boundary.md beside this file).
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
sys.dont_write_bytecode = True
import door_reads as DR  # noqa: E402
import publish as P  # noqa: E402


def g(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True, timeout=120).stdout.strip()


def main():
    tmp = tempfile.mkdtemp(prefix="accept-lsfiles-")
    try:
        r = os.path.join(tmp, "repo")
        os.makedirs(r)
        g("init", "-q", "-b", "main", cwd=r)
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
            g("config", k, v, cwd=r)
        for rel, text in (("a.txt", "x\n"), ("t.py", "pass\n")):
            with open(os.path.join(r, rel), "w", encoding="utf-8") as f:
                f.write(text)
        g("add", "-A", cwd=r)
        g("commit", "-q", "-m", "base", cwd=r)
        base = g("rev-parse", "HEAD", cwd=r)
        rec = os.path.join(tmp, "rec")
        with open(rec, "w", encoding="utf-8") as f:
            f.write("R t.py\nC %s\n" % json.dumps({"cwd": ".", "argv": ["git", "ls-files"]}))
        P.RM_ROOT = os.path.join(tmp, "rmroot")
        blobs = DR.tree_blobs(lambda *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True), base)
        DR.keep(os.path.join(P.RM_ROOT, P.DOOR_READS), "t.py", rec, blobs)
        cfg = {"pipeline_files": ["*.py"], "tests": [{"test": "t.py"}]}
        ok = True
        for what, edit, changed, want in (("an edit", lambda: open(os.path.join(r, "a.txt"), "w").write("y\n"),
                                           ["a.txt"], []),
                                          ("an added path", lambda: open(os.path.join(r, "n.txt"), "w").write("n\n"),
                                           ["n.txt"], ["t.py"])):
            edit()
            g("add", "-A", cwd=r)
            g("commit", "-q", "-m", what, cwd=r)
            with contextlib.redirect_stdout(io.StringIO()):
                got = [c["test"] for c in P.narrow_by_reads(r, [{"test": "t.py"}], changed, (base, None), cfg)]
            print("%s %s: the door runs %s (want %s)" % ("ok  " if got == want else "FAIL", what, got, want))
            ok = ok and got == want
            g("reset", "-q", "--hard", base, cwd=r)
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
