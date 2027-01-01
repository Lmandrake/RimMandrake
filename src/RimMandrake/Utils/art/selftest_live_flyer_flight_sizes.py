#!/usr/bin/env python3
"""selftest_live_flyer_flight_sizes.py - the live flight-size reader fails a stage that is absent or wrong, and says
UNMEASURED when it could not look.

A stub bridge and planted flyers: no game, no repo art. Exit 0 = all pass, 1 = a check failed."""
from __future__ import annotations

import contextlib
import io
import sys
import types
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import live_flyer_flight_sizes as V  # noqa: E402

FAILS: list[str] = []


def want(ok: bool, what: str, detail="") -> None:
    print((("PASS " if ok else "FAIL ") + what) + ("" if ok else f"  [{str(detail)[:400]}]"))
    if not ok:
        FAILS.append(what)


STAGE = "<li><bodyGraphicData><color>({0},{0},{0})</color></bodyGraphicData></li>"
KIND = ET.fromstring("<PawnKindDef><defName>T_Bird</defName><flyingAnimationInheritColors>true</flyingAnimationInheritColors>"
                     f"<lifeStages>{STAGE.format(255)}{STAGE.format(254)}{STAGE.format(253)}</lifeStages></PawnKindDef>")
NAMES = [f"T_BirdFlyEast_ff{h * 3}_0" for h in ("ff", "fe", "fd")]


def row(name: str, x: float) -> dict:
    return {"defName": name, "found": True, "fields": {"defaultGraphicData": {"drawSize": {"x": x, "y": x}}}}


def run(reply) -> tuple[int, str]:
    """main() with a bridge that answers `reply`, or raises it."""
    class Bridge:
        def __init__(self, *_a):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def call(self, _tool, args):
            if isinstance(reply, Exception):
                raise reply
            if not args.get("deep"):       # the real tool: an object field is a word, not its numbers (Steve1, 2027-01-01)
                return {"defs": [dict(d, fields={"defaultGraphicData": "(object GraphicData; pass deep=true)"})
                                 if d.get("fields") else d for d in reply["defs"]]}
            return reply

    stub = types.ModuleType("rimbridge_client")
    stub.RimBridge, stub.resolve_endpoint = Bridge, lambda: ("h", 1, "t")
    sys.modules["rimbridge_client"] = stub
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = V.main([])
    return rc, out.getvalue()


def main() -> int:
    V.C.kinds = lambda *_a, **_k: [("T_Bird", Path("planted.xml"), KIND)]
    low, high = V.C.LOW, V.C.HIGH
    good = [row(NAMES[0], low), row(NAMES[1], 1.0), row(NAMES[2], high)]
    rc, txt = run({"defs": good})
    want(rc == 0 and txt.count("ok  ") == 3, "stays green: every stage in range, the two ends included", (rc, txt))
    for size, where in ((high + 0.1, "above HIGH"), (low - 0.1, "below LOW")):
        rc, txt = run({"defs": [row(NAMES[0], size)] + good[1:]})
        want(rc == 1 and "FAIL T_Bird stage 0:" in txt, f"planted: a size {where} exits 1", (rc, txt))
    rc, txt = run({"defs": good[:2]})
    want(rc == 1 and "FAIL T_Bird stage 2:" in txt, "planted: an absent GraphicStateDef exits 1", (rc, txt))
    rc, txt = run({"defs": good[:2] + [{"requested": "GraphicStateDef/" + NAMES[2], "found": False}]})
    want(rc == 1 and "FAIL T_Bird stage 2:" in txt, "planted: a GraphicStateDef that the game says is not found exits 1", (rc, txt))
    rc, txt = run({"defs": []})
    want(rc == 2 and "UNMEASURED" in txt, "planted: an empty reply is UNMEASURED, exit 2", (rc, txt))
    rc, txt = run(OSError("no bridge"))
    want(rc == 2 and "UNMEASURED" in txt, "planted: a bridge error is UNMEASURED, exit 2", (rc, txt))
    print(f"{'OK' if not FAILS else 'FAILED'}: {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
