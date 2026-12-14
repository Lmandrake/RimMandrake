"""Check-scoped saved proof; real record logic, no live game or judge."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import scene_range as R
import range_live as L
from selftest_scene_range import Game,spec
import report_cards as RC
import live_plan as LP

class CheckAcceptance(unittest.TestCase):
    def incomplete(self):
        record=R.rehearse(Game(),spec(),'same')
        record['state']='INCOMPLETE'
        record['scenes']['burn']['readings']['c']=dict(value='UNMEASURED',evidence='owner-only original flight observation')
        return record
    def test_check_uses_its_own_bars(self):
        record=self.incomplete();before=copy.deepcopy(record)
        self.assertEqual(R.record_reading(record,spec(),'same',selection={'quiet':['a']})['state'],'OK')
        self.assertEqual(R.record_reading(record,spec(),'same',selection={'burn':['c']})['state'],'REFUSED')
        self.assertEqual(record,before)
        for selected in ({},{'unknown':['a']},{'quiet':['unknown']},{'quiet':[]},{'quiet':['c']}):
            with self.subTest(selected=selected):self.assertEqual(R.record_reading(record,spec(),'same',selection=selected)['state'],'REFUSED')
    def test_whole_fixture_stays_required(self):
        original=self.incomplete()
        mutations=[('state','SITE'),('state','UNRUN'),('state','PARTIAL'),('fingerprint','stale'),('saved',{}),('scenes',{'quiet':original['scenes']['quiet']})]
        for key,value in mutations:
            bad=copy.deepcopy(original);bad[key]=value
            with self.subTest(key=key,value=value):self.assertEqual(R.record_reading(bad,spec(),'same',selection={'quiet':['a']})['state'],'REFUSED')
        for name in ('null','null_before_save','null_before_first_scene','null_after_final_load'):
            bad=copy.deepcopy(original);bad[name]['state']='SITE'
            self.assertEqual(R.record_reading(bad,spec(),'same',selection={'quiet':['a']})['state'],'REFUSED')
        for field,value in (('wall_seconds',None),('wall_seconds',float('nan')),('wall_seconds',float('inf')),('wall_seconds',True),('null_after_load',{'state':'SITE'})):
            bad=copy.deepcopy(original);bad['scenes']['burn'][field]=value
            self.assertEqual(R.record_reading(bad,spec(),'same',selection={'quiet':['a']})['state'],'REFUSED')
    @patch.dict("os.environ",{"FIXTURE_quiet":"100","FIXTURE_burn":"101"})
    def test_every_original_map_remains_in_each_null_scope(self):
        configuration=spec();configuration['maps']=[dict(name=name,size=[250,250],biome='fixture',tile_env='FIXTURE_'+name) for name in ('quiet','burn')]
        for scene in configuration['scenes']:scene['map']=scene['name']
        original=self.incomplete();maps={name:dict(name=name,mapId=i+1,tile=i+100,size=[250,250],biome='fixture') for i,name in enumerate(('quiet','burn'))}
        maps['burn__aux']=dict(name='burn__aux',mapId=3,tile=102,size=[250,250],biome='fixture',owner_scene='burn')
        original['saved']['maps']=maps
        primary={'quiet':1,'burn':2};all_ids=dict(primary,burn__aux=3)
        for key in ('null','null_before_save','null_before_first_scene','null_after_final_load'):original[key]['map_ids']=copy.deepcopy(primary if key=='null' else all_ids)
        for scene in original['scenes'].values():scene['null_after_load']['map_ids']=copy.deepcopy(all_ids)
        self.assertEqual(R.record_reading(original,configuration,'same',selection={'quiet':['a']})['state'],'OK')
        for key in ('null_before_save','null_before_first_scene','null_after_final_load'):
            bad=copy.deepcopy(original);bad[key]['map_ids'].pop('burn__aux')
            self.assertEqual(R.record_reading(bad,configuration,'same',selection={'quiet':['a']})['state'],'REFUSED')
        bad=copy.deepcopy(original);bad['saved']['maps']['burn__aux']['mapId']=4
        self.assertEqual(R.record_reading(bad,configuration,'same',selection={'quiet':['a']})['state'],'REFUSED')

    def test_whole_range_is_unchanged(self):
        record=self.incomplete()
        self.assertEqual(R.record_reading(record,spec(),'same')['state'],'REFUSED')
        self.assertEqual(R.record_reading(R.rehearse(Game(),spec(),'same'),spec(),'same')['state'],'OK')
    def test_actual_gate_keeps_authorization_identity_table_and_cross_scene_bars(self):
        record=self.incomplete();record['loaded_mods']={'hash':'actual list'}
        table=dict(tests={key:dict(kind='live_minimal') for key in ('check_a','check_ac')},bars=[dict(id='a',decides=['check_a','check_ac']),dict(id='b',decides=[]),dict(id='c',decides=['check_ac'])])
        scenes=copy.deepcopy(spec()['scenes']);scenes[0]['runs']=['check_a','check_ac'];scenes[1]['runs']=[]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);version=root/'design/concepts/Example/version';version.mkdir(parents=True)
            (version/'live_plan.md').write_text('original plan');(version/'test_table.json').write_text(json.dumps(table))
            with patch.object(L,'config',return_value=spec()),patch.object(LP,'parse',return_value={'scenarios':scenes}),patch.object(L,'input_hash',return_value='same'),patch.object(L,'newest_record',return_value=record),patch.object(L,'saved_file_matches',return_value=True):
                def gate(check):return RC.acceptance_gate(root,'Example',check=check,fast_add=True,fx_stage=lambda m: {'state': 'GREEN', 'why': 'planted: the offline stage check reads GREEN', 'path': ''},fx_plan=lambda mod:dict(state='OK',runs={'check_a':'quiet','check_ac':'quiet'}))
                self.assertEqual(gate('check_a')['state'],RC.GATE_OPEN)
                self.assertEqual(gate('check_ac')['state'],RC.GATE_REFUSED)
                self.assertEqual(L.read_gate(root,'Example')['state'],'REFUSED')
                with patch.object(L,'saved_file_matches',return_value=False):self.assertEqual(gate('check_a')['state'],RC.GATE_REFUSED)
                with patch.object(L,'newest_record',return_value=dict(record,loaded_mods={})):self.assertEqual(gate('check_a')['state'],RC.GATE_REFUSED)
                for check in ('unknown','offline'):
                    self.assertEqual(L.read_gate(root,'Example',check=check)['state'],'REFUSED')
                record['scenes']['burn']['readings']['c']=dict(value='PASS',evidence='actual permitted original native observation')
                self.assertEqual(gate('check_ac')['state'],RC.GATE_OPEN)
                record['fingerprint'] = 'old-global'
                record['scene_fingerprints'] = {'quiet': 'quiet-current', 'burn': 'burn-old'}
                hashes = {'quiet': 'quiet-current', 'burn': 'burn-current'}
                with patch.object(L, 'scene_fingerprints', return_value=hashes):
                    self.assertEqual(gate('check_a')['state'], RC.GATE_OPEN)
                    self.assertEqual(gate('check_ac')['state'], RC.GATE_REFUSED)
                    record['scene_fingerprints']['burn'] = 'burn-current'
                    self.assertEqual(gate('check_ac')['state'], RC.GATE_OPEN)
                record.pop('scene_fingerprints')
                record['fingerprint'] = 'same'
                # The real acceptance entry point gates all scenes of a check's deciding bars.
                x,z,_,_=R.layout(spec()['scenes'])[1]['rect']
                record['null_before_save'].update(state='SITE',interferers=["before downed: ['pawn']"],positions={'pawn':[x+1,z+1]})
                self.assertEqual(gate('check_a')['state'],RC.GATE_OPEN)
                self.assertEqual(gate('check_ac')['state'],RC.GATE_REFUSED)
                record['null_before_save']['state']='PASS'
                with patch.object(RC,'live_gate',return_value=dict(state=RC.GATE_REFUSED,why=['build not complete'],path='finish build')):
                    self.assertEqual(gate('check_a')['state'],RC.GATE_REFUSED)

def t_check_uses_its_own_bars():
    case=CheckAcceptance();case.test_check_uses_its_own_bars();case.test_actual_gate_keeps_authorization_identity_table_and_cross_scene_bars()
def t_whole_fixture_stays_required():
    case=CheckAcceptance();case.test_whole_fixture_stays_required();case.test_every_original_map_remains_in_each_null_scope()
def t_whole_range_is_unchanged():CheckAcceptance().test_whole_range_is_unchanged()
def t_test_check_gate_reads_every_deciding_scene():
    from selftest_range_live import SceneGateTests
    SceneGateTests("test_check_gate_reads_every_deciding_scene").debug()

def main():
    try:
        t_test_check_gate_reads_every_deciding_scene()
        t_check_uses_its_own_bars();t_whole_fixture_stays_required();t_whole_range_is_unchanged()
    except BaseException:
        print('saved check acceptance worst=1 failing group; limit=0; cases=5');raise
    print('saved check acceptance worst=0 faults; limit=0; cases=5');return 0
if __name__=='__main__':raise SystemExit(main())
