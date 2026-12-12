// deliberately NOT in the adjacent csproj; selftest_terminal_damage_native.py builds this generated native fixture.
// Controlled native edge facts only; callback bodies are inserted from shipped Source.
// No engine, Unity, Find getter, loaded def or copied damage decision runs here.
using System;
using System.Collections.Generic;
namespace RimMandrake.LeaningScrub
{
 public class Thing {public string ThingID="original-target";public bool Destroyed;}
 public class Pawn:Thing {public Def CurJobDef;public Job CurJob;}
 public class Job {public int loadID;}
 public class Def {public string defName;}
 public class DamageInfo {public Thing Instigator;public float Amount;public Def Def;}
 public class DamageWorker {public class DamageResult {public float totalDamageDealt;}}
 public class CaptureCore {public bool Active=true;public string Id="before";}
 public class RM_MapComponent_StallFormsObservation
 {
  public CaptureCore Core=new CaptureCore();public bool Watched;
  public List<object[]> Events=new List<object[]>();
  public bool Watches(Thing t)=>Watched&&!t.Destroyed;
  public void Event(string kind,params object[] facts){Events.Add(facts);}
 }
 public static class RM_StallFormsObservation
 {
  public static RM_MapComponent_StallFormsObservation Active;
  static int scratchDepth,sleeperDepth;
  // INSERT_DamageBefore
  // INSERT_DamageAfter
 }
}
