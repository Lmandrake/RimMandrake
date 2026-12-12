// deliberately NOT in the adjacent csproj; selftest_forms_timing.py builds this generated native fixture.
// Controlled edge objects only. INSERT markers receive exact production bodies.
using System;
using System.Collections.Generic;
using RimMandrake.LeaningScrub;
public struct IntVec3
{
 public Plant Plant;public Plant GetPlant(Map map)=>Plant;
 public float AngleFlat=>0;public static IntVec3 operator -(IntVec3 a,IntVec3 b)=>new IntVec3();
}
public class Map{public MapPawns mapPawns=new MapPawns();}
public class MapPawns{public List<Pawn> AllPawnsSpawned=new List<Pawn>();}
public class Thing{public IntVec3 Position;}
public class Plant:Thing{public float Growth=1;public RM_CompRearing Rear;public T GetComp<T>() where T:class=>Rear as T;}
public class Visibility{public int Count;public void BecomeVisible(){Count++;}}
public class Pawn:Thing{public int Hits;public bool Dead,Flying,Spawned=true;public float BodySize=1;public string LabelShort="native";public Visibility Visibility=new Visibility();public Visibility GetInvisibilityComp()=>Visibility;public void TakeDamage(DamageInfo info){Hits++;}}
public class DamageInfo{public DamageInfo(object def,float amount,float armor,float angle,Thing source){}}
public static class Find{public static Clock TickManager=new Clock();public class Clock{public int TicksGame;}}
public static class RM_LeaningScrubSettings{public static float twitcherLashDamageFactor=1,twitcherLashRecoveryFactor=1,quenchRecoveryDays=.1f,rearingHours=.05f;public static bool rearingEnabled=true;}
public static class RM_WindCalendar{public static bool On(bool enabled)=>enabled;public static bool IsStall(Map map)=>false;public static bool IsGale(Map map)=>false;}
public static class DamageDefOf{public static object Extinguish=new object();}
public static class ThingDefOf{public static object Filth_FireFoam=new object();}
public static class MessageTypeDefOf{public static object NeutralEvent=new object();}
public class TargetInfo{public TargetInfo(IntVec3 position,Map map){}}
public class LookTargets:TargetInfo{public LookTargets(Plant plant):base(plant.Position,null){}}
public static class Messages{public static int Count;public static void Message(string text,TargetInfo target,object kind,bool historical){Count++;}}
public static class GenExplosion
{
 public static int Count;public static void DoExplosion(IntVec3 pos,Map map,float radius,object damage,Thing parent,object postExplosionSpawnThingDef,float postExplosionSpawnChance,int postExplosionSpawnThingCount,bool applyDamageToExplosionCellsNeighbors){Count++;}
}
public class LashProps{public float minGrowth=.5f,damageAmount=8,armorPenetration=.1f;public object damageDef=new object();public int recoveryTicks=2500;}
public class NativeLash
{
 public int readyTick=-1;public float Growth=1;public LashProps Props=new LashProps();public Thing parent=new Thing();
 // INSERT_TryStrike
}
public class NativeRear
{
 public int rearedUntilTick=-1;
 // INSERT_Rear
}
public class RearProps{public float minGrowth=.5f,minBodySize=.8f,stallFactor=2;}
public class RM_CompRearing:NativeRear{public RearProps Props=new RearProps();public bool Reared=>RM_FormsKernel.Reared(Find.TickManager.TicksGame,rearedUntilTick);}
public class NativeRearingLoop
{
 public Map map=new Map();
 // INSERT_RearingClock
 private static bool ShouldAlert(Pawn p)=>true;
 // INSERT_SweepRearing
}
public class QuenchProps{public float burstRadius=4.9f;}
public class NativeQuench
{
 public int readyTick=-1;public Thing parent=new Thing();public QuenchProps Props=new QuenchProps();
 // INSERT_Burst
}
