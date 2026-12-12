#!/usr/bin/env python3
"""Offline cuts/save_aliases: removed aliases and banned farmer definitions stay absent.
Retained independent sweetline products are controls; no historical-save compatibility is promised.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent

def check():
    bad=[]; names=set(); races=set(); cases=0
    banned={'RM_Faction_CombHolds','RM_Comber','RM_CombWarden','RM_CombTrader','RM_NamerFaction_CombHolds','RM_NamerSettlement_CombHolds'}
    for p in sorted((HERE/'Defs').rglob('*.xml')):
        root=ET.parse(p).getroot()
        for d in root:
            cases+=1
            name=d.findtext('defName')
            if name:names.add(name)
            if name and d.tag=="ThingDef" and d.find("race") is not None:races.add(name)
            if d.tag.endswith('DefAliasDef') or name in banned:bad.append(str(p.relative_to(HERE))+': '+str(name))
    names |= {'Corpse_'+n for n in races} | {'Meat_'+n for n in races}
    for p in sorted(p for folder in HERE.parent.glob('*/Defs') for p in folder.rglob('*.xml')):
        for d in ET.parse(p).getroot():
            if not d.tag.endswith('DefAliasDef'): continue
            for row in d.findall('aliases/li'):
                cases+=1
                if row.findtext('to') in names:
                    bad.append(str(p.relative_to(HERE.parent))+': shared Scrub alias '+str(row.findtext('from')))
    for name in ('RM_SweetlineTree','RM_SweetlineWool'):
        cases+=1
        if name not in names:bad.append('retained tree product missing: '+name)
    print('removals worst=%d limit=0 cases=%d'%(len(bad),cases))
    for b in bad:print('FAIL '+b)
    return int(bool(bad))
if __name__=='__main__':sys.exit(check())
