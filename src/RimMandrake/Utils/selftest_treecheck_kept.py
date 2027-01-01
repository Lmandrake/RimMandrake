#!/usr/bin/env python3
"""Selftest of the kept check tree (publish.py full_head_tree; scratch_clone.py shed).
Page: design/specs/2026-11-25-treecheck-kept-tree/boundary.md. One test per promise, named as the promise.

    python3 selftest_treecheck_kept.py              the promises (exit 0 all green, 1 a red)
    python3 selftest_treecheck_kept.py --mutants    plant each fault in a copy of publish.py and require a red
                                                    (exit 0 every plant caught, 1 a plant got past, 2 the harness broke)
    python3 selftest_treecheck_kept.py --rev <sha>  the promises against publish.py and scratch_clone.py at that commit
                                                    (the guard's instance: --rev f608eefe2c^ is red, two fresh trees)
PUBLISH_UNDER_TEST=<file> runs the promises against that copy of publish.py (the --mutants harness sets it; the base
commit's publish.py read red this way, see the item's notes).
"""
import contextlib
import fcntl
import importlib.util
import io
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
UNDER = os.environ.get("PUBLISH_UNDER_TEST") or os.path.join(HERE, "publish.py")


def load_publish():
    spec = importlib.util.spec_from_file_location("publish", UNDER)
    m = importlib.util.module_from_spec(spec)
    sys.modules["publish"] = m
    spec.loader.exec_module(m)
    return m


P = load_publish()
if os.environ.get("PUBLISH_UNDER_TEST"):        # a scratch_clone.py beside the copy under test is the one tested
    sys.path.insert(0, os.path.dirname(os.path.abspath(UNDER)))
import scratch_clone as SC  # noqa: E402
import time_budget  # noqa: E402

BASE = tempfile.mkdtemp(prefix="tckept-", dir=os.path.expanduser("~/.cache"))
__import__("atexit").register(shutil.rmtree, BASE, True)
FAILS = []
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
KEPT = getattr(P, "CHECKTREE_KEPT", "rm-treecheck-kept")      # a clone's own kept tree: the layout before the machine's
KROOT_ENV = getattr(P, "KEPT_ROOT_ENV", "PUBLISH_KEPT_ROOT")
KN_ENV = getattr(P, "KEPT_N_ENV", "PUBLISH_KEPT_TREES")
# a machine setting carried into a door check (detached_helper.MACHINE_ENV) is no input of these cases
os.environ.pop("RM_TREECHECK_KEPT_ROOT", None)


def machine(name, n=2):
    """Give the next calls a machine of their own: kept trees under BASE/<name>-kept, n of them. -> that folder."""
    root = os.path.join(BASE, name + "-kept")
    os.makedirs(root, exist_ok=True)
    os.environ[KROOT_ENV], os.environ[KN_ENV] = root, str(n)
    return root


def kept_at(root, i=0):
    return os.path.join(root, P.CHECKTREE_PREFIX + "kept-%d" % i)


def check(ok, what):
    print("%s %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def g(cwd, *a, inp=None):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, env=ENV, input=inp)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr.strip()))
    return r.stdout.strip()


def repo(name):
    """A clone-like repo: 40 files in 4 folders, an ignore rule, commit A; commit B changes one file. HEAD at B on main,
    plus a tag and a second branch; the kept trees of a machine of its own (machine). -> (top, A, B)."""
    machine(name)
    top = os.path.join(BASE, name)
    os.makedirs(top)
    g(top, "init", "-q", "-b", "main")
    for d in range(4):
        os.makedirs(os.path.join(top, "d%d" % d))
        for f in range(10):
            Path(top, "d%d" % d, "f%d.txt" % f).write_text("file %d %d\n" % (d, f))
    Path(top, ".gitignore").write_text("*.pyc\n")
    g(top, "add", "-A")
    g(top, "commit", "-q", "-m", "A")
    a = g(top, "rev-parse", "HEAD")
    g(top, "tag", "v1")
    g(top, "branch", "side")
    Path(top, "d0", "f0.txt").write_text("changed in B\n")
    g(top, "commit", "-q", "-am", "B")
    return top, a, g(top, "rev-parse", "HEAD")


def quiet(fn):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn()
    return r, buf.getvalue()


def tree_at(top, rev="HEAD", lands=None, keep=None):
    """Enter full_head_tree, run keep(tree) inside, -> (tree path, keep's result, output)."""
    def go():
        with P.full_head_tree(top, rev=rev, what=rev, lands=lands) as t:
            return t, (keep(t) if keep else None)
    (t, res), o = quiet(go)
    return t, res, o


def stats(t):
    out = {}
    for d, _ds, fs in os.walk(t):
        if ".git" in Path(d).relative_to(t).parts:
            continue
        for f in fs:
            st = os.stat(os.path.join(d, f))
            out[os.path.relpath(os.path.join(d, f), t)] = (st.st_ino, st.st_mtime_ns, st.st_ctime_ns)
    return out


def fresh_refs(top):
    """The refs a fresh `git clone --shared` of top holds: what a kept tree must read as."""
    c = tempfile.mkdtemp(prefix="ref-", dir=BASE)
    g(BASE, "clone", "-q", "--shared", "--no-checkout", top, c)
    return g(c, "for-each-ref", "--format=%(objectname) %(refname) %(symref)")


def exact(top, t, sha):
    """-> why the tree is not exactly the commit sha with a fresh clone's refs, or None."""
    if g(t, "rev-parse", "HEAD") != sha:
        return "HEAD %s" % g(t, "rev-parse", "HEAD")
    st = g(t, "status", "--porcelain", "--ignored", "-uall")
    if st:
        return "status %r" % st[:200]
    if g(t, "for-each-ref", "--format=%(objectname) %(refname) %(symref)") != fresh_refs(top):
        return "refs differ from a fresh clone's"
    return None


def t_a_second_checkout_rewrites_only_the_files_that_differ():
    top, a, b = repo("rewrite")
    t1, s1, _o = tree_at(top, rev=a, keep=stats)
    t2, s2, o2 = tree_at(top, rev=b, keep=stats)
    moved = sorted(p for p in s1 if p in s2 and s1[p] != s2[p])
    check(moved == ["d0/f0.txt"],
          "a-second-checkout-rewrites-only-the-files-that-differ: of 41 files only d0/f0.txt is written again "
          "(%d rewritten: %s)" % (len(moved), moved[:4]))
    check("reused" in o2, "a-second-checkout-rewrites-only-the-files-that-differ: the output says the tree was reused "
                          "(%r)" % o2.strip()[-160:])


def t_the_kept_tree_is_exactly_the_commit():
    top, a, b = repo("exact")
    t, _r, _o = tree_at(top)
    # plant what a check run leaves: a stray file, an ignored one, a stray folder, an edit, a staged delete, stale refs
    Path(t, "stray.txt").write_text("left by a check\n")
    Path(t, "d1", "x.pyc").write_text("bytecode\n")
    os.makedirs(os.path.join(t, "out", "deep"))
    Path(t, "out", "deep", "r.json").write_text("{}\n")
    Path(t, "d2", "f3.txt").write_text("file 2 X\n")                    # same size: only the stat tells
    g(t, "rm", "-q", "--cached", "d3/f1.txt")
    g(t, "update-ref", "refs/remotes/origin/main", a)
    g(t, "update-ref", "refs/heads/junk", a)
    g(t, "update-ref", "refs/stash", a)
    g(t, "config", "core.trustctime", "false")
    t2, why, o = tree_at(top, keep=lambda t: exact(top, t, b))
    check(t2 == t and why is None,
          "the-kept-tree-is-exactly-the-commit: stray, ignored, edited, unstaged and ref plants are gone, and the refs "
          "are a fresh clone's (%s; %s)" % (why, "same tree" if t2 == t else "another tree %s" % t2))
    check("reused" in o, "the-kept-tree-is-exactly-the-commit: it was a reuse, not a fresh tree (%r)" % o.strip()[-160:])
    _t, om, _o = tree_at(top, lands=True, keep=lambda t: g(t, "rev-parse", "refs/remotes/origin/main"))
    check(om == b, "the-kept-tree-is-exactly-the-commit: lands sets origin/main to the commit (%s)" % om[:12])
    _t, om, _o = tree_at(top, keep=lambda t: g(t, "rev-parse", "refs/remotes/origin/main"))
    check(om == b and _t == t, "the-kept-tree-is-exactly-the-commit: the next use without lands has origin/main as a "
                               "fresh clone has it (the clone's main)")

    # Either index flag can hide a tracked edit from git status. Read the file and its flag inside the next checkout.
    path = "d2/f3.txt"
    for flag in ("--assume-unchanged", "--skip-worktree"):
        top, _a, _b = repo("exact" + flag)
        t, _r, _o = tree_at(top)
        g(t, "update-index", flag, "--", path)
        Path(t, path).write_text("hidden edit\n")
        t, (content, entry), _o = tree_at(top, keep=lambda tree: (
            Path(tree, path).read_text(), g(tree, "ls-files", "-v", "--", path)))
        check(content == "file 2 3\n" and entry == "H " + path,
              "the-kept-tree-is-exactly-the-commit: after %s the tracked file is restored and unflagged (%r, %r)"
              % (flag, content, entry))


def ro_folder(t):
    os.makedirs(os.path.join(t, "ro"))
    Path(t, "ro", "f").write_text("a check's output\n")
    os.chmod(os.path.join(t, "ro"), 0o555)


def t_a_tree_that_cannot_be_made_exact_is_made_fresh():
    top, a, b = repo("broken")
    for plant, how in ((lambda t: Path(t, ".git", "index").write_bytes(b"garbage"), "a garbage index"),
                       (lambda t: shutil.rmtree(os.path.join(t, ".git")), "no .git at all"),
                       (ro_folder, "a read-only folder git clean cannot empty"),
                       (lambda t: Path(t, ".git", "HEAD").write_text("garbage\n"), "a garbage HEAD")):
        t, _r, _o = tree_at(top)
        Path(t, "stray.txt").write_text("x\n")
        plant(t)
        t2, why, o = tree_at(top, keep=lambda t: exact(top, t, b))
        check(why is None and "made fresh" in o and "cannot be made exact" in o
              and t2 == kept_at(os.environ[KROOT_ENV]),
              "a-tree-that-cannot-be-made-exact-is-made-fresh: %s -> exact fresh tree, said why (%s; %r)"
              % (how, why, o.strip()[-200:]))
    check(g(top, "rev-parse", "HEAD") == b and not g(top, "status", "--porcelain"),
          "a-tree-that-cannot-be-made-exact-is-made-fresh: the clone around it is untouched")


HOLDER = r'''
import fcntl, os, sys, time
fd = os.open(sys.argv[1], os.O_CREAT | os.O_RDWR, 0o644); fcntl.flock(fd, fcntl.LOCK_EX)
open(sys.argv[2], "w").write("held"); time.sleep(60)
'''


def t_a_second_user_makes_its_own_tree():
    top, a, b = repo("second")
    root = os.environ[KROOT_ENV]
    seen = {}

    def outer2(t):
        inner_t, inner, _o = tree_at(top, rev=a, keep=lambda u: g(u, "rev-parse", "HEAD"))
        seen["two"] = (t, inner_t, inner, os.path.isdir(inner_t))
        return exact(top, t, b)
    _t, why, _o = tree_at(top, keep=outer2)
    o_t, i_t, i_head, i_kept = seen["two"]
    check(o_t != i_t and {o_t, i_t} == {kept_at(root, 0), kept_at(root, 1)} and i_head == a and i_kept and why is None,
          "a-second-user-makes-its-own-tree: with two kept trees, a nested call gets the other kept tree at its own rev, "
          "and the outer tree stays exact (%s; %s, %s)" % (why, o_t, i_t))
    root = machine("second-one", n=1)

    def outer(t):
        seen["outer"] = t
        inner_t, inner, _o = tree_at(top, rev=a, keep=lambda u: (g(u, "rev-parse", "HEAD"), stats(u)))
        seen["inner"], seen["inner_head"] = inner_t, inner[0]
        seen["inner_gone"] = not os.path.exists(inner_t)
        return exact(top, t, b)
    _t, why, _o = tree_at(top, keep=outer)
    check(seen["outer"] != seen["inner"] and seen["inner_head"] == a and seen["inner_gone"] and why is None,
          "a-second-user-makes-its-own-tree: a nested call yields another tree at its own rev, removed after, and the "
          "outer tree stays exact (%s)" % why)
    flag = os.path.join(BASE, "held.flag")
    h = subprocess.Popen([sys.executable, "-c", HOLDER, kept_at(root) + ".lock", flag])
    try:
        for _ in range(200):
            if os.path.exists(flag):
                break
            time.sleep(0.05)
        t, why, o = tree_at(top, keep=lambda t: exact(top, t, b))
        check(t != kept_at(root) and why is None and not os.path.exists(t),
              "a-second-user-makes-its-own-tree: while another process holds the kept tree, a call makes its own and "
              "removes it after (%s; %r)" % (why, o.strip()[-120:]))
    finally:
        h.kill()
        h.wait()


def t_a_rev_other_than_head_is_checked_out():
    top, a, b = repo("rev")
    t1, why1, _o = tree_at(top, rev=a, keep=lambda t: (exact(top, t, a), Path(t, "d0", "f0.txt").read_text()))
    t2, why2, _o = tree_at(top, keep=lambda t: (exact(top, t, b), Path(t, "d0", "f0.txt").read_text()))
    check(why1 == (None, "file 0 0\n") and why2 == (None, "changed in B\n") and t1 == t2,
          "a-rev-other-than-head-is-checked-out: rev A gives A's tree, then HEAD moves the same kept tree to B "
          "(%s, %s)" % (why1, why2))


def t_a_clone_back_from_the_pool_gets_no_wrong_tree():
    top, a, b = repo("pool")
    gitdir = Path(top, ".git")
    t, _r, _o = tree_at(top)
    Path(t, "stray.txt").write_text("the last run's\n")
    Path(t, "d1", "f1.txt").write_text("the last run's edit\n")
    g(t, "update-ref", "refs/remotes/origin/main", a)
    (gitdir / "rm-treecheck-abc123" / "src").mkdir(parents=True)          # a random-named tree a killed run left
    (gitdir / KEPT / "src").mkdir(parents=True)                           # a clone's own kept tree, the old layout
    (gitdir / (KEPT + ".lock")).write_text("")
    said, _o = quiet(lambda: SC.shed(Path(top)))
    check(os.path.isdir(t) and not list(gitdir.glob(P.CHECKTREE_PREFIX + "*")),
          "a-clone-back-from-the-pool-gets-no-wrong-tree: shed removes every check tree in the clone (a random one, the "
          "old layout's own kept tree and its lock) and never the machine's kept tree (%s)" % said)
    Path(top, "d2", "f2.txt").write_text("the next run's work\n")
    g(top, "commit", "-q", "-am", "C")
    c = g(top, "rev-parse", "HEAD")
    t2, why, o = tree_at(top, keep=lambda t: exact(top, t, c))
    check(t2 == t and why is None and "reused" in o,
          "a-clone-back-from-the-pool-gets-no-wrong-tree: the next run's first call reuses it, exactly the new commit "
          "(%s)" % why)


def t_a_check_tree_keeps_no_tree_of_its_own():
    top, a, b = repo("nested")
    root = os.environ[KROOT_ENV]
    seen = {}

    def inside(t):
        return sorted(n for n in os.listdir(os.path.join(t, ".git")) if n.startswith(P.CHECKTREE_PREFIX))

    def outer(t):
        inner_t, inner, _o = tree_at(t, rev=a, keep=lambda u: g(u, "rev-parse", "HEAD"))
        seen["inner"], seen["head"], seen["inside"] = inner_t, inner, inside(t)
        seen["outer_exact"] = exact(top, t, b)
        os.makedirs(os.path.join(t, ".git", "rm-treecheck-zz9left", "src"))          # a killed red re-run's leftover
        return t
    t, _r, _o = tree_at(top, keep=outer)
    check(seen["head"] == a and seen["inner"] != t and {t, seen["inner"]} == {kept_at(root, 0), kept_at(root, 1)}
          and not seen["inside"] and seen["outer_exact"] is None,
          "a-check-tree-keeps-no-tree-of-its-own: a call on a kept tree as top (a red re-run) takes the machine's other "
          "kept tree while it is free, at its rev, and keeps nothing inside the kept tree's .git (%s; %s)"
          % (seen["inner"], seen["inside"]))
    _t, _r, o = tree_at(top)
    left = inside(t)
    check(not left and "reused" in o,
          "a-check-tree-keeps-no-tree-of-its-own: the next reuse removes a leftover inside the kept tree's .git (%s)"
          % left)
    root = machine("nested-one", n=1)

    def outer1(t):
        inner_t, inner, _o = tree_at(t, rev=a, keep=lambda u: g(u, "rev-parse", "HEAD"))
        seen["inner"], seen["head"], seen["gone"] = inner_t, inner, not os.path.exists(inner_t)
        seen["inside"] = inside(t)
        return t
    t, _r, _o = tree_at(top, keep=outer1)
    check(seen["head"] == a and seen["gone"] and seen["inner"] != t and not seen["inside"],
          "a-check-tree-keeps-no-tree-of-its-own: while every kept tree is held, the call makes a tree at its rev, "
          "removes it after, and keeps nothing inside the kept tree's .git (%s)" % seen["inside"])
    del os.environ[KROOT_ENV]
    fake_rm = os.path.join(BASE, "fake-rm-nested")
    os.makedirs(fake_rm)
    was, P.RM_ROOT = P.RM_ROOT, fake_rm
    try:
        t, _r, _o = tree_at(top, keep=outer1)
    finally:
        P.RM_ROOT = was
    check(seen["head"] == a and seen["gone"] and not seen["inside"] and t == os.path.join(top, ".git", KEPT),
          "a-check-tree-keeps-no-tree-of-its-own: a check tree outside RM_ROOT (no machine trees) keeps nothing "
          "inside its .git (%s)" % seen["inside"])


def t_a_red_re_run_of_the_commit_takes_the_checks_own_tree():
    """RIMMANDRAKE_FIT_PUBLISH_PROOF_TREES_STEVEDESKTOP_POOL_DISK: the re-run of HEAD's commit was a second checkout of
    the commit the checks' own tree already held, 4.8 GB on SteveDesktop."""
    top, a, b = repo("rerun")
    root = os.environ[KROOT_ENV]
    red = [({"test": "d1/f1.txt"}, "FAIL one\n", 1)]

    def proof(t, committed, hold_other, plant=None):
        seen = {"runs": []}

        def run_one(c, tree):
            seen["runs"].append((tree, g(tree, "rev-parse", "HEAD"), exact(top, tree, g(tree, "rev-parse", "HEAD"))
                                 if tree != top else None, g(tree, "status", "--porcelain", "--ignored", "-uall")))
            return c, 1, "FAIL one\n", 0.0
        fd = None
        if hold_other:                                           # a second publish holds the machine's other kept tree
            other = [k for k in (kept_at(root, 0), kept_at(root, 1)) if k != t][0]
            fd = os.open(other + ".lock", os.O_CREAT | os.O_RDWR, 0o644)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            Path(t, "d2", "stray.txt").write_text("a file the door's run left\n")
            Path(t, "d1", "f3.txt").write_text("an edit the door's run made\n")
            if plant:
                plant(t)
            with patch.object(P, "_fresh_tree", wraps=P._fresh_tree) as checkout:
                (still, pre), seen["out"] = quiet(lambda: P.split_pre_existing(t, (a, "the base"), red, run_one,
                                                                              committed=committed))
            seen["fresh"] = [call.args[1] for call in checkout.call_args_list]
        finally:
            if fd is not None:
                os.close(fd)
        seen["left"] = [n for n in os.listdir(os.path.join(t, ".git")) if n.startswith(P.CHECKTREE_PREFIX)]
        return seen, still, pre

    def door(committed, hold_other, plant=None):
        return tree_at(top, keep=lambda t: proof(t, committed, hold_other, plant))
    t, (seen, still, pre), _o = door(True, True)
    heads = [r for r in seen["runs"] if r[1] == b]
    check(len(heads) == 1 and heads[0][0] == t and heads[0][2] is None and len(seen["fresh"]) <= 1 and pre
          and not seen["left"],
          "a-red-re-run-of-the-commit-takes-the-checks-own-tree: while the other kept tree is held, HEAD's commit is "
          "re-run in the checks' own tree, made exact first, and the proof makes one fresh tree at most and leaves none "
          "(%s; fresh %s; left %s)" % ([(os.path.basename(r[0]), r[2]) for r in heads], sorted(seen["fresh"]),
                                        seen["left"]))
    # Populate the free slot before measuring whether the proof reuses it.
    tree_at(top, keep=lambda t: tree_at(t, rev=a))
    t, (seen, still, pre), _o = door(True, False)
    trees = sorted(os.path.basename(r[0]) for r in seen["runs"])
    check(not seen["fresh"] and trees == sorted(os.path.basename(k) for k in (kept_at(root, 0), kept_at(root, 1)))
          and pre,
          "a-red-re-run-of-the-commit-takes-the-checks-own-tree: while the other kept tree is free, the proof makes no "
          "fresh tree: HEAD's commit in the checks' own tree, the base in the other kept tree (%s; fresh %s)"
          % (trees, sorted(seen["fresh"])))
    t, (seen, still, pre), _o = door(False, False)
    heads = [r for r in seen["runs"] if r[1] == b]
    check(len(heads) == 1 and heads[0][0] != t,
          "a-red-re-run-of-the-commit-takes-the-checks-own-tree: a door run that read a working tree, not HEAD's "
          "commit, re-runs HEAD's commit in a tree of its own (%s)" % [os.path.basename(r[0]) for r in heads])
    kept_top = getattr(P, "KEPT_TOP", "rm-kept-top")
    for plant, how, said in ((lambda t: os.remove(os.path.join(t, ".git", kept_top)), "a tree that names no clone",
                              "it names no clone"),
                             (ro_folder, "a read-only folder git clean cannot empty", "git clean")):
        t, (seen, still, pre), _o = door(True, False, plant)
        if os.path.isdir(os.path.join(t, "ro")):
            os.chmod(os.path.join(t, "ro"), 0o755)
        heads = [r for r in seen["runs"] if r[1] == b]
        why = [ln for ln in seen["out"].splitlines() if "cannot be made exact again" in ln]
        check(len(heads) == 1 and heads[0][0] != t and heads[0][3] == "" and pre and why and said in why[0],
              "a-red-re-run-of-the-commit-takes-the-checks-own-tree: %s: HEAD's commit is re-run in a clean tree of its "
              "own, not in the tree as the door left it, and the output says why (%s; %s)"
              % (how, [(os.path.basename(r[0]), r[3][:80]) for r in heads], why[:1] or seen["out"].strip()[-200:]))


TERMED = r'''
import os, sys, time
sys.path.insert(0, sys.argv[1]); sys.dont_write_bytecode = True
import importlib.util
spec = importlib.util.spec_from_file_location("publish", sys.argv[2]); P = importlib.util.module_from_spec(spec)
sys.modules["publish"] = P; spec.loader.exec_module(P)
import signal
signal.signal(signal.SIGTERM, getattr(P, "_on_term", signal.SIG_DFL))
import fcntl
fd = os.open(sys.argv[5], os.O_CREAT | os.O_RDWR); fcntl.flock(fd, fcntl.LOCK_EX)
import subprocess
with P.full_head_tree(sys.argv[3]) as t:
    child = subprocess.Popen(["sleep", "300"], start_new_session=True)
    open(sys.argv[4], "w").write("%s %d" % (t, child.pid)); child.wait()
'''


def _pid_alive(pid):
    pid = int(pid)
    if os.path.isdir("/proc"):
        try:
            with open("/proc/%d/stat" % pid) as f:
                st = f.read().rsplit(")", 1)[1].split()[0]
            return st not in ("Z", "X")
        except FileNotFoundError:
            return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    r = subprocess.run(["ps", "-p", str(pid), "-o", "state="], capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S)
    st = r.stdout.strip()
    return bool(st) and not st.startswith("Z")


def t_a_killed_publish_leaves_no_random_tree():
    top, a, b = repo("termed")
    root = machine("termed", n=1)
    gitdir = os.path.join(top, ".git")
    flag = os.path.join(BASE, "termed.flag")
    p = subprocess.Popen([sys.executable, "-c", TERMED, HERE, UNDER, top, flag, kept_at(root) + ".lock"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(400):
        if os.path.exists(flag) and open(flag).read():
            break
        time.sleep(0.05)
    t, child = open(flag).read().split()
    p.send_signal(signal.SIGTERM)
    try:
        p.wait(timeout=60)          # budget: danger=a publish that ignores SIGTERM holds the selftest; longest=1s here
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()
    alive = _pid_alive(child)
    if alive:
        for fn in (lambda: os.killpg(int(child), signal.SIGKILL), lambda: os.kill(int(child), signal.SIGKILL)):
            try:
                fn()
            except OSError:
                pass
    check(not os.path.exists(t) and t != kept_at(root) and not alive,
          "a-killed-publish-leaves-no-random-tree: SIGTERM removes the random-named tree and ends the check's session "
          "(tree %s, check %s)" % ("left" if os.path.exists(t) else "gone", "alive" if alive else "ended"))
    _t, _r, _o = tree_at(top)                                           # a kept tree and its lock now exist
    old = time.time() - P.CHECKTREE_STALE_S - 60
    left = os.path.join(gitdir, "rm-treecheck-q1w2e3r4")
    os.makedirs(os.path.join(left, "src"))
    for pth in (left, kept_at(root), kept_at(root) + ".lock"):
        os.utime(pth, (old, old))
    _t, _r, o = tree_at(top)
    check(not os.path.exists(left) and os.path.isdir(kept_at(root)) and "reused" in o
          and os.path.exists(kept_at(root) + ".lock"),
          "a-killed-publish-leaves-no-random-tree: the stale sweep removes an old random-named tree and never the kept "
          "tree or its lock")


def t_darwin_ends_only_its_own_check_groups():
    rows = "101 100 101\n102 100 101\n103 99 103\n"
    with patch.object(P.sys, "platform", "darwin"), patch.object(P.os.path, "isdir", return_value=False), \
            patch.object(P.os, "getpid", return_value=100), patch.object(P.os, "killpg") as kill, \
            patch.object(P.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, rows, "")) as ps:
        P._kill_own_sessions()
        check(ps.call_count == 1 and kill.call_count == 1 and kill.call_args.args == (101, 9),
              "darwin-ends-only-its-own-check-groups: only the direct child that leads a group is killed")
    with patch.object(P.sys, "platform", "linux"), patch.object(P.os.path, "isdir", return_value=False), \
            patch.object(P.os, "listdir", side_effect=FileNotFoundError), patch.object(P.subprocess, "run") as ps:
        try:
            P._kill_own_sessions()
        except FileNotFoundError:
            pass
        check(not ps.called, "darwin-ends-only-its-own-check-groups: Linux never uses the ps fallback")
    with patch.object(P.sys, "platform", "darwin"), patch.object(P.os.path, "isdir", return_value=False), \
            patch.object(P.subprocess, "run", side_effect=OSError("ps is unavailable")) as ps:
        code = None                                     # stays None when SIGTERM returns and nothing unwinds
        try:
            P._on_term(signal.SIGTERM, None)
        except SystemExit as exc:
            code = exc.code
    check(ps.called and code == 128 + signal.SIGTERM,
          "darwin-ends-only-its-own-check-groups: SIGTERM unwinds when ps is unavailable (ps called: %s, exit code %s)"
          % (ps.called, code))


def t_one_kept_tree_serves_every_clone_of_the_machine():
    x, a, b = repo("share-x")
    root = machine("share", n=1)
    y = os.path.join(BASE, "share-y")
    g(BASE, "clone", "-q", x, y)
    g(y, "checkout", "-q", "main")
    Path(y, "d3", "f9.txt").write_text("only in y\n")
    g(y, "commit", "-q", "-am", "Y")
    yc = g(y, "rev-parse", "HEAD")
    tx, sx, _o = tree_at(x, keep=stats)
    ty, (why, sy, alt, url), oy = tree_at(y, keep=lambda t: (exact(y, t, yc), stats(t),
                                                           Path(t, ".git/objects/info/alternates").read_text().strip(),
                                                           g(t, "config", "remote.origin.url")))
    moved = sorted(q for q in sx if q in sy and sx[q] != sy[q])
    check(tx == ty == kept_at(root) and why is None and "reused" in oy and moved == ["d3/f9.txt"],
          "one-kept-tree-serves-every-clone-of-the-machine: the tree x used is reused for y, exactly y's commit with a "
          "fresh clone of y's refs, rewriting only the file that differs (%s; %s)" % (why, moved[:4]))
    check(alt == os.path.join(y, ".git", "objects") and url == y,
          "one-kept-tree-serves-every-clone-of-the-machine: it borrows y's objects and names y as its origin "
          "(%s; %s)" % (alt, url))
    Path(x, "d1", "f1.txt").write_text("only in x\n")                 # the tree's HEAD now names a commit y lacks
    g(x, "commit", "-q", "-am", "X")
    tree_at(x)
    shutil.rmtree(x)                                                    # and the clone that holds it is gone
    t2, why, o = tree_at(y, keep=lambda t: exact(y, t, yc))
    check(t2 == kept_at(root) and why is None and "reused" in o,
          "one-kept-tree-serves-every-clone-of-the-machine: after the last clone it served is removed, the next clone "
          "still reuses it, never reading that clone's commits (%s; %r)" % (why, o.strip()[-160:]))
    for i in range(3):
        z = os.path.join(BASE, "share-z%d" % i)
        g(BASE, "clone", "-q", y, z)
        tree_at(z)
    trees = sorted(n for n in os.listdir(root) if not n.endswith(".lock"))
    check(trees == [os.path.basename(kept_at(root))] and not any(
              n.startswith(P.CHECKTREE_PREFIX) for i in range(3)
              for n in os.listdir(os.path.join(BASE, "share-z%d" % i, ".git"))),
          "one-kept-tree-serves-every-clone-of-the-machine: three more clones add no tree, on the machine or in a "
          "clone (%s)" % trees)


def t_a_repo_outside_rm_root_keeps_its_tree_in_its_own_git_dir():
    top, a, b = repo("outside")
    del os.environ[KROOT_ENV]
    fake_rm = os.path.join(BASE, "fake-rm")
    os.makedirs(fake_rm)
    was, P.RM_ROOT = P.RM_ROOT, fake_rm
    try:
        t, why, o = tree_at(top, keep=lambda t: exact(top, t, b))
        t2, why2, o2 = tree_at(top, keep=lambda t: exact(top, t, b))
        inside = os.path.join(fake_rm, "clone")
        g(BASE, "clone", "-q", top, inside)
        t3, why3, _o = tree_at(inside, keep=lambda t: exact(inside, t, b))
    finally:
        P.RM_ROOT = was
    check(t == t2 == os.path.join(top, ".git", KEPT) and why is None and why2 is None and "reused" in o2
          and t3 == os.path.join(fake_rm, "treecheck-kept", P.CHECKTREE_PREFIX + "kept-0") and why3 is None,
          "a-repo-outside-rm-root-keeps-its-tree-in-its-own-git-dir: a temp repo keeps one tree in its .git and reuses "
          "it; a clone under RM_ROOT uses the machine's (%s; %s; %s)" % (t, t3, why3))


def t_the_machine_kept_root_serves_only_its_clones():
    """RM_TREECHECK_KEPT_ROOT (the machine's setting, carried into every run) puts the kept trees of the clones under
    RM_ROOT on another disk. A fixture repo outside RM_ROOT, or any repo while PUBLISH_RM_ROOT names a fixture root,
    never reaches it: on SteveDesktop 2026-12-03 a door check's fixture made 256 KB trees named rm-treecheck-text and
    rm-treecheck-refresh in the machine's kept root, because the explicit PUBLISH_KEPT_ROOT had carried the machine's
    setting into the check."""
    mroot = os.path.join(BASE, "machine-kept")
    os.makedirs(mroot, exist_ok=True)
    saved = {k: os.environ.get(k) for k in (KROOT_ENV, "RM_TREECHECK_KEPT_ROOT", "PUBLISH_RM_ROOT")}
    fake_rm = os.path.join(BASE, "fake-rm-machine")
    os.makedirs(fake_rm, exist_ok=True)
    was = P.RM_ROOT
    try:
        top, _a, _b = repo("machineroot")          # repo() gives it a machine of its own: taken away next
        os.environ.pop(KROOT_ENV, None)
        os.environ.pop("PUBLISH_RM_ROOT", None)
        os.environ["RM_TREECHECK_KEPT_ROOT"] = mroot
        inside = os.path.join(fake_rm, "clone")
        if not os.path.isdir(inside):
            g(BASE, "clone", "-q", top, inside)
        P.RM_ROOT = fake_rm
        patched_root = P.kept_root(inside)       # a fixture that moves RM_ROOT alone is not the machine
        was_m, P.MACHINE_RM_ROOT = P.MACHINE_RM_ROOT, fake_rm
        try:
            clone_root, fixture_root = P.kept_root(inside), P.kept_root(top)
            os.environ["PUBLISH_RM_ROOT"] = fake_rm
            under_fixture = P.kept_root(inside)
        finally:
            P.MACHINE_RM_ROOT = was_m
    finally:
        P.RM_ROOT = was
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check(patched_root == os.path.join(fake_rm, "treecheck-kept"),
          "the-machine-kept-root-serves-only-its-clones: a fixture that moves RM_ROOT alone keeps its trees under it "
          "(%s), not in the machine's folder (selftest_treecheck_kept took the real rm-treecheck-kept-1 so, "
          "SteveDesktop 2026-12-03 7:33 PM PST)" % patched_root)
    check(clone_root == mroot and fixture_root is None
          and under_fixture == os.path.join(fake_rm, "treecheck-kept"),
          "the-machine-kept-root-serves-only-its-clones: a clone under RM_ROOT -> %s (want %s); a repo outside -> %s "
          "(want None); a clone while PUBLISH_RM_ROOT names a fixture root -> %s (want its own treecheck-kept)"
          % (clone_root, mroot, fixture_root, under_fixture))


def t_a_clone_on_the_large_volume_gets_the_machine_kept_root():
    """A machine with two Linux disks puts some run clones under RM_BIG_ROOT (work_disk.py). Such a clone is the
    machine's clone too: it takes the machine's kept trees. Before, kept_root served only RM_ROOT, so each clone under
    RM_BIG_ROOT made a private 6 GB check tree in its git dir on SteveDesktop's hard disk (22 trees, 133 GB,
    2026-12-12; design/specs/2026-12-12-machine-disk-layout/study.md). A fixture root (PUBLISH_RM_ROOT, a patched
    RM_ROOT) never reaches the machine's trees through RM_BIG_ROOT."""
    mroot = os.path.join(BASE, "machine-kept-big")
    fake_rm = os.path.join(BASE, "fake-rm-big")
    fake_big = os.path.join(BASE, "fake-big-volume")
    clone = os.path.join(fake_big, "runs", "clones", "X.det")
    outside = os.path.join(BASE, "fake-elsewhere", "repo")
    for d in (mroot, fake_rm, clone, outside):
        os.makedirs(d, exist_ok=True)
    saved = {k: os.environ.get(k) for k in (KROOT_ENV, "RM_TREECHECK_KEPT_ROOT", "PUBLISH_RM_ROOT", "RM_BIG_ROOT")}
    was, was_m = P.RM_ROOT, P.MACHINE_RM_ROOT
    try:
        for k in (KROOT_ENV, "PUBLISH_RM_ROOT", "RM_TREECHECK_KEPT_ROOT"):
            os.environ.pop(k, None)
        os.environ["RM_BIG_ROOT"] = fake_big
        P.RM_ROOT = P.MACHINE_RM_ROOT = fake_rm
        default_root = P.kept_root(clone)                 # no machine setting: the fast root's own folder
        os.environ["RM_TREECHECK_KEPT_ROOT"] = mroot
        machine_root, outside_root = P.kept_root(clone), P.kept_root(outside)
        os.environ.pop("RM_BIG_ROOT")
        no_big = P.kept_root(clone)
        os.environ["RM_BIG_ROOT"] = fake_big
        P.MACHINE_RM_ROOT = was_m
        patched = P.kept_root(clone)                      # a fixture that patches RM_ROOT alone is not the machine
        P.MACHINE_RM_ROOT = fake_rm
        os.environ["PUBLISH_RM_ROOT"] = fake_rm
        fixture = P.kept_root(clone)
    finally:
        P.RM_ROOT, P.MACHINE_RM_ROOT = was, was_m
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check(machine_root == mroot and default_root == os.path.join(fake_rm, "treecheck-kept"),
          "a-clone-on-the-large-volume-gets-the-machine-kept-root: a clone under RM_BIG_ROOT -> %s (want %s); with no "
          "machine setting -> %s (want the fast root's treecheck-kept)" % (machine_root, mroot, default_root))
    check(outside_root is None and no_big is None and patched is None and fixture is None,
          "a-clone-on-the-large-volume-gets-the-machine-kept-root: a repo outside both roots -> %s, the clone with no "
          "RM_BIG_ROOT -> %s, under a patched RM_ROOT -> %s, under PUBLISH_RM_ROOT -> %s (want None four times)"
          % (outside_root, no_big, patched, fixture))


def t_a_fresh_tree_goes_to_the_machine_kept_root():
    """With the machine's kept trees on another disk (RM_TREECHECK_KEPT_ROOT; SteveDesktop's 1 TB disk), a fresh tree
    made because every kept tree is held (a red re-run's base, a second user) is made under that folder too, not in the
    clone's git dir on the small volume, and is removed after."""
    mroot = os.path.join(BASE, "machine-fresh-kept")
    os.makedirs(mroot, exist_ok=True)
    saved = {k: os.environ.get(k) for k in (KROOT_ENV, KN_ENV, "RM_TREECHECK_KEPT_ROOT", "PUBLISH_RM_ROOT")}
    fake_rm = os.path.join(BASE, "fake-rm-fresh")
    os.makedirs(fake_rm, exist_ok=True)
    was, was_m = P.RM_ROOT, getattr(P, "MACHINE_RM_ROOT", None)
    h = None
    seen = {}
    try:
        src, _a, b = repo("freshroot")
        inside = os.path.join(fake_rm, "clone")
        g(BASE, "clone", "-q", src, inside)
        for k in (KROOT_ENV, "PUBLISH_RM_ROOT"):
            os.environ.pop(k, None)
        os.environ["RM_TREECHECK_KEPT_ROOT"], os.environ[KN_ENV] = mroot, "1"
        P.RM_ROOT = P.MACHINE_RM_ROOT = fake_rm
        fresh_root = os.path.join(mroot, "fresh")
        stale = os.path.join(fresh_root, P.CHECKTREE_PREFIX + "stale99")
        young = os.path.join(fresh_root, P.CHECKTREE_PREFIX + "young99")
        os.makedirs(os.path.join(stale, "src"))
        os.makedirs(os.path.join(young, "src"))
        old = time.time() - P.CHECKTREE_STALE_S - 60
        os.utime(stale, (old, old))
        flag = os.path.join(BASE, "fresh-held.flag")
        h = subprocess.Popen([sys.executable, "-c", HOLDER, kept_at(mroot) + ".lock", flag])
        for _ in range(200):
            if os.path.exists(flag):
                break
            time.sleep(0.05)
        t, why, _o = tree_at(inside, keep=lambda t: (seen.setdefault("exists", os.path.isdir(t)), exact(inside, t, b))[1])
    finally:
        if h is not None:
            h.kill()
            h.wait()
        P.RM_ROOT = was
        P.MACHINE_RM_ROOT = was_m
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    real = os.path.realpath(t)
    want_fresh = os.path.realpath(fresh_root)
    check(real.startswith(want_fresh + os.sep) and seen.get("exists") and why is None
          and not os.path.exists(t),
          "a-fresh-tree-goes-to-the-machine-kept-root: with the one kept tree held, the call's own tree was %s (want "
          "under %s), exact: %s, removed after: %s" % (t, fresh_root, why, not os.path.exists(t)))
    check(not os.path.exists(stale) and os.path.isdir(young),
          "a-fresh-tree-goes-to-the-machine-kept-root: a leftover in %s older than CHECKTREE_STALE_S is removed and a "
          "young one stays (stale=%s, young=%s)" % (fresh_root, os.path.exists(stale), os.path.isdir(young)))


def t_a_tree_left_in_the_default_root_is_removed():
    """With the machine's kept trees in RM_TREECHECK_KEPT_ROOT, a check tree in the default <RM_ROOT>/treecheck-kept is a
    stray: a publish without the machine's settings made it, and no publish with them reads it. The next publish removes
    each one that no publish holds. SteveDesktop 2026-12-10: a resumed run whose unit lacked the settings left two
    5.7 GB trees there on the 80 GB work disk, and the pool read SHORT (LIVE_RESTORE_RM_POOL_ROOM)."""
    mroot = os.path.join(BASE, "machine-stray-kept")
    os.makedirs(mroot, exist_ok=True)
    saved = {k: os.environ.get(k) for k in (KROOT_ENV, KN_ENV, "RM_TREECHECK_KEPT_ROOT", "PUBLISH_RM_ROOT")}
    fake_rm = os.path.join(BASE, "fake-rm-stray")
    old = os.path.join(fake_rm, "treecheck-kept")
    stray, held = os.path.join(old, P.CHECKTREE_PREFIX + "kept-0"), os.path.join(old, P.CHECKTREE_PREFIX + "text")
    for t in (stray, held):
        os.makedirs(os.path.join(t, "src"))
        Path(t, "src", "f").write_text("a full checkout a publish without the machine's settings made\n")
    was, was_m = P.RM_ROOT, getattr(P, "MACHINE_RM_ROOT", None)
    h = None
    try:
        src, _a, b = repo("strayroot")
        inside = os.path.join(fake_rm, "clone")
        g(BASE, "clone", "-q", src, inside)
        for k in (KROOT_ENV, "PUBLISH_RM_ROOT"):
            os.environ.pop(k, None)
        os.environ["RM_TREECHECK_KEPT_ROOT"], os.environ[KN_ENV] = mroot, "1"
        P.RM_ROOT = P.MACHINE_RM_ROOT = fake_rm
        flag = os.path.join(BASE, "stray-held.flag")
        h = subprocess.Popen([sys.executable, "-c", HOLDER, held + ".lock", flag])
        for _ in range(200):
            if os.path.exists(flag):
                break
            time.sleep(0.05)
        t, why, o = tree_at(inside, keep=lambda t: exact(inside, t, b))
        held_while_locked = os.path.isdir(held)
        h.kill()
        h.wait()
        h = None
        _t, _why, after_release = tree_at(inside)
    finally:
        if h is not None:
            h.kill()
            h.wait()
        P.RM_ROOT = was
        P.MACHINE_RM_ROOT = was_m
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check(not os.path.exists(stray) and held_while_locked and why is None
          and os.path.realpath(t).startswith(os.path.realpath(mroot) + os.sep),
          "a-tree-left-in-the-default-root-is-removed: the unheld stray %s (want gone), the held one %s (want kept), "
          "the checks ran in %s (want under %s), exact: %s; said %r"
          % ("gone" if not os.path.exists(stray) else "STAYS", "kept" if held_while_locked else "GONE", t, mroot, why,
             [ln for ln in o.splitlines() if "removed" in ln][:2]))
    check(not os.path.lexists(held) and any("removed" in ln and os.path.basename(held) in ln
                                          for ln in after_release.splitlines()),
          "a-tree-left-in-the-default-root-is-removed: the next call removes the unlocked text tree and says so (%r)"
          % after_release.strip()[-300:])



def t_a_kept_tree_that_no_lane_uses_is_removed():
    """Guardian ran the tip check until 2026-12-15; its 7.1 GB tree stood until ~/rmbig read 0 MB free on 2026-12-27."""
    root = Path(BASE, "machine-idle-kept")
    saved = {k: os.environ.get(k) for k in (KN_ENV, P.TEXT_IN_SLOT_ENV)}
    os.environ.update({KN_ENV: "1", P.TEXT_IN_SLOT_ENV: "1"})      # Guardian's settings: a lane must not take the text tree away

    def tree(name, days):
        d = root / (P.CHECKTREE_PREFIX + name)
        (d / ".git").mkdir(parents=True)
        os.utime(d / ".git", (time.time() - days * 86400,) * 2)
    for name, days in (("tip", 12), ("refresh", 6), ("text", 1), ("kept-0", 0), ("recovery", 12)):
        tree(name, days)
    (root / (P.CHECKTREE_PREFIX + "half")).mkdir()          # being made: no .git yet, so its last use is not known
    (root / "other").mkdir()
    held = os.open(str(root / (P.RECOVERY_LANE + ".lock")), os.O_CREAT | os.O_RDWR)
    was = P.kept_root
    try:
        fcntl.flock(held, fcntl.LOCK_EX)
        P.kept_root = lambda top: str(root)
        _t, fd, _why = P._take_lane(BASE, BASE, P.REFRESH_LANE)     # the lane that Guardian takes every 5 minutes
        os.close(fd)
    finally:
        P.kept_root = was
        os.close(held)
        for k, v in saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
    have = sorted(n for n in os.listdir(root) if not n.endswith(".lock"))
    check(have == sorted(["other"] + [P.CHECKTREE_PREFIX + n for n in ("refresh", "text", "kept-0", "recovery", "half")]),
          "a-kept-tree-that-no-lane-uses-is-removed: 12 days unused goes; one in use, held, half made or not ours stays (%s)" % have)


def t_a_short_disk_drops_idle_kept_trees():
    """Archmagi, 2027-01-01: nine kept trees, 71 GB, some unused for 3.6 days, stood while the pool's floor margin read
    -5 GB and new worker clones were refused (OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL)."""
    import scratch_reap as SR
    root = Path(BASE, "machine-short-kept")

    def tree(name, hours):
        d = root / (P.CHECKTREE_PREFIX + name)
        (d / ".git").mkdir(parents=True)
        os.utime(d / ".git", (time.time() - hours * 3600,) * 2)
        return d

    def have():
        return sorted(n[len(P.CHECKTREE_PREFIX):] for n in os.listdir(root)
                      if n.startswith(P.CHECKTREE_PREFIX) and not n.endswith(".lock"))
    for name, hours in (("text-3", 80), ("recovery", 90), ("kept-0", 5), ("refresh", 0), ("tip", 30)):
        tree(name, hours)
    (root / (P.CHECKTREE_PREFIX + "half")).mkdir()          # being made: no .git yet
    held = os.open(str(root / (P.CHECKTREE_PREFIX + "tip.lock")), os.O_CREAT | os.O_RDWR)
    pool = Path(BASE, "short-pool")
    pool.mkdir()
    gb = 10 ** 9
    free = [250 * gb]                                       # floor 210, no clone: margin 40, then less
    real_rmtree = P._rmtree_hard

    def rmtree(p):
        real_rmtree(p)
        free[0] += 8 * gb
    patches = [patch.object(SC, "pool_root", lambda: pool), patch.object(SC, "root_free_bytes", lambda path=None: free[0]),
               patch.object(SC, "pool_floor_bytes", lambda: 210 * gb), patch.object(SC, "state_dir", lambda: pool),
               patch.object(P, "kept_root", lambda top: str(root)), patch.object(P, "_rmtree_hard", rmtree),
               patch.dict(sys.modules, {"publish": P, "scratch_clone": SC})]
    try:
        fcntl.flock(held, fcntl.LOCK_EX)
        for x in patches:
            x.start()
        r = SR.drop_kept_trees_for_room()
        check(r.get("dropped") == [] and len(have()) == 6,
              "a-short-disk-drops-idle-kept-trees: with 40 GB of margin every tree stays (%s, %s)" % (r, have()))
        free[0] = 225 * gb                                  # margin 15: two trees of 8 GB bring it to 31
        r = SR.drop_kept_trees_for_room()
        check(have() == ["half", "kept-0", "refresh", "tip"],
              "a-short-disk-drops-idle-kept-trees: the longest unused go first and no more than the room needs; a held "
              "tree stays (%s, %s)" % (r, have()))
        free[0] = 200 * gb                                  # margin -10: all it may take
        r = SR.drop_kept_trees_for_room()
        check(have() == ["half", "refresh", "tip"] and r.get("margin_gb") == -2.0,
              "a-short-disk-drops-idle-kept-trees: a tree used within the hour, a held one and one with no .git stay, "
              "and the record reads the margin after (%s, %s)" % (r, have()))
        with patch.object(SC, "pool_floor_bytes", side_effect=SC.FloorUnreadable("no store")):
            tree("text", 80)
            r = SR.drop_kept_trees_for_room()
        check("no store" in r.get("error", "") and "text" in have(),
              "a-short-disk-drops-idle-kept-trees: an unreadable floor drops nothing and says so (%s)" % r)
    finally:
        for x in reversed(patches):
            x.stop()
        os.close(held)


def t_a_clone_keeps_no_kept_tree_of_its_own():
    top, a, b = repo("legacy")
    old = os.path.join(top, ".git", KEPT)
    os.makedirs(os.path.join(old, "src"))
    Path(old, "src", "f").write_text("a full checkout of the old layout\n")
    flag = os.path.join(BASE, "legacy.flag")
    h = subprocess.Popen([sys.executable, "-c", HOLDER, old + ".lock", flag])
    try:
        for _ in range(200):
            if os.path.exists(flag):
                break
            time.sleep(0.05)
        _t, why, o = tree_at(top, keep=lambda t: exact(top, t, b))
        check(os.path.isdir(old) and why is None and "stays for now" in o,
              "a-clone-keeps-no-kept-tree-of-its-own: while an older publish holds the clone's own kept tree, it stays "
              "and the checks still run (%s)" % why)
    finally:
        h.kill()
        h.wait()
    _t, why, o = tree_at(top, keep=lambda t: exact(top, t, b))
    check(not os.path.exists(old) and why is None and "removed this clone's own kept tree" in o,
          "a-clone-keeps-no-kept-tree-of-its-own: the next call removes the clone's own kept tree and says so (%r)"
          % o.strip()[:160])



def t_the_mutants_harness_wants_a_green_unmutated_run():
    """A suite already red on the unchanged publish.py reads red under every plant too: each would count as caught."""
    red = subprocess.CompletedProcess([], 1, "FAIL a promise already red on this host\n", "")
    with patch.object(subprocess, "run", return_value=red) as run:
        code, o = quiet(mutants)
    check(code == 2 and run.call_count == 1 and "HARNESS BROKEN" in o,
          "the-mutants-harness-wants-a-green-unmutated-run: a red unmutated copy ends the harness with 2, before any "
          "plant (exit %s, %d run(s))" % (code, run.call_count))


# (name, old text, new text): each plant breaks one promise in a copy of publish.py
MUTANTS = [
    ("no clean of a check run's files", '(["clean", "-q", "-ffdx"], ["checkout"', '(["checkout"'),
    ("checkout without -f keeps an edit", '["checkout", "-q", "-f", "--detach", head]', '["checkout", "-q", "--detach", head]'),
    ("no ref sync", "    why = _sync_kept_refs(top, tree)\n", "    why = None\n"),
    ("a clean that exits 0 and keeps ignored files, and no status reading behind it",
     '    if r.returncode or r.stdout.strip():\n        return "git status', '    if False:\n        return "git status'),
    ("a broken kept tree is used as it is", 'if os.path.lexists(kept) else "none kept yet"', 'if False else "none kept yet"'),
    ("the lock is ignored", "        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)\n    except OSError:\n        os.close(fd)\n"
     "        return None, \"another", "        pass\n    except OSError:\n        os.close(fd)\n        return None, \"another"),
    ("a read-only folder blocks the fresh tree", '    shutil.rmtree(p, **({"onexc": fix} if sys.version_info >= (3, 12) else {"onerror": fix}))', "    shutil.rmtree(p, ignore_errors=True)"),
    ("rev is ignored", "    head = out(top, \"rev-parse\", rev)\n    t0", "    head = out(top, \"rev-parse\", \"HEAD\")\n    t0"),
    ("SIGTERM kills no check", "    _kill_own_sessions()\n    raise SystemExit", "    raise SystemExit"),
    ("SIGTERM skips clean-up", "    raise SystemExit(128 + signum)", "    os._exit(128 + signum)"),
    ("an unreadable process table stops SIGTERM's unwind", "    _kill_own_sessions()\n    raise SystemExit(128 + signum)",
     "    _kill_own_sessions()\n    if sys.platform == \"darwin\":\n        return\n    raise SystemExit(128 + signum)"),
    ("alternates not repointed", '            f.write(_objects_of(top) + "\\n")', "            pass"),
    ("origin stays the last clone's", '    r = _treegit(tree, "config", "remote.origin.url", top)', '    r = _treegit(tree, "config", "core.bare")'),
    ("a fresh tree in the git dir again", "    fresh_dir = _machine_fresh_dir(top) or gitdir\n", "    fresh_dir = gitdir\n"),
    ("a fresh tree skips the fresh subfolder", '    d = os.path.join(machine, "fresh")\n', "    d = machine\n"),
    ("a stale leftover in the machine fresh dir stays", "    for d in sorted({gitdir, fresh_dir}):\n", "    for d in (gitdir,):\n"),
    ("the machine root reaches a fixture root", '        if machine and not os.environ.get("PUBLISH_RM_ROOT") and',
     "        if machine and"),
    ("the machine root reaches a patched root", "os.path.realpath(RM_ROOT) == os.path.realpath(MACHINE_RM_ROOT):",
     "True:"),
    ("a clone on the large volume keeps a private tree", "    if _under_root(top, RM_ROOT) or _on_machine_big_volume(top):",
     "    if _under_root(top, RM_ROOT):"),
    ("the large volume reaches a fixture root", '    if not big or os.environ.get("PUBLISH_RM_ROOT") or \\\n            os.path.realpath(RM_ROOT) != os.path.realpath(MACHINE_RM_ROOT):\n        return False',
     "    if not big:\n        return False"),
    ("one kept tree per clone again", "    root = kept_root(top)\n    if root is None:", '    root = None\n    if root is None:'),
    ("the old per-clone tree stays", "    dropped = _drop_clone_kept(gitdir) if", "    dropped = None if"),
    ("a temp repo writes the machine's trees", '        return os.path.join(RM_ROOT, "treecheck-kept")\n    return None',
     '        return os.path.join(RM_ROOT, "treecheck-kept")\n    return os.path.join(RM_ROOT, "treecheck-kept")'),
    ("a short disk drops no kept tree", "        if not short():\n            break\n", "        break\n"),
    ("a short disk drops more than the room needs", "        if not short():\n            break\n", ""),
    ("a short disk drops the newest first", "sorted((at, n) for at, n in found if at is not None):",
     "sorted(((at, n) for at, n in found if at is not None), reverse=True):"),
    ("a short disk drops a tree just used", "time.time() - at > idle_s", "time.time() - at > -1e9"),
    ("a short disk drops a held tree", "        if fd is None:\n            continue\n        try:\n            at = used(p)",
     "        fd = fd if fd is not None else os.open(os.devnull, os.O_RDONLY)\n        try:\n            at = used(p)"),
    ("a tree that nothing uses stays", "st_mtime > KEPT_IDLE_S", "st_mtime > 1e12"),
    ("a tree left in the default root stays", "    _drop_extra_kept(old, keep_none=True)\n", "    pass\n"),
    ("a held tree in the default root is removed",
     "        try:\n            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)\n        except BlockingIOError:\n            os.close(fd)\n            continue\n",
     "        pass\n"),
    ("one kept tree whatever the slots", "names = sorted((CHECKTREE_PREFIX + \"kept-%d\" % i for i in range(kept_n()))",
     "names = sorted((CHECKTREE_PREFIX + \"kept-%d\" % i for i in range(1))"),
    ("a check tree keeps a tree of its own", ".startswith(CHECKTREE_PREFIX) and kept_root(top) is None:", ".startswith(CHECKTREE_PREFIX) and False:"),
    ("a red re-run makes fresh trees though a kept tree is free", ".startswith(CHECKTREE_PREFIX) and kept_root(top) is None:",
     ".startswith(CHECKTREE_PREFIX):"),
    ("a leftover inside the kept tree stays", "        if n.startswith(CHECKTREE_PREFIX):\n            _rmtree_hard(os.path.join(gd, n))",
     "        if False:\n            _rmtree_hard(os.path.join(gd, n))"),
    ("a fresh tree every time", "            if why is None:\n                how", "            if False:\n                how"),
    ("a red re-run checks out HEAD's commit again", "    if committed:\n        src = _kept_top_of(top)",
     "    if False:\n        src = _kept_top_of(top)"),
    ("a red re-run in the checks' tree as the door left it",
     '        why = _reuse_kept(src, top, head) if src else "it names no clone"',
     "        why = None"),
    ("a red re-run in a checks' tree that names no clone, as the door left it",
     'if src else "it names no clone"', "if src else None"),
    ("a red re-run in a checks' tree that cannot be made exact, as the door left it",
     '        if why is None:\n            if lands:\n                run(top, "update-ref"', '        if True:\n            if lands:\n                run(top, "update-ref"'),
]


def _run_on_copy(source):
    """Run the promises against a temp copy of publish.py that holds `source`. -> the finished run."""
    d = tempfile.mkdtemp(prefix="tckept-mut-", dir=os.path.expanduser("~/.cache"))
    try:
        f = os.path.join(d, "publish.py")
        with open(f, "w") as fh:
            fh.write(source)
        return subprocess.run([sys.executable, os.path.abspath(__file__)],
                              env=dict(os.environ, PUBLISH_UNDER_TEST=f, PYTHONUNBUFFERED="1"),
                              capture_output=True, text=True)
    finally:
        shutil.rmtree(d, True)


def mutants():
    src = open(os.path.join(HERE, "publish.py")).read()
    r = _run_on_copy(src)
    if r.returncode:
        red = [ln for ln in r.stdout.splitlines() if ln.startswith("FAIL ")]
        print("HARNESS BROKEN: the unmutated copy of publish.py does not run green (exit %d), so no plant can be "
              "judged: %s" % (r.returncode, "\n".join(red) or r.stderr.strip()[-600:]))
        return 2
    bad = 0
    for name, old, new in MUTANTS:
        if src.count(old) != 1:
            print("HARNESS BROKEN: the plant %r does not match publish.py once (%d)" % (name, src.count(old)))
            return 2
        mutated = src.replace(old, new)
        if name.startswith("a clean that exits 0"):
            mutated = mutated.replace('(["clean", "-q", "-ffdx"]', '(["clean", "-q", "-ffd"]')
        r = _run_on_copy(mutated)
        # a FAIL line and a non-zero exit: the plant "SIGTERM skips clean-up" fails its promise, then its os._exit ends
        # the whole suite with 143 at a later in-process SIGTERM (unbuffered, or that exit loses the FAIL line), so an
        # exit of 1 alone read it as got past
        caught = r.returncode != 0 and "FAIL " in r.stdout
        bad += not caught
        print("%s plant %r -> exit %d, %d FAIL line(s)" % ("CAUGHT" if caught else "NOT CAUGHT", name, r.returncode,
                                                            r.stdout.count("\nFAIL ") + r.stdout.startswith("FAIL ")))
    print("RESULT: %s" % ("every plant caught" if not bad else "%d plant(s) got past" % bad))
    return 1 if bad else 0


def at_rev(rev):
    """Run the promises against publish.py and scratch_clone.py as commit `rev` holds them. -> the run's exit code."""
    d = tempfile.mkdtemp(prefix="tckept-rev-", dir=os.path.expanduser("~/.cache"))
    try:
        for f in os.listdir(HERE):
            if f.endswith(".py") or f.endswith(".json"):
                shutil.copy(os.path.join(HERE, f), d)
        for f in ("publish.py", "scratch_clone.py"):
            r = subprocess.run(["git", "-C", HERE, "show", "%s:src/RimMandrake/Utils/%s" % (rev, f)],
                               capture_output=True, text=True)
            if r.returncode:
                print("HARNESS BROKEN: git show %s:%s: %s" % (rev, f, r.stderr.strip()))
                return 2
            open(os.path.join(d, f), "w").write(r.stdout)
        r = subprocess.run([sys.executable, os.path.abspath(__file__)],
                           env=dict(os.environ, PUBLISH_UNDER_TEST=os.path.join(d, "publish.py")))
        return r.returncode
    finally:
        shutil.rmtree(d, True)


def main():
    if "--mutants" in sys.argv:
        return mutants()
    if "--rev" in sys.argv:
        return at_rev(sys.argv[sys.argv.index("--rev") + 1])
    tests = [t_a_second_checkout_rewrites_only_the_files_that_differ, t_the_kept_tree_is_exactly_the_commit,
             t_a_tree_that_cannot_be_made_exact_is_made_fresh, t_a_second_user_makes_its_own_tree,
             t_a_rev_other_than_head_is_checked_out, t_a_clone_back_from_the_pool_gets_no_wrong_tree,
             t_a_check_tree_keeps_no_tree_of_its_own, t_a_red_re_run_of_the_commit_takes_the_checks_own_tree,
             t_a_killed_publish_leaves_no_random_tree, t_darwin_ends_only_its_own_check_groups,
             t_one_kept_tree_serves_every_clone_of_the_machine, t_a_clone_keeps_no_kept_tree_of_its_own,
             t_a_repo_outside_rm_root_keeps_its_tree_in_its_own_git_dir,
             t_the_machine_kept_root_serves_only_its_clones, t_a_clone_on_the_large_volume_gets_the_machine_kept_root,
             t_a_fresh_tree_goes_to_the_machine_kept_root,
             t_a_tree_left_in_the_default_root_is_removed, t_a_kept_tree_that_no_lane_uses_is_removed,
             t_a_short_disk_drops_idle_kept_trees, t_the_mutants_harness_wants_a_green_unmutated_run]
    for t in tests:
        try:
            t()
        except Exception as e:                # a test that crashes is a red, named
            check(False, "%s crashed: %s: %s" % (t.__name__[2:].replace("_", "-"), type(e).__name__, e))
    print("RESULT: %s" % ("GREEN, %d tests" % len(tests) if not FAILS else "RED, %d failing" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
