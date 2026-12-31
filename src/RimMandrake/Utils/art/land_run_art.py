#!/usr/bin/env python3
"""land_run_art.py: put the pictures of a landed HanSolo run into the art ledger, the door that the push guard asks for.

    python3 src/RimMandrake/Utils/art/land_run_art.py --base origin/main [--apply] [--replace-owner-said "<his words>"] PATH...

PATH is a mod folder or a picture whose new bytes already lie in this clone (a run's mod copied over src/). For each picture under
a Textures folder that differs from --base the tool puts the base's bytes back (or none, for a new picture) and installs the new
bytes through artledger.install_bytes, so the ledger's chain starts at what main holds. Without --apply it changes nothing and says
what would happen. A picture that the owner kept is refused by the ledger, and is then left with the base's bytes; with
--replace-owner-said (his typed order to change these pictures) it goes in as his replacement. Exit: 0 all in, 1 at least one
refused, 2 could not look. The mod's walk is the judgement of these pictures; the tool judges none.
"""
import argparse
import contextlib
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artledger as L  # noqa: E402

REASON = "script:src/RimMandrake/Utils/art/land_run_art.py"
ROOT = Path(__file__).resolve().parents[4]
CHUNK = 500      # pictures out of the git index at a time


def git(*args, input=None):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, timeout=300, input=input)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(args[:3]), r.stderr.decode(errors="replace").strip()[:300]))
    return r.stdout


def changed(base, paths):
    """[repo-relative picture] under a Textures folder whose bytes on disk differ from base's; a new or moved one counts."""
    for p in paths:
        if not (ROOT / p).exists() and not git("ls-tree", base, "--", p.rstrip("/")):
            raise RuntimeError("%s is neither on disk nor in %s" % (p, base))
    tracked = git("diff", "--name-only", "--no-renames", "--diff-filter=AM", "-z", base, "--", *paths).decode().split("\0")
    fresh = git("ls-files", "--others", "--exclude-standard", "-z", "--", *paths).decode().split("\0")
    return sorted({p for p in tracked + fresh if "/Textures/" in p and p.lower().endswith(".png")})


def in_base(base, paths):
    """The names that base holds under paths, read once. A git failure raises: it is not "no such picture"."""
    return {p for p in git("ls-tree", "-r", "-z", "--name-only", base, "--", *paths).decode().split("\0") if p}


def staged(paths):
    """{picture: "mode blob"} of the git index under paths, read once."""
    rows = (r.split("\t", 1) for r in git("ls-files", "--stage", "-z", "--", *paths).decode().split("\0") if r)
    return {name: " ".join(info.split()[:2]) for info, name in rows}


@contextlib.contextmanager
def out_of_index(entries):
    """New pictures that git knows already leave the index while they are installed: with no file on disk the ledger would read
    such a picture as a slim clone's gap. Each one that is on disk at the end gets its entry back as it was."""
    if not entries:
        yield
        return
    git("update-index", "--force-remove", "-z", "--stdin", input="\0".join(entries).encode() + b"\0")
    try:
        yield
    finally:
        back = ["%s\t%s" % (e, rel) for rel, e in entries.items() if (ROOT / rel).exists()]
        if back:
            git("update-index", "-z", "--index-info", input="\0".join(back).encode() + b"\0")


def put(dest, data):
    if data is None:
        dest.unlink(missing_ok=True)
        return
    tmp = dest.with_name(dest.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, dest)


def already_in(rel):
    mod, r = L.locate(ROOT / rel)
    live = L.cached_index().live.get((L.mod_key(mod), L.rel_key(r)), {})
    return live.get("sha") == L.sha256_bytes((ROOT / rel).read_bytes())


def land_one(rel, old, apply, words):
    """Install one picture over `old`, the base's bytes (None: the base has none, and the index must not hold it now)."""
    dest = ROOT / rel
    new = dest.read_bytes()
    mod, r = L.locate(dest)
    keep_new = True          # a plan, or a fault of the tool: the tree goes back to what it was
    try:
        put(dest, old)
        if words:
            sha = L.store_put_bytes(new) if apply else L.sha256_bytes(new)
            L.install(mod, r, sha, reason=REASON, replace_owner_said=words, dry_run=not apply, data=None if apply else new)
        else:
            L.install_bytes(dest, new, reason=REASON, dry_run=not apply)
        keep_new = not apply
        return "in" if apply else "would go in"
    except L.Refused as e:
        keep_new = not apply
        return "REFUSED: " + str(e)
    finally:
        if keep_new:
            put(dest, new)


def land(base, todo, apply, words):
    """Yield (picture, what was said) for each. Git is read once for all and written twice a chunk, never per picture:
    a run's mod can bring tens of thousands of pictures, and a git call reads the whole index each time."""
    if not todo:
        return
    folders = sorted({rel.split("/Textures/")[0] for rel in todo})
    held, index = in_base(base, folders), staged(folders)
    for i in range(0, len(todo), CHUNK):
        part = todo[i:i + CHUNK]
        done = {rel for rel in part if already_in(rel)}
        with out_of_index({rel: index[rel] for rel in part if rel not in done and rel not in held and rel in index}):
            for rel in part:
                yield rel, "already in" if rel in done else land_one(
                    rel, git("show", "%s:%s" % (base, rel)) if rel in held else None, apply, words)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--replace-owner-said", metavar="WORDS")
    a = ap.parse_args(argv)
    try:
        todo = changed(a.base, a.paths)
    except RuntimeError as e:
        print("COULD NOT LOOK: %s" % e, file=sys.stderr)
        return 2
    bad = 0
    for rel, said in land(a.base, todo, a.apply, a.replace_owner_said):
        bad += said.startswith("REFUSED")
        print("%s  %s" % (rel, said), flush=True)
    print("land_run_art: %d picture(s) differ from %s, %d refused%s" % (len(todo), a.base, bad, "" if a.apply else " (plan only: --apply writes)"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
