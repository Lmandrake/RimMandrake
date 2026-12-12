"""Living whole-scene log window and same-list preflight control noise.

DrainLog's real reader returns the retained Log.Messages buffer and totalInBuffer
(JawaBenchTerrainTools.cs). It has no cursor: retained BEGIN/END markers and a
complete unfiltered read are the evidence that no part of this window was lost.
Baseline errors are recorded as control noise, never subtracted from new errors.
"""
import time

class LogError(RuntimeError):pass

def _must(value,what):
    if not isinstance(value,dict) or value.get('success') is False:raise LogError(what+' unreadable: '+repr(value))
    return value

def _read(session):
    first=_must(session.call('jawa/drain_log',limit=1),'log count')
    total=first.get('totalInBuffer')
    if type(total) is not int or total<0:raise LogError('log count absent')
    # Ask for the full buffer, not a guessed fixed-size tail. A concurrent roll
    # or growth is diagnosed rather than interpreted as silence.
    got=_must(session.call('jawa/drain_log',limit=max(1,total)),'complete log')
    rows=got.get('messages');now=got.get('totalInBuffer')
    if type(now) is not int or not isinstance(rows,list) or len(rows)!=now:
        raise LogError('log buffer changed or was truncated while reading')
    if any(not isinstance(r,dict) or not isinstance(r.get('text'),str) or not r.get('type') for r in rows):
        raise LogError('log row unreadable')
    return rows

def _errors(rows):return [r['text'] for r in rows if r['type'] in ('Error','Exception')]
def _owned(text):return '[RM LeaningScrub]' in text or 'RimMandrake.LeaningScrub' in text

class Guard:
    def __init__(self,t,scene):
        self.t=t;self.session=t.session;self.scene=scene;self.finished=False;self.error=None
        self.control=_errors(_read(self.session))
        key='LSCRUB_SCENE_LOG_'+str(time.time_ns())
        self.start=key+'_BEGIN';self.end=key+'_END'
        self._mark(self.start)
        if not any(r['text']==self.start for r in _read(self.session)):
            raise LogError('living log start marker was not retained')
    def _mark(self,text):
        _must(self.session.call('jawa/static_call',type='Verse.Log',method='Warning',args=text),'living log marker')
    def finish(self):
        if self.finished:
            if self.error:raise self.error
            return
        self.finished=True
        try:
            self._mark(self.end);rows=_read(self.session)
            begins=[i for i,r in enumerate(rows) if r['text']==self.start]
            ends=[i for i,r in enumerate(rows) if r['text']==self.end]
            if len(begins)!=1 or len(ends)!=1 or ends[0]<=begins[0]:raise LogError('log window lost or duplicated a living sentinel')
            window=rows[begins[0]+1:ends[0]];errors=_errors(window);owned=[e for e in errors if _owned(e)]
            evidence={'scene':self.scene,'control_errors':self.control,'window_errors':errors,
                      'owned_errors':owned,'tap_loss':0,'cases':len(window),'limit':0,'worst':len(owned)}
            self.t._record('whole-scene log window and same-list control',evidence)
            print('scene log worst=%d owned errors; limit=0; cases=%d'%(len(owned),len(window)))
            if owned:raise LogError('owned errors in '+self.scene+': '+repr(owned))
        except LogError as error:
            self.error=error
            raise
