#!/usr/bin/env python3
"""armoury_donor_leftovers.py: the Armoury's last donor pictures that retire_orphan_art.py cannot take (Dec 26 2026).

retire_orphan_art.py refuses a file that any text names. Three kinds of picture are named and still not ours to draw:
  MASKED   vanilla's own texPaths. The Armoury's copies (Vanilla Textures Expanded, TangW's Retexture) hid the game's
           pictures from every mod; without them ContentFinder falls back to Core, which ships all three.
  UNREAD   the only hits are a commented-out line, a patch for a def of a donor mod that ships its own file, or the bare
           words "UI/" and "Items/"; no Def and no code names the picture.
  BLANK    a facing that shows nothing on purpose (a skull port is not seen from the front). The donor's empty file becomes
           our own empty file of the same size.
Dry run by default; --apply writes, always through the art ledger."""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from PIL import Image
from PIL.PngImagePlugin import PngInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import artledger as L  # noqa: E402

TEX = HERE.parents[3] / "src/RimStarWars/Armoury/Textures"
REASON = "script:src/RimMandrake/Utils/art/armoury_donor_leftovers.py"
MASKED = [f"Things/Building/Linked/{n}.png" for n in ("RockFlecked_Atlas", "WallSmooth_MenuIcon", "Wall_Blueprint_Atlas")]
UNREAD = ["512blank.png", "Items/Upgrades/Armor/overlay_ablative.png", "Items/armband_launcher.png", "Items/droidweapon_1.png"] + [
    f"UI/{n}.png" for n in ("Improved_Power_Blast", "Ion_Shot", "Master_Power_Blast", "Railgun_Power_Blast", "Rapid_Shot")]
BLANK = [f"Items/Bionics/{n}.png" for n in ("Dock1_east", "Dock1_south", "Dock2_south")]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    for rel in MASKED + UNREAD:
        if a.apply:
            print(L.retire(TEX / rel, reason=REASON))
        else:
            print("would retire" if (TEX / rel).is_file() else "absent", rel)
    for rel in BLANK:
        old = Image.open(TEX / rel).convert("RGBA")
        if old.getbbox(alpha_only=True):
            raise SystemExit(f"{rel} is not empty: draw it, do not blank it")
        if not a.apply:
            print("would write our own empty picture", rel, old.size)
            continue
        info = PngInfo()
        info.add_text("Comment", f"RimMandrake: empty on purpose, {rel}")
        buf = io.BytesIO()
        Image.new("RGBA", old.size, (0, 0, 0, 0)).save(buf, "PNG", pnginfo=info)
        print(L.install_bytes(TEX / rel, buf.getvalue(), reason=REASON))
    return 0


if __name__ == "__main__":
    sys.exit(main())
