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


def dotnet():
    """The dotnet to build with: RM_DOTNET, ~/.dotnet (net10, the Linux seats), then PATH or Homebrew (the Mac, net8)."""
    import shutil
    for c in (os.environ.get('RM_DOTNET'), str(Path.home()/'.dotnet/dotnet'), shutil.which('dotnet'), '/opt/homebrew/bin/dotnet'):
        if c and os.path.isfile(c):
            return c
    return None


def main():
    global DOTNET,TFM
    DOTNET=dotnet()
    if DOTNET is None:
        print('FAIL UNMEASURED no dotnet on this machine; worst=1 limit=0 cases=0');return 1
    sdks=subprocess.run([DOTNET,'--list-sdks'],text=True,capture_output=True).stdout
    TFM='net10.0' if re.search(r'^1\d\.',sdks,re.MULTILINE) else 'net8.0'
    if not CORE.is_file():
        print('FAIL missing shipped map/needs selector; worst=1 limit=0 cases=1');return 1
    program=r'''using System;
using System.Collections.Generic;
using System.Linq;
using System.Globalization;
using JawaBench.BridgeTools;
class Pawn {public string Id;public string Number;public int Map;public string[] Names=new string[0];}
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
  // holdNeeds names: ThingID, bare number or a name (short, label, full), case aside; an ID wins over a name
  var hana=new Pawn{Id="Human885",Number="885",Names=new[]{"Hana","Hana","Hana 'Hana' Ito"}};
  var kai1=new Pawn{Id="Human12",Number="12",Names=new[]{"Kai","Kai","Kai Mori"}};
  var kai2=new Pawn{Id="Human40",Number="40",Names=new[]{"Kai","Kai","Kai Sato"}};
  var odd=new Pawn{Id="Human7",Number="7",Names=new[]{"885",null,""}};
  var town=new List<Pawn>{hana,kai1,kai2,odd};
  List<Pawn> ByName(params string[] ids)=>JawaBenchRangeMapCore.ResolvePawns(town,ids,p=>p.Id,p=>p.Number,p=>p.Names);
  string NameRefusal(params string[] ids){try{ByName(ids);}catch(InvalidOperationException e){cases++;return e.Message;}cases++;return null;}
  Check(ByName("Human885").Single()==hana);Check(ByName("885").Single()==hana);Check(ByName("hana").Single()==hana);
  Check(ByName("HANA").Single()==hana);Check(ByName("Hana 'Hana' Ito").Single()==hana);Check(ByName(" human885 ").Single()==hana);
  Check(ByName("Kai Mori").Single()==kai1);Check(ByName("Kai Sato","hana").SequenceEqual(new[]{kai2,hana}));
  Check(ByName("Hana","885","Human885").Count==1);
  var amb=NameRefusal("kai");
  Check(amb!=null && amb.Contains("Human12") && amb.Contains("Human40") && amb.Contains("matched 2") && !amb.Contains("Ito") && amb.Contains("Kai Sato (Human40)"));
  var none=NameRefusal("x");
  Check(none!=null && none.Contains("ThingID (Human885)") && none.Contains("thingIDNumber (885)") && none.Contains("pawn name (Hana)")
        && none.Contains("'x' matched none") && none.Contains("Candidates:") && none.Contains("Kai Mori (Human12)"));
  Check(NameRefusal("Hana","missing")!=null);Check(NameRefusal("")!=null);
  Check(ByName("Human7").Single()==odd);
  Console.WriteLine("native map/needs selection worst=0 lost/ambiguous selections limit=0 cases="+cases);
 }
}'''
    with tempfile.TemporaryDirectory(prefix='range-map-selector-') as td:
        root=Path(td);(root/'Program.cs').write_text(program + calm_reload_probe())
        from xml.sax.saxutils import escape
        (root/'Probe.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>'+TFM+'</TargetFramework><OutputType>Exe</OutputType></PropertyGroup><ItemGroup><Compile Include="'+escape(str(CORE))+'" /></ItemGroup></Project>')
        env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1')
        result=subprocess.run([DOTNET,'run','--project',str(root/'Probe.csproj'),'-c','Release'],
                              env=env,text=True,capture_output=True,timeout=120)
        print(result.stdout,end='');print(result.stderr,end='')
        return result.returncode


if __name__=='__main__':raise SystemExit(main())
