"""Compile shipped witness decisions and verify their actual assembly provider.

Ranges: 64 direct-perception and 32 trail boolean combinations; nine age
boundaries; a 7x7 neighborhood; fire/taking/unknown event kinds. Packaging reads
real About metadata, the composition manifest and unchanged C# references.
Loaded AI perception, path following and current-schema save integration remain live.
"""
from pathlib import Path
import subprocess
import tempfile
import os
import sys
import json
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT/'src/RimMandrake/EnvironmentalHazards/Source/RM_WitnessKernel.cs'
PROGRAM = r'''
using System;
using RimMandrake.EnvironmentalHazards;
class Program {
 static int cases, faults;
 static void Check(bool ok) { cases++; if(!ok) faults++; }
 static void Main() {
  for(int b=0;b<64;b++) {
   bool enabled=(b&1)!=0, alive=(b&2)!=0, awake=(b&4)!=0, local=(b&8)!=0, sight=(b&16)!=0, act=(b&32)!=0;
   Check(RM_WitnessKernel.Direct(enabled,alive,awake,local,sight,act)==(enabled&&alive&&awake&&local&&sight&&act));
  }
  foreach(string kind in new[]{"fire","taking","unknown","",null}) for(int b=0;b<64;b++) {
   bool enabled=(b&1)!=0, alive=(b&2)!=0, awake=(b&4)!=0, local=(b&8)!=0, sight=(b&16)!=0, adjacent=(b&32)!=0;
   bool source=RM_WitnessKernel.ActAtSource(kind,adjacent);
   Check(RM_WitnessKernel.Direct(enabled,alive,awake,local,sight,source)==
     (enabled&&alive&&awake&&local&&sight&&(kind=="taking"||adjacent)));
  }
  foreach(int age in new[]{-1,0,1,599,600,601,2499,2500,2501}) {
   Check(RM_WitnessKernel.Fresh(10000-age,10000,2500)==(age>=0&&age<=2500));
   Check(RM_WitnessKernel.ContactAlive(10000-age,10000,600)==(age>=0&&age<=600));
  }
  for(int dx=-3;dx<=3;dx++) for(int dz=-3;dz<=3;dz++)
   Check(RM_WitnessKernel.Continuous(0,0,dx,dz)==(Math.Max(Math.Abs(dx),Math.Abs(dz))==1));
  foreach(string kind in new[]{"fire","taking","unknown"})
   Check(RM_WitnessKernel.SameKind("fire",kind)==(kind=="fire"));
  for(int b=0;b<32;b++) {
   bool fresh=(b&1)!=0, local=(b&2)!=0, sight=(b&4)!=0, linked=(b&8)!=0, same=(b&16)!=0;
   Check(RM_WitnessKernel.Follow(fresh,local,sight,linked,same)==(fresh&&local&&sight&&linked&&same));
  }
  Console.WriteLine("witness runtime worst="+faults+" unjustified decisions; limit=0; cases="+cases);
  Environment.Exit(faults==0?0:1);
 }
}'''

def packaging():
    manifest = json.loads((ROOT/'src/RimMandrake/Biomes.compose.json').read_text())
    owner = manifest['about']['packageId']
    member = next(row for row in manifest['entries'] if row['source']=='EnvironmentalHazards')
    engine = ET.parse(ROOT/'src/RimMandrake/EnvironmentalHazards/About/About.xml').getroot().findtext('packageId')
    about = ET.parse(ROOT/'src/RimMandrake/RimProperty/About/About.xml').getroot()
    deps = {row.findtext('packageId') for row in about.findall('modDependencies/li')}
    after = {row.text for row in about.findall('loadAfter/li')}
    project = ET.parse(ROOT/'src/RimMandrake/RimProperty/Source/RM_Property.csproj').getroot()
    assembly = ET.parse(ROOT/'src/RimMandrake/EnvironmentalHazards/Source/RM_EnvironmentalHazards.csproj').getroot().findtext('PropertyGroup/AssemblyName')
    reference = project.find("ItemGroup/Reference[@Include='%s']" % assembly)
    facts = [member['wave']<=manifest['compose_wave'], owner in deps and owner in after,
             engine not in deps and engine not in after,
             reference is not None and reference.findtext('HintPath', '').replace('\\','/').endswith('EnvironmentalHazards/Assemblies/'+assembly+'.dll') and reference.findtext('Private')=='false']
    evidence=(ROOT/'src/RimMandrake/EnvironmentalHazards/Source/RM_WitnessEvidence.cs').read_text()
    consumer=(ROOT/'src/RimMandrake/RimProperty/Source/PerceptionUtility.cs').read_text()
    facts += ['RM_WitnessKernel.ActAtSource(kind,' in evidence,
              'evidence.Record("taking", actor, targetPos, witnesses, radius)' in consumer]
    faults = sum(not fact for fact in facts)
    print('witness provider worst=%d missing compiled-provider guarantees; limit=0; cases=%d' % (faults,len(facts)))
    return faults


def main():
    if packaging():
        return 1
    if not SOURCE.exists():
        print('witness runtime worst=1 missing shipped decision; limit=0; cases=1')
        return 1
    with tempfile.TemporaryDirectory(prefix='scrub-witness-') as tmp:
        p=Path(tmp)
        (p/'Program.cs').write_text(PROGRAM)
        (p/'check.csproj').write_text(f'<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup><Compile Include="Program.cs"/><Compile Include="{SOURCE}"/></ItemGroup></Project>')
        return subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet'],env=dict(os.environ,DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1')).returncode
if __name__=='__main__':sys.exit(main())
