using System;
using RimMandrake.LeaningScrub;
class Program
{
 static int cases;
 static void Read(bool ok,string why){cases++;if(!ok)throw new Exception(why+" case="+cases);}
 static void Main(string[] args)
 {
  try
  {
   // Native default settleRadius3 +1 in HeadingTo/resident count =>16.
   // Native default drawRadius40 =>1600. Exact and adjacent squared cells.
   float[] distances={0,1,15,16,17,1599,1600,1601};
   foreach(bool spawned in new[]{false,true})foreach(bool dead in new[]{false,true})foreach(bool downed in new[]{false,true})
   foreach(bool wild in new[]{false,true})foreach(bool same in new[]{false,true})
    Read(RM_CrownMobKernel.IsMobber(spawned,dead,downed,wild,same)==(spawned&&!dead&&!downed&&wild&&same),"native membership boundary");
   foreach(float position in distances)foreach(float target in distances)foreach(bool go in new[]{false,true})foreach(bool valid in new[]{false,true})
   {
    bool resident=position<=16;bool transit=go&&valid&&target<=16;
    Read(RM_CrownMobKernel.Holds(position,go,valid,target,16)==(resident||transit),"resident/transit union");
   }
   foreach(int cap in new[]{0,1,29,30,31})foreach(int held in new[]{0,1,29,30,31,60})
   foreach(bool mobber in new[]{false,true})foreach(bool idle in new[]{false,true})foreach(bool heading in new[]{false,true})foreach(float distance in distances)
   {
    bool expected=held<cap&&mobber&&distance>16&&distance<=1600&&idle&&!heading;
    Read(RM_CrownMobKernel.CanSend(held,cap,mobber,distance,16,1600,idle,heading)==expected,"finite cap/range/priority regime");
   }
   foreach(bool mental in new[]{false,true})foreach(bool forced in new[]{false,true})foreach(bool idle in new[]{false,true})
    Read(RM_CrownMobKernel.IsIdle(mental,forced,idle)==(!mental&&!forced&&idle),"actual protected job/mental gate");
   if(args.Length>0)Read(CrownCaller.Check(args[0]),"actual compiled native caller is not linked to the tested decisions");
   // Retained challenge: later waves see all current residents plus actors
   // already sent, including ones beyond settle distance. No duplicate wave.
   int heldNow=2;
   for(int actor=0;actor<31;actor++)
   {
    bool send=RM_CrownMobKernel.CanSend(heldNow,30,true,100,16,1600,true,false);
    if(send)heldNow++;
    Read(heldNow<=30,"native cap exceeded in same wave");
   }
   Read(heldNow==30,"wave did not fill available native capacity");
   Read(RM_CrownMobKernel.Holds(100,true,true,16,16),"far inbound actor was omitted on next wave");
   Read(!RM_CrownMobKernel.CanSend(0,30,true,100,16,1600,false,false),"feeding/working actor interrupted");
   Console.WriteLine("Crown kernel worst=0 decisions; limit=0; cases="+cases);
  }
  catch(Exception e){Console.WriteLine("Crown kernel worst=1 decisions; limit=0; cases="+cases+" "+e.Message);Environment.ExitCode=1;}
 }
}
