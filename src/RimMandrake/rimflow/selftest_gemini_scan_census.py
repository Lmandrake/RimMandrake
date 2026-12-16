#!/usr/bin/env python3
"""selftest_gemini_scan_census.py - the promises of design/specs/2026-12-03-gemini-scan-census/boundary.md.

Each test builds a throwaway git tree (its pipeline_files rows, files, review records and flags) and runs the real
gemini_scan_census.py on it as a subprocess, with CODE_REVIEW_STATUS_ROOT on that tree. Exit 0 when every check passes."""
import atexit
import contextlib
import fnmatch
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(os.path.dirname(HERE), "Utils"))
import selftest_own_dirs as own_dirs  # noqa: E402  (a cut run's temp folder names its owner)
PROG = os.path.join(HERE, "gemini_scan_census.py")
ROWS = "src/RimMandrake/Utils/pipeline_tests.d/pipeline_files"
RECS = "infrastructure/state/code_review"
FAILS = []
CALL_S = 600  # budget: class=call (one census run of a tiny tree; a hung run is the danger)
_TMP = contextlib.ExitStack()
atexit.register(_TMP.close)


def tmpdir(prefix):
    """-> a temp folder that this run removes at its end. A cut run leaves it with its owner marker (own_dir), and the
    reaper's fixture sweep removes it once that process is gone: a gscensus_ folder with an unmerged repo, left by a cut
    run, once failed rm-scratch-reap (2026-12-04)."""
    return _TMP.enter_context(own_dirs.own_dir("gemini_scan_census", prefix=prefix))


def check(ok, what, got=None):
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(what)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write(root, rel, data):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))


def tree(files, globs=("pipe/*",), records=(), flags=(), untracked=()):
    """-> a temp git tree. files: {rel: bytes} (tracked); records: review record dicts; flags: flag record dicts."""
    root = tmpdir("selftest_gscensus_")
    subprocess.run(["git", "init", "-q", root], check=True, timeout=CALL_S)
    for i, g in enumerate(globs):
        write(root, "%s/row%d.json" % (ROWS, i), json.dumps({"glob": g}))
    for rel, data in files.items():
        write(root, rel, data)
    if records:
        write(root, RECS + "/OUTSIDE_REVIEWER.jsonl", "".join(json.dumps(r) + "\n" for r in records))
    if flags:
        write(root, RECS + "/flags/BENCH.jsonl", "".join(json.dumps(r) + "\n" for r in flags))
    subprocess.run(["git", "-C", root, "add", "-A"], check=True, timeout=CALL_S)
    for rel in untracked:
        write(root, rel, b"untracked\n")
    return root


def run(root, *args):
    env = dict(os.environ, CODE_REVIEW_STATUS_ROOT=root)
    p = subprocess.run([sys.executable, PROG, "--root", root] + list(args), capture_output=True, text=True, env=env,
                       timeout=CALL_S)
    return p.returncode, p.stdout, p.stderr


def rec(path, data, seat="OUTSIDE_REVIEWER", reviewer=True, ts="2026-12-03T00:00:00Z", verdict="clean"):
    r = {"path": path, "sha256": sha(data), "seat": seat, "ts": ts, "verdict": verdict, "sha": "abc"}
    if reviewer:
        r["reviewer"] = {"seat": seat, "agent": "outside-reviewer", "kind": "agent"}
    return r


def last_line(out):
    lines = [x for x in out.splitlines() if x.strip()]
    return lines[-1] if lines else ""


def t_a_read_counts_only_at_current_bytes():
    a, b, c, d = b"a = 1\n", b"b = 1\n", b"c = 1\n", b"d = 1\n"
    root = tree({"pipe/a.py": a, "pipe/b.py": b, "pipe/c.py": c, "pipe/d.py": d},
                records=[rec("pipe/a.py", a),                     # read at current bytes
                         rec("pipe/b.py", b"b = 0\n"),            # read at older bytes
                         rec("pipe/c.py", c, seat="BENCH"),       # another seat's read
                         dict(rec("pipe/d.py", d, reviewer=False))])  # old record: seat only
    rc, out, err = run(root)
    check(rc == 1, "a-read-counts-only-at-current-bytes: files left -> exit 1", (rc, err))
    check(last_line(out) == "RESULT: 2 left of 4 matched",
          "a-read-counts-only-at-current-bytes: a and d read; b (old bytes) and c (other seat) left", out)
    rc, out, _ = run(root, "--list")
    left = [x for x in out.splitlines() if x.startswith("pipe/")]
    check(left == ["pipe/b.py", "pipe/c.py"], "a-read-counts-only-at-current-bytes: --list names b and c", left)
    # a record by another seat whose reviewer is OUTSIDE_REVIEWER counts (the recorder is not the reader)
    r = rec("pipe/c.py", c, seat="BENCH")
    r["reviewer"] = {"seat": "OUTSIDE_REVIEWER"}
    root = tree({"pipe/c.py": c}, records=[r])
    rc, out, _ = run(root)
    check(rc == 0 and last_line(out) == "RESULT: 0 left of 1 matched",
          "a-read-counts-only-at-current-bytes: reviewer.seat decides, not the recording seat", (rc, out))


def t_a_flagged_file_is_not_owed():
    flag = {"event": "flag", "path": "pipe/a.py", "seat": "BENCH", "ts": "2026-12-03T00:00:00Z", "why": "x"}
    root = tree({"pipe/a.py": b"a\n", "pipe/b.py": b"b\n"}, flags=[flag])
    rc, out, _ = run(root)
    check(rc == 1 and last_line(out) == "RESULT: 1 left of 2 matched", "a-flagged-file-is-not-owed: a flagged", out)
    check("flagged 1" in out, "a-flagged-file-is-not-owed: the flagged count is printed", out)
    unflag = dict(flag, event="unflag", ts="2026-12-03T01:00:00Z")
    root = tree({"pipe/a.py": b"a\n", "pipe/b.py": b"b\n"}, flags=[flag, unflag])
    rc, out, _ = run(root)
    check(last_line(out) == "RESULT: 2 left of 2 matched", "a-flagged-file-is-not-owed: an unflag returns it", out)


def t_only_tracked_matched_files_count():
    root = tree({"pipe/a.py": b"a\n", "other/b.py": b"b\n"}, untracked=["pipe/new.py"])
    rc, out, _ = run(root)
    check(last_line(out) == "RESULT: 1 left of 1 matched",
          "only-tracked-matched-files-count: unmatched and untracked files are out", out)

    # A merge can leave several index entries for the same tracked path.
    oid = subprocess.check_output(["git", "-C", root, "rev-parse", ":pipe/a.py"], text=True,
                                  timeout=CALL_S).strip()
    index = "0 " + "0" * len(oid) + "\tpipe/a.py\n"
    index += "".join("100644 %s %d\tpipe/a.py\n" % (oid, stage) for stage in (1, 2, 3))
    subprocess.run(["git", "-C", root, "update-index", "--index-info"], input=index, text=True,
                   check=True, timeout=CALL_S)
    rc, out, err = run(root, "--list")
    left = [line for line in out.splitlines() if line.startswith("pipe/")]
    check(rc == 1 and last_line(out) == "RESULT: 1 left of 1 matched" and left == ["pipe/a.py"],
          "only-tracked-matched-files-count: an unmerged path counts once", (rc, out, err))


def t_zero_left_is_exit_zero():
    a = b"a\n"
    root = tree({"pipe/a.py": a}, records=[rec("pipe/a.py", a)])
    rc, out, _ = run(root)
    check(rc == 0 and last_line(out) == "RESULT: 0 left of 1 matched", "zero-left-is-exit-zero", (rc, out))
    # --ext narrows: the .md left does not count under --ext .py
    root = tree({"pipe/a.py": a, "pipe/p.md": b"page\n"}, records=[rec("pipe/a.py", a)])
    rc, out, _ = run(root, "--ext", ".py")
    check(rc == 0 and last_line(out) == "RESULT: 0 left of 1 matched", "zero-left-is-exit-zero: --ext .py narrows",
          (rc, out))
    rc, out, _ = run(root)
    check(rc == 1 and last_line(out) == "RESULT: 1 left of 2 matched", "zero-left-is-exit-zero: unnarrowed, 1 left",
          (rc, out))


def t_could_not_look_is_exit_two():
    # a records shard that does not parse
    root = tree({"pipe/a.py": b"a\n"})
    write(root, RECS + "/OUTSIDE_REVIEWER.jsonl", "{not json\n")
    rc, out, err = run(root)
    check(rc == 2 and "COULD NOT LOOK:" in out + err and "RESULT:" not in out,
          "could-not-look-is-exit-two: unreadable records", (rc, out, err))
    # a flag shard that does not parse
    root = tree({"pipe/a.py": b"a\n"})
    write(root, RECS + "/flags/BENCH.jsonl", "{not json\n")
    rc, out, err = run(root)
    check(rc == 2 and "COULD NOT LOOK:" in out + err, "could-not-look-is-exit-two: unreadable flags", (rc, out, err))
    # no pipeline_files folder
    root = tree({"pipe/a.py": b"a\n"}, globs=())
    rc, out, err = run(root)
    check(rc == 2 and "COULD NOT LOOK:" in out + err, "could-not-look-is-exit-two: no globs folder", (rc, out, err))
    # not a git tree
    root = tmpdir("selftest_gscensus_nogit_")
    write(root, ROWS + "/row0.json", json.dumps({"glob": "pipe/*"}))
    rc, out, err = run(root)
    check(rc == 2 and "COULD NOT LOOK:" in out + err, "could-not-look-is-exit-two: git cannot list", (rc, out, err))
    # a tracked matched file deleted from disk
    root = tree({"pipe/a.py": b"a\n"})
    os.remove(os.path.join(root, "pipe/a.py"))
    rc, out, err = run(root)
    check(rc == 2 and "COULD NOT LOOK:" in out + err and "pipe/a.py" in out + err,
          "could-not-look-is-exit-two: a matched file's bytes cannot be read", (rc, out, err))


def t_the_list_puts_code_first():
    files = {"pipe/z.json": b"{}\n", "pipe/a.md": b"p\n", "pipe/b.py": b"b\n", "pipe/c.timer": b"t\n",
             "pipe/d.txt": b"x\n", "pipe/e.jsonl": b"\n", "pipe/f": b"#!/bin/sh\n", "pipe/a.sh": b"s\n"}
    root = tree(files)
    rc, out, _ = run(root, "--list")
    left = [x for x in out.splitlines() if x.startswith("pipe/")]
    want = ["pipe/a.sh", "pipe/b.py", "pipe/c.timer", "pipe/f", "pipe/a.md", "pipe/e.jsonl", "pipe/z.json",
            "pipe/d.txt"]
    check(left == want, "the-list-puts-code-first: code and units, pages, data, other", left)


def t_tweak_unread_csharp_files_join_the_census():
    cs = b"public class M {}\n"
    receipt = json.dumps({"schema": 1, "id": "r1", "mod": "Example", "subject": "Fix",
                          "paths": ["src/RimMandrake/Example/Source/M.cs"], "reads": [],
                          "unread": ["src/RimMandrake/Example/Source/M.cs"], "offline": {}})
    a = b"a = 1\n"
    files = {
        "pipe/a.py": a,
        "src/RimMandrake/Example/Source/M.cs": cs,
        "design/concepts/Example/version/tweaks/r1.json": receipt,
    }
    root = tree(files, records=[rec("pipe/a.py", a)])
    rc, out, err = run(root, "--list")
    check(rc == 1 and "src/RimMandrake/Example/Source/M.cs" in out.splitlines()
          and last_line(out) == "RESULT: 1 left of 2 matched",
          "tweak-unread-csharp-files-join-the-census: unread Tweak C# file is left", (rc, out, err))
    old = tree(files, records=[rec("pipe/a.py", a),
                               rec("src/RimMandrake/Example/Source/M.cs", b"public class Old {}\n", seat="BENCH")])
    rc, out, err = run(old, "--list")
    check(rc == 1 and "src/RimMandrake/Example/Source/M.cs" in out.splitlines()
          and last_line(out) == "RESULT: 1 left of 2 matched",
          "tweak-unread-csharp-files-join-the-census: an older read leaves the file listed", (rc, out, err))
    # Once any reviewer reads it at its current bytes, it leaves the count.
    root2 = tree(files, records=[rec("pipe/a.py", a), rec("src/RimMandrake/Example/Source/M.cs", cs, seat="BENCH")])
    rc2, out2, err2 = run(root2, "--list")
    check(rc2 == 0 and last_line(out2) == "RESULT: 0 left of 2 matched",
          "tweak-unread-csharp-files-join-the-census: read at current bytes exits 0", (rc2, out2, err2))


def t_glob_matching_is_one_pass_per_file():
    """Matching the tracked files against the pipeline globs costs one compiled-pattern test per file, not one
    fnmatch per (file, glob): on the live repo (84,827 tracked files x 506 globs) the pair loop made 41.9M fnmatch
    calls and took ~9 of the census's ~9.4 s (waste read 311, 2026-12-16)."""
    files = {"pipe%d/f%d.py" % (g, i): b"x\n" for g in range(20) for i in range(5)}
    files.update({"other/o%d.py" % i: b"o\n" for i in range(50)})
    files.update({
        "other/pipe0/f0.py": b"unanchored\n",   # must not match pipe0/* (catches .search() on fnmatch.translate)
        "exact/a.py": b"exact\n",               # matches exact/a.py
        "exact/axpy": b"dot\n",                 # must not match exact/a.py (catches unescaped regex '.')
        "wild/f0a.py": b"wild\n",               # matches wild/f[0-1]?.py
        "wild/f2a.py": b"nowild\n",             # must not match wild/f[0-1]?.py
    })
    globs = ["pipe%d/*" % g for g in range(20)] + ["exact/a.py", "wild/f[0-1]?.py"]
    root = tree(files, globs=globs)
    want = sorted(p for p in files if any(fnmatch.fnmatch(p, g) for g in globs))
    code = ("import fnmatch,json,os,sys;sys.path[:0]=[%r];n=[0];o=fnmatch.fnmatchcase\n"
            "def c(*a):\n n[0]+=1;return o(*a)\n"
            "fnmatch.fnmatchcase=c;import gemini_scan_census as G;r=G.census(%r)\n"
            "print(json.dumps([n[0], sorted(r['matched'])]))" % (HERE, root))
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=CALL_S,
                       env=dict(os.environ, CODE_REVIEW_STATUS_ROOT=root))
    try:
        got = json.loads(p.stdout) if p.returncode == 0 else None
    except ValueError:
        got = None
    tracked_n = len(files) + len(globs)
    check(got is not None and got[1] == want and got[0] <= 2 * tracked_n,
          "glob-matching-is-one-pass-per-file: exact fnmatch parity (%d matched) with at most two fnmatchcase calls per tracked file (one is the Tweak receipt glob)"
          % len(want),
          (p.returncode, got[0] if got else p.stdout, sorted(set(got[1]) ^ set(want)) if got else None,
           p.stderr[-400:]))


def main():
    for fn in (t_a_read_counts_only_at_current_bytes, t_a_flagged_file_is_not_owed, t_only_tracked_matched_files_count,
               t_zero_left_is_exit_zero, t_could_not_look_is_exit_two, t_the_list_puts_code_first,
               t_tweak_unread_csharp_files_join_the_census,
               t_glob_matching_is_one_pass_per_file):
        try:
            fn()
        except Exception as e:  # a crash in one test is a FAIL of that test, and the others still run
            check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    print("RESULT: %s (%d failed)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
