#!/usr/bin/env python3
"""Copy the pictures that Mandrake walked from the HanSolo run into this repo, byte for byte.

The walked build is commit f4e5dd15b of ~/hansolo (run Pyrelands-20261218T222406Z): Pyrelands 1.0.5 and Deep Desert
Tribes 0.2.3, passed on 2026-12-21. The Tusken cast's pictures are by guy762 (KotOR Core), as in our Armoury; the glass
sand is the same file as Stillsand's.
Run: python3 src/RimUtinni/PyrelandsMechanics/copy_walked_art.py [path of the hansolo clone]
"""
import argparse
import os
import subprocess

COMMIT = "f4e5dd15b"
MOD = "runs/Pyrelands-20261218T222406Z/mod/"
SRC = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
TREES = {"PyrelandsMechanics/CastTusken/Textures": "RimUtinni/PyrelandsMechanics/CastTusken/Textures",
         "Pyrelands/Standalone/Textures": "RimMandrake/Pyrelands/Standalone/Textures"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("clone", nargs="?", default="~/hansolo", help="the hansolo clone to read (default: %(default)s)")
    clone = os.path.expanduser(ap.parse_args().clone)

    def git(*a):
        return subprocess.run(["git", "-C", clone, *a], check=True, stdout=subprocess.PIPE).stdout
    n = 0
    for tree, dest in TREES.items():
        for p in git("ls-tree", "-r", "--name-only", COMMIT, MOD + tree).decode().splitlines():
            if not p.endswith(".png"):
                continue
            out = os.path.join(SRC, dest, os.path.relpath(p, MOD + tree))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as f:
                f.write(git("show", "%s:%s" % (COMMIT, p)))
            n += 1
    print("copied %d pictures from %s" % (n, COMMIT))


if __name__ == "__main__":
    main()
