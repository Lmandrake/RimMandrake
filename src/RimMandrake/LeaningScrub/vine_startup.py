"""Gated same-build native restart for the two Dripping startup arms.

Called only by the saved-range live pass, never during offline checks. Uses
the existing named-game process guards and Scene load/rearm lifecycle. No
deploy, ModsConfig change, scene/cast staging, focus or timer write occurs.
"""
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
for folder in (ROOT/'src/RimMandrake/Utils',ROOT/'src/RimMandrake/rimflow'):
 if str(folder) not in sys.path:sys.path.insert(0,str(folder))


def need(value,message):
 if not value:raise ValueError(message)


def digest(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as stream:
  for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()


def gate():
 import report_cards
 # makes_save: the restart is a step of range_live's run, whose door already applied the standing-save reason; it builds no map
 value=report_cards.live_gate(str(ROOT),'LeaningScrub',makes_save=True)
 need(value['state']=='OPEN','live gate closed before actual Dripping restart')
 return value


def stop_order():
 import control
 code,text=control.hook()
 need(code==0 and not text,'control order before Dripping restart: '+text)


def local_host(session):
 import game_names
 # Exact native process ownership cannot be checked through a different
 # machine's local taskkill. The SteveDesktop lane runs this on SteveDesktop.
 need(game_names.letter(session.game)==session.letter,'named native game is not on this actual host/letter')


def bind_aliases(session):
 import scene_names
 scene_names._bind(session,session._receipt('vine.startup.rebind'),list(session._aliases))


def startup_faults(packet,enabled,pid,mvid):
 bad=[]
 try:
  need(packet.get('schema')==1 and packet.get('source')=='native_dripping_startup' and packet.get('complete') is True and packet.get('failure') is None,'actual constructor stamp absent/incomplete')
  s=packet['startup'];need(s['process']==pid,'constructor stamp belongs to another native process')
  need(s['engine_startup'] is True and s['writes_before']==0 and packet['current_writes']==0,'settings write or lazy helper substituted for engine startup')
  need(s['master'] is True and s['regrow'] is enabled,'native startup did not read the requested serialized switches')
  need(s['assembly_mvid']==mvid,'native startup changed the published implementation')
  rows=s['defs'];need(isinstance(rows,list) and rows and len({r['id'] for r in rows})==len(rows),'startup extension definition census missing/duplicated')
  need(any(r['id']=='RM_DrippingVenomvine' for r in rows),'native startup has no original Dripping definition')
  for row in rows:
   need(type(row['requested']) in (float,int) and row['requested']>0,'actual extension reset growth unread')
   need(row['after']==(row['requested'] if enabled else 0),'startup Apply result differs from the actual loaded extension')
 except (KeyError,TypeError,ValueError) as error:bad.append(str(error))
 return bad


def restart(session,name,path,ops=None):
 """Restart exactly the current process, then load unchanged saved originals."""
 gate();stop_order();local_host(session)
 required=('_end_hand','_identify','_load','_settle','_arm','_receipt','range_restore_scene')
 need(all(callable(getattr(session,k,None)) for k in required) and session._insession is True and not session.closed,'actual active Scene lifecycle unavailable')
 need(not session._calmed,'Dripping restart refuses a borrowed calm; saved range must use its explicit actor fixtures')
 path=Path(path).resolve();need(path.is_file() and path.stem==name,'actual original native save bytes absent')
 sha=digest(path);before=copy.deepcopy(session.build)
 need(before.get('pid')==session.pid and type(session.pid) is int,'native loaded process identity unread')
 if ops is None:import game_instance as ops
 processes=ops.procs(session.game)
 need(len(processes)==1 and processes[0]['pid']==session.pid and processes[0].get('start'),'named process list differs from the loaded bridge')
 wanted=session.W.wanted(['LeaningScrub'])
 # The restart and load drop the range pins: the mark holds the driver's renewal until the restore arms them again.
 session.range_quiet_down=name
 session._end_hand('close',session.id);session._insession=False;session.hand=None
 session.bridge.close();session.bridge=None
 # Closing the hand can wait for a judge while a STOP arrives.
 stop_order()
 rc,stopped=ops.stop(name=session.game,pid_=processes[0]['pid'],expected_start=processes[0]['start'],purpose='Dripping same-build startup contract',force=False,wait_s=ops.STOP_WAIT_S)
 need(rc==0 and not ops.alive([processes[0]['pid']]),'native process did not stop cleanly: '+str(stopped))
 stop_order()
 rc,launched=ops.launch(name=session.game,wait=True,front=None)
 need(rc==0,'native process did not start behind windows: '+str(launched))
 fresh=ops.procs(session.game)
 need(len(fresh)==1 and type(fresh[0].get('pid')) is int and fresh[0].get('start'),'fresh named native process identity unread')
 need(fresh[0]!=processes[0],'same native process cannot decide a fresh startup')
 rec=session._receipt('vine.startup.restart');session._identify({'did':[]},wanted,name,rec)
 after=copy.deepcopy(session.build)
 need(ops.procs(session.game)==fresh and after.get('pid')==session.pid==fresh[0]['pid'],'new bridge does not match the measured fresh native process')
 need({k:v for k,v in before.items() if k!='pid'}=={k:v for k,v in after.items() if k!='pid'},'native restart changed loaded list/build/companion')
 need(digest(path)==sha,'original native save changed while restarting')
 session._load({'did':[]},name,rec);session._settle({'did':[]},name)
 need(session.fixture.get('sha256')==sha,'native load did not read the unchanged original saved range')
 session._arm({'did':[]},session.contract,rec)
 # Process restart erases the static all-map environment/needs pins. Reapply
 # the actual range driver callback before any caller may advance a clock.
 restored=session.range_restore_scene();session.range_quiet_down=None
 bind_aliases(session)
 return dict(before=before,after=after,save=str(path),sha256=sha,process_start=processes[0]['start'],process_identity_before=processes[0],process_identity_after=fresh[0],stopped=stopped,launched=launched,range_restore=restored,
             provenance='actual named-process stop/start; same immutable build/list and unchanged saved-original bytes; native Scene reidentify/load/settle/rearm')
