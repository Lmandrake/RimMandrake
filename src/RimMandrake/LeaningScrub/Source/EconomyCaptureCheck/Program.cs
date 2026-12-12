using System;
using RimMandrake.LeaningScrub;
static class Program
{
 static int n;
 static void Check(bool b,string why){n++;if(!b)throw new Exception(why);}
 static int Main(){try{
  foreach(bool item in new[]{false,true})foreach(bool compressed in new[]{false,true})
   Check(RM_EconomyCaptureKernel.ObserveItem(item,compressed)==(item&&!compressed),"only identity-preserving item scope");
  for(int cap=1;cap<=32;cap++){
   var s=new RM_EconomyCaptureKernel();Check(s.Begin("capture",cap,cap),"begin");
   Check(!s.Begin("replacement",cap,cap),"cannot erase active capture");
   for(int i=0;i<cap;i++){Check(s.Watch("item"+i),"bounded watch");Check(s.Append("{}"),"bounded append");}
   Check(s.Events.Count==cap&&s.Watched.Count==cap,"retained exact evidence");
   Check(!s.Append("{}")&&s.Failure=="event overflow","overflow explicit");
   Check(s.Events.Count==cap,"overflow never silently evicts");s.Stop();Check(!s.Active,"stop");
   Check(s.Begin("next",cap,cap),"new capture after stop");
   for(int i=0;i<cap;i++)s.Watch("item"+i);
   Check(!s.Watch("excess")&&s.Failure=="object overflow","object overflow");
  }
  var invalid=new RM_EconomyCaptureKernel();Check(!invalid.Begin("",1,1),"empty identity");Check(!invalid.Begin("c",0,1),"zero events");
  Check(!invalid.Begin("c",1,0),"zero objects");Check(!invalid.Append("{}"),"inactive no telemetry");
  Check(RM_EconomyCaptureKernel.Quote("a\t\n\"\\\r")=="\"a\\t\\n\\\"\\\\\\r\"","JSON controls");
  Console.WriteLine("PASS economy capture worst=0 violations; limit=0; cases="+n);return 0;
 }catch(Exception e){Console.WriteLine("FAIL economy capture worst=1 violation; limit=0; cases="+n+"; "+e.Message);return 1;}}
}
