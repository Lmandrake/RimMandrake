#!/usr/bin/env python3
"""A verified snapshot's post-patch building route survives sheet refresh; ordinary source freshness stays unchanged.
The snapshot never excuses changed installed bytes or a Config from another load.
"""
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parent))
import sheet_freshness as F
import art_sheet as A
import artledger as L


def main():
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp); db=p/'defs.sqlite'; cfg=p/'ModsConfig.xml'
        with sqlite3.connect(db) as c:
            c.execute('create table defs(def_name text,def_type text,json text)')
            c.execute('create table mods(load_order integer,package_id text)')
            c.execute('create table provenance(key text,value text)')
            c.execute('insert into provenance values (?,?)',('captured_utc','2026-12-14T01:53:45Z'))
            c.execute('insert into mods values (1,?)',('mandrake.wreckedmachines',))
            c.execute('insert into defs values (?,?,?)',('RM_Machine_Refurbished','ThingDef',json.dumps({'fields':{'graphicData':{'texPath':'Fresh/Refurbished/Machine'}}})))
        cfg.write_text('<ModsConfigData><activeMods><li>mandrake.wreckedmachines</li></activeMods></ModsConfigData>')
        binding={'database':str(db),'mods_config':str(cfg),'captured_utc':'2026-12-14T01:53:45Z'}
        F.validate_runtime_bindings(binding)
        row={'key':'RM_Machine_Refurbished','art':{'resources':[{'res':'Fresh/Refurbished/Machine','role':'body'}]}}
        world=SimpleNamespace(tex_by_def={'RM_Machine_Refurbished':{'Donor/Machine'}},slots={})
        ordinary,_=F.fresh_resources(row,world)
        assert ordinary[0]['res']=='Donor/Machine','ordinary source-XML freshness must stay intact'
        current,_=F.fresh_resources(row,world,runtime_database=db)
        assert current[0]['res']=='Fresh/Refurbished/Machine','snapshot post-patch route must survive refresh'
        assert A.load_order(cfg)[0]=={'mandrake.wreckedmachines':0},'explicit actual small Config must not use frozen full list'
        root=p/'Mod/Textures/Fresh/Refurbished';root.mkdir(parents=True); png=root/'Machine.png';png.write_bytes(b'installed pixels')
        donor = p / 'Mod/Textures/Donor/Machine.png'
        donor.parent.mkdir(parents=True)
        donor.write_bytes(b'distinct donor pixels')
        sh=L.sha256_file(png)
        it={'id':row['key'],'graphics':[{'res':current[0]['res'],'cols':[{'kind':'live','label':'IN GAME','faces':{'single':sh}}]}]}
        ctx=SimpleNamespace(world=world,idx=L.Index(events=[]),roots=[('Mod',p/'Mod/Textures')])
        man=F.build_manifest([it],p,[row],{'runtime_database':db,'runtime_mods_config':cfg},runtime_bindings=binding)
        assert not F.verify_items([it],p,ctx,man),'snapshot verification must agree with its post-patch route'
        assert row['key'] in F.verify_items([it], p, ctx), 'source verification must require the installed donor route'

        empty_item = {'id': row['key'], 'graphics': []}
        installed_pixels = png.read_bytes()
        png.unlink()
        assert not F.verify_items([empty_item], p, ctx, man), 'no installed runtime picture is missing yet'
        png.write_bytes(installed_pixels)
        missing_route = F.verify_items([empty_item], p, ctx, man)

        config = cfg.read_bytes()
        config = config.replace(b'</ModsConfigData>', b'<!-- old --></ModsConfigData>')
        cfg.write_bytes(config)
        man = F.build_manifest([it], p, [row], {'runtime_database': db, 'runtime_mods_config': cfg},
                               runtime_bindings=binding)
        assert not F.verify_items([it], p, ctx, man)
        stat = cfg.stat()
        replacement = cfg.with_suffix('.replacement')
        replacement.write_bytes(config.replace(b'<!-- old -->', b'<!-- new -->'))
        os.utime(replacement, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        replacement.replace(cfg)
        changed_input = F.verify_items([it], p, ctx, man)
        png.write_bytes(b'new installed pixels');F._SHA.clear()
        assert row['key'] in F.verify_items([it],p,ctx,man),'runtime snapshot must still reject changed installed bytes'
        cfg.write_text('<ModsConfigData><activeMods><li>different.mod</li></activeMods></ModsConfigData>')
        try:F.validate_runtime_bindings(binding)
        except ValueError:pass
        else:raise AssertionError('foreign Config accepted')
        cfg.write_text('<ModsConfigData><activeMods><li>mandrake.wreckedmachines</li></activeMods></ModsConfigData>')
        binding['captured_utc']='old capture'
        try:F.validate_runtime_bindings(binding)
        except ValueError:pass
        else:raise AssertionError('wrong capture accepted')
        failures = []
        if not any('draw' in reason for reason in missing_route.get(row['key'], [])):
            failures.append('newly installed runtime route on an empty row was accepted')
        if not any('input runtime_mods_config' in reason and 'changed' in reason
                   for reason in changed_input.get('_sheet', [])):
            failures.append('same-size Config replacement with preserved mtime was accepted')
        assert not failures, ', '.join(failures)
    print('PASS: post-patch snapshot routes, ordinary XML freshness, exact Config/capture identity, changed installed-byte refusal')
    return 0
if __name__=='__main__':sys.exit(main())
