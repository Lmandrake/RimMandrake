#!/usr/bin/env python3
"""Compare adult standing and frame-1 flying widths from src defs and PNGs."""
import copy
import math
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import selftest_skinflap_flutter as T  # noqa: E402
from def_inventory import resolve_inherit, txt  # noqa: E402

HELD_MODS = {
    "GimmeSomeSlack", "FlowWorks", "ExplosiveKnockback", "Pyrelands", "Contagion",
    "Cauldron", "FeverWood", "GelatinousSlime", "LeaningScrub", "Stillsand", "Graffiti",
}
EXCEPTIONS = {"RM_Kirruk": "vanilla Chicken flight frames are unavailable in src"}


def opaque_fraction(textures, tex_path):
    for folder in textures:
        for suffix in ("_east.png", "_south.png", ".png"):
            path = folder / (tex_path + suffix)
            if path.is_file():
                with Image.open(path) as image:
                    alpha = image.convert("RGBA").getchannel("A")
                    box = alpha.point(lambda value: 255 if value > 32 else 0).getbbox()
                    if box is None:
                        raise ValueError(f"empty alpha bounds in {path}")
                    return (box[2] - box[0]) / image.width
    raise FileNotFoundError(f"texture missing from src: {tex_path}")


def draw_width(value, field):
    if not value:
        raise ValueError(f"missing {field}")
    width = float(value.strip("()").split(",")[0])
    if not math.isfinite(width) or width < 0:
        raise ValueError(f"invalid {field}: {value}")
    return width


def measure(kind, prefix, textures):
    adult = kind.find("lifeStages/li[last()]/bodyGraphicData")
    standing_size = draw_width(txt(adult, "drawSize"), "adult drawSize")
    if standing_size == 0:
        raise ValueError("zero adult drawSize")
    standing_tex = txt(adult, "texPath")
    if not standing_tex or not prefix:
        raise ValueError("missing adult texPath or default flight prefix")
    flying_size = draw_width(txt(kind, "flyingAnimationDrawSize"), "flyingAnimationDrawSize")
    # the adult's frame size as the engine gives it (flight_sizes), drawn on the adult's own mesh; taken for a number of 1,
    # so that the ratio and the suggested number come from one rule
    one = copy.deepcopy(kind)
    one.find("flyingAnimationDrawSize").text = "1"
    air_per_number = T.flight_sizes(one)[-1] * standing_size * opaque_fraction(textures, prefix + "1")
    standing_width = standing_size * opaque_fraction(textures, standing_tex)
    return flying_size * air_per_number / standing_width, standing_width / air_per_number


def planted() -> int:
    """measure() on planted kinds: the adult's flight frame has the size the engine gives it. -> failures."""
    grey = ("(255,255,255)", "(254,254,254)")

    def kind(flag, inherit, colours=("", "")):
        li = "".join(f"<li><bodyGraphicData><texPath>stand</texPath><drawSize>{s}</drawSize>"
                     + (f"<color>{c}</color>" if c else "") + "</bodyGraphicData></li>" for s, c in zip((0.3, 1.0), colours))
        return ET.fromstring(f"<PawnKindDef><flyingAnimationDrawSize>1.0</flyingAnimationDrawSize>"
                             f"<flyingAnimationDrawSizeIsMultiplier>{flag}</flyingAnimationDrawSizeIsMultiplier>"
                             f"<flyingAnimationInheritColors>{inherit}</flyingAnimationInheritColors>"
                             f"<lifeStages>{li}</lifeStages></PawnKindDef>")

    cases = (("flag on, no colours: the first stage's size", kind("true", "false"), 0.3),
             ("flag on, equal colours: the first stage's animation", kind("true", "true"), 0.3),
             ("flag on, own colours: the adult's size", kind("true", "true", grey), 1.0),
             ("flag off: the plain number", kind("false", "false"), 1.0))
    failed = 0
    with tempfile.TemporaryDirectory() as td:
        image = Image.new("RGBA", (64, 64))
        image.paste((255, 255, 255, 255), (16, 16, 48, 48))
        for name in ("stand.png", "fly_1.png"):
            image.save(Path(td) / name)
        for what, pk, want in cases:
            ratio, target = measure(pk, "fly_", [Path(td)])
            ok = abs(ratio - want) < 1e-9 and abs(target - 1 / want) < 1e-9
            failed += not ok
            print(f"{'PASS' if ok else 'FAIL'} planted: {what}, ratio {ratio:.2f} (want {want}), number for 1.0 {target:.2f}")
    return failed


def main(root=HERE.parents[3]):
    kinds, named, cache = [], {}, {}
    counts = Counter()
    for path in sorted(root.glob("src/**/Defs/**/*.xml")):
        try:
            defs = ET.parse(path).getroot()
        except (ET.ParseError, OSError) as exc:
            print(f"UNRESOLVED {path.relative_to(root)}: {exc}")
            counts["UNRESOLVED"] += 1
            continue
        if defs.tag != "Defs":
            continue
        mod = next(parent.parent for parent in path.parents if parent.name == "Defs")
        for kind in defs:
            if kind.tag.split(".")[-1] != "PawnKindDef":
                continue
            if kind.get("Name"):
                named[kind.get("Name")] = kind
            if kind.get("Abstract", "false").lower() != "true":
                kinds.append((mod, kind))

    texture_dirs = sorted(root.glob("src/**/Textures"))
    flyers = 0
    for mod, kind in sorted(kinds, key=lambda row: txt(row[1], "defName")):
        kind, _, _ = resolve_inherit(kind, named, cache)
        prefix = txt(kind, "flyingAnimationFramePathPrefix")
        if not prefix and not txt(kind, "flyingAnimationFramePathPrefixFemale"):
            continue
        flyers += 1
        name = txt(kind, "defName") or str(mod.relative_to(root)) + " (missing defName)"
        local = mod / "Textures"
        if mod.name in HELD_MODS:
            status, detail = "EXCEPTION", f"held mod ({mod.name})"
        elif name in EXCEPTIONS and prefix == "Things/Pawn/Animal/Chicken/Chicken_Flying_":
            status, detail = "EXCEPTION", EXCEPTIONS[name]
        else:
            try:
                ratio, target = measure(kind, prefix, [local] + [d for d in texture_dirs if d != local])
                status = "PASS" if 0.75 <= ratio <= 1.5 else "FAIL"
                detail = f"ratio {ratio:.2f}"
                if status == "FAIL":
                    detail += f" (flyingAnimationDrawSize {target:.2f} for ratio 1.0)"
            except (OSError, ValueError) as exc:
                status, detail = "UNRESOLVED", str(exc)
        print(f"{status} {name} {detail}")
        counts[status] += 1

    if not flyers:
        print("EMPTY: no PawnKindDefs with a flying animation in src")
    print(f"flyers {flyers}: {counts['PASS']} PASS, {counts['FAIL']} FAIL, "
          f"{counts['UNRESOLVED']} UNRESOLVED, {counts['EXCEPTION']} EXCEPTION")
    return int(not flyers or counts["FAIL"] > 0 or counts["UNRESOLVED"] > 0)


if __name__ == "__main__":
    sys.exit(int(bool(planted()) | main()))
