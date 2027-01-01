#!/usr/bin/env python3
"""flyer_size_census.py - is each flyer about as large in the air as on the ground?

The engine draws a flight frame on the mesh of the pawn's own life stage (PawnRenderNode_AnimalPart.MeshSetFor: the
stage's ground drawSize) and then scales it by the frame's drawSize (PawnRenderNodeWorker.ScaleFor, the same in 1.6 and
1.7). So, whatever the flag says:

    squares in the air = the stage's ground drawSize x the drawSize that AnimationDefGenerator_Flying gives the frame

and that frame size is flyingAnimationDrawSize, times the stage's (or the first stage's) drawSize AGAIN when
flyingAnimationDrawSizeIsMultiplier is true. A plain number with the flag false is therefore already "times the stage's
size", as the game's own birds use it (Duck 1.7, Vulture 1.5), and the soorrak was seen to fly at it: 4.5 squares
x 1.6 = 7.2. Found on 2027-01-01, by RIMMANDRAKE_BEASTS_THAT_GREW_GET_SHARPER_PICTURES_LARGER: our defs took the plain number
for squares and the flag for a plain factor, so an adult tibidee of 11 squares flew at 93.

Each def is judged merged with its parents (ParentName), as the engine reads it.

Judged for each life stage and each sex: squares in the air / squares on the ground, which must lie in LOW..HIGH (open
wings may reach further than the standing body; the game's own birds lie between 1.25 and 2.1).

Exit 0 = every flyer in src/ passes, 1 = a flyer does not (listed), 2 = a def could not be read (UNMEASURED, named).
--except-held prints a flyer of a mod on the owner's hold list as HELD and does not judge it.
Checked by selftest_flyer_size_census.py.

    python3 src/RimMandrake/Utils/art/flyer_size_census.py [--except-held]
"""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import selftest_skinflap_flutter as T  # noqa: E402
from def_inventory import resolve_inherit  # noqa: E402

LOW, HIGH = 0.75, 2.2


def kinds(repo: Path | None = None, unread: list | None = None) -> list[tuple[str, Path, ET.Element]]:
    """(defName, def file, def merged with its parents) of each flyer. A def file that cannot be read goes on `unread`."""
    named, own, cache = {}, [], {}
    for f in sorted(((repo or REPO) / "src").rglob("Defs/**/*.xml")):
        try:
            root = ET.parse(f).getroot()
        except (ET.ParseError, OSError) as e:
            if unread is not None:
                unread.append((f, f"{type(e).__name__}: {e}"))
            continue
        for pk in root.iter("PawnKindDef"):
            if pk.get("Name"):
                named[pk.get("Name")] = pk
            if (pk.get("Abstract") or "").lower() != "true":
                own.append((f, pk))
    out = []
    for f, pk in own:       # a parent may be read after its child, so merge when every file is in
        pk = resolve_inherit(pk, named, cache)[0]
        if (pk.findtext("flyingAnimationFramePathPrefix") or "").strip():
            out.append((pk.findtext("defName"), f, pk))
    return out


def held_mods() -> dict[str, str]:
    """{mod folder name: hold date} from the owner's hold list (control store owner layer)."""
    rf = str(REPO / "src/RimMandrake/rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import mod_owner_hold as MOH
    return {m: h.get("date", "?") for m, h in MOH.load().items() if not h.get("control")}


def mod_of(f: Path) -> str:
    """The mod folder of a def file: src/<tier>/<Mod>/Defs/..."""
    return f.relative_to(REPO / "src").parts[1]


def sizes(pk: ET.Element) -> list[tuple[str, float, float]]:
    """(stage and sex, squares on the ground, squares in the air) for each picture of each life stage."""
    rows = []
    for i, (st, (male, female)) in enumerate(zip(pk.findall("lifeStages/li"), T.flight_sizes_by_sex(pk))):
        for sex, slot, frame in (("", "bodyGraphicData", male), (" female", "femaleGraphicData", female)):
            if st.find(slot) is not None and frame is not None:
                ground = T.parse_size(st.findtext(slot + "/drawSize"))
                rows.append((f"stage {i}{sex}", ground, ground * frame))
    return rows


def faults(rows: list[tuple[str, float, float]]) -> list[str]:
    return [f"{who}: {air:.2f} squares in the air, {ground:.2f} on the ground"
            for who, ground, air in rows if not LOW <= air / ground <= HIGH]


def main(argv: list[str]) -> int:
    held = held_mods() if "--except-held" in argv else {}
    off, blind, n = 0, 0, 0
    unread: list = []
    flyers = kinds(unread=unread)
    for f, why in unread:
        print(f"UNMEASURED {f.relative_to(REPO)}: {why}")
        blind += 1
    for d, f, pk in flyers:
        n += 1
        try:
            rows = sizes(pk)
            bad = faults(rows)
        except (ValueError, IndexError, AttributeError, ZeroDivisionError) as e:
            rows, bad = [], []
            print(f"UNMEASURED {d} ({f.relative_to(REPO)}): {type(e).__name__}: {e}")
            blind += 1
            continue
        if not rows:
            print(f"UNMEASURED {d} ({f.relative_to(REPO)}): no life stage states a picture")
            blind += 1
        elif mod_of(f) in held:
            print(f"HELD {d} (mod {mod_of(f)} held by the owner since {held[mod_of(f)]}; not judged)")
        elif bad:
            off += 1
            print(f"OFF {d}: " + "; ".join(bad))
        else:
            print(f"ok  {d}: " + "; ".join(f"{w} {a:.2f} over {g:.2f}" for w, g, a in rows))
    print(f"{n} flyers, {off} not about their own size in the air, {blind} unmeasured")
    return 2 if blind else (1 if off else 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
