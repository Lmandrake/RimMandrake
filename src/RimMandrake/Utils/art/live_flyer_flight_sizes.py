#!/usr/bin/env python3
"""live_flyer_flight_sizes.py - in the running game, is each flyer about its own size in the air?

The live half of flyer_size_census.py. RimWorld (AnimationDefGenerator_Flying) makes one flight GraphicStateDef for each
life stage colour when flyingAnimationInheritColors is true, named <PawnKind>FlyEast_<aarrggbb>_0. This reads, through
jawa/get_defs (read-only, no tick), the drawSize the engine gave each stage's first east frame. The renderer draws that
frame on the stage's own mesh, so this number is squares in the air over squares on the ground, and it must lie in the
census's LOW..HIGH. A stage whose GraphicStateDef is absent is a FAIL: the engine did not key that stage's flight by its
colour. Flyers with InheritColors false are left to the census.
The game must have loaded the defs of this tree (deploy first; defs are parsed at startup).

Exit 0 = every read stage passes, 1 = a stage does not (listed), 2 = could not look (no bridge or no reply), UNMEASURED.

    python.exe src/RimMandrake/Utils/art/live_flyer_flight_sizes.py [PawnKind ...]
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import flyer_size_census as C  # noqa: E402
import selftest_skinflap_flutter as T  # noqa: E402

def color_hex(text: str | None) -> str:
    """The engine's name key for a stage colour: Color32 as aarrggbb (CreateAnimFromFrames)."""
    r, g, b, a = (round(x * 255) for x in T.parse_color(text))
    return f"{(a << 24) | (r << 16) | (g << 8) | b:08x}"


def wanted(only: set[str]) -> list[tuple[str, int, str]]:
    """(pawnkind, stage, GraphicStateDef name) for each stage of each flyer whose flight is keyed by colour."""
    rows = []
    for d, _f, pk in C.kinds():
        if only and d not in only:
            continue
        if (pk.findtext("flyingAnimationInheritColors") or "false").strip().lower() != "true":
            continue
        for i, st in enumerate(pk.findall("lifeStages/li")):
            rows.append((d, i, f"{d}FlyEast_{color_hex(st.findtext('bodyGraphicData/color'))}_0"))
    return rows


def main(argv: list[str]) -> int:
    rows = wanted(set(argv))
    if not rows:
        print("UNMEASURED: no flyer with InheritColors true matched")
        return 2
    try:
        from rimbridge_client import RimBridge, resolve_endpoint
        host, port, token = resolve_endpoint()
        with RimBridge(host, port, token) as rb:
            reply = rb.call("jawa/get_defs", {"defs": ";".join(f"GraphicStateDef/{n}" for _, _, n in rows),
                                              "fields": "defaultGraphicData", "deep": True, "limit": len(rows) + 10})
    except Exception as e:  # noqa: BLE001 - any bridge fault is a could-not-look, named
        print(f"UNMEASURED: bridge call failed: {type(e).__name__}: {e}")
        return 2
    got = {x.get("defName") or x.get("requested", "").split("/")[-1]: x for x in reply.get("defs") or []}
    if not got:
        print(f"UNMEASURED: jawa/get_defs returned no rows ({str(reply)[:200]})")
        return 2
    bad = 0
    for d, i, name in rows:
        row = got.get(name)
        size = (((row or {}).get("fields") or {}).get("defaultGraphicData") or {}).get("drawSize") or {}
        if not row or not row.get("found") or "x" not in size:
            print(f"FAIL {d} stage {i}: {name} not in the game (the engine did not key this stage by its colour)")
            bad += 1
            continue
        ok = C.LOW <= size["x"] <= C.HIGH
        print(f"{'ok  ' if ok else 'FAIL'} {d} stage {i}: {size['x']} x its own size in the air")
        bad += 0 if ok else 1
    print(f"{len(rows)} flyer stages read, {bad} not about their own size")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
