#!/usr/bin/env python3
"""selftest_bench_window.py: what the bench window promises and a test can read without a game.

    python3 src/RimUtinni/MenuShell/selftest_bench_window.py     exit 0 clean, 1 a promise is broken, 2 could not look

The rules (place on the screen, words of the state light, bar, order after a drag, steps of plus and minus) run as the real C#
file in tests_bench/. The rest reads the source: each word comes from the language file, each picture from the one skin file,
the switch ships on, and no bench is known by its name. Page: design/specs/2026-12-31-jawa-interface/bench_window.md.
"""
import glob
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(HERE, "Source", "Bench")
FAILS = []
# an English word or label drawn straight from the code (a translation key before .Translate is not one)
LOOSE = r'(?:Words|Widgets\.Label|ButtonText|Key)\([^;\n]*?"([A-Z][a-z]+(?: [^"]*)?)"(?!\.Translate)'
BENCH_NAMES = r'"(?:Table\w+|ElectricStove|FueledStove|FabricationBench|DrugLab|RSW_\w+|ButcherSpot\w*|ElectricSmelter|HandTailoringBench|ElectricTailoringBench|FueledSmithy|ElectricSmithy|CraftingSpot|BiofuelRefinery|Brewery)"|ThingDefOf\.\w*(?:Table|Bench|Stove)\w*'

BEHAVIOR_CSPROJ = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net8.0</TargetFramework>
    <RollForward>Major</RollForward>
    <EnableDefaultCompileItems>false</EnableDefaultCompileItems>
    <LangVersion>latest</LangVersion>
  </PropertyGroup>
  <ItemGroup>
    <Compile Include="Stubs.cs" />
    <Compile Include="TestMain.cs" />
    <Compile Include="BenchRules.cs" />
    <Compile Include="BenchBoard.cs" />
    <Compile Include="BenchHost.cs" />
  </ItemGroup>
</Project>
"""

BEHAVIOR_STUBS = r"""using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;

namespace HarmonyLib
{
    public static class Priority { public const int Last = 0; }
    [AttributeUsage(AttributeTargets.All, AllowMultiple = true)]
    public sealed class HarmonyPatchAttribute : Attribute { public HarmonyPatchAttribute() {} public HarmonyPatchAttribute(Type t, string m) {} }
    [AttributeUsage(AttributeTargets.All)]
    public sealed class HarmonyPriorityAttribute : Attribute { public HarmonyPriorityAttribute(int p) {} }
    public sealed class Patch { public string owner; public MethodInfo PatchMethod; }
    public sealed class Patches { public List<Patch> Prefixes = new(); public List<Patch> Postfixes = new(); public List<Patch> Transpilers = new(); public List<Patch> Finalizers = new(); }
    public static class Harmony { public static Patches GetPatchInfo(MethodInfo m) => null; }
    public static class AccessTools
    {
        public delegate ref F FieldRef<in T, F>(T instance);
        public static MethodInfo PropertyGetter(Type t, string name) => t?.GetProperty(name, BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic)?.GetGetMethod(true);
        public static MethodInfo Method(Type t, string name) => t?.GetMethod(name, BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic);
        public static T MethodDelegate<T>(MethodInfo m) where T : Delegate => m == null ? null : (T)Delegate.CreateDelegate(typeof(T), m);
        public static FieldRef<T, F> FieldRefAccess<T, F>(string name) => null;
    }
}

namespace UnityEngine
{
    public struct Color { public static Color white = default; }
    public struct Vector2
    {
        public float x, y;
        public Vector2(float x, float y) { this.x = x; this.y = y; }
        public static bool operator ==(Vector2 a, Vector2 b) => a.x == b.x && a.y == b.y;
        public static bool operator !=(Vector2 a, Vector2 b) => !(a == b);
        public override bool Equals(object o) => o is Vector2 v && this == v;
        public override int GetHashCode() => HashCode.Combine(x, y);
        public override string ToString() => $"({x},{y})";
    }
    public struct Rect
    {
        public float x, y, width, height;
        public Rect(float x, float y, float w, float h) { this.x = x; this.y = y; width = w; height = h; }
        public bool Contains(Vector2 p) => p.x >= x && p.x <= x + width && p.y >= y && p.y <= y + height;
    }
    public enum EventType { Repaint, Layout, MouseDown, MouseDrag, MouseUp, KeyDown, KeyUp, Used }
    public sealed class Event { public static Event current = new Event(); public EventType type; public Vector2 mousePosition; }
    public enum TextAnchor { UpperLeft }
    public static class GUI
    {
        public static Color color;
        public static void BeginGroup(Rect r) {}
        public static void EndGroup() {}
    }
    public static class GUIUtility { public static int hotControl; public static int keyboardControl; }
    public static class Time { public static float realtimeSinceStartup = 1f; }
    public static class Mathf
    {
        public static int Max(int a, int b) => Math.Max(a, b);
        public static int Clamp(int v, int lo, int hi) => Math.Clamp(v, lo, hi);
        public static float Clamp01(float v) => Math.Clamp(v, 0f, 1f);
    }
}

namespace Verse.AI
{
    public sealed class Job { public RimWorld.Bill bill; }
    public class JobDriver {}
    public sealed class JobDriver_DoBill : JobDriver { public int ticksSpentDoingRecipeWork; public float workLeft; }
    public sealed class Pawn_JobTracker { public JobDriver curDriver; }
}

namespace Verse
{
    public struct TaggedString
    {
        public string RawText;
        public TaggedString(string s) { RawText = s; }
        public string Resolve() => RawText;
        public TaggedString CapitalizeFirst() => this;
        public static implicit operator string(TaggedString t) => t.RawText;
    }
    public static class Ext
    {
        public static TaggedString Translate(this string s, params object[] a) => new TaggedString(s);
        public static bool NullOrEmpty(this string s) => string.IsNullOrEmpty(s);
    }
    public struct IntVec3
    {
        public static IntVec3 Invalid = default;
        public bool AdjacentTo8WayOrInside(Thing t) => false;
        public static bool operator ==(IntVec3 a, IntVec3 b) => true;
        public static bool operator !=(IntVec3 a, IntVec3 b) => false;
        public override bool Equals(object o) => true;
        public override int GetHashCode() => 0;
    }
    public class Thing { public Map MapHeld; }
    public class ThingDef { public bool hasInteractionCell; }
    public class Building : Thing { public ThingDef def = new(); public IntVec3 InteractionCell; }
    public class Faction { public static Faction OfPlayer = new(); }
    public class MapPawns { public List<Pawn> SpawnedPawnsInFaction(Faction f) => new(); }
    public class Map { public MapPawns mapPawns = new(); }
    public class Pawn : Thing { public Verse.AI.Job CurJob; public IntVec3 Position; public Verse.AI.Pawn_JobTracker jobs = new(); }
    public class RecipeWorkerCounter { public virtual int CountProducts(RimWorld.Bill_Production b) => 0; }
    public class RecipeDef { public string defName = "R"; public int targetCountAdjustment = 1; public int formingTicks; public RecipeWorkerCounter WorkerCounter = new(); public float WorkAmountTotal(Thing t) => 100f; }
    public static class Log { public static void WarningOnce(string s, int k) {} public static void Message(string s) {} public static void ErrorOnce(string s, int k) {} }
    public static class GenUI { public static int Multiplier = 1; public static int CurrentAdjustmentMultiplier() => Multiplier; }
    public enum GameFont { Small }
    public static class Text { public static GameFont Font; public static UnityEngine.TextAnchor Anchor; }
    public static class Mouse { public static bool IsOver(UnityEngine.Rect r) => r.Contains(UnityEngine.Event.current.mousePosition); }
    public class FloatMenuOption {}
    public class ModAssemblyHandler { public List<Assembly> loadedAssemblies = new(); }
    public class ModContentPack { public string Name; public ModAssemblyHandler assemblies = new(); }
    public static class LoadedModManager { public static List<ModContentPack> RunningModsListForReading = new(); }
}

namespace RimWorld
{
    using Verse;
    public interface IBillGiver {}
    public class BillStack
    {
        public const int MaxCount = 15;
        public IBillGiver billGiver;
        private readonly List<Bill> list = new();
        public int Count => list.Count;
        public Bill this[int i] => list[i];
        public Bill DoListing(UnityEngine.Rect r, Func<List<FloatMenuOption>> m, ref UnityEngine.Vector2 s, ref float h) => null;
    }
    public class BillRepeatModeDef { public TaggedString LabelCap => new TaggedString("mode"); }
    public static class BillRepeatModeDefOf
    {
        public static BillRepeatModeDef Forever = new();
        public static BillRepeatModeDef TargetCount = new();
        public static BillRepeatModeDef RepeatCount = new();
    }
    public class Bill
    {
        public BillStack billStack;
        public RecipeDef recipe = new();
        public bool suspended;
        public string LabelCap => "bill";
        protected virtual string StatusString => "";
        public float GetWorkAmount() => 100f;
        public UnityEngine.Rect DoInterface(float x, float y, float w, int i) => default;
        protected virtual void DoConfigInterface(UnityEngine.Rect r, UnityEngine.Color c) {}
        public void DoStatusLineInterface(UnityEngine.Rect r) {}
    }
    public class Bill_Production : Bill
    {
        public BillRepeatModeDef repeatMode = BillRepeatModeDefOf.TargetCount;
        public bool paused;
        public int targetCount, unpauseWhenYouHave, repeatCount;
        public string RepeatInfoText => "";
        public bool ShouldDoNow() => true;
        protected override void DoConfigInterface(UnityEngine.Rect r, UnityEngine.Color c) {}
        protected virtual object GetBillDialog() => null;
    }
    public class UnfinishedThing : Thing { public float workLeft; }
    public class Bill_ProductionWithUft : Bill_Production { public UnfinishedThing BoundUft; }
    public enum FormingState { Forming }
    public class Bill_Autonomous : Bill_Production { public FormingState State; public float formingTicks; }
    public static class TutorSystem { public static bool TutorialMode; public static void Notify_Event(string s) {} }
    public class InspectTabBase
    {
        protected UnityEngine.Vector2 size;
        protected virtual void FillTab() {}
        protected virtual void UpdateSize() {}
        public void DoTabGUI() {}
    }
    public class ITab_Bills : InspectTabBase { public Bill mouseoverBill; protected override void FillTab() {} }
    public class Dialog_BillConfig
    {
        public void DoWindowContents(UnityEngine.Rect r) {}
        protected void DoIngredientConfigPane(float x, ref float y, float w, float h) {}
        protected void GeneratePawnRestrictionOptions() {}
        protected void FillOutputDropdownOptions() {}
    }
}

namespace RimUtinni.MenuShell
{
    using RimWorld;
    using Verse;
    internal static class BenchWindow { internal static bool Takes(ITab_Bills t) => false; }
    internal static class BenchSmallList { internal static bool Draw(BillStack s, UnityEngine.Rect r, Func<List<FloatMenuOption>> m, ref UnityEngine.Vector2 sc, ref float vh, ref Bill res) => false; }
}
"""

BEHAVIOR_MAIN = r"""using System;
using RimUtinni.MenuShell;
using RimWorld;
using UnityEngine;
using Verse;

static class TestMain
{
    static int bad;
    static void Is(string name, object got, object want)
    {
        bool ok = Equals(got, want);
        if (!ok) bad++;
        Console.WriteLine((ok ? "ok    " : "FAIL  ") + name + (ok ? "" : ": got " + got + ", want " + want));
    }

    static void Main()
    {
        // BenchBoard.Press: stepping target down to 0 and back up must keep unpauseWhenYouHave < targetCount
        GenUI.Multiplier = 1;
        var b1 = new Bill_Production { repeatMode = BillRepeatModeDefOf.TargetCount, targetCount = 1, unpauseWhenYouHave = 0 };
        BenchBoard.Press(b1, -1);
        BenchBoard.Press(b1, 1);
        Is("Press target 1->0->1 keeps unpause below target", b1.targetCount == 1 && b1.unpauseWhenYouHave < b1.targetCount, true);

        GenUI.Multiplier = 10;
        var b2 = new Bill_Production { repeatMode = BillRepeatModeDefOf.TargetCount, targetCount = 4, unpauseWhenYouHave = 2 };
        BenchBoard.Press(b2, -1);
        BenchBoard.Press(b2, 1);
        Is("Press Shift target 4->0->10 keeps unpause below target", b2.targetCount == 10 && b2.unpauseWhenYouHave == 9, true);

        GenUI.Multiplier = 1;
        var b3 = new Bill_Production { repeatMode = BillRepeatModeDefOf.TargetCount, targetCount = 10, unpauseWhenYouHave = 5 };
        BenchBoard.Press(b3, 1);
        Is("Press target 10->11 preserves unpause delta", b3.targetCount == 11 && b3.unpauseWhenYouHave == 6, true);

        // BenchHost.Strip: outside-strip MouseDown stays blocked, while active key/drag/MouseUp pass through
        var strip = new Rect(10, 10, 100, 50);
        var outside = new Vector2(500, 300);

        GUIUtility.hotControl = 0; GUIUtility.keyboardControl = 0;
        Event.current = new Event { type = EventType.MouseDown, mousePosition = outside };
        bool ran = false;
        BenchHost.Strip(strip, new Vector2(0, 0), new Vector2(100, 50), false, () => ran = true);
        Is("Strip blocks MouseDown outside strip", ran, false);

        GUIUtility.hotControl = 0; GUIUtility.keyboardControl = 42;
        Event.current = new Event { type = EventType.KeyDown, mousePosition = outside };
        ran = false;
        BenchHost.Strip(strip, new Vector2(0, 0), new Vector2(100, 50), false, () => ran = true);
        Is("Strip delivers KeyDown outside strip when keyboardControl is active", ran, true);

        GUIUtility.hotControl = 7; GUIUtility.keyboardControl = 0;
        Event.current = new Event { type = EventType.MouseDrag, mousePosition = outside };
        Vector2 seen = new Vector2(-1, -1);
        BenchHost.Strip(strip, new Vector2(0, 0), new Vector2(100, 50), false, () => seen = Event.current.mousePosition);
        Is("Strip delivers hosted MouseDrag outside strip with real mousePosition", seen == outside, true);

        GUIUtility.hotControl = 7; GUIUtility.keyboardControl = 0;
        Event.current = new Event { type = EventType.MouseUp, mousePosition = outside };
        seen = new Vector2(-1, -1);
        BenchHost.Strip(strip, new Vector2(0, 0), new Vector2(100, 50), true, () => seen = Event.current.mousePosition);
        Is("Strip delivers MouseUp outside strip with spoofed mousePosition to clear hotControl", seen == new Vector2(-9999f, -9999f) && Event.current.mousePosition == outside, true);

        GUIUtility.hotControl = 0; GUIUtility.keyboardControl = 0;
        Event.current = new Event { type = EventType.Repaint, mousePosition = outside };
        BenchHost.Strip(strip, new Vector2(0, 0), new Vector2(100, 50), true, () => Event.current.type = EventType.Used);
        Is("Strip restores mousePosition even if draw marks event Used", Event.current.mousePosition == outside, true);

        Environment.Exit(bad == 0 ? 0 : 1);
    }
}
"""


def there(path):
    """Whether a picture is on the disk, or git marks its file as left out of this clone (a slim clone holds no png)."""
    if os.path.exists(path):
        return True
    r = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(__file__)), "ls-files", "-v", "--", path], capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.startswith("S ")


def check(name, cond, detail=""):
    print("%s  %s%s" % ("ok  " if cond else "FAIL", name, "" if cond else ": %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def code(path):
    """The file without its comments: a name in a comment decides nothing."""
    text = open(path, encoding="utf-8-sig").read()
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)


def rules():
    dotnet = next((d for d in (shutil.which("dotnet"), os.path.expanduser("~/.dotnet/dotnet")) if d and os.path.exists(d)), None)
    if dotnet is None:
        print("UNMEASURED: no dotnet on this machine: the rules were not run")
        return False
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, DOTNET_ROOT=os.path.dirname(os.path.realpath(dotnet)), DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1")
        shutil.copytree(os.path.join(HERE, "tests_bench"), os.path.join(tmp, "tests_bench"), ignore=shutil.ignore_patterns("bin", "obj"))
        os.makedirs(os.path.join(tmp, "Source", "Bench"))
        src = os.path.join(BENCH, "BenchRules.cs")
        if os.path.exists(src):
            shutil.copy(src, os.path.join(tmp, "Source", "Bench"))
        r = subprocess.run([dotnet, "run", "--project", os.path.join(tmp, "tests_bench")], capture_output=True, text=True, env=env)
        sys.stdout.write(r.stdout)
        check("the rules of the window", r.returncode == 0 and "ok  " in r.stdout, (r.stdout + r.stderr)[-600:] if "FAIL" not in r.stdout else "see above")
        beh = os.path.join(tmp, "beh")
        os.makedirs(beh)
        for name, body in (("BenchBehaviorTest.csproj", BEHAVIOR_CSPROJ), ("Stubs.cs", BEHAVIOR_STUBS), ("TestMain.cs", BEHAVIOR_MAIN)):
            open(os.path.join(beh, name), "w", encoding="utf-8").write(body)
        for name in ("BenchRules.cs", "BenchBoard.cs", "BenchHost.cs"):
            shutil.copy(os.path.join(BENCH, name), os.path.join(beh, name))
        r2 = subprocess.run([dotnet, "run", "--project", beh], capture_output=True, text=True, env=env)
        sys.stdout.write(r2.stdout)
        check("BenchBoard.Press and BenchHost.Strip behavior", r2.returncode == 0 and "ok  " in r2.stdout, (r2.stdout + r2.stderr)[-600:] if "FAIL" not in r2.stdout else "see above")
    return True


def prove_patterns():
    """The two source checks see a planted fault, and pass what the code may hold."""
    for line in ('Widgets.ButtonText(r, "Suspend")', 'Widgets.Label(r, "Add Bill")', 'BenchLook.Words(r, "Add a bill", c)'):
        check("an English word in the code is seen: " + line, re.findall(LOOSE, line))
    for line in ('Widgets.Label(r, "Suspend".Translate())', 'BenchLook.Key(r, "RUT_Bench_Add".Translate(), "signDown")'):
        check("a translation key is no English word: " + line, not re.findall(LOOSE, line))
    for name in ("HandTailoringBench", "ElectricTailoringBench", "FueledSmithy", "ElectricSmithy", "CraftingSpot", "BiofuelRefinery", "Brewery"):
        check("a bench known by its name is seen: " + name, re.findall(BENCH_NAMES, 'def.defName == "%s"' % name))
    check("a word of ours is no bench name", not re.findall(BENCH_NAMES, '"RUT_Bench_Add".Translate()'))


def prove_ui_scale():
    """prove_bench_window.surgery and settings scale get_ui_layout coords by Prefs.UIScale."""
    spec = importlib.util.spec_from_file_location("prove_bench_window", os.path.join(HERE, "prove_bench_window.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    prior_rows = list(mod.ROWS)
    try:
        class FakeG:
            class GameSays(Exception):
                pass
        class FakeBench:
            def __init__(self):
                self.G = FakeG
                self.people = ["p0"]
                self.clicks = []
                self.val = True
            def open(self, *a, **kw): pass
            def labels(self):
                return [
                    ("Operations", {"x": 200.0, "y": 100.0, "width": 80.0, "height": 30.0}),
                    ("Bench window", {"x": 100.0, "y": 200.0, "width": 200.0, "height": 28.0}),
                ]
            def press_at(self, x, y):
                self.clicks.append((x, y))
                self.val = not self.val
            def press(self, *a, **kw): pass
            def close_dialogs(self): pass
            def away(self): pass
            def shot(self, *a, **kw): pass
            def switch(self, on): self.val = on
            def read(self):
                return {"screen": "1280,960,1.25", "spots": {"small.add": [0, 0, 100, 30], "small0.name": [0, 0, 150, 20]}, "game": {}, "errors": "0"}
            def call(self, tool, **kw):
                if tool == "jawa/bill_list":
                    return {"billCount": 1}
                if tool == "jawa/mod_settings_field":
                    return {"value": self.val}
                return {}
        b = FakeBench()
        was_sleep, was_row = mod.time.sleep, mod.row
        mod.time.sleep = lambda _: None
        mod.row = lambda *a, **kw: None
        try:
            mod.surgery(b)
            check("prove_bench_window.surgery scales Operations tab click by UIScale", b.clicks == [(300, 143)], b.clicks)
            b.clicks.clear()
            mod.settings(b)
            check("prove_bench_window.settings scales Mod Settings checkbox click by UIScale", b.clicks == [(175, 267), (175, 267)], b.clicks)
        finally:
            mod.time.sleep, mod.row = was_sleep, was_row
    finally:
        mod.ROWS[:] = prior_rows


def main():
    files = sorted(glob.glob(os.path.join(BENCH, "*.cs")))
    check("the window has its source", len(files) > 1, BENCH)
    text = {os.path.basename(f): code(f) for f in files}
    every = "\n".join(text.values())
    keys = {e.tag for e in ET.parse(os.path.join(HERE, "Languages", "English", "Keyed", "MenuShell.xml")).getroot()}
    used = set(re.findall(r'"(RUT_Bench_\w+)"', every + code(os.path.join(HERE, "Source", "MenuShellMod.cs"))))
    check("it has words", len(used) > 20, len(used))
    check("each word is in the language file", not used - keys, sorted(used - keys))
    check("no word of the language file is without use", not {k for k in keys if k.startswith("RUT_Bench_")} - used, sorted({k for k in keys if k.startswith("RUT_Bench_")} - used))
    loose = re.findall(LOOSE, every)
    check("no English sentence stands in the code", not loose, loose[:5])

    home = ET.parse(os.path.join(HERE, "Textures", "Skin", "skin.xml")).getroot()
    colours, textures = {e.tag for e in home.find("colours")}, {e.tag: e.text for e in home.find("textures")}
    asked = set(re.findall(r'\bC\("(\w+)"', every))
    check("each colour is a colour of the one skin file", asked and not asked - colours, sorted(asked - colours))
    asked = set(re.findall(r'\b(?:Tex|SkinLight\.Texture)\("(\w+)"', every)) | set(re.findall(r'"(sign[A-Z]\w*)"', every))
    check("each picture is a picture of the one skin file", asked and not asked - set(textures), sorted(asked - set(textures)))
    for lamp in ("lamp", "lampLit", "lampBad", "lampOff", "buttonBad"):
        path = os.path.join(HERE, "Textures", *(textures.get(lamp) or "missing").split("/")) + ".png"
        check("the picture %s is there" % lamp, there(path), path)

    mod = code(os.path.join(HERE, "Source", "MenuShellMod.cs"))
    check("the switch ships on", re.search(r"bool benchWindow = true", mod) and re.search(r'Look\(ref benchWindow, "benchWindow", true\)', mod))
    check("the switch is a plain check box", re.search(r"CheckboxLabeled\([^;]*ref benchWindow", mod))
    check("the validation switches it", '"benchWindow"' in open(os.path.join(HERE, "validation.py"), encoding="utf-8").read())

    names = re.findall(BENCH_NAMES, every)
    check("no bench is known by its name", files and not names, names)
    prove_patterns()
    prove_ui_scale()
    ran = rules()
    print("%d promise(s) broken" % len(FAILS) if FAILS else "the bench window keeps its promises that need no game")
    return 1 if FAILS else 0 if ran else 2


if __name__ == "__main__":
    sys.exit(main())
