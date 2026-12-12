#!/usr/bin/env python3
"""The authorized thunderstep is one complete base-tier creature, with no SW dependency."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
def run():
    tests=0
    def check(ok,why):
        nonlocal tests
        tests+=1
        if not ok:raise AssertionError(why)
    path=HERE/'Defs/ThingDefs_Races/RM_Thunderstep.xml'
    check(path.exists(),'base thunderstep def absent')
    source=path.read_text();root=ET.fromstring(source)
    race=root.find('ThingDef');kind=root.find('PawnKindDef')
    check(race.findtext('defName')=='RM_Thunderstep','race identity')
    check(kind.findtext('defName')=='RM_Thunderstep' and kind.findtext('race')=='RM_Thunderstep','kind identity')
    check('RSW_' not in source and 'swanimals/' not in source and 'swbestiary' not in source.lower(),'SW dependency retained')
    check(any(li.get('Class')=='RimMandrake.LeaningScrub.RM_FireStamperExtension' for li in race.findall('modExtensions/li')),'positive base stamper marker absent')
    check(any(li.get('Class')=='RimMandrake.CreatureBehaviors.RM_ParentalEnrageExtension' for li in race.findall('modExtensions/li')),'parental opt-in lost')
    check(race.find('comps/li[@Class="RimMandrake.CreatureBehaviors.RM_CompProperties_ParentalEnrage"]') is not None,'parental ticker lost')
    check(float(race.findtext('race/baseBodySize'))==6,'commissioned size lost')
    check(race.find('race/nameGenerator') is None and race.find('race/specificMeatDef') is None,'automatic owned names/meat replaced by foreign references')
    check(race.findtext('race/leatherDef')=='Leather_Heavy','native leather missing')
    for t in kind.findall('.//texPath'):
        if t.text.startswith('Things/Pawn/Animal/RM_Thunderstep/'):
            for direction in ['north','south','east']:
                check((HERE/'Textures'/Path(t.text+'_'+direction+'.png')).exists(),'owned render absent: '+t.text+' '+direction)
        else:check(t.text=='Things/Pawn/Animal/Cow/Dessicated_Bull','unexpected foreign corpse art')
    biome=ET.parse(HERE/'Defs/BiomeDefs/RM_LeaningScrub_Biome.xml').getroot()
    check(biome.find('BiomeDef/wildAnimals/RM_Thunderstep') is not None,'base roster missing')
    check(not (REPO/'src/RimStarWars/SWBestiary/Defs/ThingDefs_Races/RSW_ShrublandGiant.xml').exists(),'old duplicate race still loads')
    campaign=(REPO/'src/RimUtinni/UtinniPatches/Patches/WildAnimals_LeaningScrub.xml').read_text()
    check('<RSW_ShrublandGiant>' not in campaign,'campaign duplicates native species')
    print('PASS thunderstep base worst=0 dependency/wiring faults; limit=0; cases='+str(tests))
    return 0
if __name__=='__main__':
    try:sys.exit(run())
    except (AssertionError,ET.ParseError,FileNotFoundError) as exc:
        print('FAIL thunderstep base worst=1 dependency/wiring fault; limit=0;',exc);sys.exit(1)
