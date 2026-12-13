#!/usr/bin/env python3
"""selftest_publish_tree_room.py - the publish selection and style trees are made where RM_PUBLISH_TREE_DIR says
(RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A, row 0.3; design/specs/2026-12-12-machine-disk-layout/study.md).

The danger: each publish wrote an 18,672-file tree (821 MB) and a style tree (90 MB) into its clone's `.git` and deleted
them; on SteveDesktop that is the hard disk or the NVMe, and the selection step took 22 to 32 s while the disk stalled
(4.4 s in RAM). A tree left by a killed publish in the setting's folder (RAM there) is never freed until a reboot, so a
tree older than PUBLISH_TREE_STALE_S is removed the next time the folder is used.

Offline: a one-commit git fixture in a temp dir. Exit 0 all pass, 1 on any failure.
"""
import os
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import publish as P  # noqa: E402

FAILS = []


def check(ok, msg):
    print("%s  %s" % ("PASS" if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def sh(cwd, *a):
    return subprocess.run(["git", "-C", cwd] + list(a), check=True, capture_output=True, text=True).stdout.strip()


def main():
    with tempfile.TemporaryDirectory(prefix="treeroom-") as d:
        top = os.path.join(d, "top")
        os.makedirs(top)
        sh(top, "init", "-q", "-b", "main")
        sh(top, "config", "user.email", "t@example.org")
        sh(top, "config", "user.name", "t")
        open(os.path.join(top, "a.py"), "w").write("x = 1\n")
        sh(top, "add", "a.py")
        sh(top, "commit", "-q", "-m", "one")
        rev = sh(top, "rev-parse", "HEAD")
        gitdir = os.path.join(top, ".git")
        env = {k: v for k, v in os.environ.items() if k != P.PUBLISH_TREE_ENV}

        with patch.dict(os.environ, env, clear=True):
            with P.selection_tree(top, rev) as room:
                check(os.path.dirname(room) == gitdir and os.path.isfile(os.path.join(room, "a.py")),
                      "no setting: the selection tree is made in the clone's .git, as before (%s)" % room)

        base = os.path.join(d, "shm", "rm-publish")
        with patch.dict(os.environ, dict(env, **{P.PUBLISH_TREE_ENV: base})):
            with P.selection_tree(top, rev) as room:
                inside = os.path.dirname(room) == base and os.path.isfile(os.path.join(room, "a.py"))
                clean = not [n for n in os.listdir(gitdir) if n.startswith(P.CHECKTREE_PREFIX)]
            check(inside and clean and not os.path.exists(room),
                  "setting: the selection tree is made under the setting's folder (made if absent), none in .git, and gone after")
            with P.style_tree(top, rev, ["a.py"]) as room:
                inside = os.path.dirname(room) == base and os.path.isfile(os.path.join(room, "a.py"))
                clean = not [n for n in os.listdir(gitdir) if n.startswith(P.CHECKTREE_PREFIX)]
            check(inside and clean and not os.path.exists(room),
                  "setting: the style tree is made there too, none in .git, and gone after")

            old = os.path.join(base, P.CHECKTREE_PREFIX + "selection-killed")
            fresh = os.path.join(base, P.CHECKTREE_PREFIX + "selection-running")
            other = os.path.join(base, "keep-me")
            for p in (old, fresh, other):
                os.makedirs(p, exist_ok=True)
            past = time.time() - P.PUBLISH_TREE_STALE_S - 60
            os.utime(old, (past, past))
            os.utime(other, (past, past))
            with P.selection_tree(top, rev):
                pass
            check(not os.path.exists(old) and os.path.exists(fresh) and os.path.exists(other),
                  "a tree left by a killed publish (older than PUBLISH_TREE_STALE_S) is removed when the folder is next "
                  "used; a younger tree (a publish running now) and a folder of another name stay")

            os.mkdir(old)
            os.utime(old, (past, past))
            with P.style_tree(top, rev, ["a.py"]):
                pass
            check(not os.path.exists(old) and os.path.exists(fresh) and os.path.exists(other),
                  "using the folder for a style tree also reaps the stale tree and preserves the other directories")

        blocker = os.path.join(d, "afile")
        open(blocker, "w").close()
        with patch.dict(os.environ, dict(env, **{P.PUBLISH_TREE_ENV: os.path.join(blocker, "sub")})):
            with P.selection_tree(top, rev) as room:
                check(os.path.dirname(room) == gitdir and os.path.isfile(os.path.join(room, "a.py")),
                      "a setting that cannot be made: the tree falls back to the clone's .git, and the publish goes on")
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
