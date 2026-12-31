#!/usr/bin/env python3
"""retire_orphan_art.py: retire Textures files that nothing draws, through the art ledger.

A texture is an orphan when no XML and no C# anywhere under src/ (Defs, Patches, Source, LoadFolders/version
folders such as `1.6/Defs`, Staged/ trees — every .xml/.cs outside obj/, bin/ and Textures/) names its texPath: not
the file's stem (Things/X/Y for Things/X/Y.png, facing suffixes _north/_east/_south/_west/_side/_front/_back
stripped, and a mask's base path: Y_m, Y_Mask, Y_northm name Y), not its folder (a Graphic_Random / Graphic_Collection texPath names the folder), and not its folder as a
string-literal prefix (`"Things/X/" + name` in C#). This script re-checks that before every retire and refuses a
file that anything still names, so the reason it writes is a verifiable mechanical tag.

Owner-KEPT pictures are refused (dry run and --apply alike) and reported, never forced: retiring one needs his words.
A picture shown on a review sheet (its sha in any `infrastructure/state/art/sheets/*.snapshot.json`, env
ART_SHEETS_DIR overrides) is refused as SHEET: it leaves by his ruling on that sheet (`art.py enact`), not as an orphan.
A shadowed stand-in is not refused as SHEET: `Textures/StandIn/<rel>` whose twin `Textures/<rel>` holds our render.
Nothing draws it, the sheet draws its bytes from the art store (which retire fills), and a pick of it on the sheet
installs from the store, so the sheet loses nothing (RIMMANDRAKE_RETIRE_SIXTEEN_DEAD_DONOR_PICTURES_HELD_BY_SHEETS).
This is THE route for leftover pictures: `leftovers.py` only pre-filters them and refuses to delete or retire one.
--apply never just deletes and never parks a copy in agent storage (the user's order, 2026-12-20: "delete old things period
don't just move aside"): artledger.retire archives the bytes in the art store, deletes the repo file and appends a `live`
event with sha None, so `art.py install <mod> <rel> <sha>` puts it back.

    python3 src/RimMandrake/Utils/art/retire_orphan_art.py --item <ITEM_ID> <Textures png path>...          # dry run
    python3 src/RimMandrake/Utils/art/retire_orphan_art.py --item <ITEM_ID> --apply <Textures png path>...  # retire

--covers retires another kind of leftover: an old picture that hides the right one. When two mods hold the same path under
Textures/, the game draws the picture of the mod that loads last, so an old picture in a patch mod hides the picture of
the base mod. A def names both, so the orphan check can never clear it. With --covers a file is retired only when another
mod under src/ holds a picture with other bytes at the same path that he kept or that the art ledger put in later, and
the file itself is not kept. You name the file, so you decide that its mod is the one that loads last.

--copy-of <mod folder> retires a second copy: a file is retired only when that mod holds the same bytes at the same path under
Textures/. The picture stays in the game, so a keep of his on it holds. You name the mod, so you decide that it is loaded
wherever the path is drawn.
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import artledger as A  # noqa: E402

FACING = re.compile(r"_(north|east|south|west|side|front|back)$")
# a CutoutComplex mask of a drawn texPath X: X_m / X_Mask (single) or X_northm / X_north_m (per facing). Its
# stripped stem is ADDED as a needle, never substituted: a stem merely ending in "m" must still match itself.
MASK = re.compile(r"(_(north|east|south|west|side|front|back))?(_?m|_?Mask)$")
SCAN_EXT = {".xml", ".cs"}
SKIP_PARTS = {"obj", "bin", "Textures", ".git", "node_modules"}


def corpus(src: Path) -> list[tuple[str, str]]:
    """(path relative to src's parent, text) for every .xml/.cs under src/ outside obj/, bin/ and Textures/:
    LoadFolders (`1.6/Defs`, `VehicleTier/Defs`), Staged/ trees and tool sources all count as readers — a miss here
    retires art something still draws."""
    out = []
    for f in sorted(src.rglob("*")):
        if f.suffix not in SCAN_EXT or SKIP_PARTS.intersection(f.relative_to(src).parts[:-1]) or not f.is_file():
            continue
        out.append((str(f.relative_to(src.parent)), f.read_text(encoding="utf-8", errors="replace")))
    return out


def readers(src: Path, needles: list[str], texts: list[tuple[str, str]] | None = None,
            prefixes: list[str] = ()) -> list[str]:
    """Every scanned file that contains one of `needles` as a whole texPath, or one of `prefixes` as a string
    literal ending in `/"` (a path built at runtime from that folder)."""
    pats = [re.compile(r"(?<![\w/])" + re.escape(n) + r"(?![\w/])") for n in needles]
    pats += [re.compile(r'"' + re.escape(p) + r'/"') for p in prefixes]
    return [rel for rel, text in (texts if texts is not None else corpus(src)) if any(p.search(text) for p in pats)]


SHA = re.compile(r"\b[0-9a-f]{64}\b")


def sheets_dir() -> Path:
    return Path(os.environ["ART_SHEETS_DIR"]) if os.environ.get("ART_SHEETS_DIR") else \
        A.REPO_ROOT / "infrastructure" / "state" / "art" / "sheets"


def sheet_shas() -> dict[str, str]:
    """sha -> the first review-sheet snapshot that shows it (every 64-hex string in every snapshot file)."""
    out: dict[str, str] = {}
    for f in sorted(sheets_dir().glob("*.snapshot.json")):
        for s in SHA.findall(f.read_text(encoding="utf-8", errors="replace")):
            out.setdefault(s, f.name)
    return out


def folder_of(rel: str) -> list[str]:
    return [rel.rsplit("/", 1)[0]] if "/" in rel else []


def shadowed_twin(path: Path) -> Path | None:
    """For Textures/StandIn/<rel>, the twin Textures/<rel> in the same mod when it exists (our render took the slot)."""
    parts = path.parts
    ks = [k for k in range(len(parts) - 1) if parts[k] == "Textures" and parts[k + 1] == "StandIn"]
    if not ks:
        return None
    twin = Path(*parts[:ks[-1] + 1], *parts[ks[-1] + 2:])
    return twin if twin.is_file() else None


def covered_twins(src: Path, idx, mod: str, rel: str, sha: str) -> list[str]:
    """The other mods under src/ whose picture at the same Textures/ path the file wrongly hides: it has other bytes,
    and he kept it, or the art ledger put it in after the file."""
    cover = idx.live.get((mod, rel), {})
    mine = cover.get("ts") if cover.get("sha") == sha else None
    out = []
    for f in sorted(src.glob(f"*/*/Textures/{glob.escape(rel)}")):
        twin_mod, _ = A.locate(f)
        twin = A.sha256_file(f)
        if twin_mod == mod or twin == sha:
            continue
        theirs = idx.live.get((twin_mod, rel), {})
        newer = mine and theirs.get("sha") == twin and (A._when(theirs.get("ts")) or 0) > (A._when(mine) or 0)
        if idx.protected(twin) or newer:
            out.append(twin_mod)
    return out


def needles_for(rel: str) -> list[str]:
    stem = rel[:-4] if rel.lower().endswith(".png") else rel
    out = [FACING.sub("", stem)]
    unmasked = MASK.sub("", stem)
    if unmasked and unmasked not in out:
        out.append(unmasked)
    if "/" in stem:
        out.append(stem.rsplit("/", 1)[0])
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--item", required=True, help="the rimflow item that found the orphans (goes in the reason)")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--covers", action="store_true", help="retire an old picture that hides a kept or newer "
                    "picture of the same path in another mod (see above), not an orphan")
    ap.add_argument("--copy-of", metavar="MOD", help="retire a second copy of a picture that MOD (src/<tier>/<mod>) "
                    "holds at the same path with the same bytes (see above)")
    a = ap.parse_args(argv)
    if a.covers and a.copy_of:
        print("--covers and --copy-of are two different questions: name one")
        return 2
    if not re.fullmatch(r"[A-Z0-9_]+", a.item):
        print("--item must be a rimflow id (A-Z, 0-9, _)")
        return 2
    reason = "script:src/RimMandrake/Utils/art/retire_orphan_art.py %s %s" % (
        "covers" if a.covers else "copy" if a.copy_of else "orphan", a.item)
    src = A.src_root()
    texts = [] if a.covers or a.copy_of else corpus(src)
    on_sheet = sheet_shas()
    if not on_sheet:
        print("UNMEASURED  no sha read from any review-sheet snapshot under %s: cannot clear a picture" % sheets_dir())
        return 2
    bad = 0
    for p in a.paths:
        path = Path(p).resolve()
        if not path.is_file():
            print("ABSENT  %s" % p)
            continue
        try:
            mod, rel = A.locate(path)
        except A.Refused as e:
            bad += 1
            print("REFUSED %s  %s" % (p, e))
            continue
        sha = A.sha256_file(path)
        idx = A.cached_index()
        if a.copy_of:
            other = src.parent / a.copy_of / "Textures" / rel
            if other.resolve() == path or not other.is_file() or A.sha256_file(other) != sha:
                bad += 1
                print("NO COPY %s  %s  %s" % (sha[:12], p, "is the picture itself" if other.resolve() == path else
                                              "%s has %s at this path" % (a.copy_of, "other bytes" if other.is_file() else "no picture")))
                continue
        hits = [] if a.covers or a.copy_of else readers(src, needles_for(rel), texts, folder_of(rel))
        if hits:
            bad += 1
            print("READ    %s  still named by %s" % (p, ", ".join(hits[:3])))
            continue
        twins = covered_twins(src, idx, mod, rel, sha) if a.covers else []
        if a.covers and not twins:
            bad += 1
            print("NO TWIN %s  %s  no other mod holds a kept or a newer picture at this path" % (sha[:12], p))
            continue
        if idx.protected(sha) and not a.copy_of and not A.held_elsewhere(idx, sha, (mod, rel)):
            bad += 1
            print("KEPT    %s  %s  owner-kept; retiring it needs his words or a Conductor instruction" % (sha[:12], p))
            continue
        if sha in on_sheet and not twins and not a.copy_of and shadowed_twin(path) is None:
            bad += 1
            print("SHEET   %s  %s  shown on review sheet %s; it leaves by his ruling there (art.py enact)"
                  % (sha[:12], p, on_sheet[sha]))
            continue
        if not a.apply:
            print("WOULD   %s  %s" % (sha[:12], p))
            continue
        try:
            r = A.retire(path, reason=reason)
            print("%-7s %s  %s  -> art store" % (r["status"].upper(), (r.get("old") or "")[:12], p))
        except A.Refused as e:
            bad += 1
            print("REFUSED %s  %s" % (p, e))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
