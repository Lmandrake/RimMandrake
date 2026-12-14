#!/usr/bin/env python3
"""Actual composer + live identity over temporary Git/deploy/receipt fixtures; no game."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import uuid

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'Utils')]
import biomes_compose as C
import build_match as B
import deploy_custom_mods as D
import game_instance as GI
import game_names as GN
import judge_beside as J
import loaded_build as L
import modset_builder as M


class Fixture:
    def __init__(self,case):
        self.temp=tempfile.TemporaryDirectory(prefix='composed-identity-');case.addCleanup(self.temp.cleanup)
        self.home=Path(self.temp.name);self.root=self.home/'repo';self.root.mkdir()
        self.game=self.home/'game';self.mods=self.game/'Mods';self.mods.mkdir(parents=True)
        self.data=self.home/'data';(self.data/'Config').mkdir(parents=True)
        self.pid='fixture.biomes';self.target='Fixture.Biomes';self.ids=['ludeon.rimworld',self.pid]
        self.manifest={'target':self.target,'compose_wave':2,'about':{'name':'Fixture composed host','packageId':self.pid,'author':'Fixture','supportedVersions':['1.6'],'description':'fixture'},'shell':{'source':'FixtureShell','assemblies':['Shell.dll']},'entries':[{'key':'Member','source':'FixtureMember','label':'Fixture member','wave':2,'group':'biome'},{'key':'Sibling','source':'FixtureSibling','label':'Fixture sibling','wave':2,'group':'engine'}]}
        self.put('src/RimMandrake/Biomes.compose.json',json.dumps(self.manifest))
        self.mvids={}
        for index,name in enumerate(('FixtureMember','FixtureSibling','FixtureShell'),1):
            self.put('src/RimMandrake/'+name+'/About/About.xml','<ModMetaData><name>'+name+'</name><packageId>fixture.'+name.lower()+'</packageId><modDependencies><li><packageId>fixture.fixturemember</packageId></li></modDependencies></ModMetaData>')
            ident=uuid.UUID(int=index);self.mvids[name]=ident
            dll='Shell.dll' if name=='FixtureShell' else name+'.dll'
            self.put('src/RimMandrake/'+name+'/Assemblies/'+dll,b'MZ fixture '+ident.bytes_le+b' identity')
            self.put('src/RimMandrake/'+name+'/Assemblies/'+dll+'.srchash','fixture-source')
            if name!='FixtureShell':self.put('src/RimMandrake/'+name+'/Defs/'+name+'.xml','<Defs><BiomeDef><defName>'+name+'</defName></BiomeDef><ThingDef MayRequire="fixture.fixturemember"><mods><li>FixtureMember</li></mods></ThingDef></Defs>')
        self.put('src/RimMandrake/FixtureMember/proof/held.json','{"fixture":true}')
        self.git('init','-q');self.git('add','-A');self.git('commit','-q','-m','committed composed fixture')
        self.commit=self.git('rev-parse','HEAD').strip()
        scratch=self.home/'compose';scratch.mkdir()
        with patch.object(C,'scratch_dir',return_value=str(scratch)):
            _,composed,_=C.build(str(self.root/'src'),D.tree,[],log=lambda _:None)
        self.folder=self.mods/self.target;shutil.copytree(composed,self.folder)
        self.core=self.mods/'Core/About';self.core.mkdir(parents=True);(self.core/'About.xml').write_text('<ModMetaData><packageId>ludeon.rimworld</packageId></ModMetaData>')
        (self.data/'Config/ModsConfig.xml').write_text('<ModsConfigData><activeMods>'+''.join('<li>'+i+'</li>' for i in self.ids)+'</activeMods></ModsConfigData>')
        assemblies=[]
        for name,ident in self.mvids.items():
            dll='Shell.dll' if name=='FixtureShell' else name+'.dll'
            path=next(self.folder.rglob(dll))
            assemblies.append({'name':dll[:-4],'location':str(path),'mvid':str(ident),'fileHoldsLoadedCode':True})
        self.receipt={'success':True,'packageIds':self.ids,'ticksGame':123,'loaded':{'pid':12345,'gameKey':GN.key(GN.show('b')),'listFingerprint':L.fingerprint(self.ids),'mods':[{'packageId':self.pid,'state':'LOADED','folder':str(self.folder),'assemblies':assemblies}]}}
        self.started=time.time()+600
    def put(self,rel,data):
        p=self.root/rel;p.parent.mkdir(parents=True,exist_ok=True)
        if isinstance(data,bytes):p.write_bytes(data)
        else:p.write_text(data)
        return p
    def git(self,*args):return subprocess.run(['git','-C',str(self.root),'-c','user.name=fixture','-c','user.email=fixture@example.invalid','-c','commit.gpgsign=false',*args],capture_output=True,text=True,check=True).stdout
    def identity(self,receipt=None,holds=None,mod='FixtureMember',game=None,default_game=False):
        outer=self
        class Bridge:
            def call(self,tool,args):
                if tool!='jawa/running_mods':raise AssertionError('no live tool allowed: '+tool)
                return copy.deepcopy(receipt or outer.receipt)
        evidence=J.LiveEvidence(str(self.root),mod,game or GN.show('b'),{},str(self.home),Bridge(),self.commit)
        # The default game (Steam's install) has no instance folder: data_dir refuses it, as the real one does.
        data=dict(side_effect=GI.InstanceError('default game has no instance folder')) if default_game else dict(return_value=str(self.data))
        import game_paths as GP
        with patch.object(GI,'game_dir',return_value=str(self.game)),patch.object(GI,'data_dir',**data),patch.object(GP,'MODS_CONFIG',str(self.data/'Config/ModsConfig.xml')),patch.object(GI,'procs',return_value=[{'pid':12345,'start':self.started}]),patch.object(D,'load_holds',return_value=copy.deepcopy(holds or [])),patch.object(C,'scratch_dir',return_value=str(self.home/'compose')),patch.object(M,'DATA',str(self.home/'empty-data')),patch.object(M,'WORKSHOP',str(self.home/'empty-workshop')):
            return evidence.identity()


class Cases(unittest.TestCase):
    def test_matching_complete_host_is_identified(self):
        f=Fixture(self);build,fingerprint=f.identity()
        self.assertTrue(build.startswith('sha256:'));self.assertEqual(fingerprint,L.fingerprint(f.ids))
    def test_default_game_named_by_its_name_reads_steams_config(self):
        # Steve1 rehearsal 50 (2026-12-13): LiveEvidence got the NAME of the default game ('Steve1'), compared it with
        # the letter GI.DEFAULT, and asked data_dir for a folder the default game lacks: every Sweetline reading UNMEASURED.
        f=Fixture(self);name=GI._n(GI.DEFAULT)
        f.receipt['loaded']['gameKey']=GN.key(name)
        build,fingerprint=f.identity(game=name,default_game=True)
        self.assertTrue(build.startswith('sha256:'));self.assertEqual(fingerprint,L.fingerprint(f.ids))
    def test_checkout_and_wave_drift_do_not_replace_the_commit(self):
        f=Fixture(self);expected=f.identity()
        f.put('src/RimMandrake/FixtureSibling/Defs/FixtureSibling.xml','<Defs>checkout drift</Defs>')
        f.put('src/RimMandrake/FixtureMember/Assemblies/FixtureMember.dll',b'checkout drift')
        changed=copy.deepcopy(f.manifest);changed['compose_wave']=0;f.put('src/RimMandrake/Biomes.compose.json',json.dumps(changed))
        self.assertEqual(f.identity(),expected)
    def test_complete_host_payload_negatives(self):
        for rel in ('Assemblies/Shell.dll','Biomes/_Kits/Sibling/Assemblies/FixtureSibling.dll','About/About.xml','LoadFolders.xml','Biomes.roster.xml'):
            with self.subTest(rel=rel):
                f=Fixture(self);path=f.folder/rel
                path.write_bytes(path.read_bytes().replace(b'Fixture composed host',b'Changed composed host') if rel=='About/About.xml' else path.read_bytes()+b' drift')
                with self.assertRaises(J.Refused):f.identity()
        for mode in ('absent','extra'):
            with self.subTest(mode=mode):
                f=Fixture(self)
                if mode=='absent':next(f.folder.rglob('FixtureSibling.xml')).unlink()
                else:(f.folder/'extra.xml').write_text('<Defs/>')
                with self.assertRaises(J.Refused):f.identity()
    def test_all_host_loaded_mvids_are_required(self):
        for which in (0,1,2):
            f=Fixture(self);r=copy.deepcopy(f.receipt);r['loaded']['mods'][0]['assemblies'][which]['mvid']=str(uuid.UUID(int=999))
            with self.assertRaises(J.Refused):f.identity(r)
        f=Fixture(self);r=copy.deepcopy(f.receipt);r['loaded']['mods'][0]['assemblies'].pop()
        with self.assertRaises(J.Refused):f.identity(r)
    def test_game_list_process_and_foreign_guards_remain(self):
        for change in ('game','list','fingerprint','process','foreign','disk-replaced'):
            with self.subTest(change=change):
                f=Fixture(self);r=copy.deepcopy(f.receipt)
                if change=='game':r['loaded']['gameKey']='wrong.game'
                elif change=='list':r['packageIds']=list(reversed(r['packageIds']));r['loaded']['listFingerprint']=L.fingerprint(r['packageIds'])
                elif change=='fingerprint':r['loaded']['listFingerprint']='wrong'
                elif change=='process':r['loaded']['pid']=1
                elif change=='disk-replaced':r['loaded']['mods'][0]['assemblies'][0]['fileHoldsLoadedCode']=False
                else:
                    row=r['loaded']['mods'][0];row['state']='FOREIGN_COPY';row['why']='FixtureSibling';row['assemblies'][1]['location']='/foreign/FixtureSibling.dll'
                with self.assertRaises((J.Refused,J.CouldNotLook)) as failure:f.identity(r)
                expected={'game':'the game is','list':'first difference','fingerprint':'fingerprint','process':'process','foreign':'FixtureSibling','disk-replaced':'changed after'}[change]
                self.assertIn(expected,str(failure.exception))
    def test_source_holds_translate_and_unheld_files_stay_required(self):
        f=Fixture(self);path=f.folder/'Biomes/Member/proof/held.json';path.write_text('held old bytes')
        holds=[{'pattern':'FixtureMember/proof/*','reason':'fixture held evidence','lineno':1,'hits':0}]
        dest_holds=[{'pattern':'Fixture.Biomes/Biomes/Member/proof/*','reason':'fixture destination hold','lineno':2,'hits':0}]
        self.assertTrue(f.identity(holds=holds)[0].startswith('sha256:'))
        self.assertTrue(f.identity(holds=dest_holds)[0].startswith('sha256:'))
        with self.assertRaises(J.Refused):f.identity()
        next(f.folder.rglob('FixtureSibling.xml')).write_text('<Defs>unheld drift</Defs>')
        with self.assertRaises(J.Refused):f.identity(holds=holds)
        with self.assertRaises(J.Refused):f.identity(holds=dest_holds)
    def test_poststart_file_and_directory_writes_still_refuse(self):
        import os
        for directory in (False,True):
            f=Fixture(self)
            target=next(f.folder.rglob('FixtureSibling.xml'))
            if directory:target=target.parent
            os.utime(target,(f.started+1,f.started+1))
            with self.assertRaises(J.Refused) as failure:f.identity()
            self.assertIn('directory changed' if directory else 'changed at or after',str(failure.exception))
    def test_unreadable_and_missing_committed_inputs_fail_closed(self):
        f=Fixture(self);(f.folder/'About/About.xml').write_text('<malformed')
        with self.assertRaises(J.CouldNotLook) as failure:f.identity()
        self.assertIn('not deployed',str(failure.exception))
        f=Fixture(self);source=f.root/'src/RimMandrake/FixtureShell/Assemblies/Shell.dll';source.unlink();f.git('add','-A');f.git('commit','-q','-m','missing committed shell');f.commit=f.git('rev-parse','HEAD').strip()
        with self.assertRaises(J.CouldNotLook) as failure:f.identity()
        self.assertIn('settings-shell assembly not built',str(failure.exception))
        f=Fixture(self);manifest=copy.deepcopy(f.manifest);manifest['target']='../unsafe';f.put('src/RimMandrake/Biomes.compose.json',json.dumps(manifest));f.git('add','-A');f.git('commit','-q','-m','unsafe committed target');f.commit=f.git('rev-parse','HEAD').strip()
        with self.assertRaises(J.CouldNotLook) as failure:f.identity()
        self.assertIn('unsafe committed composition path',str(failure.exception))
        self.assertFalse((f.home/'unsafe').exists())


    def test_materialized_bytes_must_match_the_committed_blob(self):
        import committed_compose as CC
        f=Fixture(self);destination=f.home/'materialized';destination.mkdir()
        real=subprocess.run
        def corrupt(argv,**kw):
            if argv[-2:]!=['cat-file','--batch']:return real(argv,**kw)
            for index,oid in enumerate(kw['input'].splitlines()):
                raw=subprocess.check_output(['git','-C',str(f.root),'cat-file','blob',oid.decode()])
                if index==0:raw=bytes([raw[0]^1])+raw[1:]
                kw['stdout'].write(oid+b' blob '+str(len(raw)).encode()+b'\n'+raw+b'\n')
            return subprocess.CompletedProcess(argv,0,stderr=b'')
        with patch.object(CC.subprocess,'run',side_effect=corrupt):
            with self.assertRaises(CC.CouldNotCompose) as failure:CC._materialize(str(f.root),f.commit,f.manifest,destination)
        self.assertIn('does not match',str(failure.exception))


    def test_temporary_commit_and_compose_inputs_are_removed(self):
        f=Fixture(self);before_dirs=set((f.home/'compose').iterdir());before_cache=set(D._INV)
        f.identity()
        self.assertEqual(set((f.home/'compose').iterdir()),before_dirs)
        self.assertEqual(set(D._INV),before_cache)


    def test_payload_does_not_swallow_caller_exceptions(self):
        import committed_compose as CC
        for exc_cls,msg in ((KeyError,'caller-key-error'),(OSError,'deployed-read-error'),(ValueError,'caller-value-error')):
            with self.subTest(exc=exc_cls.__name__):
                f=Fixture(self);before_dirs=set((f.home/'compose').iterdir());before_cache=set(D._INV)
                with patch.object(C,'scratch_dir',return_value=str(f.home/'compose')):
                    with self.assertRaises(exc_cls) as failure:
                        with CC.payload(str(f.root),f.commit,'FixtureMember') as host:
                            self.assertTrue(Path(host['folder']).is_dir())
                            raise exc_cls(msg)
                self.assertIn(msg,str(failure.exception))
                self.assertEqual(set((f.home/'compose').iterdir()),before_dirs)
                self.assertEqual(set(D._INV),before_cache)


    def test_standalone_and_code_home_comparisons_keep_existing_checks(self):
        import os
        f=Fixture(self)
        s_mvid=uuid.UUID(int=4);h_mvid=uuid.UUID(int=5)
        f.put('src/RimMandrake/FixtureStandalone/About/About.xml','<ModMetaData><name>FixtureStandalone</name><packageId>fixture.standalone</packageId></ModMetaData>')
        f.put('src/RimMandrake/FixtureStandalone/Assemblies/FixtureStandalone.dll',b'MZ fixture '+s_mvid.bytes_le+b' standalone')
        f.put('src/RimMandrake/FixtureStandalone/Assemblies/FixtureStandalone.dll.srchash','standalone-source')
        f.put('src/RimMandrake/FixtureStandalone/Defs/Standalone.xml','<Defs><ThingDef><defName>Standalone</defName></ThingDef></Defs>')
        f.put('src/RimMandrake/FixtureHome/About/About.xml','<ModMetaData><name>FixtureHome</name><packageId>fixture.home</packageId></ModMetaData>')
        f.put('src/RimMandrake/FixtureHome/Source/FixtureHome.csproj','<Project/>')
        f.put('src/RimMandrake/FixtureHome/Assemblies/FixtureHome.dll',b'MZ fixture '+h_mvid.bytes_le+b' home')
        f.put('src/RimMandrake/FixtureHome/Assemblies/FixtureHome.dll.srchash','home-source')
        f.put('src/RimMandrake/FixtureHome/Defs/Homed.xml','<Defs><ThingDef><defName>Homed</defName></ThingDef></Defs>')
        f.put('src/RimMandrake/FixtureHome/Defs/Other.xml','<Defs><ThingDef><defName>Other</defName></ThingDef></Defs>')
        f.put('design/concepts/FixtureHomed/code_home.json',json.dumps({'homes':[{'folder':'src/RimMandrake/FixtureHome','only':['src/RimMandrake/FixtureHome/Defs/Homed.xml','src/RimMandrake/FixtureHome/Assemblies/FixtureHome.dll']}]}))
        f.git('add','-A');f.git('commit','-q','-m','add standalone and code-home fixtures');f.commit=f.git('rev-parse','HEAD').strip()
        s_folder=f.mods/'FixtureStandalone';shutil.copytree(f.root/'src/RimMandrake/FixtureStandalone',s_folder)
        h_folder=f.mods/'FixtureHome';shutil.copytree(f.root/'src/RimMandrake/FixtureHome',h_folder)
        ids=f.ids+['fixture.standalone','fixture.home']
        (f.data/'Config/ModsConfig.xml').write_text('<ModsConfigData><activeMods>'+''.join('<li>'+i+'</li>' for i in ids)+'</activeMods></ModsConfigData>')
        receipt=copy.deepcopy(f.receipt);receipt['packageIds']=ids;receipt['loaded']['listFingerprint']=L.fingerprint(ids)
        receipt['loaded']['mods'].extend([
            {'packageId':'fixture.standalone','state':'LOADED','folder':str(s_folder),'assemblies':[{'name':'FixtureStandalone','location':str(s_folder/'Assemblies/FixtureStandalone.dll'),'mvid':str(s_mvid),'fileHoldsLoadedCode':True}]},
            {'packageId':'fixture.home','state':'LOADED','folder':str(h_folder),'assemblies':[{'name':'FixtureHome','location':str(h_folder/'Assemblies/FixtureHome.dll'),'mvid':str(h_mvid),'fileHoldsLoadedCode':True}]},
        ])
        for mod,row_idx,xml_path in (('FixtureStandalone',1,s_folder/'Defs/Standalone.xml'),('FixtureHomed',2,h_folder/'Defs/Homed.xml')):
            with self.subTest(mod=mod):
                build,fp=f.identity(receipt,mod=mod)
                self.assertTrue(build.startswith('sha256:'));self.assertEqual(fp,L.fingerprint(ids))
                orig=xml_path.read_bytes()
                xml_path.write_bytes(orig+b' drift')
                with self.assertRaises(J.Refused):f.identity(receipt,mod=mod)
                xml_path.write_bytes(orig);os.utime(xml_path,(f.started-10,f.started-10))
                stale=copy.deepcopy(receipt);stale['loaded']['mods'][row_idx]['assemblies'][0]['mvid']=str(uuid.UUID(int=999))
                with self.assertRaises(J.Refused):f.identity(stale,mod=mod)
                os.utime(xml_path,(f.started+1,f.started+1))
                with self.assertRaises(J.Refused) as failure:f.identity(receipt,mod=mod)
                self.assertIn('changed at or after',str(failure.exception))
                os.utime(xml_path,(f.started-10,f.started-10))
        (f.root/'src/RimMandrake/Biomes.compose.json').unlink()
        f.git('add','-A');f.git('commit','-q','-m','remove compose manifest for standalone fallback');f.commit=f.git('rev-parse','HEAD').strip()
        self.assertTrue(f.identity(receipt,mod='FixtureStandalone')[0].startswith('sha256:'))


def t_committed_complete_host():return unittest.TestSuite([Cases('test_matching_complete_host_is_identified'),Cases('test_default_game_named_by_its_name_reads_steams_config'),Cases('test_checkout_and_wave_drift_do_not_replace_the_commit'),Cases('test_source_holds_translate_and_unheld_files_stay_required'),Cases('test_unreadable_and_missing_committed_inputs_fail_closed'),Cases('test_materialized_bytes_must_match_the_committed_blob'),Cases('test_temporary_commit_and_compose_inputs_are_removed'),Cases('test_payload_does_not_swallow_caller_exceptions')])
def t_all_loaded_host_assemblies():return unittest.TestSuite([Cases('test_all_host_loaded_mvids_are_required'),Cases('test_game_list_process_and_foreign_guards_remain')])
def t_deploy_freshness_stays_required():return unittest.TestSuite([Cases('test_complete_host_payload_negatives'),Cases('test_poststart_file_and_directory_writes_still_refuse'),Cases('test_standalone_and_code_home_comparisons_keep_existing_checks')])
def main():
    r=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([t_committed_complete_host(),t_all_loaded_host_assemblies(),t_deploy_freshness_stays_required()]))
    print('composed identity worst=%d limit=0 cases=%d'%(len(r.failures)+len(r.errors),r.testsRun))
    return int(not r.wasSuccessful())
if __name__=='__main__':raise SystemExit(main())
