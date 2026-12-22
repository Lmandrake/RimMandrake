"""Owner-attended Crown flight collection on the sealed original sidecar.

The ordinary vine reader never calls this. --with-owner takes the owner's
actual words through the existing Scene authority path. No cast, destination,
flight flag, cooldown or gameplay outcome is created by the collector.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import vine_rooms_range as V

ROOT=Path(__file__).resolve().parents[3]


def faults(data):
 bad=[];frames=data.get('frames') or [];expected=set(data.get('originals') or [])
 if not frames or not expected or data.get('packet',{}).get('complete') is not True:return ['original owner Crown channels incomplete']
 busy=data['busy'];first={}
 for frame in frames:
  crowns=[plant for plant in frame['plants'] if 'crown' in plant]
  if not crowns:bad.append('original Crown stand missing')
  for plant in crowns:
   c=plant['crown'];members=c['members']
   if {p['id'] for p in members}!=expected:bad.append('original Crown actors changed')
   held=sum(p['member'] and (p['resident'] or p['heading']) for p in members)
   if held>c['cap']:bad.append('native residents plus in-transit candidates exceed the loaded cap')
   b=next((p for p in members if p['id']==busy),None)
   if b is None:bad.append('original busy candidate missing')
   else:
    key=(b.get('job'),b.get('job_id'));first.setdefault('busy',key)
    if key!=first['busy']:bad.append('native Crown replaced the original forced busy job')
  if frame['map']!=frames[0]['map'] or frame['tick']<frames[0]['tick']:bad.append('original owner map/clock changed')
 sends=[e for e in data['packet']['events'] if e.get('kind')=='native_crown_send' and e.get('accepted') is True]
 if not sends:bad.append('no actual original Crown send was accepted')
 for e in sends:
  old=e['before']['plant'];c=old['crown'];actor=next((p for p in c['members'] if p['id']==e['actor']),None)
  held=sum(p['member'] and (p['resident'] or p['heading']) for p in c['members'])
  if e.get('natural') is not True or e['actor'] not in expected or e['actor']==busy or actor is None or actor.get('member') is not True or actor.get('idle') is not True or actor.get('resident') is not False or actor.get('heading') is not False or held>=c['cap']:bad.append('Crown send bypassed the actual native idle/cap gate')
  if e.get('job')!='Goto' or e.get('after',{}).get('grounded') is not False:bad.append('Crown send did not actually launch its original actor')
  target=e.get('target')
  if not isinstance(target,list) or len(target)!=2 or sum((a-b)**2 for a,b in zip(target,old['at']))>(c['settle_radius']+1.)**2:bad.append('actual Crown flight target is outside the original stand region')
 arrived=False
 for e in sends:
  for frame in frames:
   if frame['tick']<=frames[0]['tick']:continue
   for plant in frame['plants']:
    if plant['id']==e['plant'] and any(p['id']==e['actor'] and p['resident'] for p in plant['crown']['members']):arrived=True
 if not arrived:bad.append('no actually sent original settled beside its attributed Crown')
 return sorted(set(bad))


def collect(session,seal):
 import loaded_map_flights as F
 from scene import cond as c
 V.need(bool(session.with_owner),'actual owner attendance is required before any Crown flight clock')
 ids=seal['residents']+seal['idle']+[seal['busy']];p=V.Port(session,[0,0,250,250]);frames=[];traces=[];captures=[]
 expected={(seal['map'],identity) for identity in ids}
 def play(until,limit):
  V.need(set(F.unsafe(F.census(p)))==expected,'another loaded flyer is outside the owner Crown contract')
  tracks=[c.track('thing:'+identity,'Flying') for identity in ids]+[c.track('thing:'+identity,'Position') for identity in ids]
  run=session.run(until=until,limit=limit,speed='Normal',record=tracks)
  V.need(run.why=='hit' and 0<=run.tick-run.tick_from<=limit and limit<=6000,'actual owner Crown clock incomplete/overran')
  V.need(Path(run.trace).is_file(),'actual owner native per-tick flight trace absent');traces.append(run.trace)
  frames.append(V.forms(p));return run
 with p.settings(modEnabled=True,crownMobEnabled=True,runwayBloomEnabled=False),p.hazards(contactVenomEnabled=False):
  with V.capture(p,'vine_crown_owner_originals',ids+[seal['plant']]):
   before=V.forms(p);V.need(before['map']==seal['map'] and before['tick']==seal['tick'],'owner did not load the sealed original Crown clock/map')
   V.need(before['assembly_mvid']==seal['frame']['assembly_mvid'],'owner Crown observer/build changed from original staging')
   frames.append(before);count=before['counts']['crown_send'];p.call('jawa/weather_set',weather='RM_Stall',lockWeather=True)
   play(c.value('static:'+V.FORM_EDGE,'CrownSendCount')>count,6000)
   captures.append(session.shot(tuple(seal['rect']),name='crown_actual_native_launch',zoom=24))
   # Actual per-tick traces remain separate from these temporal native frames.
   # Twenty-four250tick samples cover one declared6000tick settling phase.
   for _ in range(24):play(250,250)
   captures.append(session.shot(tuple(seal['rect']),name='crown_actual_stall_cloud',zoom=24))
   p.call('jawa/weather_set',weather='Clear',lockWeather=True);play(250,250)
   captures.append(session.shot(tuple(seal['rect']),name='crown_actual_returning_wind',zoom=24))
  packet=V.observation(p,'Events')
 pictures=[]
 for shot in captures:
  path=Path(shot.path).resolve();V.need(path.is_file() and shot.fresh is True,'actual owner Crown capture absent/stale')
  pictures.append(dict(path=str(path),tick=shot.tick,size=shot.size,fresh=shot.fresh))
 data=dict(originals=ids,busy=seal['busy'],frames=frames,packet=packet,traces=traces,captures=pictures,manifest=seal)
 data['faults']=faults(data);data['worst']=len(data['faults']);data['limit']=0;data['cases']=len(frames)
 print('native owner Crown worst='+str(data['worst'])+'; limit=0; cases='+str(data['cases']),flush=True)
 return data


def main(argv=None):
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--game',required=True);ap.add_argument('--manifest',required=True);ap.add_argument('--with-owner',required=True);args=ap.parse_args(argv)
 import vine_startup as S
 S.gate();S.stop_order();V.need(args.with_owner.strip(),'quote his actual attendance words')
 seal=json.loads(Path(args.manifest).read_text());V.need(seal.get('removed_from_main') is True and seal.get('capture_stopped') is True,'original sidecar lifecycle is incomplete')
 current=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip();V.need(current==seal['published_sha'],'same published original Crown build is required')
 contract=json.loads((ROOT/'design/concepts/LeaningScrub/version/judge_look_scenes.json').read_text())
 V.need('sc_crown' in contract['scenes'],'committed original Crown look contract is required before owner flight')
 from scene import open as open_scene
 with open_scene(args.game,needs={'mods':['LeaningScrub'],'map':seal['save']},with_owner=args.with_owner) as session:
  try:
   V.need(session.fixture.get('sha256')==seal['sha'],'owner sidecar native bytes changed')
   data=collect(session,seal);path=(Path(session.run_dir)/'crown_owner_native.json').resolve();path.write_text(json.dumps(data,sort_keys=True,indent=2,default=str)+'\n');print(str(path),flush=True)
   # The fresh reader sees committed contract + native scene/captures. The
   # builder's numerical reading never supplies that reader's verdict.
   judged=subprocess.run([sys.executable,str(ROOT/'src/RimMandrake/rimflow/judge_beside.py'),'look','LeaningScrub','live_game','--sha',current,'--scene','sc_crown','--no-restage','the owner-attended Crown flight lives in this process: no command stages it again'],cwd=ROOT)
   return 1 if data['faults'] else judged.returncode
  finally:
   # Owner scene/judge finish before the original full flyer-free range is
   # restored. Never leave an inactive live flyer behind for another range.
   sha,why=session._fixture_sha(seal['restore_save']);V.need(sha==seal['restore_sha'],'original full-range restore bytes changed: '+str(why))
   if session._insession:session._end_hand('close',session.id);session._insession=False
   session._load({'did':[]},seal['restore_save'],session._receipt('crown.owner.restore'))
   session._settle({'did':[]},seal['restore_save']);session._arm({'did':[]},session.contract,session._receipt('crown.owner.restore.arm'))
   import loaded_map_flights as F
   F.require_clear(V.Port(session,[0,0,250,250]))


if __name__=='__main__':raise SystemExit(main())
