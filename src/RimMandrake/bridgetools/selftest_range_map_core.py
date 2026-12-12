#!/usr/bin/env python3
"""Compile the shipped generic map/pawn selector without a Unity player."""
import os
import re
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
CORE=HERE/'JawaBench.BridgeTools/JawaBenchRangeMapCore.cs'


def calm_reload_probe():
    """Run the native arm and reload methods with a stand-in for the loaded game."""
    calm=(CORE.parent/'JawaBenchCalmProfile.cs').read_text()
    methods=calm[calm.index('        internal static string Arm('):calm.index('        private static void PrepareKeeps(')]
    fields='\n'.join(re.findall(r'^        private static .*_(?:scopeMaps|scopeMapIds|weatherExceptMapId|explicitScope).*;$',
                                 calm,flags=re.MULTILINE))
    return r'''
class Map {public int uniqueID; public Map(int id) {uniqueID=id;}}
enum ProgramState {Playing}
class Current {public static object Game=new object(); public static ProgramState ProgramState;}
class Find {public static List<Map> Maps; public static Map CurrentMap;}
class JawaBenchCalm {public static string EnsurePatched()=>null;}
class JawaBenchCalmCore {
 public static IEnumerable<string> ParseNames(string ids,object unused,out string unknown) {
  unknown=null;return ids==null ? Array.Empty<string>() : ids.Split(',');
 }
}
class JawaBenchCompanionSafety {
 public static object LoadedSave(out string unused) {unused=null;return new object();}
 public static string Effective(out string why,out string detail) {why=detail="";return "";}
}
class P {public class Profile {public double Minutes=30;}}
class ProfileSession {
 public P.Profile P=new P.Profile(); public Lease L=new Lease(); public List<string> LastLeave;
 public class Lease {public double SecondsLeft(double now)=>60;}
 public void SuspendForLoad() {}
 public string Arm(P.Profile p,object game,bool campaign,double now,Func<object,object,object> apply)=>null;
 public string Rearm(object game,bool campaign,double now,Func<object,object,object> apply,List<string> lines)=>null;
}
class CalmReloadProbe {
 static ProfileSession S=new ProfileSession();
 static int MapId; static string LastFault,RearmPolicy;
 static double Now=>0; static bool Campaign()=>false;
 static void PrepareKeeps(P.Profile profile) {}
 static object Apply(object c,object r,Map map,P.Profile p,double minutes)=>null;
 static void Watch(Map map) {MapId=map.uniqueID;}
''' + fields + methods + r'''
 public static void CheckReload(bool explicitScope,bool keepOldMap) {
  var old=new Map(11);
  Current.ProgramState=ProgramState.Playing;
  Find.CurrentMap=old;
  Find.Maps=new List<Map>{old};
  if(Arm(new P.Profile(),old,explicitScope ? "11" : null)!=null)throw new Exception("initial scope refused");
  var current=new Map(22);
  Find.CurrentMap=current;
  Find.Maps=new List<Map>{current};
  if(keepOldMap)Find.Maps.Add(new Map(11));
  LastFault=null;
  Rearm();
  if(explicitScope && !keepOldMap) {
   if(LastFault==null)throw new Exception("missing explicit scope accepted");
   return;
  }
  var expected=explicitScope ? Find.Maps[1] : current;
  if(LastFault!=null || _scopeMaps.Single()!=expected || _scopeMapIds.Single()!=expected.uniqueID || MapId!=current.uniqueID)
   throw new Exception("reload did not select the expected map scope: "+LastFault);
 }
}
'''


def main():
    if not CORE.is_file():
        print('FAIL missing shipped map/needs selector; worst=1 limit=0 cases=1');return 1
    program=r'''using System;
using System.Collections.Generic;
using System.Linq;
using System.Globalization;
using JawaBench.BridgeTools;
class Pawn {public string Id;public string Number;public int Map;}
class Program {
 static int cases;
 static void Check(bool ok) {cases++;if(!ok)throw new Exception("selection mismatch case"+cases);}
 static List<Pawn> Select(List<Pawn> values,params string[] ids)=>JawaBenchRangeMapCore.Resolve(values,ids,p=>p.Id,p=>p.Number);
 static void Refuse(List<Pawn> values,params string[] ids) {bool refused=false;try{Select(values,ids);}catch(InvalidOperationException){refused=true;}Check(refused);}
 static void Main() {
  for(int left=0;left<8;left++)for(int right=0;right<8;right++) {
   var values=new List<Pawn>();int id=0;
   for(int map=0;map<2;map++)for(int j=0;j<(map==0?left:right);j++) {id++;values.Add(new Pawn{Id="Human"+id,Number=id.ToString(),Map=map});}
   foreach(var p in values) {Check(Select(values,p.Id).Single()==p);Check(Select(values,p.Number).Single()==p);}
   Check(Select(values,values.Select(p=>p.Id).ToArray()).Count==values.Count);
   Check(Select(values).Count==0);Refuse(values,"absent");
  }
  var a=new Pawn{Id="Human1",Number="1",Map=0};var b=new Pawn{Id="Human2",Number="2",Map=1};
  var both=new List<Pawn>{a,b};Check(Select(both,"Human1","2").SequenceEqual(new[]{a,b}));
  Check(Select(both,"Human1","1").SequenceEqual(new[]{a}));
  Refuse(new List<Pawn>{a,new Pawn{Id="Human1",Number="3",Map=2}},"Human1");
  Refuse(both,"Human1","missing");
  Refuse(new List<Pawn>{a,new Pawn{Id="Human3",Number="1",Map=2}},"1");
  Refuse(new List<Pawn>{new Pawn{Id="11",Number="11"},new Pawn{Id="11",Number="11"}},"11");
  foreach(bool explicitScope in new[]{false,true})foreach(bool keepOldMap in new[]{false,true}) {
   CalmReloadProbe.CheckReload(explicitScope,keepOldMap);cases++;
  }
  for(int map=0;map<32;map++)for(int excluded=-1;excluded<32;excluded++)
   Check(JawaBenchRangeMapCore.Held(map,excluded)==(map!=excluded));
  Console.WriteLine("native map/needs selection worst=0 lost/ambiguous selections limit=0 cases="+cases);
 }
}'''
    with tempfile.TemporaryDirectory(prefix='range-map-selector-') as td:
        root=Path(td);(root/'Program.cs').write_text(program + calm_reload_probe())
        from xml.sax.saxutils import escape
        (root/'Probe.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net10.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup><ItemGroup><Compile Include="'+escape(str(CORE))+'" /></ItemGroup></Project>')
        env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1')
        result=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(root/'Probe.csproj'),'-c','Release'],
                              env=env,text=True,capture_output=True,timeout=120)
        print(result.stdout,end='');print(result.stderr,end='')
        return result.returncode


if __name__=='__main__':raise SystemExit(main())
