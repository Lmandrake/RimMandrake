#!/usr/bin/env python3
"""land_run_art.py: a landed run's pictures go through the art ledger. In a throwaway git repository with a stand-in ledger:
a plan changes nothing; an install starts from the base's bytes; a second run installs nothing twice; a refused picture is left
with the base's bytes and exits 1; a base that git cannot read is "could not look" (2), never "nothing to do".

    python3 src/RimMandrake/Utils/art/selftest_land_run_art.py
"""
import contextlib
import hashlib
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import land_run_art as T  # noqa: E402

FAILED = []


def check(what, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else "  " + str(detail)[:300]))
    if not ok:
        FAILED.append(what)


class Ledger:
    """The artledger surface that the tool uses, over dicts."""
    class Refused(Exception):
        pass

    def __init__(self, root):
        self.root, self.live, self.prev, self.kept, self.stored, self.replaced = root, {}, [], set(), {}, []

    def locate(self, dest):
        a, b = str(Path(dest).relative_to(self.root)).split("/Textures/")
        return a, b

    mod_key = rel_key = staticmethod(lambda x: x)
    sha256_bytes = staticmethod(lambda b: hashlib.sha256(b).hexdigest())

    def cached_index(self):
        return self

    def store_put_bytes(self, data):
        sha = self.sha256_bytes(data)
        self.stored[sha] = data
        return sha

    def install(self, mod, rel, sha, *, reason=None, replace_owner_said=None, dry_run=False, data=None):
        dest = self.root / mod / "Textures" / rel
        if data is not None:
            if not dry_run or self.sha256_bytes(data) != sha:
                raise self.Refused("bad dry-run data")
        else:
            if sha not in self.stored:
                raise self.Refused("not in store")
            data = self.stored[sha]
        tracked = subprocess.run(["git", "-C", str(self.root), "ls-files", "--", str(dest)], capture_output=True, timeout=60).stdout
        if tracked and not dest.exists():
            raise self.Refused("tracked and absent: a slim clone")
        if rel in self.kept and not (replace_owner_said and replace_owner_said.strip()):
            raise self.Refused("he kept it")
        if dry_run:
            return
        self.prev.append((rel, dest.read_bytes() if dest.exists() else None))
        if replace_owner_said:
            self.replaced.append((rel, replace_owner_said))
        dest.write_bytes(data)
        self.live[(mod, rel)] = {"sha": sha}

    def install_bytes(self, dest, data, reason, dry_run):
        key = self.locate(dest)
        tracked = subprocess.run(["git", "-C", str(self.root), "ls-files", "--", str(dest)], capture_output=True, timeout=60).stdout
        if tracked and not Path(dest).exists():
            raise self.Refused("tracked and absent: a slim clone")
        if key[1] in self.kept:
            raise self.Refused("he kept it")
        if dry_run:
            return
        self.prev.append((key[1], Path(dest).read_bytes() if Path(dest).exists() else None))
        Path(dest).write_bytes(data)
        self.live[key] = {"sha": self.sha256_bytes(data)}


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        rc = T.main(list(args))
    return rc, out.getvalue()


def main():
    with tempfile.TemporaryDirectory(prefix="land_run_art_") as d:
        root = Path(d)
        env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_SYSTEM="/dev/null")

        def git(*a):
            return subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, env=env, timeout=60).stdout
        tex = root / "src/T/M/Textures"
        tex.mkdir(parents=True)
        (tex / "old.png").write_bytes(b"old 1")
        (tex / "kept.png").write_bytes(b"kept 1")
        git("init", "-q", "-b", "main"); git("add", "src"); git("commit", "-q", "-m", "base", "--", "src"); git("tag", "base")
        (tex / "old.png").write_bytes(b"old 2"); (tex / "kept.png").write_bytes(b"kept 2"); (tex / "new.png").write_bytes(b"new 1")
        git("add", "src"); git("commit", "-q", "-m", "landing", "--", "src")
        led = Ledger(root)
        led.kept.add("kept.png")
        T.ROOT, T.L = root, led

        rc, out = run("--base", "base", "src/T/M")
        same = [(tex / n).read_bytes() for n in ("old.png", "kept.png", "new.png")] == [b"old 2", b"kept 2", b"new 1"]
        check("a plan writes nothing, in the tree or the ledger", same and not led.live and rc == 1 and "3 picture(s)" in out, out)
        check("the plan takes a committed new picture as --apply does", "new.png  would go in" in out, out)
        rc, out = run("--base", "base", "--apply", "src/T/M")
        check("an install starts from the base's bytes, and from none for a new picture", dict(led.prev) == {"old.png": b"old 1", "new.png": None}, led.prev)
        check("the new bytes lie in the tree", (tex / "old.png").read_bytes() == b"old 2" and (tex / "new.png").read_bytes() == b"new 1")
        check("a refused picture keeps the base's bytes and the exit is 1", rc == 1 and (tex / "kept.png").read_bytes() == b"kept 1" and "he kept it" in out, out)
        rc, out = run("--base", "base", "--apply", "src/T/M")
        check("a second run installs nothing twice and exits 0", rc == 0 and len(led.prev) == 2 and out.count("already in") == 2, out)

        # Untracked new picture (copied over src/, never git-added)
        (tex / "untracked.png").write_bytes(b"fresh 1")
        rc, out = run("--base", "base", "src/T/M")
        check("an untracked new picture is planned without writing", rc == 0 and "untracked.png  would go in" in out and ("src/T/M", "untracked.png") not in led.live and (tex / "untracked.png").read_bytes() == b"fresh 1", out)
        rc, out = run("--base", "base", "--apply", "src/T/M")
        check("an untracked new picture installs from none", rc == 0 and "untracked.png  in" in out and dict(led.prev).get("untracked.png") is None and ("src/T/M", "untracked.png") in led.live and (tex / "untracked.png").read_bytes() == b"fresh 1", (rc, out, led.prev))

        # --replace-owner-said plan and apply on a kept picture
        (tex / "kept.png").write_bytes(b"kept 2")
        rc, out = run("--base", "base", "--replace-owner-said", "replace kept art", "src/T/M")
        check("a --replace-owner-said plan writes nothing to store or ledger", rc == 0 and "kept.png  would go in" in out and not led.stored and ("src/T/M", "kept.png") not in led.live and (tex / "kept.png").read_bytes() == b"kept 2", (rc, out, led.stored))
        rc, out = run("--base", "base", "--apply", "--replace-owner-said", "replace kept art", "src/T/M")
        check("--replace-owner-said --apply installs the kept picture from base bytes", rc == 0 and "kept.png  in" in out and (tex / "kept.png").read_bytes() == b"kept 2" and led.replaced == [("kept.png", "replace kept art")] and dict(led.prev).get("kept.png") == b"kept 1" and bool(led.stored), (rc, out, led.replaced, led.prev))

        # Committed/staged new picture with unstaged edits on disk: plan and apply must leave the git index untouched
        (tex / "new.png").write_bytes(b"new 2")
        stage_before = git("ls-files", "--stage", "--", "src/T/M/Textures/new.png")
        rc, out = run("--base", "base", "src/T/M")
        stage_after_plan = git("ls-files", "--stage", "--", "src/T/M/Textures/new.png")
        check("a plan leaves a tracked new picture's git index entry untouched when disk has unstaged edits", rc == 0 and "new.png  would go in" in out and (tex / "new.png").read_bytes() == b"new 2" and stage_after_plan == stage_before, (stage_before, stage_after_plan, out))
        # A git index lock failure during land() must not leave the new picture deleted on disk
        lock = root / ".git" / "index.lock"
        lock.write_bytes(b"")
        raised = False
        try:
            list(T.land("base", ["src/T/M/Textures/new.png"], False, None))
        except RuntimeError:
            raised = True
        finally:
            lock.unlink(missing_ok=True)
        check("a git rm --cached failure restores the new picture on disk", raised and (tex / "new.png").exists() and (tex / "new.png").read_bytes() == b"new 2", (raised, (tex / "new.png").exists()))
        rc, out = run("--base", "base", "--apply", "src/T/M")
        stage_after_apply = git("ls-files", "--stage", "--", "src/T/M/Textures/new.png")
        check("--apply installs the edited new picture without staging its unstaged bytes", rc == 0 and "new.png  in" in out and (tex / "new.png").read_bytes() == b"new 2" and stage_after_apply == stage_before, (stage_before, stage_after_apply, out))

        # Git is asked a fixed number of times, whatever the number of new pictures
        def calls(n, tag):
            for k in range(n):
                (tex / ("%s%d.png" % (tag, k))).write_bytes(b"%s %d" % (tag.encode(), k))
            git("add", "src")
            before, real, seen = git("ls-files", "--stage", "--", "src"), T.git, []
            T.git = lambda *a, **k: (seen.append(a[0]), real(*a, **k))[1]
            try:
                rc, out = run("--base", "base", "--apply", "src/T/M")
            finally:
                T.git = real
            check("%d new pictures go in and the index stays as it was" % n, rc == 0 and out.count("  in\n") == n and git("ls-files", "--stage", "--", "src") == before, out)
            return len(seen)
        few, many = calls(2, "few"), calls(20, "many")
        check("ten times the new pictures ask git no more often", few == many, (few, many))

        git("mv", "src/T/M/Textures/old.png", "src/T/M/Textures/moved.png")
        rc, out = run("--base", "base", "src/T/M")
        check("a moved picture is listed under its new name", "moved.png" in out, out)
        rc, out = run("--base", "base", "src/T/Mistyped")
        check("a path that names nothing is COULD NOT LOOK, exit 2", rc == 2 and "neither on disk" in out, (rc, out))
        rc, out = run("--base", "no-such-commit", "src/T/M")
        check("an unreadable base is COULD NOT LOOK, exit 2", rc == 2 and "COULD NOT LOOK" in out, (rc, out))
    print("selftest_land_run_art: " + ("FAILED " + ", ".join(FAILED) if FAILED else "OK"))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
