#!/usr/bin/env python3
"""Offline regressions for the settings, picture checks and clothes tools."""
import contextlib
import io
import json
import multiprocessing
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

import selftest_painted_clothes as selftest
import dress
import live_looks


def run_csharp(program, *sources):
    """Compile one C# program with these sources of the mod and run it; returns the finished process."""
    dotnet = shutil.which("dotnet") or str(Path.home() / ".dotnet/dotnet")
    env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1")
    sdk = subprocess.check_output([dotnet, "--version"], text=True, env=env).strip()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "Program.cs").write_text(program)
        for name in sources:
            shutil.copy(selftest.HERE / "Source" / name, root)
        (root / "ClothesTest.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            f'<OutputType>Exe</OutputType><TargetFramework>net{sdk.split(".")[0]}.0</TargetFramework>'
            '</PropertyGroup></Project>'
        )
        return subprocess.run([dotnet, "run", "--project", str(root)], capture_output=True, text=True, env=env)


class ClothesRegressions(unittest.TestCase):
    def test_the_rules_of_heads_and_hats(self):
        """A strap only under the chin of a man; a painted hat is never moved; a hat that no head can wear is refused."""
        run = run_csharp("""
using System;
using System.Linq;
using RimMandrake.PaintedClothes;

static class Test
{
    static void Is(object got, object want, string what) { if (!got.Equals(want)) throw new Exception(what + ": " + got + ", not " + want); }
    static HeadRules.Worn On(params (bool closed, bool overFace, bool painted)[] hats) { var w = new HeadRules.Worn(); foreach (var h in hats) w.Add(h.closed, h.overFace, h.painted); return w; }

    static void Main()
    {
        string Sets(bool chin, bool eyes, bool brows) => string.Join(" ", HeadRules.Sets(chin, eyes, brows));
        Is(Sets(false, true, true), "OnHighBrows/ OnPaintedBodies/", "a Gamorrean");
        Is(Sets(true, true, false), "OnManChins/OnPaintedBodies/ OnManChins/ OnPaintedBodies/", "a painted man");
        Is(Sets(true, false, false), "OnManChins/", "a man as the game draws him");
        Is(Sets(false, false, false), "", "a head of unknown shape");

        Is(HeadRules.ManlikeChin(null, false, true), true, "the painted man of the mod Faces"); Is(HeadRules.ManlikeChin(null, true, false), true, "the man of the game");
        Is(HeadRules.ManlikeChin(false, false, true), false, "a head that says no"); Is(HeadRules.ManlikeChin(null, false, false), false, "a head of another mod");

        var painted = (false, false, true); var drawn = (false, false, false); var helmet = (true, true, true); var goggles = (false, true, false);
        Is(On(painted).LiesAsPainted, true, "a painted hat lies"); Is(On(painted).Lift(.2f, false), 0f, "nobody lifts a painted hat");
        Is(On(drawn).LiesAsPainted, false, "a drawn hat may be moved"); Is(On(drawn).Lift(.2f, false), .2f, "a drawn hat clears the eyes");
        Is(On(drawn).Lift(.2f, true), 0f, "from behind it stays"); Is(On(painted, drawn).LiesAsPainted, false, "two hats, one drawn");
        Is(On(helmet).Lift(.2f, false), 0f, "a closed helmet stays"); Is(On(helmet).LiesAsPainted, false, "a closed helmet is left to the mod Faces");
        Is(On(goggles).Lift(.2f, false), 0f, "what covers the eyes stays"); Is(On().LiesAsPainted, false, "a bare head");

        //                noHats noMasks closed overMouth covers airtight
        Is(HeadRules.Fits(true,  true,   false, false,    true,  false), false, "a cap on a cone");
        Is(HeadRules.Fits(true,  true,   true,  false,    true,  false), true,  "a closed helmet on a cone");
        Is(HeadRules.Fits(true,  true,   false, false,    true,  true),  true,  "a vacuum helmet on a cone");
        Is(HeadRules.Fits(true,  true,   false, false,    false, false), true,  "a collar on a cone");
        Is(HeadRules.Fits(false, true,   false, true,     true,  false), false, "a mask on a snout");
        Is(HeadRules.Fits(false, true,   false, false,    true,  false), true,  "a cap over a snout");
        Is(HeadRules.Fits(false, false,  false, true,     true,  false), true,  "a mask on a man");
        Is(HeadRules.Fits(true,  true,   false, true,     true,  false, madeForIt: true, ownHelmet: true), true, "a hood that was cut for the cone");
        Is(HeadRules.Fits(true,  true,   true,  false,    true,  true,  madeForIt: true, ownHelmet: true), true, "the war helm of the cone");
        Is(HeadRules.Fits(true,  true,   true,  false,    true,  true,  ownHelmet: true), false, "a man's closed helmet on a cone that has its own");
        Is(HeadRules.Fits(true,  true,   false, false,    true,  true,  ownHelmet: true), false, "a man's vacuum helmet on a cone that has its own");
        Is(HeadRules.Fits(true,  true,   false, false,    false, false, ownHelmet: true), true,  "a collar on a cone that has its own helmet");

        //                       painted asked lean  youngPicture
        Is(HeadRules.BodyWidth(1f,    1.35f, true,  false), 1.35f, "a lean body under a great head");
        Is(HeadRules.BodyWidth(1f,    1f,    true,  false), 1f,    "a body whose head asks nothing");
        Is(HeadRules.BodyWidth(1.38f, 1f,    true,  false), 1.38f, "the painted thin body of the mod Faces");
        Is(HeadRules.BodyWidth(1.38f, 1.35f, true,  false), 1.38f, "two reasons never add up");
        Is(HeadRules.BodyWidth(1f,    1.35f, false, false), 1f,    "a child, and a body that is broad already");
        Is(HeadRules.BodyWidth(1f,    1.35f, true,  true),  1f,    "a youth in the clothes that the mod Faces painted");

        //              plain    painted  under a collar  paintedTorso
        Is(HeadRules.Body("plain", "slim", "collared", true),  "collared", "a coat under a stiff collar");
        Is(HeadRules.Body("plain", "slim", "collared", false), "collared", "an unpainted person under a stiff collar");
        Is(HeadRules.Body("plain", "slim", null,       true),  "slim",     "a painted man");
        Is(HeadRules.Body("plain", "slim", null,       false), "plain",    "another man");
        Is(HeadRules.Body("plain", null,   null,       true),  "plain",    "a painted man where nobody cut a garment for him");
    }
}
""", "RM_HeadRules.cs")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_install_stops_faces_from_moving_a_painted_hat(self):
        run = run_csharp("""
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimMandrake.PaintedClothes;
using RimWorld;
using Verse;

namespace HarmonyLib
{
    public enum ArgumentType { Normal, Out }
    public class HarmonyPatch : Attribute
    {
        public HarmonyPatch(Type type, string method, params Type[] args) { }
        public HarmonyPatch(Type type, string method, Type[] args, ArgumentType[] kinds) { }
    }
    public class HarmonyMethod
    {
        public readonly MethodInfo Method;
        public HarmonyMethod(Type type, string name) => Method = AccessTools.Method(type, name);
    }
    public static class AccessTools
    {
        public static Type TypeByName(string name) => typeof(AccessTools).Assembly.GetType(name);
        public static MethodInfo Method(Type type, string name) =>
            type.GetMethod(name, BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic);
    }
    public class Harmony
    {
        public static MethodInfo Prefix;
        public Harmony(string id) { }
        public Harmony CreateClassProcessor(Type type) => this;
        public void Patch() { }
        public void Patch(MethodInfo original, HarmonyMethod prefix)
        {
            if (original == AccessTools.Method(typeof(RM_Faces.RM_HatSubWorker), "Fit"))
                Prefix = prefix.Method;
        }
    }
}

namespace Verse
{
    public class DefModExtension { }
    public class HeadTypeDef
    {
        public string defName;
        public List<DefModExtension> modExtensions;
        public ModContentPack modContentPack;
    }
    public class ModContentPack { public bool IsOfficialMod; }
    public static class DefDatabase<T> { public static readonly List<T> AllDefsListForReading = new(); }
    public enum Rot4 { North, South }
    public record PawnDrawParms(Pawn pawn, Rot4 facing);
    public class Pawn
    {
        public ApparelTracker apparel = new();
        public Story story;
        public object Named(string label) => this;
    }
    public class Story { public HeadTypeDef headType; }
    public class ApparelTracker { public List<Apparel> WornApparel = new(); }
    public class Thing { public ThingDef def; }
    public class ThingDef
    {
        public ApparelProperties apparel;
        public bool IsApparel => apparel != null;
        public object equippedStatOffsets;
        public bool HasModExtension<T>() where T : DefModExtension => GetModExtension<T>() != null;
        public List<DefModExtension> modExtensions;
        public T GetModExtension<T>() where T : DefModExtension => modExtensions?.OfType<T>().FirstOrDefault();
    }
    public static class Log { public static void Warning(string message) => throw new Exception(message); }
    public static class FixtureExtensions
    {
        public static bool NullOrEmpty(this string text) => string.IsNullOrEmpty(text);
        public static string Translate(this string text, object arg) => text;
        public static float GetStatOffsetFromList(this object offsets, object stat) => 0f;
    }
}

namespace RimWorld
{
    public class Apparel : Thing { public string WornGraphicPath => def.apparel.wornGraphicPath ?? def.apparel.wornGraphicPaths[0]; }
    public class ApparelProperties
    {
        public object LastLayer;
        public string wornGraphicPath = "";
        public List<string> wornGraphicPaths;
        public List<object> bodyPartGroups = new();
        public bool PawnCanWear(Pawn pawn, bool _) => true;
    }
    public static class ApparelLayerDefOf { public static readonly object Overhead = new(), EyeCover = new(); }
    public static class BodyPartGroupDefOf { public static readonly object FullHead = new(), UpperHead = new(), Eyes = new(); }
    public static class StatDefOf { public static readonly object VacuumResistance = new(); }
    public static class EquipmentUtility
    {
        public static bool CanEquip(Thing thing, Pawn pawn, out string cantReason, bool _)
        { cantReason = null; return true; }
    }
}

namespace RimMandrake.PaintedClothes
{
    public class ClosedHelmet : DefModExtension { }
    public class TucksHair : DefModExtension { }
    public static class PaintedPeople { public static bool Head(Pawn p) => false; }
    public static class PaintedClothesSettings { public static bool painted = true, hatsMustFit = true, closedHelmets = true; }
    public static class Wardrobe
    {
        public enum Painter { Unknown, Us, ItsMod }
        public const string HarmonyId = "fixture", LogTag = "[hat fixture]", Ours = "RM_PaintedClothes/";
        public static Painter PaintedBy(string path) => path == "painted" ? Painter.ItsMod : Painter.Unknown;
        public static bool Drawn(string path) => path == Ours + "OnSnouts/shell" || path == Ours + "OnHighBrows/shell" || path == Ours + "UnderCollars/harness";
    }
}

namespace RM_Faces
{
    public static class RM_HatSubWorker
    {
        public static int Calls;
        public static bool Fit(PawnDrawParms parms) { Calls++; return true; }

        public static bool RunFit(PawnDrawParms parms)
        {
            object[] args = { parms, false };
            if (Harmony.Prefix == null || (bool)Harmony.Prefix.Invoke(null, args))
                return Fit(parms);
            return (bool)args[1];
        }
    }
}

static class Test
{
    static void Main()
    {
        var hat = new ThingDef
        {
            apparel = new ApparelProperties { LastLayer = ApparelLayerDefOf.Overhead, wornGraphicPath = "painted" }
        };
        DefDatabase<ThingDef>.AllDefsListForReading.Add(hat);
        var fittedHat = new ThingDef
        {
            apparel = new ApparelProperties { LastLayer = ApparelLayerDefOf.Overhead, wornGraphicPath = "unknown" }
        };
        var warHelm = new ThingDef
        {
            apparel = new ApparelProperties { LastLayer = ApparelLayerDefOf.EyeCover, wornGraphicPath = "unknown", bodyPartGroups = new List<object> { BodyPartGroupDefOf.FullHead } },
            modExtensions = new List<DefModExtension> { new ClosedHelmet(), new MadeForHeads { heads = new List<string> { "Cone", "NotInTheGame" } } }
        };
        var mansHelm = new ThingDef
        {
            apparel = new ApparelProperties { LastLayer = ApparelLayerDefOf.Overhead, wornGraphicPath = "unknown", bodyPartGroups = new List<object> { BodyPartGroupDefOf.FullHead } },
            modExtensions = new List<DefModExtension> { new ClosedHelmet() }
        };
        var ownClosed = new ThingDef
        {
            apparel = new ApparelProperties { LastLayer = ApparelLayerDefOf.Overhead, wornGraphicPath = "unknown", bodyPartGroups = new List<object> { BodyPartGroupDefOf.FullHead } },
            modExtensions = new List<DefModExtension> { new ClosedHelmet() }
        };
        DefDatabase<ThingDef>.AllDefsListForReading.Add(warHelm); DefDatabase<ThingDef>.AllDefsListForReading.Add(mansHelm); DefDatabase<ThingDef>.AllDefsListForReading.Add(ownClosed);
        var cone = new HeadTypeDef { defName = "Cone", modExtensions = new List<DefModExtension> { new HeadShape { noHats = true, noMasks = true } } };
        var coneByList = new HeadTypeDef { defName = "ConeByList", modExtensions = new List<DefModExtension> { new HeadShape { noHats = true, noMasks = true, madeForIt = new List<ThingDef> { ownClosed } } } };
        var horned = new HeadTypeDef { defName = "Horned", modExtensions = new List<DefModExtension> { new HeadShape { noHats = true, noMasks = true } } };
        DefDatabase<HeadTypeDef>.AllDefsListForReading.Add(cone); DefDatabase<HeadTypeDef>.AllDefsListForReading.Add(coneByList); DefDatabase<HeadTypeDef>.AllDefsListForReading.Add(horned);
        var head = new HeadTypeDef
        {
            modExtensions = new List<DefModExtension>
            {
                new HeadShape { up = .2f, highBrows = true, madeForIt = new List<ThingDef> { fittedHat } }
            }
        };
        DefDatabase<ThingDef>.AllDefsListForReading.Add(fittedHat);
        DefDatabase<HeadTypeDef>.AllDefsListForReading.Add(head);
        var several = new ThingDef { apparel = new ApparelProperties { LastLayer = ApparelLayerDefOf.Overhead, wornGraphicPaths = new List<string> { "painted", "painted" } } };
        var helmet = new ThingDef { apparel = new ApparelProperties { LastLayer = ApparelLayerDefOf.Overhead, wornGraphicPath = "shell" } };
        DefDatabase<ThingDef>.AllDefsListForReading.AddRange(new[] { several, helmet });
        Heads.Install();
        var pawn = new Pawn();
        var draw = new PawnDrawParms(pawn, Rot4.South);
        if (!RM_Faces.RM_HatSubWorker.RunFit(draw))
            throw new Exception("Faces should still run its worker on a bare head");
        pawn.apparel.WornApparel.Add(new Apparel { def = hat });
        if (RM_Faces.RM_HatSubWorker.RunFit(draw) || RM_Faces.RM_HatSubWorker.Calls != 1)
            throw new Exception("Faces ran its hat worker on a painted hat");

        pawn.story = new Story { headType = head };
        pawn.apparel.WornApparel.Clear();
        pawn.apparel.WornApparel.Add(new Apparel { def = fittedHat });
        if (Heads.HatUp(draw) != 0f)
            throw new Exception("Painted Clothes lifted a hat made for this head");
        if (RM_Faces.RM_HatSubWorker.RunFit(draw) || RM_Faces.RM_HatSubWorker.Calls != 1)
            throw new Exception("Faces ran its hat worker on a hat made for this head");

        // The war helm of a cone goes on a cone, and from then on no closed helmet of a man does. Another odd head keeps the closed helmets.
        Pawn Of(HeadTypeDef h) => new Pawn { story = new Story { headType = h } };
        if (!Heads.Fits(warHelm.apparel, Of(cone)) || Heads.Fits(mansHelm.apparel, Of(cone)) || !Heads.Fits(mansHelm.apparel, Of(horned))) throw new Exception("the war helm of the cone");
        if (!Heads.Fits(ownClosed.apparel, Of(coneByList)) || Heads.Fits(mansHelm.apparel, Of(coneByList))) throw new Exception("a closed helmet listed in HeadShape.madeForIt");

        // A garment with several pictures of its own (the slice cap) was taken for one that nobody painted, and hovered.
        pawn.apparel.WornApparel[0] = new Apparel { def = several };
        if (Heads.HatUp(draw) != 0f) throw new Exception("Painted Clothes lifted a painted hat with several pictures");

        // A snout stands out of a closed helmet of the game: such a head gets the picture with glass and is not drawn; every other head keeps its own.
        var shell = new Apparel { def = helmet };
        if (Heads.Picture(pawn, "shell") != "RM_PaintedClothes/OnHighBrows/shell" || Heads.ShutsInSnout(pawn, shell)) throw new Exception("a head without a snout got the picture for a snout");
        ((HeadShape)head.modExtensions[0]).noMasks = true;
        if (Heads.Picture(pawn, "shell") != "RM_PaintedClothes/OnSnouts/shell" || !Heads.ShutsInSnout(pawn, shell)) throw new Exception("a snout stands out of the helmet");
        if (Heads.ShutsInSnout(pawn, new Apparel { def = hat })) throw new Exception("an open hat hides the head");
        PaintedClothesSettings.closedHelmets = false;
        if (Heads.ShutsInSnout(pawn, shell) || Heads.Picture(pawn, "shell") != "RM_PaintedClothes/OnHighBrows/shell") throw new Exception("the setting is off");

        // The spikes on the shoulders of a harness stood out past a tall collar: under a collar it shows its cut without them, and only there.
        var harness = new ThingDef { apparel = new ApparelProperties() };
        var collar = new ThingDef { apparel = new ApparelProperties(), modExtensions = new List<DefModExtension> { new TucksHair() } };
        Pawn lord = Of(cone); lord.apparel.WornApparel.Add(new Apparel { def = harness });
        if (Heads.CollarCut(lord, "harness") != null) throw new Exception("no collar is worn");
        lord.apparel.WornApparel.Add(new Apparel { def = collar });
        if (Heads.CollarCut(lord, "harness") != "RM_PaintedClothes/UnderCollars/harness" || Heads.CollarCut(lord, "gown") != null) throw new Exception("the cut under a collar");
        if (Heads.CollarCut(null, "harness") != null) throw new Exception("nobody wears it");
    }
}
""", "RM_Heads.cs", "RM_HeadRules.cs")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_hair_under_a_hat_is_drawn_as_the_hair_of_the_game(self):
        """The first film showed every head of hair white: the node named no colour, and the game then draws white."""
        node = (Path(__file__).parent / "Source/RM_HairUnderHat.cs").read_text()
        for word in ("colorType = PawnRenderNodeProperties.AttachmentColorType.Hair", "HairLayer = 62f", "baseLayer = HairUnderHats.HairLayer", "HairUnderHatWorker : PawnRenderNodeWorker_FlipWhenCrawling"):
            self.assertIn(word, node)

    def test_hair_under_hat_honors_closed_helmet_with_skip_flags_and_hat_lift(self):
        """A ClosedHelmet with renderSkipFlags stays closed, and HairUnderHats lifts a hat shell only when Heads.HatUp actually lifts it."""
        run = run_csharp("""
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimMandrake.PaintedClothes;
using RimWorld;
using UnityEngine;
using Verse;

namespace HarmonyLib
{
    public enum ArgumentType { Normal, Out }
    public class HarmonyPatch : Attribute
    {
        public HarmonyPatch(Type type, string method, params Type[] args) { }
        public HarmonyPatch(Type type, string method, Type[] args, ArgumentType[] kinds) { }
    }
    public static class Priority { public const int Last = 0; }
    public class HarmonyMethod
    { public int priority;
        public readonly MethodInfo Method;
        public HarmonyMethod(Type type, string name) => Method = AccessTools.Method(type, name);
    }
    public static class AccessTools
    {
        public static Type TypeByName(string name) => typeof(AccessTools).Assembly.GetType(name);
        public static MethodInfo Method(Type type, string name) =>
            type.GetMethod(name, BindingFlags.Static | BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
    }
    public class Harmony
    {
        public Harmony(string id) { }
        public Harmony CreateClassProcessor(Type type) => this;
        public void Patch() { }
        public void Patch(MethodInfo original, HarmonyMethod prefix = null, HarmonyMethod postfix = null) { }
    }
}

namespace UnityEngine
{
    public class Object { public static void Destroy(Object o) { } }
    public struct Vector2 { public float x, y; public Vector2(float x, float y) { this.x = x; this.y = y; } }
    public class Texture2D : Object { }
    public class Material { public Texture2D mainTexture = new(); }
    public class Shader { }
    public struct Color { }
}

namespace Verse
{
    public class DefModExtension { }
    public class Root { public void Update() { } }
    public class ModContentPack { public bool IsOfficialMod; }
    public class HeadTypeDef { public string defName; public List<DefModExtension> modExtensions; public ModContentPack modContentPack; public Vector2 hairMeshSize = new(1.5f, 1.5f); }
    public class HairDef { public bool noGraphic; }
    public class BodyTypeDef { public UnityEngine.Vector2 headOffset; }
    public static class DefDatabase<T> { public static readonly List<T> AllDefsListForReading = new(); }
    public struct Rot4
    {
        public static readonly Rot4 North = new(0), East = new(1), South = new(2);
        private readonly int v;
        private Rot4(int v) => this.v = v;
        public static bool operator ==(Rot4 a, Rot4 b) => a.v == b.v;
        public static bool operator !=(Rot4 a, Rot4 b) => a.v != b.v;
        public override bool Equals(object o) => o is Rot4 r && r.v == v;
        public override int GetHashCode() => v;
    }
    public struct PawnDrawParms { public Pawn pawn; public Rot4 facing; public ulong skipFlags; }
    public class PawnRenderer { public Color? StatueColor; public void SetAllGraphicsDirty() { } }
    public class PawnDrawer { public PawnRenderer renderer = new(); }
    public class Story { public HeadTypeDef headType; public HairDef hairDef = new(); public BodyTypeDef bodyType = new(); }
    public class ApparelTracker { public List<Apparel> WornApparel = new(); }
    public class Thing { public ThingDef def; }
    public class Pawn
    {
        public ApparelTracker apparel = new();
        public Story story = new();
        public PawnDrawer Drawer = new();
        public bool Discarded;
        public object Named(string label) => this;
    }
    public class ThingDef
    {
        public ApparelProperties apparel;
        public bool IsApparel => apparel != null;
        public object equippedStatOffsets;
        public List<DefModExtension> modExtensions;
        public T GetModExtension<T>() where T : DefModExtension => modExtensions?.OfType<T>().FirstOrDefault();
        public bool HasModExtension<T>() where T : DefModExtension => GetModExtension<T>() != null;
    }
    public class Graphic
    {
        public string path;
        public Shader Shader;
        public Vector2 drawSize;
        public Color Color, ColorTwo;
        public Material MatAt(Rot4 side) => new();
    }
    public class Graphic_Multi : Graphic { }
    public static class GraphicDatabase
    {
        public static T Get<T>(string path, Shader shader, Vector2 drawSize, Color c1, Color c2) where T : Graphic, new() => new() { path = path };
    }
    public static class ShaderDatabase { public static readonly Shader Transparent = new(), Cutout = new(); }
    public class RenderSkipFlagDef { public ulong bit; public static explicit operator ulong(RenderSkipFlagDef d) => d.bit; }
    public static class RenderSkipFlagDefOf { public static readonly RenderSkipFlagDef Hair = new() { bit = 1 }, Eyes = new() { bit = 2 }; }
    [Flags] public enum RotDrawMode { Fresh = 1, Rotting = 2 }
    public class PawnRenderNodeProperties
    {
        public enum AttachmentColorType { Hair }
        public string debugLabel; public Type nodeClass, workerClass; public object parentTagDef;
        public AttachmentColorType colorType; public RotDrawMode rotDrawMode; public float baseLayer; public bool useGraphic;
    }
    public static class PawnRenderNodeTagDefOf { public static readonly object Head = new(); }
    public class PawnRenderTree { public bool ShouldAddNodeToTree(PawnRenderNodeProperties p) => true; }
    public class PawnRenderNode { public PawnRenderNode(Pawn p, PawnRenderNodeProperties props, PawnRenderTree tree) { } public virtual Graphic GraphicFor(Pawn p) => null; }
    public class PawnRenderNode_Hair : PawnRenderNode { public PawnRenderNode_Hair(Pawn p, PawnRenderNodeProperties props, PawnRenderTree tree) : base(p, props, tree) { } }
    public class PawnRenderNodeWorker_FlipWhenCrawling { public virtual bool CanDrawNow(PawnRenderNode node, PawnDrawParms parms) => true; }
    public abstract class DynamicPawnRenderNodeSetup
    {
        public virtual bool HumanlikeOnly => false;
        public abstract IEnumerable<(PawnRenderNode node, PawnRenderNode parent)> GetDynamicNodes(Pawn pawn, PawnRenderTree tree);
    }
    public static class Log
    {
        public static void Warning(string message) => throw new Exception(message);
        public static void ErrorOnce(string message, int key) => throw new Exception(message);
    }
    public static class FixtureExtensions
    {
        public static bool NullOrEmpty(this string text) => string.IsNullOrEmpty(text);
        public static string Translate(this string text, object arg) => text;
        public static float GetStatOffsetFromList(this object offsets, object stat) => 0f;
    }
}

namespace RimWorld
{
    public class Apparel : Thing { public string WornGraphicPath => !def.apparel.wornGraphicPath.NullOrEmpty() ? def.apparel.wornGraphicPath : def.apparel.wornGraphicPaths?[0] ?? ""; }
    public class DrawData { public float LayerForRot(Rot4 rot, float defaultLayer) => defaultLayer; }
    public class ApparelProperties
    { public DrawData drawData;
        public object LastLayer;
        public string wornGraphicPath = "";
        public List<string> wornGraphicPaths;
        public List<object> bodyPartGroups = new();
        public List<RenderSkipFlagDef> renderSkipFlags;
        public bool PawnCanWear(Pawn pawn, bool _) => true;
    }
    public struct ApparelGraphicRecord { public Graphic graphic; public Apparel sourceApparel; public ApparelGraphicRecord(Graphic g, Apparel a) { graphic = g; sourceApparel = a; } }
    public static class ApparelGraphicRecordGetter
    {
        public static bool TryGetGraphicApparel(Apparel a, BodyTypeDef b, bool statue, out ApparelGraphicRecord rec)
        { rec = new ApparelGraphicRecord(new Graphic_Multi { path = a.WornGraphicPath, Shader = ShaderDatabase.Cutout }, a); return true; }
    }
    public static class ApparelLayerDefOf { public static readonly object Overhead = new(), EyeCover = new(); }
    public static class BodyPartGroupDefOf { public static readonly object FullHead = new(), UpperHead = new(), Eyes = new(); }
    public static class StatDefOf { public static readonly object VacuumResistance = new(); }
    public static class EquipmentUtility { public static bool CanEquip(Thing thing, Pawn pawn, out string cantReason, bool _) { cantReason = null; return true; } }
}

namespace RimMandrake.PaintedClothes
{
    public class ClosedHelmet : DefModExtension { }
    public static class PaintedPeople { public static bool Head(Pawn p) => false; }
    public static class PaintedClothesSettings { public static bool painted = true, hatsMustFit = true, closedHelmets = true, hairUnderHats = true, fuller = true; }
    public static class Wardrobe
    {
        public enum Painter { Unknown, Us, ItsMod }
        public const string HarmonyId = "fixture", LogTag = "[hair fixture]", Ours = "RM_PaintedClothes/";
        public static readonly Dictionary<string, Texture2D> Mine = new();
        public static Painter PaintedBy(string path) => path == "painted_cap" ? Painter.ItsMod : Painter.Unknown;
        public static bool Drawn(string path) => false;
        public static Picture Read(Texture2D t) => new(16, 16, new byte[16 * 16 * 4]);
        public static Texture2D Write(Picture p, string name) => new();
        public static void RedrawAll() { }
    }
}

static class Test
{
    static (bool closed, float up) Ask(Pawn p, Graphic hair)
    {
        HairUnderHats.Pressed(p, hair);
        var q = (IEnumerable)typeof(HairUnderHats).GetField("asked", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        object last = null; foreach (object item in q) last = item;
        Type t = last.GetType();
        return ((bool)t.GetField("Closed").GetValue(last), (float)t.GetField("Up").GetValue(last));
    }

    static void Main()
    {
        var head = new HeadTypeDef { defName = "HighHead", modExtensions = new List<DefModExtension> { new HeadShape { up = 0.2f } } };
        DefDatabase<HeadTypeDef>.AllDefsListForReading.Add(head);
        var closedWithFlags = new ThingDef
        {
            apparel = new ApparelProperties
            {
                LastLayer = ApparelLayerDefOf.Overhead, wornGraphicPath = "closed_flags",
                bodyPartGroups = new List<object> { BodyPartGroupDefOf.FullHead },
                renderSkipFlags = new List<RenderSkipFlagDef> { RenderSkipFlagDefOf.Hair }
            },
            modExtensions = new List<DefModExtension> { new ClosedHelmet() }
        };
        var visorOverFace = new ThingDef
        {
            apparel = new ApparelProperties
            {
                LastLayer = ApparelLayerDefOf.Overhead, wornGraphicPath = "visor_face",
                bodyPartGroups = new List<object> { BodyPartGroupDefOf.UpperHead, BodyPartGroupDefOf.Eyes },
                renderSkipFlags = new List<RenderSkipFlagDef> { RenderSkipFlagDefOf.Hair }
            }
        };
        var openDrawnCap = new ThingDef
        {
            apparel = new ApparelProperties { LastLayer = ApparelLayerDefOf.Overhead, wornGraphicPath = "drawn_cap", bodyPartGroups = new List<object> { BodyPartGroupDefOf.UpperHead } }
        };
        var openPaintedCap = new ThingDef
        {
            apparel = new ApparelProperties { LastLayer = ApparelLayerDefOf.Overhead, wornGraphicPath = "painted_cap", bodyPartGroups = new List<object> { BodyPartGroupDefOf.UpperHead } }
        };
        var cone = new HeadTypeDef { defName = "Cone", modExtensions = new List<DefModExtension> { new HeadShape { noHats = true } } };
        DefDatabase<HeadTypeDef>.AllDefsListForReading.Add(cone);
        ThingDef Robe(params object[] parts) => new ThingDef { apparel = new ApparelProperties { LastLayer = new object(), wornGraphicPath = "robe", bodyPartGroups = parts.ToList() } };
        ThingDef burka = Robe(BodyPartGroupDefOf.FullHead), parka = Robe(BodyPartGroupDefOf.UpperHead);
        DefDatabase<ThingDef>.AllDefsListForReading.AddRange(new[] { closedWithFlags, visorOverFace, openDrawnCap, openPaintedCap, burka, parka });
        Heads.Install();
        HairUnderHats.Install();

        var tall = new Pawn { story = new Story { headType = cone }, apparel = new ApparelTracker { WornApparel = new List<Apparel>() } };
        if (Heads.Fits(burka.apparel, tall)) throw new Exception("a robe with the whole head in it goes on a head that no hat fits");
        if (!Heads.Fits(parka.apparel, tall)) throw new Exception("a coat without a cover for the face is refused");

        var hair = new Graphic_Multi { path = "Long", Shader = ShaderDatabase.Cutout };
        Pawn Wearing(ThingDef d) => new() { story = new Story { headType = head }, apparel = new ApparelTracker { WornApparel = new List<Apparel> { new() { def = d } } } };

        var (closed1, up1) = Ask(Wearing(closedWithFlags), hair);
        if (!closed1) throw new Exception("ClosedHelmet with renderSkipFlags was treated as open");
        if (up1 != 0f) throw new Exception("ClosedHelmet shell was lifted by " + up1 + " even though Heads.HatUp is 0");

        var (closed2, up2) = Ask(Wearing(visorOverFace), hair);
        if (closed2 || up2 != 0f) throw new Exception("Unpainted overFace headgear was lifted by " + up2 + " (closed=" + closed2 + ")");

        var (closed3, up3) = Ask(Wearing(openDrawnCap), hair);
        if (closed3 || Math.Abs(up3 - 0.2f / 1.5f * HairPress.Canvas) > 0.01f) throw new Exception("Unpainted open cap lost its lift: " + up3);

        var (closed4, up4) = Ask(Wearing(openPaintedCap), hair);
        if (closed4 || up4 != 0f) throw new Exception("Painted open cap was lifted by " + up4);
    }
}
""", "RM_HairUnderHat.cs", "RM_Heads.cs", "RM_HeadRules.cs", "RM_HairPress.cs", "RM_Unline.cs")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_a_hat_that_presses_the_hair_in_one_view_only(self):
        """The slice cap covers the crown from the front and not from behind; the view without a picture showed another side, and the back of the head was bald."""
        run = run_csharp("""
using System;
using RimMandrake.PaintedClothes;

static class Test
{
    static Picture Block(int x0, int y0, int x1, int y1)
    {
        var p = new Picture(512, 512, new byte[512 * 512 * 4]);
        for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) for (int c = 0; c < 4; c++) p.Rgba[(y * 512 + x) * 4 + c] = 255;
        return p;
    }
    static void Main()
    {
        Picture hair = Block(120, 110, 392, 420), cap = Block(150, 130, 362, 230), band = Block(150, 215, 362, 230);
        HairPress.Hat[] On(Picture p) => new[] { new HairPress.Hat(p) };
        Picture[] all = { hair, hair, hair };
        Picture[] made = HairPress.Views(all, new[] { On(cap), On(cap), On(band) }, false);
        if (made[0] == null || made[0] == hair || made[1] == hair) throw new Exception("the cap presses nothing");
        if (made[2] != hair) throw new Exception("no whole hair behind");
        if (HairPress.Views(all, new[] { On(band), On(band), On(band) }, false) != null) throw new Exception("a band presses hair");
        if (HairPress.Views(new[] { hair, null, hair }, new[] { On(cap), On(cap), On(cap) }, false)[1] != null) throw new Exception("a view without hair");
        if (HairPress.Run(hair, Array.Empty<HairPress.Hat>(), 2, true) == null) throw new Exception("closed helmet with empty view");
        if (HairPress.Run(hair, new[] { new HairPress.Hat(Block(150, 130, 240, 230)) }, 1, true) == null) throw new Exception("closed helmet empty on face side");
    }
}
""", "RM_HairPress.cs", "RM_Unline.cs")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_glazed_preserves_outer_rim_colour_on_semi_transparent_edges(self):
        """Glazing a helmet's visor must not premultiply and darken semi-transparent outer edges away from the visor."""
        import numpy as np
        import hats

        im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle((148, 138, 364, 362), fill=(240, 240, 240, 128))
        d.rectangle((150, 140, 362, 360), fill=(240, 240, 240, 255))
        d.rectangle((210, 220, 302, 290), fill=(0, 0, 0, 0))
        out, new = hats.glazed(im, "south")
        self.assertTrue(new.any())
        a = np.asarray(out)
        self.assertEqual(tuple(int(v) for v in a[139, 256]), (240, 240, 240, 128))

    def test_between_uses_the_painted_source_body(self):
        import numpy as np
        from own_cuts import between

        vanilla_y, _ = between(("Hulk", "south"), ("Male", "south"))
        painted_y, _ = between(("Hulk", "south", True), ("Male", "south"))
        self.assertFalse(np.array_equal(vanilla_y, painted_y))

    def test_refit_keeps_the_armhole_repair_when_narrowing_the_same_coat(self):
        import numpy as np
        import refit

        path = "SWApparel/CharacterOutfits/Jolee/Apparel_Fat_east"
        before = Image.new("RGBA", (512, 512))
        ImageDraw.Draw(before).rectangle((90, 180, 420, 420), fill="blue")
        after = Image.new("RGBA", (512, 512))
        ImageDraw.Draw(after).rectangle((90, 180, 420, 420), fill="red")
        body = np.zeros((512, 512), bool)
        body[180:421, 150:360] = True

        def armholes():
            yield "Armoury", path, after

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(refit, "ALL", (armholes, refit.snug)), patch.object(refit, "armholes", armholes), \
                 patch.object(refit, "SNUG", {"CharacterOutfits/Jolee/Apparel": (None, 9, ("Fat",))}), \
                 patch.object(refit, "VIEWS", ("east",)), patch.object(refit, "get", return_value=before), \
                 patch.object(refit, "body_mask", return_value=body):
                refit.main(tmp)
            with Image.open(Path(tmp) / "Armoury" / "Textures" / f"{path}.png") as result:
                self.assertEqual(result.getpixel((255, 300)), (255, 0, 0, 255))
                self.assertEqual(result.getpixel((100, 300))[3], 0)

    def test_harvest_since_accepts_a_launch_before_midnight(self):
        import datetime as dt
        import harvest_log

        class Clock(dt.datetime):
            @classmethod
            def now(cls):
                return cls(2026, 12, 27, 0, 30)

        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "Player.log"
            log.touch()
            when = dt.datetime(2026, 12, 27, 0, 20).timestamp()
            os.utime(log, (when, when))
            with patch.object(harvest_log.datetime, "datetime", Clock), \
                 patch.object(harvest_log, "DEFAULT_MODSCONFIG", Path(tmp) / "ModsConfig.xml"), \
                 contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(harvest_log.provenance(log, [harvest_log.EXITED_MARKER], since="23:50"), [])
                with self.assertRaises(SystemExit) as refusal:
                    harvest_log.provenance(log, [harvest_log.EXITED_MARKER], since="00:25")
                self.assertEqual(refusal.exception.code, 2)

    def test_our_own_outlines_fit_every_body(self):
        """Each of our own garments has an outline in each view, inside the canvas; what stands above the shoulders keeps its width on every body."""
        import numpy as np
        from own_cuts import CUTS, HEAD, between, frame, shape
        from own_looks import OWN
        self.assertEqual({k["cut"] for k in OWN.values()}, set(CUTS))
        for slug in CUTS:
            for facing in ("south", "east", "north"):
                for body in ("Male",) if slug in HEAD else ("Male", "Female", "Thin", "Fat", "Hulk"):
                    m = shape(slug, body, facing)
                    self.assertGreater(m.sum(), 400, (slug, body, facing))
                    top = m[0].copy()
                    if (slug, body, facing) == ("slicers_vest", "Hulk", "north"):
                        # The existing aerial touches the top here.
                        top[170:185] = False
                    self.assertFalse(top.any() or m[-1].any() or m[:, 0].any() or m[:, -1].any(), (slug, body, facing))
        aerial = np.zeros((512, 512)); top = frame("Male", "north")[1]; aerial[top - 90:top - 60, 300:310] = 1
        for body in ("Female", "Thin", "Fat", "Hulk"):
            rows, columns = between(("Male", "north"), (body, "north"))
            got = aerial[np.clip(rows.round().astype(int), 0, 511), np.clip(columns.round().astype(int), 0, 511)]
            self.assertLessEqual(got.sum(1).max(), 16, body)
            self.assertGreaterEqual(got.sum(1).max(), 7, body)

    def test_an_install_of_two_looks_leaves_the_other_pictures(self):
        """The folder of fitted looks is scratch. Installed from a folder that holds two looks of forty, no other picture of the mod goes; an old one of these looks does."""
        import fit
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / "fit", Path(tmp) / "mod"
            for root, names in ((src, ("coat_Male_south", "coat_Male_southm")), (dst, ("coat_Male_south", "coat_Male_east", "hat_south", "gloves", "coat_long_Male_south"))):
                root.mkdir()
                for n in names: Image.new("RGBA", (4, 4), (9, 9, 9, 255)).save(root / f"{n}.png")
            sys.path.insert(0, str(Path(fit.__file__).parents[1] / "art")); import artledger
            with contextlib.redirect_stdout(io.StringIO()), patch.object(artledger, "retire", lambda f, reason: Path(f).unlink()): fit.install(src, dst, take=lambda rel: True)
            self.assertEqual({f.stem for f in dst.glob("*.png")}, {"coat_Male_south", "coat_Male_southm", "hat_south", "gloves", "coat_long_Male_south"})

    def test_shoulder_pieces_lie_on_the_shoulders_of_every_body(self):
        """A plate that lies on a shoulder of the average man lies on the shoulder of a big one too, not beside his neck: the body is wide there, and a neck is not."""
        from own_cuts import SHOULDERS, body_mask, frame
        self.assertEqual({k for k, v in SHOULDERS.items() if v == "skin"}, {"armoured_coat", "coat_of_bags", "boiler_armour", "malak_cape", "wrap_spiral", "wrap_banded", "wrap_draped", "wrap_segmented"})      # they cover the trunk
        self.assertEqual({k for k, v in SHOULDERS.items() if v == "shirt"}, {"work_frame", "scrap_shoulders"})
        for facing in ("south", "east", "north"):
            for body, faces in (("Male", False), ("Female", False), ("Thin", False), ("Fat", False), ("Hulk", False), ("Female", True), ("Thin", True), ("Hulk", True)):
                _, y0, h, _, _ = frame(body, facing, faces, "skin"); wide = body_mask(body, facing, faces).sum(1)
                self.assertGreater(wide[int(y0 + .2 * h)], .62 * wide.max(), (body, facing, faces))
            self.assertLess(frame("Hulk", facing, True)[1] + 60, frame("Hulk", facing, True, "skin")[1])       # under his neck
            self.assertEqual(frame("Hulk", facing, True, "shirt")[1:3], frame("Hulk", facing, True, "skin")[1:3])       # his shirts lie there too
        self.assertEqual(frame("Male", "south")[1:3], frame("Male", "south", False, "skin")[1:3])        # the painted one: his measure stays

    def test_clothes_lie_on_the_shoulders_of_the_painted_hulk(self):
        """A shirt, coat or armour stands no higher over the shoulders of the painted Hulk than it stands over those of the average man: it never goes up beside his neck.
        A hood belongs to the head, and heads have one place on every body: its upper edge stays where the average man has it."""
        import numpy as np
        from looks import LOOKS
        from orders import VIEWS
        from own_cuts import frame
        def rise(file, body, facing, painted):
            """How far the cloth stands over the trunk without its neck, at places between the neck and the edge of the shoulders; None where there is no cloth."""
            mask, y0, h = frame(body, facing, painted, "skin")[:3]; trunk = mask.copy(); trunk[:int(y0)] = False
            cloth = np.asarray(Image.open(file).convert("RGBA"))[..., 3] > 128; x = np.where(trunk.any(0))[0]; out = []
            for t in np.r_[np.linspace(.10, .32, 8), np.linspace(.68, .90, 8)]:
                c = int(x[0] + t * (x[-1] - x[0])); top = np.argmax(cloth[:, c]); out.append(np.argmax(trunk[:, c]) - top if cloth[:int(y0 + .4 * h), c].any() else np.nan)
            return np.array(out, float), int(np.argmax(cloth.any(1)))
        root = selftest.HERE / "Textures/RM_PaintedClothes"; hoods = {v["name"] for v in LOOKS.values() if v.get("hood")}; looks = json.loads((selftest.HERE / "worn_looks.json").read_text()); wrong, seen = [], 0
        for path, bodies in looks.items():
            if "Hulk" not in bodies: continue
            seen += 1
            for facing in bodies["Hulk"]:
                if facing not in VIEWS: continue
                (hulk, top), (man, his) = rise(root / f"OnPaintedBodies/{path}_Hulk_{facing}.png", "Hulk", facing, True), rise(root / f"{path}_Male_{facing}.png", "Male", facing, False)
                d = (hulk - man)[~np.isnan(hulk - man)]
                if "Apparel_" + Path(path).name in hoods: bad = abs(top - his) > 8
                else: bad = len(d) and np.median(d) > 25 and np.nanmedian(hulk) > 10         # a corset reaches no shoulder
                if bad: wrong.append((Path(path).name, facing, int(np.median(d)) if len(d) else top - his))
        self.assertGreater(seen, 30)
        self.assertEqual(wrong, [], f"{len({w[0] for w in wrong})} of {seen} garments")

    def test_clothes_reach_the_edges_of_the_painted_hulk(self):
        """What covers the average man to the end of his trunk covers the painted Hulk to its end; sleeved clothes and vests leave no skin beside his shoulders and none at his chest from the side;
        the shoulder pieces of the vest and a band over the shoulder go up to its edge, and no neckline leaves his nape bare."""
        import numpy as np
        from looks import LOOKS
        from own_cuts import body_mask, frame
        root = selftest.HERE / "Textures/RM_PaintedClothes"
        looks = json.loads((selftest.HERE / "worn_looks.json").read_text())
        garments = dress.garments()
        # Batch fitting skips shirt_bare, which shares the basic shirt's worn path.
        by_path = {
            garments[look["name"]]["path"]: look
            for slug, look in LOOKS.items()
            if slug != "shirt_bare" and look["name"] in garments and not look.get("head")
        }
        first = lambda m: int(np.argmax(m)) if m.any() else 512
        last = lambda m: 511 - int(np.argmax(m[::-1].any(1))) if m.any() else -1
        wrong, seen = [], 0
        for path, bodies in looks.items():
            look = by_path.get(path)
            if "Hulk" not in bodies or look is None: continue
            seen += 1; name = Path(path).name
            for facing in ("south", "east", "north"):
                if facing not in bodies["Hulk"]: continue
                hulk, man = (np.asarray(Image.open(root / f).convert("RGBA"))[..., 3] > 128 for f in (f"OnPaintedBodies/{path}_Hulk_{facing}.png", f"{path}_Male_{facing}.png"))
                body, y0, h = frame("Hulk", facing, True, "skin")[:3]; rows = slice(int(y0 + .2 * h), int(y0 + .75 * h)); skin = body & ~hulk
                if last(man) >= last(body_mask("Male", facing)) - 6 and last(hulk) < last(body) - 6: wrong.append((name, facing, "hem", int(last(body) - last(hulk))))
                if look.get("hood") and facing == "south":                      # the slit for the eyes stays at the eyes
                    slit = [np.asarray(Image.open(root / f).convert("RGB")).astype(float)[100:260, 250:262].mean((1, 2)) for f in (f"{path}_Male_south.png", f"OnPaintedBodies/{path}_Hulk_south.png")]; slit_rows = [int(np.median(np.where(q < 130)[0])) for q in slit]
                    if abs(slit_rows[0] - slit_rows[1]) > 4: wrong.append((name, facing, "slit", slit_rows[1] - slit_rows[0]))
                edge = body.copy(); edge[:int(y0)] = False; low = lambda c: float(np.median([first(hulk[int(y0):, x]) + int(y0) - np.argmax(edge[:, x]) for x in range(c - 8, c + 9)]))
                if facing == "north" and (look.get("sleeves") or look.get("vest") or look.get("straps")) and low(254) > 10: wrong.append((name, facing, "nape", int(low(254))))
                if facing == "east" and look.get("band") and low(262) > 12: wrong.append((name, facing, "band", int(low(262))))
                if not (look.get("sleeves") or look.get("vest")): continue
                front = np.array([first(hulk[y, ::-1]) - np.argmax(body[y, ::-1]) for y in range(rows.start, rows.stop)]); back = np.array([first(hulk[y]) - np.argmax(body[y]) for y in range(rows.start, rows.stop)])
                for side, bare in (("right", front),) + ((("left", back),) if facing != "east" else ()):
                    if np.percentile(bare, 75) > 4: wrong.append((name, facing, side, int(np.percentile(bare, 75))))
            if look.get("straps"):
                for facing in ("south", "north"):
                    body, y0 = frame("Hulk", facing, True, "skin")[:2]; body = body.copy(); body[:int(y0)] = False; hulk = np.asarray(Image.open(root / f"OnPaintedBodies/{path}_Hulk_{facing}.png").convert("RGBA"))[..., 3] > 128
                    at = [x for d in range(48, 62, 2) for x in (254 - d, 254 + d)]; low = np.median([first(hulk[:, x]) - np.argmax(body[:, x]) for x in at])
                    if low > 12: wrong.append((name, facing, "strap", int(low)))
        self.assertGreater(seen, 30)
        self.assertEqual(wrong, [])

    def test_the_plain_shirt_closes_under_every_chin(self):
        """From the side the plain shirt ended before a fat man in a square corner with bare skin on it, let a wedge of a Gamorrean's neck out, and showed a scrap of a
        woman's neck under the chin bar of a helmet (three judges, Dec 31 2026). Between head or helmet and shirt no skin shows, and no cloth stands off the body."""
        import numpy as np
        from own_cuts import body_mask
        from refit import AHEAD
        src = Path(__file__).resolve().parents[2]; people = src / "RimMandrake/Utils/clothes/people"
        on = lambda f: np.asarray(Image.open(f).convert("RGBA").resize((512, 512), Image.LANCZOS))[..., 3] > 128
        man, woman, pig = on(people / "man_bald_east.png"), on(people / "woman_bald_east.png"), on(src / "RimStarWars/StarWarsRaces/Textures/RimMandrakeSW/Heads/Gamorrean/Gamorrean_Head_east.png")
        bar = on(src / "RimStarWars/Armoury/Textures/RM_PaintedClothes/OnManChins/SWApparel/Republic/trooper/Helmet_east.png")
        y, x = np.mgrid[0:512, 0:512]; bad = {}
        for body, faces, heads in (("Male", False, (man, man | bar)), ("Female", False, (woman, woman | bar)), ("Thin", False, (man, woman, woman | bar)), ("Fat", False, (man, man | bar, pig)), ("Hulk", False, (man, man | bar)),
                                   ("Female", True, (woman, woman | bar)), ("Thin", True, (woman, woman | bar))):
            shirt = on(Path(__file__).parent / f"Textures/RM_PaintedClothes/{'OnPaintedBodies/' if faces else ''}Things/Pawn/Humanlike/Apparel/ShirtBasic/ShirtBasic_{body}_east.png")
            skin = body_mask(body, "east", faces); far = lambda m: np.where(m.any(1), 511 - np.argmax(m[:, ::-1], 1), 0)
            for n, head in enumerate(heads):                                                  # the head stands 123 rows higher than the body and AHEAD of its middle
                over = np.zeros((512, 512), bool); over[:389] = head[123:]; over = np.roll(over, round(AHEAD[body] / 1.5 * 512), 1)
                low = int(np.flatnonzero(over.any(1))[-1]); bare = int((skin & ~shirt & ~over & (x > 256) & (y > 170) & (y < low + 60)).sum())
                if bare > (60 if head is not man and head is not woman and head is not pig else 300): bad[body, faces, n] = bare        # under a bare jaw a little of the neck is right
            off = int((far(shirt) - far(skin))[212:235].max())
            if off > 8: bad[body, faces, "stands off"] = off
        self.assertEqual(bad, {})

    def test_the_repair_of_the_shirt_finds_nothing_left_to_do(self):
        """A second run of refit.py collar_front must not lift the neckline again."""
        import refit
        self.assertEqual([path for _, path, _ in refit.collar_front()], [])

    def test_the_neck_of_the_painted_hulk_stands_in_his_collars(self):
        """The far rim of a deep collar lies behind his neck, the near rim before it; a low neckline goes up to his neck from the side and nothing hangs over the edge that it had."""
        import numpy as np
        import fit
        _, top, l, r = fit.trunk("south"); base = int(top[(l + r) // 2]); mid = int((l + r) / 2)
        coat = Image.new("RGBA", (512, 512)); d = ImageDraw.Draw(coat)
        d.rectangle((120, base - 20, 390, 480), fill=(200, 200, 200, 255)); d.ellipse((mid - 70, base - 5, mid + 70, base + 50), fill=(30, 30, 30, 255))
        a = np.asarray(fit.show_neck(coat))[..., 3]
        self.assertEqual((a[base - 12, mid], a[base + 25, mid], a[base + 80, mid], a[base + 25, l - 15], a[base - 12, l - 15]), (0, 0, 255, 255, 255))
        plain = Image.new("RGBA", (512, 512)); ImageDraw.Draw(plain).rectangle((120, base + 5, 390, 480), fill=(200, 200, 200, 255))
        self.assertTrue((np.asarray(fit.show_neck(plain)) == np.asarray(plain)).all())                # no hole, nothing goes
        body, top, l, r = fit.trunk("east"); cloth = body & (np.arange(512)[:, None] > top[None] + 50 * np.clip((np.arange(512)[None] - l) / 60, 0, 1))
        shirt = Image.fromarray(np.dstack([np.full((512, 512, 3), 200, np.uint8), cloth.astype(np.uint8) * 255]), "RGBA")
        rows, cut = fit.raise_neckline(shirt, "east"); done = fit.remap(shirt, rows, np.mgrid[0:512, 0:512][1]); on = (np.asarray(done)[..., 3] > 128) & ~cut; x = r + 40
        self.assertGreater(np.argmax(cloth[:, x]) - np.argmax(on[:, x]), 25)
        self.assertGreaterEqual(np.argmax(on[:, x]), int(top[x]) - 8)
        self.assertTrue((rows[470] == 470).all())                                                     # the hem stays

    def test_outline_answers_are_asked_once_and_kept_per_mod(self):
        run = run_csharp("""
using System;
using System.Linq;
using RimMandrake.PaintedClothes;
static class Test
{
    static void Need(bool ok, string what) { if (!ok) throw new Exception(what); }
    static void Main()
    {
        string[] loaded = { "Shinzy.Apparello", "mandrake.rm.armoury", "vanillaexpanded.vapparele_steam" };
        Need(!loaded.Any(OutlineAnswers.On), "as shipped, no mod loses its outline");
        Need(string.Join(",", OutlineAnswers.Unasked(loaded)) == "Shinzy.Apparello,vanillaexpanded.vapparele_steam", "every new mod is in the one question, our own never");
        OutlineAnswers.Answer(new[] { "Shinzy.Apparello" }, true);
        Need(OutlineAnswers.On("shinzy.apparello_steam"), "the Workshop copy of a mod is the same mod");
        Need(!OutlineAnswers.On("vanillaexpanded.vapparele"), "a mod that was not asked about stays as drawn");
        OutlineAnswers.Answer(new[] { "vanillaexpanded.vapparele" }, false);
        Need(!OutlineAnswers.On("vanillaexpanded.vapparele_steam") && OutlineAnswers.On("Shinzy.Apparello"), "each mod keeps its own answer");
        Need(!OutlineAnswers.Unasked(loaded).Any(), "an answered mod is never asked about again, whatever the answer was");
        OutlineAnswers.Answer(new[] { "Shinzy.Apparello" }, false);
        Need(!OutlineAnswers.On("Shinzy.Apparello") && !OutlineAnswers.Unasked(loaded).Any(), "an answer can change and is still an answer");
    }
}
""", "RM_OutlineAnswers.cs")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_leaving_outlines_as_drawn_saves_the_answer(self):
        run = run_csharp("""
using System;
using System.Collections.Generic;
using RimMandrake.PaintedClothes;
using Verse;

namespace Verse
{
    enum ProgramState { Playing }
    static class Current { public static ProgramState ProgramState = ProgramState.Playing; }
    static class LongEventHandler { public static bool AnyEventNowOrWaiting => false; }
    static class Log { public static void Error(string message) => throw new Exception(message); }
    record ModContentPack(string PackageId, string Name);
    record Dialog_MessageBox(string Text, string Yes, Action TakeOff, string No, Action LeaveAsDrawn, string Title);
    class WindowStack
    {
        public Dialog_MessageBox Question;
        public bool WindowsForcePause => Question != null;
        public void Add(Dialog_MessageBox question) => Question = question;
    }
    static class Find { public static WindowStack WindowStack = new(); }
    static class LoadedModManager { public static T GetMod<T>() where T : new() => new T(); }
}

namespace RimMandrake.PaintedClothes
{
    class PaintedClothesMod { public T GetSettings<T>() where T : new() => new T(); }
    class PaintedClothesSettings
    {
        public static bool ask = true;
        private static HashSet<string> savedAnswered = new(), savedOff = new();

        public void Write()
        {
            savedAnswered = new(OutlineAnswers.answered);
            savedOff = new(OutlineAnswers.off);
        }

        public static void Reload()
        {
            OutlineAnswers.answered = new(savedAnswered);
            OutlineAnswers.off = new(savedOff);
        }
    }

    static class Wardrobe
    {
        public const string LogTag = "[offer fixture]";
        public static List<ModContentPack> ClothingMods = new() { new("other.clothes", "Other Clothes") };
        public static void Changed(bool _) { }
    }
}

static class Test
{
    static void Main()
    {
        OutlineOffer.Look();
        var question = Find.WindowStack.Question ?? throw new Exception("Expected an offer for Other Clothes");
        question.LeaveAsDrawn();

        // Discard the live answers and reload only the snapshot taken by Write.
        PaintedClothesSettings.Reload();
        Find.WindowStack = new WindowStack();
        OutlineOffer.Look();

        if (Find.WindowStack.Question != null)
            throw new Exception("The declined outline offer came back after reloading settings");
        if (OutlineAnswers.On("other.clothes"))
            throw new Exception("The declined mod should keep its outline after reloading settings");
    }
}
""", "RM_OutlineAnswers.cs", "RM_OutlineOffer.cs")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_settings_keep_edits_pending_until_close(self):
        code = (selftest.HERE / "Source/RM_PaintedClothesMod.cs").read_text()
        window, close = code.split("public override void WriteSettings()", 1)
        for value in ("fold", "round"):
            self.assertNotIn(f"PaintedClothesSettings.{value} = ", window)
            self.assertIn(f"PaintedClothesSettings.{value} = ", close)

    def test_shared_path_loads_mask_without_consulting_first_shader(self):
        code = (selftest.HERE / "Source/RM_Wardrobe.cs").read_text()

        def section(start, end):
            return start + code.split(start, 1)[1].split(end, 1)[0]

        # Run the production routing, cache, and publication with in-memory textures.
        # The worker returns the fixture pixels so this case does not depend on line detection.
        wardrobe = "".join((
            section("internal const string Slim", "public static string Status"),
            section("private static void AfterGetter", "internal static Dictionary<string, Texture2D> Mine"),
            section("private static Garment Start", "private static void Work"),
            section("private static void Finish", "internal static Picture Read"),
        ))
        harness = r"""
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using RimMandrake.PaintedClothes;
using Picture = System.String;
using Texture2D = System.String;
using Shader = System.String;

static class PaintedClothesSettings
{
    public const bool painted = false;
    public const float fold = .35f, round = .3f;
}
static class OutlineAnswers { public static bool On(string id) => id == "asked.for"; }
static class Unline
{
    public record Result(float Width, Picture Image, Picture Mask);
}
class ModContentPack { public string PackageId; }
class BodyType { public string defName; }
class Story { public BodyType bodyType; }
class Pawn { public Story story; public bool collared; }
class Apparel { public Pawn Wearer; }
static class PaintedPeople
{
    public static bool painted;
    public static bool Torso(Pawn p) => painted;
    public static bool Head(Pawn p) => painted;
}
static class Heads
{
    public static bool AnySet(string path) => path == "robe";
    public static bool AnyCollarCut(string path) => path == "harness_Thin";
    public static string CollarCut(Pawn p, string path) => p.collared && AnyCollarCut(path) ? "RM_PaintedClothes/UnderCollars/" + path : null;
    public static string Picture(Pawn p, string path) => PaintedPeople.painted && path == "robe" ? "RM_PaintedClothes/OnPaintedBodies/robe" : path;
}
static class ShaderDatabase
{
    public const string Cutout = "plain", CutoutComplex = "masked";
}
class Graphic_Multi
{
    public string path, Shader;
    public int drawSize, color, colorTwo;
    public Texture2D Mask;
}
record ApparelGraphicRecord(Graphic_Multi graphic, Apparel sourceApparel);
static class GraphicDatabase
{
    public static Graphic_Multi Get<T>(string path, Shader shader, int size, int color, int colorTwo)
        => new() { path = path, Shader = shader,
            Mask = shader == ShaderDatabase.CutoutComplex ? Wardrobe.Texture(path + "_southm") : null };
}
static class FixtureExtensions
{
    public static bool NullOrEmpty(this string s) => string.IsNullOrEmpty(s);
}
static class Log
{
    public static void ErrorOnce(string message, int key) => throw new Exception(message);
}
static class Wardrobe
{
    public const string LogTag = "[wardrobe fixture]";
    private static readonly Dictionary<string, Texture2D> Mine = new();
    private static readonly Dictionary<string, Texture2D> Original = new()
        { ["coat_south"] = "coat pixels", ["coat_southm"] = "mask pixels", ["cape_south"] = "cape pixels", ["shirt_south"] = "shirt pixels",
          ["robe_south"] = "robe pixels", ["RM_PaintedClothes/OnPaintedBodies/robe_south"] = "slim robe pixels" };
    public static Texture2D Texture(string path) => Mine.GetValueOrDefault(path);
    private static Texture2D Tex(string path) => Original.GetValueOrDefault(path);
    private static ModContentPack Owner(string path) => path == "shirt" ? null : new ModContentPack { PackageId = path == "coat" ? "asked.for" : "not.asked" };
    private static Picture Read(Texture2D texture) => texture;
    private static Texture2D Write(Picture picture, string name) => picture;
    private static void Work(Job job) => job.Done = job.Image.Zip(job.Mask,
        (image, mask) => new Unline.Result(1, image, mask)).ToArray();

    private static ApparelGraphicRecord Get(string shader, string path = "coat", Apparel worn = null)
    {
        var record = new ApparelGraphicRecord(new Graphic_Multi { path = path, Shader = shader }, null);
        AfterGetter(worn, false, true, ref record);
        return record;
    }
    public static void Main()
    {
        var first = Get(ShaderDatabase.Cutout).graphic;
        var second = Get(ShaderDatabase.CutoutComplex).graphic;
        if (first.path == "coat" || second.path != first.path)
            throw new Exception("Expected both shaders to use the same converted texture path");
        if (second.Mask != "mask pixels")
            throw new Exception("The second shader did not receive the fixture mask");
        foreach (string left in new[] { "cape", "shirt" })
            if (Get(ShaderDatabase.Cutout, left).graphic.path != left)
                throw new Exception("The " + left + " belongs to no mod that the player chose, so it stays as drawn");
        // A mod that ships its own second set for the painted people: they get it, everybody else gets the mod's first set.
        foreach (bool person in new[] { false, true, false })
        {
            PaintedPeople.painted = person;
            string want = person ? "RM_PaintedClothes/OnPaintedBodies/robe" : "robe", got = Get(ShaderDatabase.Cutout, "robe", new Apparel { Wearer = new Pawn() }).graphic.path;
            if (got != want) throw new Exception("The robe on " + (person ? "a painted" : "another") + " person has the pictures " + got + ", not " + want);
        }
        // A garment of the body with a cut for under a collar: that cut under a collar, else its own picture, on painted and unpainted people alike.
        foreach (bool person in new[] { false, true })
        foreach (bool collar in new[] { false, true, false })
        {
            PaintedPeople.painted = person; var worn = new Apparel { Wearer = new Pawn { collared = collar, story = new Story { bodyType = new BodyType { defName = "Thin" } } } };
            string want = collar ? "RM_PaintedClothes/UnderCollars/harness_Thin" : "harness_Thin", got = Get(ShaderDatabase.Cutout, "harness_Thin", worn).graphic.path;
            if (got != want) throw new Exception("The harness " + (collar ? "under a collar" : "alone") + " has the pictures " + got + ", not " + want);
        }
    }
""" + wardrobe + "}"
        run = run_csharp(harness, "RM_HeadRules.cs")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_picture_check_rejects_gray_outline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "worn_looks.json").write_text(json.dumps({"Coat": {"Male": ["south"]}}))
            textures = root / "Textures/RM_PaintedClothes"
            textures.mkdir(parents=True)
            image = Image.new("RGBA", (512, 512))
            ImageDraw.Draw(image).rectangle((100, 100, 400, 400), fill=(200, 200, 200, 255),
                                            outline=(40, 40, 40, 255), width=12)
            image.save(textures / "Coat_Male_south.png")
            with patch.object(selftest, "HERE", root), patch.object(selftest, "fails", []), contextlib.redirect_stdout(io.StringIO()):
                selftest.pictures()
                self.assertEqual(selftest.fails, ["no black outline"])

    def test_preview_layers_follow_apparel_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("Male_south", "man_south", "Coat_Male_south", "Shirt_Male_south"):
                file = root / (("bodies/" if name == "Male_south" else "") + name + ".png")
                file.parent.mkdir(exist_ok=True)
                file.touch()
            rows = {
                name: {"path": path, "head": False, "kind": "worn", "layers": [layer],
                       "pictures": {"Male": {"south": {}}}}
                for name, path, layer in (("Apparel_Duster", "Coat", "Shell"),
                                          ("Apparel_BasicShirt", "Shirt", "OnSkin"))
            }
            def image(file):
                colors = {"Coat": "red", "Shirt": "blue"}
                return Image.new("RGBA", (512, 512), colors.get(file.stem.split("_")[0], (0, 0, 0, 0)))
            with patch.object(dress, "P", root), patch.object(dress, "big", image):
                preview = dress.person("man/Male:duster+shirt", "south", rows, root, False)
            self.assertEqual(preview.getpixel((100, 200)), (255, 0, 0, 255))

    def test_items_defaults_to_own_garments(self):
        import orders
        from own_looks import OWN

        path = Path(orders.__file__)
        slug = next(iter(OWN))
        order_id = f"clothes_{slug}_{orders.version(slug)}"
        with patch.object(sys, "argv", [str(path), "items"]), patch.dict(os.environ, RM_ART_QUEUE_HOST=""):
            with patch.object(Image, "open", side_effect=FileNotFoundError) as load_painting:
                with self.assertRaises(FileNotFoundError):
                    runpy.run_path(str(path), run_name="__main__")
        load_painting.assert_called_once_with(orders.QUEUE / "_artsrc" / order_id / f"{order_id}.png")

    def test_batch_fit_honors_explicit_version(self):
        versions = {}
        class Pool:
            def __init__(self, workers): pass
            def __enter__(self): return self
            def __exit__(self, *exc): pass
            def starmap(self, fn, rows, chunksize):
                args = next(row for row in rows if row[0] == "flakvest")
                with patch.dict(fn.__globals__, {
                    "fit": lambda slug, ver, out: versions.update({slug: ver}),
                    "painted_people": lambda *args: None,
                }):
                    fn(*args)

        import orders
        path = Path(dress.__file__).with_name("fit.py")
        with patch.object(orders, "garments", return_value={}), patch.object(multiprocessing, "Pool", Pool):
            with patch.object(sys, "argv", [str(path), "all", "--v", "v1"]), self.assertRaises(SystemExit):
                runpy.run_path(str(path), run_name="__main__")
        self.assertEqual(versions, {"flakvest": "v1"})

    def test_black_silhouette_returns_original_pixels(self):
        image = Image.new("RGBA", (128, 128))
        ImageDraw.Draw(image).ellipse((20, 20, 108, 108), fill=(0, 0, 0, 255))
        result, width = selftest.unline(image, form=.3)
        self.assertEqual((result.size, width), (image.size, 0))
        self.assertEqual(result.tobytes(), image.tobytes())

    def test_rim_covers_thin_skin_and_leaves_open_fronts(self):
        import numpy as np
        import fit
        body = np.zeros((512, 512), bool)
        body[100:400, 150:360] = True
        coat = Image.new("RGBA", (512, 512))
        draw = ImageDraw.Draw(coat)
        draw.rectangle((150, 100, 353, 399), fill=(200, 200, 200, 255))      # a strip of skin 6 wide at the right
        draw.rectangle((230, 100, 270, 399), fill=(0, 0, 0, 0))              # an open front
        done, mask = fit.rim((coat, None), body)
        alpha = np.asarray(done)[..., 3]
        self.assertIsNone(mask)
        self.assertGreater(alpha[250, 356], 200)
        self.assertEqual(alpha[250, 250], 0)
        jacket = Image.new("RGBA", (512, 512))
        ImageDraw.Draw(jacket).rectangle((150, 100, 359, 330), fill=(200, 200, 200, 255))      # the belly under it stays bare
        self.assertEqual(np.asarray(fit.rim((jacket, None), body)[0])[370, 250, 3], 0)

    def test_closed_garment_reaches_the_chest_and_a_cape_lies_lower(self):
        import numpy as np
        import fit
        body = np.zeros((512, 512), bool)
        body[200:400, 200:340] = True
        cloth = np.zeros((512, 512, 4), np.float32)
        cloth[200:400, 200:310] = 255
        self.assertEqual(cloth[300, 335, 3], 0)
        self.assertGreater(fit.to_front(cloth, body)[300, 335, 3], 200)
        low = fit.lower(cloth, 30)[..., 3]
        self.assertEqual((low[215, 250], low[245, 250] > 200, low[399, 250] > 200), (0, True, True))

    def test_no_half_clear_patch_stays_inside_the_cloth(self):
        import numpy as np
        import fit
        body = np.zeros((512, 512), bool)
        body[100:400, 150:360] = True
        cloth = np.zeros((512, 512, 4), np.uint8)
        cloth[100:400, 150:360] = 255
        cloth[200:240, 200:240, 3] = 130
        cloth[100:400, 359, 3] = 130
        alpha = np.asarray(fit.solid(Image.fromarray(cloth, "RGBA"), body))[..., 3]
        self.assertEqual((alpha[220, 220], alpha[300, 359], alpha[50, 50]), (255, 130, 0))

    def test_plain_kids_pass_dresses_children(self):
        calls = []
        def sc(cls, method, args):
            calls.append((method, args))
            return f"ids=p{len(calls)}" if method == "Three" else "dressed;"
        bridge = types.SimpleNamespace(call=lambda *a, **kw: None, sc=sc)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wear = root / "wear.json"
            wear.write_text(json.dumps({"kidshirt": {"wear": "Apparel_KidShirt", "set": "kids"}}))
            with patch.dict(sys.modules, rbpy=bridge), patch.dict(os.environ, WG=tmp, GD=tmp):
                with patch.object(live_looks.time, "sleep"), patch.object(live_looks, "open", return_value=io.StringIO(), create=True), contextlib.redirect_stdout(io.StringIO()):
                    live_looks.film(wear, tmp, root, ["kids:plain"])
        stock = {f"p{i}" for i, (m, a) in enumerate(calls, 1) if m == "Three" and "_AverageNormal|" in a}
        children = {p for m, a in calls if m == "Child" for p in a.split(",")}
        dressed = {p for m, a in calls if m == "Dress" for p in a.split("|")[0].split(",")}
        self.assertTrue(dressed)
        self.assertEqual(dressed, stock & children)
        self.assertEqual({a.partition("|")[2] for m, a in calls if m == "Dress"}, {"Apparel_KidShirt"})


if __name__ == "__main__":
    unittest.main()
