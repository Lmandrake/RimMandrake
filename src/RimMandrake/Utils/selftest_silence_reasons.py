#!/usr/bin/env python3
"""MAP_SILENCE_SINGLE_OWNER_1 offline check: compiles CreatureBehaviors/Source/RM_SilenceReasons.cs (pure C#, no Verse) with the
Windows dotnet.exe and runs 12 assertions on the reason bookkeeping (hush starts on the first reason, restore only when the last
reason leaves, open-ended reasons never expire). Then plants a defect (Remove always says "restore") and requires the run to fail.
Also checks the wiring: FeverWood no longer ends sustainers itself and both sides go through the one service.

    python3 src/RimMandrake/Utils/selftest_silence_reasons.py
"""
import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[3] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
from winbuild import run_interop_captured  # noqa: E402  (WSL lost-launch retry)
import os, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CB = os.path.join(ROOT, "src", "RimMandrake", "CreatureBehaviors", "Source")
FW = os.path.join(ROOT, "src", "RimMandrake", "FeverWood", "Source", "RM_MapComponent_TentacleWatch.cs")
STAGE = rm_str("scratch", "silencetest")
DOTNET = "/mnt/c/Users/Mandrake/.dotnet/dotnet.exe"
PROG = r'''using System; using System.Collections.Generic; using RimMandrake.CreatureBehaviors;
class P { static int bad; static void Eq(string n, object a, object b){ if(!Equals(a,b)){bad++;Console.WriteLine("FAIL "+n+": "+a+" != "+b);} else Console.WriteLine("ok   "+n);}
static int Main(){
 var r=new Dictionary<string,int>();
 Eq("first add starts hush", RM_SilenceReasons.Add(r,"hunt",100), true);
 Eq("second add does not", RM_SilenceReasons.Add(r,"sentinel",RM_SilenceReasons.Indefinite), false);
 Eq("same key shorter keeps later", RM_SilenceReasons.Add(r,"hunt",50), false); Eq("hunt end kept", r["hunt"], 100);
 Eq("expire at 100 leaves sentinel (not empty)", RM_SilenceReasons.Expire(r,100), false); Eq("count after expire", r.Count, 1);
 Eq("sentinel never expires", RM_SilenceReasons.Expire(r,int.MaxValue-1), false);
 Eq("remove unknown does not restore", RM_SilenceReasons.Remove(r,"nope"), false);
 Eq("remove last restores", RM_SilenceReasons.Remove(r,"sentinel"), true);
 RM_SilenceReasons.Add(r,"a",10); RM_SilenceReasons.Add(r,"b",20);
 Eq("remove one of two does not restore", RM_SilenceReasons.Remove(r,"a"), false);
 Eq("expire last restores", RM_SilenceReasons.Expire(r,20), true);
 Eq("expire empty is false", RM_SilenceReasons.Expire(r,999), false);
 Console.WriteLine(bad==0?"ALL OK":"FAILED "+bad); return bad; } }
'''
# The REAL RM_MapComponent_SilenceCue.cs, saved and loaded against a Scribe that behaves like the game's: a value is read in
# the LoadingVars pass only, and a local of ExposeData does not live on to PostLoadInit.
CUE_STUBS = r'''using System; using System.Collections.Generic;
namespace Verse {
 public enum LoadSaveMode { Inactive, Saving, LoadingVars, ResolvingCrossRefs, PostLoadInit }
 public enum LookMode { Value }
 public static class Scribe { public static LoadSaveMode mode; public static Dictionary<string,object> file=new Dictionary<string,object>(); }
 public static class Scribe_Values { public static void Look<T>(ref T v, string k, T d=default(T)) {
   if(Scribe.mode==LoadSaveMode.Saving) Scribe.file[k]=v; else if(Scribe.mode==LoadSaveMode.LoadingVars) v=Scribe.file.ContainsKey(k)?(T)Scribe.file[k]:d; } }
 public static class Scribe_Collections { public static void Look<T>(ref List<T> v, string k, LookMode m) {
   if(Scribe.mode==LoadSaveMode.Saving) Scribe.file[k]=v==null?null:new List<T>(v); else if(Scribe.mode==LoadSaveMode.LoadingVars) v=Scribe.file.ContainsKey(k)&&Scribe.file[k]!=null?new List<T>((List<T>)Scribe.file[k]):null; } }
 public class Map { public BiomeDef Biome; public MapPawns mapPawns; }
 public class BiomeDef { public List<SoundDef> soundsAmbient; }
 public class MapPawns { public List<Pawn> AllPawnsSpawned=new List<Pawn>(), FreeColonistsSpawned=new List<Pawn>(); }
 public class Def { public T GetModExtension<T>() where T:class { return null; } }
 public class Job { public object def; }
 public class Pawn { public Def def; public Job CurJob; public IntVec3 Position; }
 public struct IntVec3 { public static IntVec3 operator-(IntVec3 a, IntVec3 b){return a;} public int LengthHorizontalSquared{get{return 0;}} }
 public class MapComponent { public Map map; public MapComponent(Map m){map=m;} public virtual void MapComponentTick(){} public virtual void ExposeData(){} }
 public class SoundDef {}
 public static class Find { public static TickManager TickManager=new TickManager(); public static Map CurrentMap; public static SoundRoot SoundRoot=new SoundRoot(); }
 public class TickManager { public int TicksGame; }
 public class SoundRoot { public Verse.Sound.SustainerManager sustainerManager=new Verse.Sound.SustainerManager(); }
 public static class Ext { public static bool NullOrEmpty<T>(this List<T> l){return l==null||l.Count==0;} public static string Translate(this string s){return s;} }
 public static class Messages { public static void Message(string s, object t, bool historical){} }
}
namespace Verse.Sound { public class SustainerManager { public List<Sustainer> AllSustainers=new List<Sustainer>(); }
 public class SoundInfo { public bool IsOnCamera; } public class Sustainer { public SoundInfo info; public Verse.SoundDef def; public bool Ended; public void End(){} } }
namespace RimWorld { public static class JobDefOf { public static object PredatorHunt=new object(); } public static class MessageTypeDefOf { public static object ThreatBig; }
 public static class AmbientSoundManager { public static void Notify_SwitchedMap(){} } }
namespace RimMandrake.CreatureBehaviors { public class RM_SilenceAuraExtension { public float triggerRadius; public int hushDurationTicks; }
 public static class RM_CreatureBehaviorsSettings { public static bool silenceCueEnabled=true; } }
'''
CUE_PROG = r'''using System; using System.Collections.Generic; using Verse; using RimMandrake.CreatureBehaviors;
class P { static int bad; static void Ok(string n, bool ok){ if(!ok)bad++; Console.WriteLine((ok?"ok   ":"FAIL ")+n);}
 static RM_MapComponent_SilenceCue Load(){ var c=new RM_MapComponent_SilenceCue(new Map());
  foreach(var m in new[]{LoadSaveMode.LoadingVars,LoadSaveMode.ResolvingCrossRefs,LoadSaveMode.PostLoadInit}){Scribe.mode=m;c.ExposeData();} Scribe.mode=LoadSaveMode.Inactive; return c; }
 static void Save(RM_MapComponent_SilenceCue c){ Scribe.file.Clear(); Scribe.mode=LoadSaveMode.Saving; c.ExposeData(); Scribe.mode=LoadSaveMode.Inactive; }
 static int Main(){
  var a=new RM_MapComponent_SilenceCue(new Map()); a.AddReason(RM_MapComponent_SilenceCue.ReasonExternal, 5000); a.AddReason("sentinel", RM_SilenceReasons.Indefinite);
  Save(a); var b=Load();
  Ok("a timed reason is still held after a save and load", b.IsHushed);
  b.RemoveReason(RM_MapComponent_SilenceCue.ReasonExternal);
  Ok("only the timed reason was saved", !b.IsHushed);
  Scribe.file.Clear(); Scribe.file["hushed"]=true; Scribe.file["hushEndTick"]=900; var old=Load();
  Ok("a save from before the reason set stays hushed", old.IsHushed);
  Save(new RM_MapComponent_SilenceCue(new Map())); Ok("a quiet save loads as not hushed", !Load().IsHushed);
  Console.WriteLine(bad==0?"ALL OK":"FAILED "+bad); return bad; } }
'''
CSPROJ = '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>'


def run(kernel_text):
    os.makedirs(STAGE, exist_ok=True)
    open(os.path.join(STAGE, "RM_SilenceReasons.cs"), "w", encoding="utf-8").write(kernel_text)
    open(os.path.join(STAGE, "P.cs"), "w", encoding="utf-8").write(PROG)
    open(os.path.join(STAGE, "T.csproj"), "w", encoding="utf-8").write(CSPROJ)
    r = run_interop_captured([DOTNET, "run"], cwd=STAGE, capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


def run_cue():
    stage = STAGE + "_cue"
    os.makedirs(stage, exist_ok=True)
    for name in ("RM_SilenceReasons.cs", "RM_MapComponent_SilenceCue.cs"):
        shutil.copy(os.path.join(CB, name), os.path.join(stage, name))
    open(os.path.join(stage, "Stubs.cs"), "w", encoding="utf-8").write(CUE_STUBS)
    open(os.path.join(stage, "P.cs"), "w", encoding="utf-8").write(CUE_PROG)
    open(os.path.join(stage, "T.csproj"), "w", encoding="utf-8").write(CSPROJ)
    r = run_interop_captured([DOTNET, "run"], cwd=stage, capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


def main():
    if not os.path.exists(DOTNET):
        print("UNMEASURED: no Windows dotnet.exe on this machine")
        return 0
    kernel = open(os.path.join(CB, "RM_SilenceReasons.cs"), encoding="utf-8").read()
    bad = 0
    rc, out = run(kernel)
    ok = rc == 0 and "ALL OK" in out
    print(("ok   " if ok else "FAIL ") + "real kernel: 12/12 assertions" + ("" if ok else " | " + out[-300:]))
    bad += not ok
    planted = kernel.replace("return reasons.Remove(key) && reasons.Count == 0;", "return reasons.Remove(key);")
    assert planted != kernel
    rc, out = run(planted)
    hit = rc != 0 and "FAIL" in out
    print(("ok   " if hit else "FAIL ") + "planted defect (Remove restores while another reason is held) is caught")
    bad += not hit
    rc, out = run_cue()
    ok = rc == 0 and "ALL OK" in out
    print(("ok   " if ok else "FAIL ") + "real SilenceCue: the hush survives a save and load" + ("" if ok else " | " + out[-600:]))
    bad += not ok
    fw = open(FW, encoding="utf-8").read()
    cue = open(os.path.join(CB, "RM_MapComponent_SilenceCue.cs"), encoding="utf-8").read()
    checks = [
        ("FeverWood does not end sustainers itself", "sustainerManager" not in fw and "Notify_SwitchedMap" not in fw),
        ("FeverWood registers a reason", "AddReason(SilenceReasonSentinel" in fw and "RemoveReason(SilenceReasonSentinel" in fw),
        ("SilenceCue restores only via the reason set", cue.count("Notify_SwitchedMap") == 1 and "private void Restore()" in cue),
        ("kernel is in the csproj", "RM_SilenceReasons.cs" in open(os.path.join(CB, "RM_CreatureBehaviors.csproj"), encoding="utf-8").read()),
    ]
    for label, good in checks:
        print(("ok   " if good else "FAIL ") + label)
        bad += not good
    print(f"silence reasons selftest: {7 - bad}/7 ok")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
