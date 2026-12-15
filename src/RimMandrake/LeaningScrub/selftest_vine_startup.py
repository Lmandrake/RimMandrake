"""Startup lifecycle protocol controls; never opens a game."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import vine_startup as S


class Startup(unittest.TestCase):
 def test_restart_inside_the_rehearse_that_makes_the_standing_save_is_not_refused_for_its_absence(self):
  """Steve3, 2026-12-14: the Dripping restart runs inside rehearse LeaningScrub, which passed range_live's door with
  makes_save=True; asking again without it refused 'has no standing save' before the rehearse could make that save.
  The restart loads the saved original and builds no map. A gate closed for another reason still stops it."""
  import report_cards
  seen=[]
  def gate(root,mod,**kw):
   seen.append(kw);return dict(state='OPEN' if kw.get('makes_save') else 'REFUSED',why=['no standing save'])
  with patch.object(report_cards,'live_gate',side_effect=gate):S.gate()
  self.assertTrue(seen[0].get('makes_save'))
  with patch.object(report_cards,'live_gate',return_value=dict(state='REFUSED',why=['offline card open'])):
   with self.assertRaises(Exception):S.gate()

 def test_native_constructor_stamp_refuses_write_alias_wrong_mode_and_build(self):
  stamp=dict(schema=1,source='native_dripping_startup',complete=True,failure=None,current_writes=0,startup=dict(process=44,engine_startup=True,writes_before=0,master=True,regrow=True,assembly_mvid='native',defs=[dict(id='RM_DrippingVenomvine',after=.3,requested=.3)]))
  self.assertEqual(S.startup_faults(stamp,True,44,'native'),[])
  for mutate in (lambda p:p['startup'].update(engine_startup=False),lambda p:p.update(current_writes=1),lambda p:p['startup'].update(writes_before=1),lambda p:p['startup'].update(process=43),lambda p:p['startup'].update(regrow=False),lambda p:p['startup'].update(master=False),lambda p:p['startup'].update(assembly_mvid='changed'),lambda p:p['startup']['defs'][0].update(after=0)):
   bad=copy.deepcopy(stamp);mutate(bad);self.assertTrue(S.startup_faults(bad,True,44,'native'))

 def test_restart_uses_exact_original_process_and_save_without_deploy_or_cast(self):
  for fault in (None,'gate_closed','order_during_close','pid','pid_reused','bridge_pid','after_start_missing','after_extra','after_changed','build','save','stop','launch','foreign','restore_absent'):
   with self.subTest(fault=fault),tempfile.TemporaryDirectory() as tmp:
    save=Path(tmp)/'original.rws';save.write_bytes(b'original native save')
    calls=[];marks=[];build=dict(pid=44,list='same',dlls={'LeaningScrub':{'mvid':'native'}},version='1.7',mods=10,companion={'mvid':'bridge'})
    class Session:
     id='original.session';game='ArchSmall';letter='b';key='archmagi.b';_insession=True;_calmed=False;contract=None;closed=False;pid=44;range_quiet_down=None
     def __init__(self):self.build=copy.deepcopy(build);self.bridge=SimpleNamespace(close=lambda:calls.append('bridge.close'));self.W=SimpleNamespace(wanted=lambda mods:[('LeaningScrub','actualpid','part',[])])
     def _end_hand(self,*args):calls.append('close')
     def _receipt(self,name):return SimpleNamespace(could_not_look=[])
     def _identify(self,p,w,name,r):calls.append('identify');self.pid=44 if fault in ('pid','pid_reused') else 46 if fault=='bridge_pid' else 45;self.build=dict(copy.deepcopy(build),pid=self.pid);self.build['list']='changed' if fault=='build' else 'same'
     def _load(self,p,name,r):calls.append('load');marks.append(self.range_quiet_down);self.fixture=dict(name=name,sha256='wrong' if fault=='save' else S.digest(save))
     def _settle(self,p,name):calls.append('settle')
     def _arm(self,p,c,r):calls.append('arm');self._insession=True
     def range_restore_scene(self):calls.append('restore');marks.append(self.range_quiet_down);return {'restored':'all-owned-originals'}
    class Ops:
     STOP_WAIT_S=120
     def __init__(self):self.reads=0
     def procs(self,name):
      self.reads+=1
      if self.reads==1 or fault=='pid':return [{'pid':44,'start':'native.start'}]
      row=dict(pid=44 if fault=='pid_reused' else 45,start=None if fault=='after_start_missing' else 'changed.start' if fault=='after_changed' and self.reads>=3 else 'new.start')
      return [row,dict(pid=46,start='other.start')] if fault=='after_extra' else [row]
     def stop(self,**a):calls.append(('stop',a));return (1 if fault=='stop' else 0,'native stop')
     def alive(self,pids):return []
     def launch(self,**a):calls.append(('launch',a));return (1 if fault=='launch' else 0,'native launch')
    session=Session()
    if fault=='restore_absent':session.range_restore_scene=None
    ops=Ops()
    def check_order():
     if fault=='order_during_close' and 'close' in calls:
      raise ValueError('STOP during hand close')
    with (
     patch.object(S,'gate',return_value={'state':'OPEN'},side_effect=ValueError('gate closed') if fault=='gate_closed' else None),
     patch.object(S,'stop_order',side_effect=check_order),
     patch.object(S,'local_host',side_effect=ValueError('foreign') if fault=='foreign' else None),
     patch.object(S,'bind_aliases',side_effect=lambda s:calls.append('bind')),
    ):
     if fault=='gate_closed':
      with self.assertRaisesRegex(ValueError,'gate closed'):S.restart(session,'original',save,ops=ops)
      self.assertEqual(calls,[])
      self.assertEqual(ops.reads,0)
     elif fault=='order_during_close':
      with self.assertRaisesRegex(ValueError,'STOP during hand close'):S.restart(session,'original',save,ops=ops)
      self.assertIn('close',calls)
      self.assertEqual(calls,['close','bridge.close'])
     elif fault not in (None,'pid_reused'):
      with self.assertRaises(ValueError):S.restart(session,'original',save,ops=ops)
     else:
      proof=S.restart(session,'original',save,ops=ops);self.assertEqual(proof['before']['pid'],44);self.assertEqual(proof['after']['pid'],44 if fault=='pid_reused' else 45)
      self.assertEqual(proof['process_identity_after'],dict(pid=44 if fault=='pid_reused' else 45,start='new.start'))
      stop=next(c[1] for c in calls if isinstance(c,tuple) and c[0]=='stop')
      self.assertEqual(stop,dict(name='ArchSmall',pid_=44,expected_start='native.start',purpose='Dripping same-build startup contract',force=False,wait_s=120))
      self.assertEqual([c for c in calls if isinstance(c,str)],['close','bridge.close','identify','load','settle','arm','restore','bind'])
      self.assertEqual(save.read_bytes(),b'original native save')
      # a renewal due inside the restart and load read the dropped pins as expired (Steve1 rehearsal 49, 2026-12-13)
      self.assertEqual(marks,['original','original']);self.assertIsNone(session.range_quiet_down)
  result=self._outcome.result;worst=len(result.failures)+len(result.errors)
  print('native startup transport worst='+str(worst)+' false restart/stamp accepts; limit=0; cases=24')


if __name__=='__main__':unittest.main()
