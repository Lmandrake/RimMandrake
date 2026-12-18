#!/usr/bin/env python3
"""selftest_rimflow_author.py - every commit a pipeline unit makes is authored and committed as RimFlow; the owner's own
commits keep his name (owner ruling by question card, 2026-12-17: pipeline author name "RimFlow").

The layer: one drop-in, `50-rimflow-author.conf`, in each unit-family drop-in folder of src/RimMandrake/Utils/systemd
(rm-.service.d, testq-.service.d, timer-guard.service.d, account-plan.service.d). systemd applies a prefix drop-in to
every unit of that name, transient ones too (rm-role-*, rm-detached-*), and rm-deploy-update installs drifted drop-ins.
No clone's git config changes, so a commit from the owner's hand or his Claude windows still reads "Lukas Mandrake".

Promises, one check each:
  covered    every shipped *.service (this folder and every host folder) falls under a family that carries the drop-in
  address    the drop-in sets author and committer name RimFlow and exactly the public 313496996+ noreply address
  behaviour  a commit made with the drop-in's environment in a fixture repo whose local config says "Lukas Mandrake"
             reads RimFlow as author and committer; the same commit without it reads Lukas Mandrake
  replay     a ./publish-style replay (GIT_AUTHOR_* of the original commit) keeps the owner as author, RimFlow committer

Fixtures only: a temp git repo; nothing reads or writes ~/.config/systemd/user or calls systemctl.

    python3 src/RimMandrake/Utils/selftest_rimflow_author.py
"""
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
UNITS = HERE / "systemd"
DROPIN = "50-rimflow-author.conf"
NOREPLY = "313496996+Lmandrake@users.noreply.github.com"
NAME = "RimFlow"
WANT = {"GIT_AUTHOR_NAME": NAME, "GIT_COMMITTER_NAME": NAME, "GIT_AUTHOR_EMAIL": NOREPLY, "GIT_COMMITTER_EMAIL": NOREPLY}
FAILS = []


def check(cond, msg, detail=""):
    print(("ok    " if cond else "FAIL  ") + msg + ("" if cond else "  %s" % (detail,)))
    if not cond:
        FAILS.append(msg)


def dropin_env(path):
    """-> {var: value} of every Environment= line of a drop-in (systemd's quoting is shell-like for these values)."""
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*Environment=(.*)", line)
        if m:
            for word in shlex.split(m.group(1)):
                k, _, v = word.partition("=")
                env[k] = v
    return env


def family_dirs():
    """-> [drop-in dir] that carry the RimFlow drop-in, in this folder and each host folder."""
    return sorted(p.parent for p in UNITS.rglob(DROPIN))


def covered(service, dirs):
    """True when a drop-in dir applies to `service` by systemd's rules: `<name>.service.d` or a dash-prefix `<p>-.service.d`."""
    for d in dirs:
        stem = d.name[:-len(".service.d")] if d.name.endswith(".service.d") else None
        if stem is None:
            continue
        if service == stem + ".service" or (stem.endswith("-") and service.startswith(stem)):
            return True
    return False


def git(repo, *a, env=None):
    base = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    base.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    base.update(env or {})
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, env=base, check=True).stdout


def main():
    dirs = family_dirs()
    check(bool(dirs), "the RimFlow drop-in ships in at least one unit family", str(UNITS))
    services = sorted(p.name for p in UNITS.rglob("*.service"))
    loose = [s for s in services if not covered(s, dirs)]
    check(services and not loose, "every shipped service falls under a family that carries the drop-in (%d services)"
          % len(services), loose[:8])
    for d in dirs:
        env = dropin_env(d / DROPIN)
        # exact equality: the public 313496996+ noreply, so neither Gmail nor a bare mandrake@ noreply can pass
        check(env == WANT, "%s/%s sets RimFlow and the public noreply address, nothing else" % (d.name, DROPIN), env)

    env = dropin_env(dirs[0] / DROPIN) if dirs else WANT
    with tempfile.TemporaryDirectory(prefix="rimflow_author_") as td:
        repo = Path(td)
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "user.name", "Lukas Mandrake")
        git(repo, "config", "user.email", NOREPLY)
        (repo / "a.txt").write_text("one\n")
        git(repo, "add", "a.txt")
        git(repo, "commit", "-q", "-m", "owner", env=None)
        owner = git(repo, "log", "-1", "--format=%an|%ae|%cn|%ce").strip()
        check(owner == "Lukas Mandrake|%s|Lukas Mandrake|%s" % (NOREPLY, NOREPLY),
              "a commit outside a pipeline unit keeps the owner's name", owner)
        (repo / "a.txt").write_text("two\n")
        git(repo, "commit", "-q", "-am", "pipeline", env=env)
        pipe = git(repo, "log", "-1", "--format=%an|%ae|%cn|%ce").strip()
        check(pipe == "%s|%s|%s|%s" % (NAME, NOREPLY, NAME, NOREPLY),
              "a commit under the drop-in's environment is RimFlow's, author and committer", pipe)
        # ./publish and land.sh re-create a commit with commit-tree and the original's GIT_AUTHOR_* (publish.py replay)
        tree = git(repo, "rev-parse", "HEAD~1^{tree}").strip()
        meta = git(repo, "show", "-s", "--format=%an%x00%ae%x00%aI", "HEAD~1").split("\0")
        replay_env = dict(env, GIT_AUTHOR_NAME=meta[0], GIT_AUTHOR_EMAIL=meta[1], GIT_AUTHOR_DATE=meta[2].strip())
        sha = subprocess.run(["git", "-C", str(repo), "commit-tree", tree, "-m", "owner"], capture_output=True, text=True,
                             check=True, env={**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
                                              "GIT_CONFIG_GLOBAL": "/dev/null", **replay_env}).stdout.strip()
        rep = git(repo, "log", "-1", "--format=%an|%cn", sha).strip()
        check(rep == "Lukas Mandrake|RimFlow", "a pipeline replay of the owner's commit keeps him as author", rep)

    print("%d FAIL" % len(FAILS) if FAILS else "all ok")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
