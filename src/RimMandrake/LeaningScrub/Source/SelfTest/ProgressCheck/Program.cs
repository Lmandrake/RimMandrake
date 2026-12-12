using System;
using RimMandrake.LeaningScrub;
class Program
{
 static int cases;
 static void Read(bool ok,string why){cases++;if(!ok)throw new Exception(why+" case="+cases);}
 static void Main()
 {
  try
  {
   foreach(bool game in new[]{false,true})foreach(bool map in new[]{false,true})foreach(bool session in new[]{false,true})foreach(bool capture in new[]{false,true})
   foreach(int start in new[]{0,100,2147477647})foreach(int delta in new[]{-1,0,1,5999,6000,6001})
   {
    long tick=(long)start+delta;
    Read(RM_ProgressScopeKernel.Open(game,map,session,capture,start,start+6000,tick)==(game&&map&&session&&capture&&tick>=start&&tick<=start+6000),"identity/expiry scope");
   }
   foreach(double factor in new[]{1d,2d,20d,120d})foreach(float value in new[]{0f,.00000001f,.01f,1f})
   {
    float actual=RM_ProgressScopeKernel.Growth(value,factor);Read(actual==(float)(value*factor),"native growth scaling");
    Read(value!=0||actual==0,"zero native growth was invented");
   }
   foreach(double factor in new[]{1d,2d,20d,120d})foreach(int baseLoss in new[]{0,1,2,17})
    Read(RM_ProgressScopeKernel.Loss(baseLoss,factor)==(int)Math.Round(baseLoss*factor),"native timer loss");
   foreach(int origin in new[]{0,1,2500})foreach(int elapsed in new[]{0,1,5999,6000})foreach(double factor in new[]{1d,2d,20d,120d})
    Read(RM_ProgressScopeKernel.Age(origin,elapsed,factor)==origin+(int)Math.Floor(elapsed*factor),"elapsed age must preserve original debt");
   foreach(double bad in new[]{double.NaN,double.PositiveInfinity,0d,-1d})
   {bool refused=false;try{RM_ProgressScopeKernel.Growth(1,bad);}catch(ArgumentException){refused=true;}Read(refused,"invalid factor accepted");}
   bool overflow=false;try{RM_ProgressScopeKernel.Loss(int.MaxValue,2);}catch(OverflowException){overflow=true;}Read(overflow,"timer overflow clamped");
   overflow=false;try{RM_ProgressScopeKernel.Age(int.MaxValue,1,1);}catch(OverflowException){overflow=true;}Read(overflow,"age overflow clamped");
   Console.WriteLine("native progress worst=0 invalid decisions; limit=0; cases="+cases);
  }
  catch(Exception e){Console.WriteLine("native progress worst=1 invalid decisions; limit=0; cases="+cases+" "+e.Message);Environment.ExitCode=1;}
 }
}
