#!/usr/bin/env python3
"""Run shipped native ecology decisions and runtime/def wiring, without a game."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]

def wiring():
    cases=0
    def check(ok,why):
        nonlocal cases
        cases+=1
        if not ok:raise AssertionError(str(why)+'; cases='+str(cases))
    source=(HERE/'Source/RM_ScrubEcology.cs').read_text()
    bloom=(HERE/'Source/RM_RunwayBloom.cs').read_text()
    fauna=ET.parse(HERE/'Defs/ThingDefs_Races/RM_LeaningScrubFauna.xml').getroot()
    flora=ET.parse(HERE/'Defs/ThingDefs_Plants/RM_LeaningScrubFuzzFlora.xml').getroot()
    for name,flag in [('RM_Shokka','edgeAmbush'),('RM_Fuzzviper','wallAmbush'),('RM_Vissler','finiteArms'),('RM_Fuzzrunner','denUser'),('RM_Tikkit','denUser')]:
        node=next(d for d in fauna.findall('ThingDef') if d.findtext('defName')==name)
        check(node.findtext('comps/li/'+flag)=='true',(name,flag))
    for name,flag in [('RM_Ribbonwhip','canopyOnly'),('RM_Crustweevil','cruststarGrazer')]:
        node=next(d for d in fauna.findall('ThingDef') if d.findtext('defName')==name)
        check(any(li.findtext(flag)=='true' for li in node.findall('modExtensions/li')),(name,flag))
    ribbon=next(d for d in fauna.findall('ThingDef') if d.findtext('defName')=='RM_Ribbonwhip')
    check(any(c.get('Class')=='RimMandrake.LeaningScrub.RM_CompProperties_CanopyInfo' for c in ribbon.findall('comps/li')),'Ribbonwhip has native canopy explanation')
    check('RM_EcologyKernel.CanopyExplanation(' in source and 'class RM_CompCanopyInfo : ThingComp' in source,'native inspect comp uses shipped canopy explanation')
    body=ET.parse(HERE/'Defs/BodyDefs/RM_VisslerBody.xml').getroot()
    check(len(body.findall("BodyDef/corePart/parts/li[def='RM_VisslerArmPart']"))==6,'six anatomical arms')
    vissler=next(d for d in fauna.findall('ThingDef') if d.findtext('defName')=='RM_Vissler')
    check(vissler.findtext('race/body')=='RM_VisslerBody','owned Vissler anatomy')
    check(vissler.findtext('comps/li/shedPart')=='RM_VisslerArmPart','shed actual arms')
    check('?.ShedOne(a)' in bloom and 'Thing shed = ThingMaker.MakeThing(ext.shedThing)' not in bloom,'finite shed caller')
    check('RM_RouteCellFilters.Register("leaningscrub.canopy", CanopyApplies' in source,'canopy registry')
    for token in ['Scribe_References.Look(ref anchor','Scribe_Collections.Look(ref shedWounds','p.health.AddHediff(missing,part)','p.health.RestorePart(part)','missing.IsFresh=false','shedWounds[i]!=null&&p.health.hediffSet.hediffs.Contains(shedWounds[i])','RM_EcologyKernel.Crossing(','plant.Graze(pawn)','moisture.Step(', 'p.def.HasModExtension<RM_RippleCoverExtension>()', 'nameof(BeforeMove)', 'nameof(AfterMove)', '___pawn.Position==__state.Value', 'GetComponent<RM_MapComponent_AmbushTraffic>()?.Moved', 'GetComponent<RM_MapComponent_AmbushTraffic>()?.Remove']:
        check(token in source,token)
    for name,flag in [('RM_Pillowmoss','condenses'),('RM_Cruststar','lichen')]:
        node=next(d for d in flora.findall('ThingDef') if d.findtext('defName')==name)
        check(node.findtext('comps/li/'+flag)=='true',(name,flag))
    print('PASS ecology adapter wiring worst=0 faults; limit=0; cases='+str(cases))

def main():
    try:wiring()
    except (AssertionError,StopIteration,ET.ParseError) as exc:
        print('FAIL ecology adapter wiring worst=1 fault; limit=0;',exc);return 1
    dotnet=shutil.which('dotnet') or str(Path.home()/'.dotnet/dotnet')
    env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_ROLL_FORWARD='Major')
    return subprocess.call([dotnet,'run','--project',str(HERE/'Source/EcologyCheck/EcologyCheck.csproj'),'--configuration','Release'],env=env)
if __name__=='__main__':sys.exit(main())
