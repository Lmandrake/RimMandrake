#!/usr/bin/env python3
"""selftest_seat_sync_head_moved_under_carry.py — a refused move never writes old bytes over a file that HEAD already holds.

RIMMANDRAKE_FIND_WHAT_DROPPED_REVIEW_RECORD_LINE_DISPATCH_CLONE_STUCK (the dispatch clone, 2026-12-01 11:55-12:02 PST):
a publish carried upstream's new line into a clean shard (reset_merging), a second writer of the same clone (the deploy
pull, after _clean_landed_dirt) moved HEAD to a NEWER commit and git wrote the same bytes, and the publish then refused
("HEAD moved under the merge"). Its undo (_uncarry) took upstream's line back out: the file read "starts with what the
carry wrote", which git's own checkout also satisfies. The shard ended one line short of HEAD, dirty for good, and every
later ./sync refused: 52 commits behind.

Upstream appends to a union shard (T1), then changes an unrelated file (T2). A second writer moves to T2
just after the carry or just after the index update. In the latter case an editor save makes the reset refuse.
After either refusal both the shard and its index entry must match HEAD.

`--at REV` replays seat_sync.py as it was at commit REV (the rest of the repo stays as now): the class guard of
OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW is shown red on the 2026-12-01 instance with `--at a642abb183^`.

    python3 src/RimMandrake/Utils/selftest_seat_sync_head_moved_under_carry.py [--at REV]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import seat_sync as S  # noqa: E402

SHARD = "infrastructure/state/ledger/events/BENCH.jsonl"
FAILS = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def git(cwd, *a):
    return subprocess.run(["git", "-C", cwd] + list(a), check=True, capture_output=True, text=True).stdout.strip()


def write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p) or root, exist_ok=True)
    with open(p, "w") as f:
        f.write(text)


def replay_at(rev):
    """-> seat_sync as it was at `rev`, with __file__ the real path, so its paths resolve into this repo."""
    import types
    rel = "src/RimMandrake/Utils/seat_sync.py"
    root = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    src = subprocess.run(["git", "-C", root, "show", "%s:%s" % (rev, rel)], capture_output=True, text=True, check=True,
                         timeout=60, stdin=subprocess.DEVNULL).stdout  # hang guard: a local git show takes < 1 s
    mod = types.ModuleType("seat_sync")
    mod.__file__ = os.path.join(root, rel)
    sys.modules["seat_sync"] = mod
    exec(compile(src, "%s@%s" % (rel, rev), "exec"), mod.__dict__)
    return mod


def run_case(move_during_reset):
    with tempfile.TemporaryDirectory() as td:
        for k, v in {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                     "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": "/dev/null", "LC_ALL": "C"}.items():
            os.environ[k] = v
        o, a, b = (os.path.join(td, n) for n in ("o.git", "a", "b"))
        git(td, "init", "-q", "--bare", "-b", "main", o)
        git(td, "clone", "-q", o, a)
        write(a, ".gitattributes", "infrastructure/state/ledger/events/*.jsonl merge=union\n")
        write(a, SHARD, '{"e":1}\n')
        write(a, "other.txt", "o1\n")
        git(a, "add", "-A")
        git(a, "commit", "-q", "-m", "base")
        git(a, "push", "-q", "origin", "main")
        git(td, "clone", "-q", o, b)
        head = git(b, "rev-parse", "HEAD")
        write(a, SHARD, '{"e":1}\n{"e":"upstream"}\n')
        git(a, "commit", "-q", "-am", "T1: upstream appends")
        git(a, "push", "-q", "origin", "main")
        t1 = git(a, "rev-parse", "HEAD")
        write(a, "other.txt", "o2\n")
        git(a, "commit", "-q", "-am", "T2: leaves the shard alone")
        git(a, "push", "-q", "origin", "main")
        t2 = git(a, "rev-parse", "HEAD")
        git(b, "fetch", "-q", "origin")

        real_carry, real_reset = S._carry, S.reset_keep

        def move_to_newer_head():
            # The deploy updater clears the landed dirt before moving the clone.
            git(b, "restore", "--source", head, "--staged", "--worktree", "--", SHARD)
            git(b, "reset", "-q", "--keep", t2)

        def carry_then_move(g, it, park):
            real_carry(g, it, park)
            move_to_newer_head()

        def move_then_reset(g, old, target, keep):
            move_to_newer_head()
            write(b, "other.txt", "a save after the move\n")
            return real_reset(g, old, target, keep)

        if move_during_reset:
            method, replacement, expected = "reset_keep", move_then_reset, "Entry 'other.txt' not uptodate"
        else:
            method, replacement, expected = "_carry", carry_then_move, "HEAD moved under the merge"
        refusal = ""
        with patch.object(S, method, replacement):
            try:
                S.reset_merging(S.Git(b), head, t1)
            except S.Refused as exc:
                refusal = str(exc)
        check(expected in refusal, f"the move refuses for {expected!r} ({refusal})")
        check(git(b, "rev-parse", "HEAD") == t2, "HEAD stays where the other writer put it")
        check(Path(b, SHARD).read_text() == git(b, "show", "HEAD:" + SHARD) + "\n",
              "the shard holds HEAD's bytes: the refusal's undo wrote nothing over git's checkout")
        status = git(b, "status", "--porcelain", "--", SHARD)
        check(not status, f"the shard and its index entry match HEAD (status: {status!r})")


def main(argv):
    global S
    if "--at" in argv:
        rev = argv[argv.index("--at") + 1]
        S = replay_at(rev)
        print("     seat_sync.py replayed at %s" % rev)
    for move_during_reset in (False, True):
        run_case(move_during_reset)
    print("ALL PASS" if not FAILS else "%d FAIL" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
