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
    """The five names of artledger that the tool uses, over a dict."""
    class Refused(Exception):
        pass

    def __init__(self, root):
        self.root, self.live, self.prev, self.kept = root, {}, [], set()

    def locate(self, dest):
        a, b = str(Path(dest).relative_to(self.root)).split("/Textures/")
        return a, b

    mod_key = rel_key = staticmethod(lambda x: x)
    sha256_bytes = staticmethod(lambda b: hashlib.sha256(b).hexdigest())

    def cached_index(self):
        return self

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
            subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, env=env, timeout=60)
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
