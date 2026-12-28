#!/usr/bin/env python3
"""Selftest of the door's read records (door_reads.py, door_reads_hook/, publish.py narrow_by_reads).
Page: design/specs/2026-11-26-door-reads/boundary.md. One test per promise, named as the promise.

    python3 selftest_door_reads.py        exit 0 all green, 1 a red
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import door_reads as DR  # noqa: E402
import publish as P  # noqa: E402
import time_budget  # noqa: E402

FAILS = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        FAILS.append(what)


def g(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def repo(tmp):
    r = os.path.join(tmp, "repo")
    os.makedirs(r)
    g("init", "-q", "-b", "main", cwd=r)
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
        g("config", k, v, cwd=r)
    return r


def commit(r, msg):
    g("add", "-A", cwd=r)
    g("commit", "-q", "-m", msg, cwd=r)
    return g("rev-parse", "HEAD", cwd=r)


def hooked(r, script, rec, extra_env=None):
    """Run python `script` (a path in r) under the hook, cwd r. -> CompletedProcess."""
    env = DR.hook_env(dict(os.environ, **(extra_env or {})), r, rec)
    return subprocess.run([sys.executable, script], cwd=r, env=env, capture_output=True, text=True,
                          timeout=time_budget.CALL_S)


PROBE = r'''
import glob, os, subprocess, sys
sys.path.insert(0, "lib")
open("data/a.txt").read()
import mod_b
os.listdir("listed")
glob.glob("globbed/*.md")
subprocess.run([sys.executable, "-c", "open('data/child.txt').read()"], check=True)
subprocess.run(["git", "show", "HEAD:data/shown.txt"], capture_output=True)
subprocess.run(["git", "-C", sys.argv[1], "status"], capture_output=True)       # outside the tree: reads nothing of it
subprocess.run(["true"])
open("data/missing.txt") if os.path.exists("data/missing.txt") else None
'''


def t_records_what_a_test_reads(tmp):
    r = repo(tmp)
    for rel in ("data/a.txt", "data/child.txt", "data/shown.txt", "listed/x", "globbed/y.md"):
        write(r, rel, "x\n")
    write(r, "lib/mod_b.py", "B = 1\n")
    write(r, "probe.py", PROBE)
    commit(r, "base")
    outside = os.path.join(tmp, "outside")
    os.makedirs(outside)
    g("init", "-q", cwd=outside)
    rec = os.path.join(tmp, "rec")
    p = subprocess.run([sys.executable, "probe.py", outside], cwd=r, env=DR.hook_env(dict(os.environ), r, rec),
                       capture_output=True, text=True, timeout=time_budget.CALL_S)
    got = DR.parse(rec)
    want = {"probe.py", "data/a.txt", "lib/mod_b.py", "data/child.txt", "data/shown.txt"}
    check(p.returncode == 0 and want <= got["files"],
          "records-what-a-test-reads: files opened, imported, read by a hooked child and by git show (%s; %s)"
          % (sorted(want - got["files"]), p.stderr.strip()[-200:]))
    check({"listed", "globbed"} <= got["dirs"], "records-what-a-test-reads: folders listed (%s)" % sorted(got["dirs"]))
    check(not got["unknown"], "records-what-a-test-reads: a git child outside the tree and `true` hide nothing (%s)"
          % got["unknown"])
    # a git child started in a subfolder reads its `-- paths` relative to that subfolder; a `rev:path` stays rooted
    sub = os.path.join(tmp, "subrec")
    with open(sub, "w", encoding="utf-8") as f:
        f.write("C %s\n" % json.dumps({"cwd": "lib", "argv": ["git", "log", "--", "mod_b.py"]}))
        f.write("C %s\n" % json.dumps({"cwd": "lib", "argv": ["git", "show", "HEAD:data/shown.txt"]}))
        f.write("C %s\n" % json.dumps({"cwd": "lib", "argv": ["git", "show", "HEAD:./here.py"]}))
        f.write("C %s\n" % json.dumps({"cwd": "lib", "argv": ["git", "show", ":staged/a.txt"]}))
        f.write("C %s\n" % json.dumps({"cwd": "lib", "argv": ["git", "show", ":0:staged/b.txt"]}))
        f.write("C %s\n" % json.dumps({"cwd": "lib", "argv": ["git", "hash-object", "-w", "hashed.txt"]}))
        f.write("C %s\n" % json.dumps({"cwd": ".", "argv": ["git", "hash-object", "-w", "--stdin"]}))
        f.write("C %s\n" % json.dumps({"cwd": ".", "argv": ["git", "check-ignore", "-q", "--no-index", "sub/deep/x.txt"]}))
    sg = DR.parse(sub)
    want_sg = {"lib/mod_b.py", "data/shown.txt", "lib/here.py", "staged/a.txt", "staged/b.txt", "lib/hashed.txt",
               ".gitignore", "sub/.gitignore", "sub/deep/.gitignore", "sub/deep/x.txt"}
    check(want_sg <= sg["files"] and "mod_b.py" not in sg["files"] and not sg["unknown"],
          "records-what-a-test-reads: subfolder `-- paths`, `rev:./path`, `:path`, `hash-object`, `check-ignore` (%s; %s)"
          % (sorted(want_sg - sg["files"]), sg["unknown"]))
    # a child that reads only the machine's state, never a file of the tree: systemctl's query verbs, journalctl
    st = os.path.join(tmp, "staterec")
    with open(st, "w", encoding="utf-8") as f:
        for argv in (["systemctl", "--user", "show", "-p", "ActiveState", "--value", "rm-x.service"],
                     ["systemctl", "--user", "is-active", "rm-x.timer"], ["journalctl", "--user", "-u", "rm-x", "-n", "5"],
                     ["/home/x/.config/waypoint/waypoint", "machine"]):
            f.write("C %s\n" % json.dumps({"cwd": ".", "argv": argv}))
    st_unknown = DR.parse(st)["unknown"]
    check(not st_unknown, "records-what-a-test-reads: systemctl show/is-active, journalctl and `waypoint machine` read no file of the tree (%s)"
          % st_unknown)
    for argv in (["systemctl", "--user", "start", "rm-x.service"], ["systemctl", "--user", "link", "./rm-x.service"],
                 ["systemctl", "--user", "show", "./rm-x.service"], ["journalctl", "--file", "logs/x.journal"], ["journalctl", "-D", "logs"],
                 ["journalctl", "--directory=logs"], ["journalctl", "--root", "img"], ["journalctl", "--image=x.raw"],
                 ["waypoint", "list"], ["waypoint"], ["waypoint", "machine", "data/a.txt"]):
        one = os.path.join(tmp, "onerec")
        with open(one, "w", encoding="utf-8") as f:
            f.write("C %s\n" % json.dumps({"cwd": ".", "argv": argv}))
        check(DR.parse(one)["unknown"], "a-read-the-hook-cannot-see-is-unknown: %s may read or run the tree (%s)"
              % (" ".join(argv), DR.parse(one)))
    top = os.path.join(tmp, "toprec")
    with open(top, "w", encoding="utf-8") as f:
        f.write("C %s\n" % json.dumps({"cwd": ".", "argv": ["git", "log", "--", "."]}))
    check(DR.parse(top)["unknown"], "a-read-the-hook-cannot-see-is-unknown: git log -- . names the whole tree (%s)"
          % DR.parse(top))
    check(DR.hook_env({}, r, rec)["PYTHONPATH"].split(os.pathsep)[0] == DR.HOOK_DIR,
          "records-what-a-test-reads: the hook is first on PYTHONPATH")
    q = subprocess.run([sys.executable, "-c", "open('data/a.txt').read()"], cwd=r, capture_output=True, text=True,
                       env=dict(os.environ, PYTHONPATH=DR.HOOK_DIR), timeout=time_budget.CALL_S)
    check(q.returncode == 0 and q.stderr == "", "records-what-a-test-reads: without RM_DOOR_READS the hook does nothing")
    # threads: the hook's re-entry guard was one flag for the process, so a read in one thread while another thread was
    # inside the hook went unrecorded (measured 2026-11-26: 8 threads, 361 of 400 reads lost; 1 thread, 0)
    for i in range(200):
        write(r, "many/f%d.txt" % i, "x\n")
    write(r, "threads.py", "import concurrent.futures\n"
          "def rd(i):\n    with open('many/f%d.txt' % i) as f:\n        f.read()\n"
          "with concurrent.futures.ThreadPoolExecutor(8) as ex:\n    list(ex.map(rd, range(200)))\n")
    trec = os.path.join(tmp, "trec")
    p = hooked(r, "threads.py", trec)
    lost = [i for i in range(200) if "many/f%d.txt" % i not in DR.parse(trec)["files"]]
    check(p.returncode == 0 and not lost, "records-what-a-test-reads: reads in 8 threads at once are each recorded "
          "(%d of 200 lost; %s)" % (len(lost), p.stderr.strip()[-200:]))


def t_a_read_the_hook_cannot_see_is_unknown(tmp):
    r = repo(tmp)
    write(r, "a.txt", "x\n")
    cases = {
        "a Python child without the hook": "import subprocess, sys\nsubprocess.run([sys.executable, '-c', '1'], env={'PATH': '/usr/bin'})\n",
        "a Python child that skips it (-I)": "import subprocess, sys\nsubprocess.run([sys.executable, '-I', '-c', '1'])\n",
        "a Python child without the read root": "import os, subprocess, sys\n"
        "env = dict(os.environ)\ndel env['RM_DOOR_READS_ROOT']\n"
        "subprocess.run([sys.executable, '-c', \"open('a.txt').read()\"], env=env, check=True)\n",
        "a Python child with a different read root": "import os, subprocess, sys\n"
        "env = dict(os.environ, RM_DOOR_READS_ROOT='/dev')\n"
        "subprocess.run([sys.executable, '-c', \"open('a.txt').read()\"], env=env, check=True)\n",
        # -s prints each file's blob: a listing of the contents, not of the names
        "git ls-files -s in the tree": "import subprocess\nsubprocess.run(['git', 'ls-files', '-s'], capture_output=True)\n",
        "git ls-files --others in the tree": "import subprocess\nsubprocess.run(['git', 'ls-files', '--others'], "
                                             "capture_output=True)\n",
        "git ls-files with a magic pathspec": "import subprocess\nsubprocess.run(['git', 'ls-files', '--', "
                                              "':(exclude)a.txt'], capture_output=True)\n",
        # an exclude pathspec reads every path but the one it names
        "git log with a magic pathspec": "import subprocess\nsubprocess.run(['git', 'log', '--oneline', '--', "
                                         "':(exclude)a.txt'], capture_output=True)\n",
        "a shell child in the tree": "import subprocess\nsubprocess.run('cat a.txt', shell=True, capture_output=True)\n",
        "a clone of the tree": "import subprocess, sys, tempfile\nsubprocess.run(['git', 'clone', '-q', '.', tempfile.mkdtemp()])\n",
        # git verbs that take their paths on stdin: the argv names none of what they read
        "git cat-file --batch in the tree": "import subprocess\nsubprocess.run(['git', 'cat-file', '--batch'], "
                                            "input='HEAD:a.txt\\n', capture_output=True, text=True)\n",
        "git hash-object --stdin-paths in the tree": "import subprocess\nsubprocess.run(['git', 'hash-object', "
                                                     "'--stdin-paths'], input='a.txt\\n', capture_output=True, text=True)\n",
        "git check-ignore --stdin in the tree": "import subprocess\nsubprocess.run(['git', 'check-ignore', '--stdin'], "
                                                "input='a.txt\\n', capture_output=True, text=True)\n",
        "git show HEAD with no path in the tree": "import subprocess\nsubprocess.run(['git', 'show', '--name-only', "
                                                  "'HEAD'], capture_output=True)\n",
        "git show HEAD: root tree in the tree": "import subprocess\nsubprocess.run(['git', 'show', 'HEAD:'], "
                                                "capture_output=True)\n",
        # an empty pathspec after `--` is the whole tree, as no `--` is
        "git log -- with no path in the tree": "import subprocess\nsubprocess.run(['git', 'log', '--oneline', '--'], "
                                               "capture_output=True)\n",
    }
    for i, (name, src) in enumerate(cases.items()):
        write(r, "c%d.py" % i, src)
    commit(r, "base")
    blobs = DR.tree_blobs(lambda *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True), "HEAD")
    store = os.path.join(tmp, "store")
    for i, name in enumerate(cases):
        rec = os.path.join(tmp, "rec%d" % i)
        hooked(r, "c%d.py" % i, rec)
        DR.keep(store, "c%d.py" % i, rec, blobs)
        ans, why = DR.relation(store, "c%d.py" % i, {"other.py"}, blobs)
        check(ans == "unknown", "a-read-the-hook-cannot-see-is-unknown: %s -> %s (%s)" % (name, ans, why))


def t_an_untouched_test_is_left_out(tmp):
    r = repo(tmp)
    write(r, "t.py", "open('lib.py').read()\nimport os\nos.listdir('d')\n")
    write(r, "lib.py", "x = 1\n")
    write(r, "other.py", "y = 1\n")
    write(r, "d/one.txt", "1\n")
    commit(r, "base")
    blobs = DR.tree_blobs(lambda *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True), "HEAD")
    store, rec = os.path.join(tmp, "store"), os.path.join(tmp, "rec")
    hooked(r, "t.py", rec)
    DR.keep(store, "t.py", rec, blobs)
    for changed, want in (({"other.py"}, "not touched"), ({"lib.py"}, "touched"), ({"t.py"}, "touched"),
                          ({"d/two.txt"}, "touched"), ({"e/two.txt"}, "not touched")):
        ans, why = DR.relation(store, "t.py", changed, blobs)
        check(ans == want, "an-untouched-test-is-left-out: a change to %s -> %s (%s)" % (sorted(changed)[0], ans, why))
    # a new subfolder of a listed folder is a new entry in that folder's listing: a glob of specs/*/page.md, or a walk,
    # sees the file in it (2026-11-27: the records of selftest_boundary_check.py and selftest_codex_lane.py list
    # design/specs, and a new design/specs/<date>-x/boundary.md read "not touched")
    write(r, "g.py", "import glob\nfor p in glob.glob('specs/*/page.md'):\n    open(p).read()\n")
    write(r, "specs/old/page.md", "1\n")
    commit(r, "glob")
    blobs = DR.tree_blobs(lambda *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True), "HEAD")
    grec = os.path.join(tmp, "grec")
    hooked(r, "g.py", grec)
    DR.keep(store, "g.py", grec, blobs)
    for changed, want in (({"specs/new/page.md"}, "touched"), ({"specs/old/page.md"}, "touched"),
                          ({"specs/old/deeper/z.md"}, "not touched"), ({"other.py"}, "not touched")):
        ans, why = DR.relation(store, "g.py", changed, blobs)
        check(ans == want, "an-untouched-test-is-left-out: a test that globbed specs/*/page.md, a change to %s -> %s (%s)"
              % (sorted(changed)[0], ans, why))


FMT = DR.FORMAT


def t_a_folder_gains_an_entry_only_by_an_added_path(tmp):
    """A folder listed higher up gains an entry only when the change adds (or deletes) a path in a folder new there. An
    edit to a file that exists does not, and a newer record's listing of the folder decides over an older one's
    (2026-12-15, Archmagi's door: the one-record file of 2026-11-27 of selftest_list_dispatch.py listed design/concepts
    without Ignition, so every edit to design/concepts/Ignition/journal.md selected it; 9,296 such selections,
    66,718 check-s in the door log of 12-03..12-16)."""
    name = "a-folder-gains-an-entry-only-by-an-added-path"
    store, test = os.path.join(tmp, "store"), "lister.py"
    old = {"format": FMT, "test": test, "files": {"legacy_only.py": "1"},
           "dirs": {"design/concepts": ["Contagion"]}, "lists": [], "git_paths": [], "unknown": []}
    os.makedirs(store)
    with open(DR._path(store, test), "w", encoding="utf-8") as f:       # the one-record file of before 2026-11-27
        json.dump(old, f)
    blobs = ({"legacy_only.py": "1"}, {})
    edit, new = "design/concepts/Ignition/journal.md", "design/concepts/Fresh/journal.md"
    for changed, names, want in (({edit}, set(), "not touched"),       # an edit: the folder Ignition is not new
                                 ({edit}, {edit}, "touched"),           # added, and the only listing lacks Ignition
                                 ({edit}, None, "touched")):            # the caller cannot tell: as if added
        ans, why = DR.relation(store, test, changed, blobs, listed=names)
        check(ans == want, "%s: relation, %s %s -> %s (%s)" % (name, edit, "unknown" if names is None else
                                                                 ("added" if names else "edited"), ans, why))
        got = DR.observed_input(store, test, changed, changed if names is None else names)
        check((got is not None) == (want == "touched"), "%s: observed_input, %s %s -> %s" % (
            name, edit, "unknown" if names is None else ("added" if names else "edited"), got))
    # a newer record lists design/concepts with Ignition in it: the older listing no longer says Ignition is new, while
    # reads recorded only in the older one-record file still count as observed inputs
    rec = os.path.join(tmp, "rec")
    with open(rec, "w", encoding="utf-8") as f:
        f.write("D design/concepts\n")
    kept1, _ = DR.keep(store, test, rec, ({}, {"design/concepts": ["Contagion", "Ignition"]}))
    got_old = DR.observed_input(store, test, {"legacy_only.py"}, set())
    check(got_old == "it read legacy_only.py",
          "%s: observed_input still reads older one-record file alongside a newer record -> %s" % (name, got_old))
    for changed, want in ((edit, None), (new, "it listed design/concepts, which gains Fresh")):
        got = DR.observed_input(store, test, {changed}, {changed})
        check(got == want, "%s: a newer record listed Ignition; observed_input, %s added -> %s (want %s)"
              % (name, changed, got, want))
    # a still-newer record that does not list design/concepts leaves kept1 as the newest record listing that folder
    rec2 = os.path.join(tmp, "rec2")
    with open(rec2, "w", encoding="utf-8") as f:
        f.write("R other.py\n")
    kept2, _ = DR.keep(store, test, rec2, ({"other.py": "1"}, {}))
    st1 = os.stat(kept1)
    os.utime(kept2, ns=(st1.st_atime_ns, st1.st_mtime_ns + 1_000_000_000))
    for changed, want in ((edit, None), (new, "it listed design/concepts, which gains Fresh")):
        got = DR.observed_input(store, test, {changed}, {changed})
        check(got == want,
              "%s: newest record does not list design/concepts; observed_input, %s added -> %s (want %s)"
              % (name, changed, got, want))


def t_a_record_of_other_code_decides_nothing(tmp):
    r = repo(tmp)
    write(r, "t.py", "import sys\nsys.path.insert(0, '.')\nimport lib\nopen('data.json').read()\n")
    write(r, "lib.py", "x = 1\n")
    write(r, "data.json", "{}\n")
    commit(r, "base")
    blobs = DR.tree_blobs(lambda *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True), "HEAD")
    store, rec = os.path.join(tmp, "store"), os.path.join(tmp, "rec")
    hooked(r, "t.py", rec)
    DR.keep(store, "t.py", rec, blobs)
    write(r, "data.json", '{"a": 1}\n')
    commit(r, "data moves")
    b2 = DR.tree_blobs(lambda *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True), "HEAD")
    ans, why = DR.relation(store, "t.py", {"other.py"}, b2)
    check(ans == "not touched", "a-record-of-other-code-decides-nothing: data it read moved on main, the code did not: "
                                "the record still decides (%s, %s)" % (ans, why))
    write(r, "lib.py", "x = 2\n")
    commit(r, "code moves")
    b3 = DR.tree_blobs(lambda *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True), "HEAD")
    ans, why = DR.relation(store, "t.py", {"other.py"}, b3)
    check(ans == "unknown" and "lib.py" in why,
          "a-record-of-other-code-decides-nothing: a .py file it ran moved on main: unknown (%s, %s)" % (ans, why))
    check(DR.relation(os.path.join(tmp, "none"), "t.py", {"x"}, b3)[0] == "unknown",
          "a-record-of-other-code-decides-nothing: no record is unknown")
    os.makedirs(os.path.join(tmp, "bad"))
    with open(DR._path(os.path.join(tmp, "bad"), "t.py"), "w") as f:
        f.write("{torn")
    check(DR.relation(os.path.join(tmp, "bad"), "t.py", {"x"}, b3)[0] == "unknown",
          "a-record-of-other-code-decides-nothing: a torn record is unknown")


def t_a_tree_that_never_landed_hides_no_record(tmp):
    """Publishes in the line overwrite one record per test with the blobs of their own trees, landed or not (46 % of
    the door's selected runs read "another version", publish_line.md 2026-11-27). A record of the base's code must
    still decide after a record of another tree is kept; the store keeps a bounded number of trees per test."""
    r = repo(tmp)
    write(r, "t.py", "import sys\nsys.path.insert(0, '.')\nimport lib\n")
    write(r, "lib.py", "x = 1\n")
    base = commit(r, "base")
    tb = lambda: DR.tree_blobs(lambda *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True),
                               "HEAD")
    b1 = tb()
    store, rec = os.path.join(tmp, "store"), os.path.join(tmp, "rec")
    hooked(r, "t.py", rec)
    DR.keep(store, "t.py", rec, b1)
    write(r, "lib.py", "x = 2\n")
    commit(r, "a tree that never lands")
    hooked(r, "t.py", rec)
    DR.keep(store, "t.py", rec, tb())
    ans, why = DR.relation(store, "t.py", {"other.py"}, b1)
    check(ans == "not touched", "a-tree-that-never-landed-hides-no-record: the base's record still decides after "
                                "another tree's record is kept (%s, %s)" % (ans, why))
    ans, why = DR.relation(store, "t.py", {"lib.py"}, b1)
    check(ans == "touched", "a-tree-that-never-landed-hides-no-record: a change to what the base's record read "
                            "touches the test (%s, %s)" % (ans, why))
    for i in range(DR.TREES + 3):
        write(r, "lib.py", "x = %d\n" % (10 + i))
        commit(r, "tree %d" % i)
        hooked(r, "t.py", rec)
        DR.keep(store, "t.py", rec, tb())
    kept = DR.records(store, "t.py")
    check(len(kept) == DR.TREES, "a-tree-that-never-landed-hides-no-record: the store keeps the newest %d trees of a "
                                 "test (%d kept)" % (DR.TREES, len(kept)))
    ans, why = DR.relation(store, "t.py", {"other.py"}, tb())
    check(ans == "not touched", "a-tree-that-never-landed-hides-no-record: the newest tree's record decides (%s, %s)"
                                % (ans, why))


HUB = "def use_a():\n    import leaf_a\n    return leaf_a.A\n\n\ndef use_b():\n    import leaf_b\n    return leaf_b.B\n"
TEST = r'''import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hub
with open(os.environ["DOOR_PROBE_LOG"], "a") as f:
    f.write("%s\n" % os.path.basename(__file__))
assert hub.use_{x}() == 1
print("ok")
'''


def t_the_door_runs_only_the_tests_a_change_touches(tmp):
    """In legacy mode two pipeline tests share a hub that imports each leaf lazily.
    The import closure ties both tests to both leaves.
    The first door run has no records and runs both; after it, a change to leaf_b runs only the test that loads it, and
    a change to the hub runs both."""
    r = repo(tmp)
    write(r, "pipe/hub.py", HUB)
    write(r, "pipe/leaf_a.py", "A = 1\n")
    write(r, "pipe/leaf_b.py", "B = 1\n")
    write(r, "pipe/t_a.py", TEST.replace("{x}", "a"))
    write(r, "pipe/t_b.py", TEST.replace("{x}", "b"))
    cfg = {"timeout_s": 120, "pipeline_files": ["pipe/*.py"], "tests": [{"test": "pipe/t_a.py"}, {"test": "pipe/t_b.py"}]}
    commit(r, "base")
    log = os.path.join(tmp, "ran.log")
    os.environ["DOOR_PROBE_LOG"] = log
    old_root, P.RM_ROOT = P.RM_ROOT, os.path.join(tmp, "rmroot")

    def door(changed):
        if os.path.exists(log):
            os.unlink(log)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), patch.dict(os.environ, {P.LEGACY_PIPELINE_SELECTION: "1"}):
            P._run_pipeline_checks(r, changed, cfg, base=(g("rev-parse", "HEAD", cwd=r), None))
        ran = sorted(open(log).read().split()) if os.path.exists(log) else []
        return ran, buf.getvalue()
    try:
        static = sorted(c["test"] for c in P.pipeline_selection(r, ["pipe/leaf_b.py"], cfg))
        check(static == ["pipe/t_a.py", "pipe/t_b.py"], "the-door-runs-only-the-tests-a-change-touches: sanity: the import "
                                              "closure names both tests for leaf_b (%s)" % static)
        ran, out = door(["pipe/leaf_b.py"])
        check(ran == ["t_a.py", "t_b.py"], "the-door-runs-only-the-tests-a-change-touches: with no record, both run "
                                           "(%s)" % ran)
        ran, out = door(["pipe/leaf_b.py"])
        check(ran == ["t_b.py"] and "1 left out" in out,
              "the-door-runs-only-the-tests-a-change-touches: a leaf_b change runs t_b only (%s; %r)"
              % (ran, out.strip()[-200:]))
        with patch.dict(cfg["tests"][0], {"inputs": ["pipe/leaf_*.py"]}):
            ran, out = door(["pipe/leaf_b.py"])
        check(ran == ["t_a.py", "t_b.py"],
              "the-door-runs-only-the-tests-a-change-touches: an explicit inputs glob keeps t_a despite its reads (%s)"
              % ran)
        ran, out = door(["pipe/hub.py"])
        check(ran == ["t_a.py", "t_b.py"], "the-door-runs-only-the-tests-a-change-touches: a hub change runs both (%s)"
              % ran)
        write(r, "pipe/leaf_a.py", "A = 1\nimport leaf_b\n")     # leaf_a now loads leaf_b: its old record is of other code
        commit(r, "leaf_a imports leaf_b")
        ran, out = door(["pipe/leaf_b.py"])
        check(ran == ["t_a.py", "t_b.py"], "the-door-runs-only-the-tests-a-change-touches: after leaf_a changed on "
                                           "main, t_a's old record decides nothing and t_a runs (%s)" % ran)
        ran, out = door(["pipe/leaf_b.py"])
        check(ran == ["t_a.py", "t_b.py"], "the-door-runs-only-the-tests-a-change-touches: t_a's new record reads "
                                           "leaf_b, so it runs for a leaf_b change (%s)" % ran)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sel = P.narrow_by_reads(r, [{"test": "pipe/t_a.py"}], ["pipe/leaf_b.py"], (None, "no origin/main here"), cfg)
        check(sel == [{"test": "pipe/t_a.py"}] and "not used" in buf.getvalue(),
              "the-door-runs-only-the-tests-a-change-touches: no base to read: every named test runs, said aloud")
    finally:
        P.RM_ROOT = old_root
        os.environ.pop("DOOR_PROBE_LOG", None)


LISTER = r'''
import subprocess
subprocess.run(["git", "ls-files"], capture_output=True)
'''


def t_a_listing_is_touched_only_by_a_path_it_gains_or_loses(tmp):
    """A test that runs a plain `git ls-files` reads the names of the tracked files, not their contents: a change that
    only edits a file leaves its listing as it was. Before 2026-11-28 its record answered "unknown" (18 of the 68
    records with a read the hook cannot see, SteveDesktop's store, 2026-11-28 8:00 PM PST)."""
    r = repo(tmp)
    for rel in ("a.txt", "sub/x.txt", "docs/a.md", "other/o.txt"):
        write(r, rel, "x\n")
    write(r, "t.py", LISTER)
    commit(r, "base")
    blobs = DR.tree_blobs(lambda *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True), "HEAD")
    store, rec = os.path.join(tmp, "store"), os.path.join(tmp, "rec")
    p = hooked(r, "t.py", rec)
    DR.keep(store, "t.py", rec, blobs)
    name = "a-listing-is-touched-only-by-a-path-it-gains-or-loses"
    for changed, listed, want in (({"a.txt"}, set(), "not touched"),          # an edit: the names are as they were
                                  ({"new.txt"}, {"new.txt"}, "touched"),        # an added path
                                  ({"a.txt"}, {"a.txt"}, "touched"),            # a deleted path
                                  ({"b.txt"}, {"a.txt", "b.txt"}, "touched"),   # a rename, both names
                                  ({"a.txt"}, None, "touched")):                # the caller cannot tell: as if added
        ans, why = DR.relation(store, "t.py", changed, blobs, listed=listed)
        check(p.returncode == 0 and ans == want, "%s: plain git ls-files, a change to %s (gains or loses %s) -> %s (%s)"
              % (name, sorted(changed)[0], "unknown" if listed is None else sorted(listed), ans, why))
    # a pathspec narrows the listing: after `--`, bare, a glob, and the folder the child started in
    recs = {"after --": {"cwd": ".", "argv": ["git", "ls-files", "-z", "--", "sub"]},
            "bare": {"cwd": ".", "argv": ["git", "ls-files", "sub"]},
            "a glob": {"cwd": ".", "argv": ["git", "ls-files", "docs/*.md"]},
            "in a subfolder": {"cwd": "sub", "argv": ["git", "ls-files"]},
            "-C a subfolder": {"cwd": "sub", "argv": ["git", "-C", "sub", "ls-files", "--error-unmatch", "--", "."]}}
    for label, c in recs.items():
        rp = os.path.join(tmp, "rec-" + label.replace(" ", "_"))
        with open(rp, "w", encoding="utf-8") as f:
            f.write("C %s\n" % json.dumps(c))
        test = "t-%s.py" % label.replace(" ", "_")
        DR.keep(store, test, rp, blobs)
        gained = "docs/b.md" if label == "a glob" else "sub/new.txt"
        for changed, want in (({gained}, "touched"), ({"other/new.txt"}, "not touched")):
            ans, why = DR.relation(store, test, changed, blobs, listed=set(changed))
            check(ans == want, "%s: git ls-files %s, a change that adds %s -> %s (%s)"
                  % (name, label, sorted(changed)[0], ans, why))
        ans, why = DR.relation(store, test, {"sub/x.txt"}, blobs, listed=set())
        check(ans == "not touched", "%s: git ls-files %s, an edit of sub/x.txt -> %s (%s)" % (name, label, ans, why))
    # the door hands relation the paths a change adds or deletes, a rename's two names among them
    cfg = {"timeout_s": 120, "pipeline_files": ["*.py"], "tests": [{"test": "t.py"}]}
    old_root, P.RM_ROOT = P.RM_ROOT, os.path.join(tmp, "rmroot")
    try:
        DR.keep(os.path.join(P.RM_ROOT, P.DOOR_READS), "t.py", rec, blobs)
        rrec = os.path.join(tmp, "rrec")
        with open(rrec, "w", encoding="utf-8") as f:
            f.write("R a.txt\n")
        DR.keep(os.path.join(P.RM_ROOT, P.DOOR_READS), "reader.py", rrec, blobs)
        for what, edit, changed, want in (
                ("an edit of a.txt", lambda: write(r, "a.txt", "y\n"), ["a.txt"], []),
                ("a new file", lambda: write(r, "new.txt", "n\n"), ["new.txt"], ["t.py"]),
                ("a deleted file", lambda: g("rm", "-q", "a.txt", cwd=r), ["a.txt"], ["t.py"]),
                ("a rename of a.txt (git diff --name-only names only b.txt)",
                 lambda: g("mv", "a.txt", "b.txt", cwd=r), ["b.txt"], ["t.py"])):
            base = g("rev-parse", "HEAD", cwd=r)
            edit()
            commit(r, what)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                sel = P.narrow_by_reads(r, [{"test": "t.py"}], changed, (base, None), cfg)
            check([c["test"] for c in sel] == want, "%s: the door, %s -> runs %s (%s)"
                  % (name, what, [c["test"] for c in sel], buf.getvalue().strip()[-160:]))
            if changed == ["b.txt"]:
                with contextlib.redirect_stdout(buf):
                    sel = P.narrow_by_reads(r, [{"test": "reader.py"}], changed, (base, None), cfg)
                check([c["test"] for c in sel] == ["reader.py"],
                      "%s: the door runs a test that read only the old name of a rename" % name)
            g("reset", "-q", "--hard", base, cwd=r)
    finally:
        P.RM_ROOT = old_root
    # a git child that this tree's folder starts but `--git-dir`/`--work-tree` or a clone's source aim at another repo
    # lists nothing here (2026-12-04: the publish selftests' fixture doors ran `git --git-dir <fixture> --work-tree
    # <fixture> ls-files -v` from the repo's folder, and their records listed the whole tree: 4 tests, each selected
    # by every added file; item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)
    other = os.path.join(tmp, "other")
    os.makedirs(other)
    g("init", "-q", other, cwd=tmp)
    write(other, "o.txt", "o\n")
    g("add", "o.txt", cwd=other)
    g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "o", cwd=other)
    write(r, "elsewhere.py", "import subprocess, tempfile\nO = %r\n"
          "subprocess.run(['git', '--git-dir', O + '/.git', '--work-tree', O, 'ls-files', '-v'], capture_output=True)\n"
          "subprocess.run(['git', '--work-tree=' + O, '--git-dir=' + O + '/.git', 'ls-files'], capture_output=True)\n"
          "subprocess.run(['git', 'clone', '-q', O, tempfile.mkdtemp() + '/c'], capture_output=True)\n" % other)
    commit(r, "elsewhere")
    blobs = DR.tree_blobs(lambda *a: subprocess.run(["git", "-C", r, *a], capture_output=True, text=True), "HEAD")
    erec = os.path.join(tmp, "erec")
    p = hooked(r, "elsewhere.py", erec)
    DR.keep(store, "elsewhere.py", erec, blobs)
    ans, why = DR.relation(store, "elsewhere.py", {"new.txt"}, blobs, listed={"new.txt"})
    check(p.returncode == 0 and ans == "not touched",
          "%s: a git child aimed at another repo (--git-dir, --work-tree, a clone of it), a change that adds new.txt "
          "-> %s (%s)" % (name, ans, why))


def main():
    for t in (t_records_what_a_test_reads, t_a_read_the_hook_cannot_see_is_unknown, t_an_untouched_test_is_left_out,
              t_a_record_of_other_code_decides_nothing, t_a_tree_that_never_landed_hides_no_record,
              t_the_door_runs_only_the_tests_a_change_touches, t_a_listing_is_touched_only_by_a_path_it_gains_or_loses,
              t_a_folder_gains_an_entry_only_by_an_added_path):
        tmp = tempfile.mkdtemp(prefix="doorreads-")
        try:
            t(tmp)
        except Exception as e:                       # a crash of one test is a red of that promise, named
            import traceback
            traceback.print_exc()
            check(False, "%s crashed: %r" % (t.__name__[2:].replace("_", "-"), e))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print("%s: %d red" % ("RED" if FAILS else "GREEN", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
