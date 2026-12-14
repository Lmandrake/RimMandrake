// deliberately NOT in the adjacent csproj; selftest_forms_timing.py builds this generated native fixture.
using System;
using System.Collections.Generic;
using System.Reflection;
using RimMandrake.LeaningScrub;
class Program
{
 static int cases,bad;static string first;
 static void Check(bool value,string why){cases++;if(!value){bad++;if(first==null)first=why;}}
 static bool Finite(float value)=>!float.IsNaN(value)&&!float.IsInfinity(value);
 static bool Schedule(int now,double duration)=>!double.IsNaN(duration)&&!double.IsInfinity(duration)&&duration>=0&&duration<=int.MaxValue&&(long)now+(long)duration<=int.MaxValue;
 static void Result(Func<int> action,bool valid,int expected,string why)
 {
  try{int actual=action();Check(valid&&actual==expected,why+" actual="+actual+" expected="+expected+" valid="+valid);}
  catch(ArgumentException){Check(!valid,why+" refused valid input");}
  catch(OverflowException){Check(!valid,why+" overflowed valid input");}
 }
 static int Main()
 {
  var clocks=new List<int>{int.MinValue,-1,0,1,100000};for(int i=0;i<=8192;i++)clocks.Add(int.MaxValue-i);
  float[] scales={float.NaN,float.NegativeInfinity,float.PositiveInfinity,-float.MaxValue,-2,-0f,0,.01f,.05f,MathF.BitDecrement(.0502f),.0502f,MathF.BitIncrement(.0502f),.1f,.5f,1,2,3,8,float.MaxValue};
  foreach(int now in clocks)
  {
   foreach(int interval in new[]{int.MinValue,-1,0,1,60,123,125,251,253,2500,6000,int.MaxValue})
   {
    int duration=Math.Max(1,interval);bool valid=Schedule(now,duration);
    Result(()=>RM_FormsKernel.NextScratch(now,interval),valid,valid?(int)((long)now+duration):0,"scratch now="+now+" interval="+interval);
    foreach(float factor in scales)
    {
     float product=interval*factor;double delay=Math.Max(60,Math.Round(product));valid=Finite(factor)&&Finite(product)&&Schedule(now,delay);
     Result(()=>RM_FormsKernel.LashReady(now,interval,factor),valid,valid?(int)((long)now+(long)delay):0,"lash now="+now+" factor="+factor);
    }
    foreach(int prior in new[]{-1,now,int.MaxValue})
    {
     valid=interval>=0&&Schedule(now,interval);int expected=valid?Math.Max(prior,(int)((long)now+interval)):0;
     Result(()=>RM_FormsKernel.Rear(prior,now,interval),valid,expected,"rear now="+now+" duration="+interval);
    }
   }
   foreach(float days in scales)
   {
    float product=Math.Max(.1f,days)*60000;double duration=Math.Round(product);bool valid=Finite(days)&&Finite(product)&&Schedule(now,duration);
    Result(()=>RM_FormsKernel.QuenchReady(now,days),valid,valid?(int)((long)now+(long)duration):0,"quench now="+now+" days="+days);
   }
   foreach(int next in new[]{int.MinValue,-1,0,now,int.MaxValue})Check(RM_FormsKernel.ClockStale(false,now,next)==((long)now-next>2500),"stale subtraction now="+now+" next="+next);
  }
  foreach(float hours in scales)foreach(float factor in scales)foreach(bool stall in new[]{false,true})
  {
   float product=Math.Max(.05f,hours)*2500;double baseTicks=Math.Round(product);
   bool valid=Finite(hours)&&Finite(product)&&baseTicks>=0&&baseTicks<=int.MaxValue;
   double duration=valid?(stall?Math.Round((int)baseTicks*factor):baseTicks):double.NaN;
   valid=valid&&(!stall||Finite(factor))&&!double.IsNaN(duration)&&!double.IsInfinity(duration)&&duration>=0&&duration<=int.MaxValue;
   Result(()=>RM_FormsKernel.RearTicks(hours,stall,factor),valid,valid?(int)duration:0,"rear duration hours="+hours+" factor="+factor+" stall="+stall);
  }
  // Exact shipped caller bodies run only against controlled edges, not Verse.
  foreach(int now in new[]{0,int.MaxValue-6000,int.MaxValue-59,int.MaxValue})
  {
   Find.TickManager.TicksGame=now;var victim=new Pawn();var lash=new NativeLash();
   bool valid=(long)now+2500<=int.MaxValue;
   try{bool hit=lash.TryStrike(victim);Check(hit==valid&&victim.Hits==(valid?1:0)&&lash.readyTick==(valid?now+2500:-1),"native lash effect ordering now="+now);}
   catch(Exception error){Check(false,"native lash escaped refusal: "+error.GetType().Name);}
   var rear=new NativeRear();valid=(long)now+6000<=int.MaxValue;
   try{object result=typeof(NativeRear).GetMethod("Rear").Invoke(rear,new object[]{6000});Check(result is bool b&&b==valid&&rear.rearedUntilTick==(valid?now+6000:-1),"native rear state ordering now="+now);}
   catch(Exception error){Check(false,"native rear escaped refusal: "+error.GetType().Name);}
   var quench=new NativeQuench();GenExplosion.Count=Messages.Count=0;
   try{object result=typeof(NativeQuench).GetMethod("Burst").Invoke(quench,new object[]{new Map()});Check(result is bool b&&b==valid&&quench.readyTick==(valid?now+6000:-1)&&GenExplosion.Count==(valid?1:0)&&Messages.Count==(valid?1:0),"native quench effect ordering now="+now);}
   catch(Exception error){Check(false,"native quench escaped refusal: "+error.GetType().Name);}
  }
  foreach(bool alreadyReared in new[]{false,true})
  {
   int now=int.MaxValue-10;Find.TickManager.TicksGame=now;var rear=new RM_CompRearing{rearedUntilTick=alreadyReared?int.MaxValue:-1};
   var plant=new Plant{Rear=rear};var pawn=new Pawn{Position=new IntVec3{Plant=plant}};var loop=new NativeRearingLoop();loop.map.mapPawns.AllPawnsSpawned.Add(pawn);Messages.Count=0;
   loop.SweepRearing(now);
   Check(rear.rearedUntilTick==(alreadyReared?int.MaxValue:-1)&&Messages.Count==0&&pawn.Visibility.Count==(alreadyReared?1:0),"failed extension changed/reported a stand or hid existing valid rearing");
  }
  {
   int now=int.MaxValue-125;Find.TickManager.TicksGame=now;var rear=new RM_CompRearing();var plant=new Plant{Rear=rear};var pawn=new Pawn{Position=new IntVec3{Plant=plant}};
   var loop=new NativeRearingLoop();loop.map.mapPawns.AllPawnsSpawned.Add(pawn);Messages.Count=0;loop.SweepRearing(now);
   Check(rear.rearedUntilTick==int.MaxValue&&Messages.Count==1&&pawn.Visibility.Count==1,"representable last-tick rear lost original alert/reveal");
  }
  // The hoard's first-seen book keeps an item key only while it lies spawned against the stand on its map. A save-compressible
  // item is saved with no load id, so its key would load null ("Null key while loading dictionary ... rmHoardFirstSeen",
  // Steve1 rehearsal 49, 2026-12-13): the save writes it by def and cell instead, and the live book keeps every clock, so an
  // autosave resets nothing and a reload gives the chunk its saved clock back.
  foreach(bool spawned in new[]{false,true})foreach(bool sameMap in new[]{false,true})foreach(int dist in new[]{0,1,2,3,8})
   Check(RM_FormsKernel.HoardKeyKept(spawned,sameMap,dist)==(spawned&&sameMap&&dist<=2),"hoard key spawned="+spawned+" sameMap="+sameMap+" distSq="+dist);
  foreach(bool compressible in new[]{false,true})Check(RM_FormsKernel.HoardSavesByReference(compressible)==!compressible,"hoard save form compressible="+compressible);
  {
   string chunk=RM_FormsKernel.HoardLocator("ChunkGranite",5,7);
   Check(chunk!=RM_FormsKernel.HoardLocator("ChunkGranite",7,5)&&chunk!=RM_FormsKernel.HoardLocator("ChunkSlate",5,7),"hoard locator names def and cell");
   var pending=new System.Collections.Generic.Dictionary<string,int>{{chunk,100}};int tick;
   Check(RM_FormsKernel.HoardRestoreClock(pending,chunk,out tick)&&tick==100&&pending.Count==0,"hoard chunk clock restored once");
   Check(!RM_FormsKernel.HoardRestoreClock(pending,chunk,out tick)&&!RM_FormsKernel.HoardRestoreClock(null,chunk,out tick),"hoard restored clock is not given twice");
   var book=new System.Collections.Generic.Dictionary<int,int>{{9,100}};int grow=500;
   int took=RM_FormsKernel.HoardSweep(book,1,new[]{9},new[]{false},100+grow,grow,0,5,false,true,id=>1);
   Check(took==1,"hoard takes a reloaded chunk at its saved first-seen tick plus the grow-in, not grow-in after the load");
  }
  Console.WriteLine("Forms native timing worst="+bad+"; limit=0; cases="+cases+"; first="+first);return bad==0?0:1;
 }
}
