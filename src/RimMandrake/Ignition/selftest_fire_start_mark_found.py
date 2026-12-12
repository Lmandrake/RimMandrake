#!/usr/bin/env python3
"""selftest_fire_start_mark_found.py -- T_FIRE_START_MARK_FOUND: a person who has never heard of the mark finds it and reads the cause.

The danger (the user's look at the Fire-start marks station of the Ignition 0.2.0 walk, 2026-12-12): "I haven't the
faintest idea what this is talking about. Mark that indicates what lit it? There were some small fires, they burned out,
people left..." The marks WERE placed (the walk save holds one at the lightning patch's start cell and one at the blast
patch's), but a ring picture of 0.85 cell in burned grass says nothing by itself, and the station text never said what to
look for or where.

Each check names what it guards:
  label     the map component draws the cause in words beside every spawned mark at Middle zoom or closer
            (MapComponentOnGUI -> Thing_RM_FireStartMark.DrawCauseLabel), so the mark announces itself.
  actor     the actor of a mark is resolved to the thing's name before it is shown (ActorLabel), so a device never reads as
            a raw id like RM_IgnitionFixture_DeclaredIgniter98261.
  text      the station's text in walk_stage.json says what the mark looks like (a small orange ring with a flame), where to
            look (the west end of each burned patch) and what the words say ("Lit by lightning" and the other two).
Exit 0 green, 1 red.

    python3 src/RimMandrake/Ignition/selftest_fire_start_mark_found.py [--root <tree>]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS: list[str] = []


def check(ok: bool, what: str) -> None:
    print("%s  %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.join(HERE, "..", "..", ".."))
    root = os.path.abspath(ap.parse_args().root)
    mod = os.path.join(root, "src", "RimMandrake", "Ignition")
    src = open(os.path.join(mod, "Source", "Game", "FireStartMark.cs"), encoding="utf-8").read()
    check("override void MapComponentOnGUI" in src and "DrawCauseLabel()" in src and "CameraZoomRange.Middle" in src,
          "label: the map component draws each mark's cause at Middle zoom or closer")
    check("ActorLabel(inc.Actor)" in src, "actor: the mark is initialised with the resolved name of its actor, not the raw id")
    stage = json.load(open(os.path.join(root, "design", "concepts", "Ignition", "version", "walk_stage.json"), encoding="utf-8"))
    rows = [s for s in stage.get("stations", stage) if isinstance(s, dict) and s.get("name") == "Fire-start marks"]
    check(len(rows) == 1, "text: walk_stage.json has the Fire-start marks station")
    if rows:
        text = rows[0].get("look", "") + " " + rows[0].get("test_now", "")
        low = text.lower()
        check("orange ring" in low and "flame" in low, "text: it says what the mark looks like (an orange ring with a flame)")
        check("west end" in low or "left edge" in low, "text: it says where to look (the west end of each burned patch)")
        check("Lit by lightning" in text and "Lit by a hot blast" in text and "Lit by device" in text,
              "text: it quotes the words beside the three marks")
    print("%s: %d check(s) failed" % ("RED" if FAILS else "GREEN", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
