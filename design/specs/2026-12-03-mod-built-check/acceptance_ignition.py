#!/usr/bin/env python3
"""acceptance_ignition.py: the acceptance reading of mod_built.py on Ignition's real tree (item
RIMMANDRAKE_GATE_LOOKS_AND_LIVE_ON_MOD_BUILT_CARD_PASSED_UNBUILT). Evidence, not a selftest: it reads the mod as the
repository holds it, so its readings move with Ignition.

It reads Ignition at the commit where its Offline build card completed (88a1be1b80) and at HEAD. Then it makes
commits that no ref names (a temporary index; the work tree and every ref stay as they were): one on HEAD whose
build_state.md has the two where symbols corrected (the census brought up to date), which must read BUILT; and one
planted fault on top of that commit for each kind below, each of which must read NOT BUILT for its own reason.

    python3 design/specs/2026-12-03-mod-built-check/acceptance_ignition.py     exit 0 every reading as expected, 1 not
"""
import os
import subprocess
import sys
import tempfile

ROOT = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=120,
                      check=True).stdout.strip()
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "rimflow"))
import mod_built as MB      # noqa: E402

MOD, OLD = "Ignition", "88a1be1b80"
SRC, PAGE = "src/RimMandrake/Ignition", "design/concepts/Ignition/version/build_state.md"


def git(*args, env=None, data=None):
    p = subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, input=data, env=env, timeout=120)
    if p.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(args), p.stderr.decode()))
    return p.stdout


def show(rev, path):
    return git("show", "%s:%s" % (rev, path))


def commit_on(base, changes, msg):
    """-> a commit on base with changes ({path: bytes, or None to remove}), made in a temporary index."""
    with tempfile.TemporaryDirectory() as d:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(d, "index"))
        git("read-tree", base, env=env)
        for path, data in changes.items():
            if data is None:
                git("update-index", "--force-remove", path, env=env)
            else:
                blob = git("hash-object", "-w", "--stdin", data=data).decode().strip()
                git("update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, path), env=env)
        tree = git("write-tree", env=env).decode().strip()
    return git("commit-tree", tree, "-p", base, "-m", msg).decode().strip()


def line(name, r, want, reason=None):
    faults = [w for w, _p in r.get("faults") or []]
    good = r["state"] == want and (reason is None or any(reason in w for w in faults))
    print("%s  %-44s %s at %s: %d fault(s)%s" % ("ok  " if good else "FAIL", name, r["state"], (r.get("rev") or "?")[:10],
                                               len(faults), "".join("\n        - " + w[:200] for w in faults[:4])))
    return good


def main():
    good = True
    old = MB.read(ROOT, MOD, OLD)
    good &= line("Ignition at %s (card completed)" % OLD, old, MB.NOT_BUILT, "build_state.md is absent")
    head = git("rev-parse", "HEAD").decode().strip()
    now = MB.read(ROOT, MOD, head)
    print("      Ignition at HEAD %s as it is: %s (%s)" % (head[:10], now["state"], now["why"][:300]))
    page = show(head, PAGE).decode()
    fixed = (page.replace("Game/Comps.cs:RM_IgnitionDraw.Ember |", "Game/Comps.cs:RM_IgnitionDraw.EmberGlow |")
             .replace("Game/Blast.cs:SubmitBlast,Transmission;", "Game/Blast.cs:SubmitBlast,BlastTransmission;"))
    green = commit_on(head, {PAGE: fixed.encode()}, "acceptance: the census brought up to date (two where symbols)")
    good &= line("HEAD + the census brought up to date", MB.read(ROOT, MOD, green), MB.BUILT)

    about = show(green, SRC + "/About/About.xml").decode()
    defs = [p for p in git("ls-tree", "-r", "--name-only", green, "--", SRC + "/Defs").decode().split() if
            p.endswith(".xml")]
    dll = [p for p in git("ls-tree", "-r", "--name-only", green, "--", SRC + "/Assemblies").decode().split() if
           p.endswith(".dll")][0]
    first_row = next(ln for ln in fixed.splitlines() if ln.startswith("| bar_fire_edge |"))
    planted = [
        ("a not built row", {PAGE: fixed.replace(first_row, first_row.replace("| built |", "| not built |"))
                             .encode()}, "row bar_fire_edge"),
        ("a locked bar with no row", {PAGE: "\n".join(ln for ln in fixed.splitlines()
                                                      if not ln.startswith("| bar_turning_wind |")).encode()},
         "locked bar turning_wind"),
        ("Source changed after the census", {SRC + "/Source/Game/Fire.cs": show(green, SRC + "/Source/Game/Fire.cs")
                                             + b"\n// planted\n"}, "is older than the change"),
        ("a DLL that is not its source's build", {dll: b"MZ planted"}, "does not match its source"),
        ("Defs that do not parse", {defs[0]: b"<Defs><ThingDef>\n"}, "does not parse"),
        ("About.xml without packageId", {SRC + "/About/About.xml": about.replace("<packageId>", "<pid>")
                                         .replace("</packageId>", "</pid>").encode()}, "has no packageId"),
        ("a scene file the test table names, gone", {SRC + "/scenes/dn_turn_north.py": None}, "dn_turn_north.py"),
        ("a where symbol that exists nowhere", {PAGE: fixed.replace("Game/Fire.cs:TickFire,WetCell,CanIgnite",
                                                                    "Game/Fire.cs:TickFire,WetCell,CanIgniteGhost")
                                                .encode()}, "CanIgniteGhost"),
    ]
    for name, changes, reason in planted:
        c = commit_on(green, changes, "acceptance: planted fault: %s" % name)
        good &= line("planted: " + name, MB.read(ROOT, MOD, c), MB.NOT_BUILT, reason)
    print("ACCEPTANCE %s" % ("HOLDS" if good else "FAILS"))
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
