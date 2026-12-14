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
  text      the station's text in walk_stage.json says what the mark looks like (a ring of embers: the art since 2026-12-14
            is a scorched ember ring, made by make_fire_start_mark_texture.py; before, an orange ring with a flame), where to
            look (the west edge of each burned patch) and what the words say ("Lit by lightning" and the other two).
Exit 0 green, 1 red.

    python3 src/RimMandrake/Ignition/selftest_fire_start_mark_found.py [--root <tree>]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
from selftest_game_methods import method, run

FAILS: list[str] = []


def check(ok: bool, what: str) -> None:
    print("%s  %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


MARK_PROBE = r"""
using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
using RimMandrake.Ignition;
using IntVec3 = RimMandrake.Ignition.Cell2;

int fails = 0;
var origin = new Cell2(5, 5);
var map = new Map();
var component = new Component(map);

Burn(component, 1000, "lightning", 6);
component.Tick(1100);
component.MapComponentOnGUI();
Expect("Lit by lightning", GenMapUI.Label, "Middle zoom draws the visible mark's cause");

component.Tick(17500);
Burn(component, 17600, "order", 6);
component.Tick(17700);
Expect("Lit by order (Ada)", map.listerThings.Marks[0].LabelText, "repeat fire updates the cause at the same origin");
Expect(17700, map.listerThings.Marks[0].placedTick, "repeat mark gets a fresh fade timer");
Expect(1, map.listerThings.Marks.Count, "repeat fire leaves one mark");

map = new Map();
component = new Component(map);
const string fixtureId = "RM_IgnitionFixture_DeclaredIgniter98261";
map.listerThings.AllThings.Add(new Thing { ThingID = fixtureId, LabelShortCap = "Declared igniter" });
Burn(component, 1000, "device", 6, fixtureId);
component.Tick(1100);
GenMapUI.Label = null;
component.MapComponentOnGUI();
Expect("Lit by device: Declared igniter", GenMapUI.Label, "device mark draws the resolved actor name");

map = new Map();
component = new Component(map);
Burn(component, 1000, "lightning", 5);
var edge = new Cell2(9, 5);
component.fireEdge.Fires.Add(edge, true);
for (int tick = 2500; tick <= 17500; tick += 2500)
    component.Tick(tick);
component.burnRecord.NoteSpread(edge, new Cell2(10, 5), 17510);
component.Tick(17520);
Expect(1, map.listerThings.Marks.Count, "sixth cell after a quiet interval leaves a mark");
if (map.listerThings.Marks.Count == 1)
{
    Expect(origin, map.listerThings.Marks[0].Position, "slow fire keeps its original cell");
    Expect("Lit by lightning", map.listerThings.Marks[0].LabelText, "slow fire keeps its cause");
}
return fails == 0 ? 0 : 1;

void Burn(Component c, int tick, string cause, int cells, string actor = "Ada")
{
    c.burnRecord.NoteOrigin(origin, tick, cause, actor);
    for (int x = 1; x < cells; x++)
        c.burnRecord.NoteSpread(new Cell2(4 + x, 5), new Cell2(5 + x, 5), tick);
}

void Expect<T>(T expected, T actual, string reading)
{
    bool pass = EqualityComparer<T>.Default.Equals(expected, actual);
    Console.WriteLine($"{(pass ? "PASS" : "FAIL")} {reading}: expected {expected}, got {actual}");
    if (!pass) fails++;
}

namespace RimMandrake.Ignition
{
    public record struct Cell2(int X, int Y)
    {
        internal bool InBounds(Map map) => true;
        internal bool Fogged(Map map) => false;
        internal Thing GetFirstThing(Map map, ThingDef def)
        {
            var cell = this;
            return map.listerThings.Marks.Find(mark => mark.Position == cell);
        }
    }
}

class ComponentBase
{
    public virtual void MapComponentOnGUI() { }
}

class Component : ComponentBase
{
    private const int FireStepTicks = 10;
    private static readonly ThingDef FireStartMarkDef = new();
    private readonly bool initialized = true;
    private readonly Map map;
    private readonly Settings S = new();
    private int fireStartMarksPlaced;
    public readonly RM_BurnRecordKernel burnRecord = new();
    public readonly FireEdge fireEdge = new();

    public Component(Map map) { this.map = map; Find.CurrentMap = map; }
    public void Tick(int tick) => TickFireStartMarks(tick);
    private static Cell2 IV(Cell2 cell) => cell;
    ACTOR_LABEL
    DRAW_LABELS
    PLACE_MARKS
}

class Thing_RM_FireStartMark : Thing
{
    private string cause, actor, inspectText;
    private int litTick, burnedCells;
    public int placedTick;
    INITIALIZE_MARK
    LABEL_TEXT
    DRAW_CAUSE
}
class Thing
{
    public bool Spawned;
    public Cell2 Position;
    public string ThingID, LabelShortCap;
}
class Pawn : Thing { public string LabelShort => LabelShortCap; }
class FireEdge { public readonly Dictionary<Cell2, bool> Fires = new(); }
class Settings { public bool FireStartMarkEnabled = true; }
class ThingDef { }
class Map { public readonly Lister listerThings = new(); }
class Lister
{
    public readonly List<Thing_RM_FireStartMark> Marks = new();
    public readonly List<Thing> AllThings = new();
    public List<Thing> ThingsOfDef(ThingDef def) => new List<Thing>(Marks);
}
static class ThingMaker
{
    public static Thing MakeThing(ThingDef def) => new Thing_RM_FireStartMark();
}
static class GenSpawn
{
    public static void Spawn(Thing_RM_FireStartMark mark, Cell2 cell, Map map)
    {
        mark.Position = cell;
        mark.Spawned = true;
        map.listerThings.Marks.Add(mark);
    }
}
static class Find
{
    public static Map CurrentMap;
    public static readonly Camera CameraDriver = new();
}
class Camera
{
    public CameraZoomRange CurrentZoom = CameraZoomRange.Middle;
    public CellRect CurrentViewRect = new();
}
class CellRect { public bool Contains(Cell2 cell) => true; }
enum CameraZoomRange { Middle }
enum EventType { Repaint }
class Event
{
    public static readonly Event current = new();
    public EventType type = EventType.Repaint;
}
record struct Color(float R, float G, float B);
static class GenMapUI
{
    public static string Label;
    public static void DrawThingLabel(Thing thing, string label, Color color) => Label = label;
}
"""


def check_mark_behavior(mod, source):
    probe = MARK_PROBE.replace("DRAW_LABELS", method(source, "public override void MapComponentOnGUI()"))
    probe = probe.replace("ACTOR_LABEL", method(source, "internal string ActorLabel("))
    probe = probe.replace("PLACE_MARKS", method(source, "private void TickFireStartMarks("))
    probe = probe.replace("INITIALIZE_MARK", method(source, "public void Initialize("))
    probe = probe.replace("LABEL_TEXT", next(line for line in source.splitlines() if "public string LabelText =>" in line))
    probe = probe.replace("DRAW_CAUSE", method(source, "public void DrawCauseLabel()"))
    check(run(probe, os.path.join(mod, "Source", "Kernel", "RM_BurnRecordKernel.cs")),
          "visible mark renders its cause and resolved actor, survives slow spread, and refreshes after a repeat fire")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.join(HERE, "..", "..", ".."))
    root = os.path.abspath(ap.parse_args().root)
    mod = os.path.join(root, "src", "RimMandrake", "Ignition")
    src = open(os.path.join(mod, "Source", "Game", "FireStartMark.cs"), encoding="utf-8").read()
    check_mark_behavior(mod, src)
    stage = json.load(open(os.path.join(root, "design", "concepts", "Ignition", "version", "walk_stage.json"), encoding="utf-8"))
    rows = [s for s in stage.get("stations", stage) if isinstance(s, dict) and s.get("name") == "Fire-start marks"]
    check(len(rows) == 1, "text: walk_stage.json has the Fire-start marks station")
    if rows:
        text = rows[0].get("look", "") + " " + rows[0].get("test_now", "")
        low = text.lower()
        check("ring" in low and ("ember" in low or "flame" in low),
              "text: it says what the mark looks like (a ring of embers or flame)")
        check(any(w in low for w in ("west end", "west edge", "left edge")),
              "text: it says where to look (the west edge of each burned patch)")
        check("Lit by lightning" in text and "Lit by a hot blast" in text and "Lit by device" in text,
              "text: it quotes the words beside the three marks")
    print("%s: %d check(s) failed" % ("RED" if FAILS else "GREEN", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
