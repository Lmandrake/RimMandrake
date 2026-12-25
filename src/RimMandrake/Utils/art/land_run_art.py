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
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artledger as L  # noqa: E402

REASON = "script:src/RimMandrake/Utils/art/land_run_art.py"
ROOT = Path(__file__).resolve().parents[4]


def git(*args):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, timeout=300)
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


def base_bytes(base, rel):
    """The picture in base, or None when base has none there. A git failure raises: it is not "a new picture"."""
    return git("show", "%s:%s" % (base, rel)) if git("ls-tree", base, "--", rel) else None


def put(dest, data):
    if data is None:
        dest.unlink(missing_ok=True)
        return
    tmp = dest.with_name(dest.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, dest)


def land(base, rel, apply, words):
    dest, new, old = ROOT / rel, (ROOT / rel).read_bytes(), base_bytes(base, rel)
    mod, r = L.locate(dest)
    if L.cached_index().live.get((L.mod_key(mod), L.rel_key(r)), {}).get("sha") == L.sha256_bytes(new):
        return "already in"
    # a committed or staged new picture is known to git: with no file on disk the ledger would read it as a slim clone's gap
    stage = git("ls-files", "--stage", "--", rel).decode().strip() if old is None else ""
    keep_new = True          # a plan, or a fault of the tool: the tree goes back to what it was
    removed = False
    try:
        put(dest, old)
        if stage:
            git("rm", "-q", "--cached", "--", rel)
            removed = True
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
        if removed and dest.exists():
            mode, blob = stage.split()[:2]
            git("update-index", "--add", "--cacheinfo", mode, blob, rel)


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
    for rel in todo:
        said = land(a.base, rel, a.apply, a.replace_owner_said)
        bad += said.startswith("REFUSED")
        print("%s  %s" % (rel, said))
    print("land_run_art: %d picture(s) differ from %s, %d refused%s" % (len(todo), a.base, bad, "" if a.apply else " (plan only: --apply writes)"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
