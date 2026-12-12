"""Integrity reader for original wind audio. Listening is a sealed live verdict.

No energy threshold claims audibility: nonzero PCM only establishes the capture
is not digital silence. The listener judges beds, transitions and mixer controls.
"""
import hashlib
import json
from pathlib import Path
import sys
import wave

ROOT=Path(__file__).resolve().parents[3]
ORDINARY=('clear_day','clear_night','fog_day','fog_night')
ARMS=ORDINARY+('stall','gale','return_clear','return_fog')+tuple(n+'_'+c for n in ORDINARY for c in ('muted','restored'))


def require(ok, why):
    if not ok:raise ValueError(why)


def manifest_sha256(packet):
    """Bind the program's sealed listening record to exact clips and time intervals.

    The pass driver supplies this through run_look(pass_evidence=...) after copying
    the original WAVs into evidence_files. The seal covers this additional field.
    """
    raw=json.dumps(sorted(packet['clips'],key=lambda c:c['arm']),sort_keys=True,separators=(',',':')).encode()
    return hashlib.sha256(raw).hexdigest()


def sealed(packet):
    path=str(ROOT/'src/RimMandrake/rimflow')
    if path not in sys.path:sys.path.insert(0,path)
    import judge_beside as J
    for r in J.read_sealed_verdicts(str(ROOT),'LeaningScrub'):
        passed={p.get('clause') if isinstance(p,dict) else p for p in r.get('passed',[])}
        if (J.valid_seal(r) and not r.get('void') and r.get('kind')=='live_game' and r.get('scene')=='sc_wind_audio'
            and r.get('audio_manifest_sha256')==manifest_sha256(packet)
            and r.get('look_id')==packet['look_id'] and r.get('scene_fp')==packet['scene_fp']
            and {'wind_audio','wind_sound'}.issubset(r.get('scope') or [])
            and {'wind_audio','wind_sound'}.issubset(passed)
            and J.picture_look_valid(r,packet['build'],packet['mod_list_hash'])):
            return True
    return False


def evaluate(path):
    result=dict(outcome='UNMEASURED',worst=None,limit=0,cases=0)
    if not path:return dict(result,why='no LSCRUB_WIND_AUDIO_EVIDENCE; recorded audio and live listening verdict required')
    try:
        path=Path(path);p=json.loads(path.read_text())
        require(p['scene']=='sc_wind_audio' and all(isinstance(p[k],str) and p[k].strip() for k in
                ('build','mod_list_hash','look_id','scene_fp')), 'missing scene/build/list/look identity')
        clips=p['clips']
        require(isinstance(clips,list) and len(clips)==len(ARMS) and {c['arm'] for c in clips}==set(ARMS), 'missing or duplicate audio regimes')
        intervals={};sources=set();bad=[]
        for c in clips:
            source=(path.parent/c['file']).resolve()
            require(source.is_relative_to(path.parent.resolve()) and source!=path.resolve(), 'audio path escapes packet')
            require(source not in sources, 'same WAV reused for different regimes')
            sources.add(source)
            raw=source.read_bytes();digest=hashlib.sha256(raw).hexdigest()
            require(digest==c['sha256'], 'changed original recording')
            with wave.open(str(source),'rb') as w:
                width=w.getsampwidth();frames=w.getnframes();channels=w.getnchannels();rate=w.getframerate()
                require(w.getcomptype()=='NONE' and width in (1,2,3,4) and channels>0 and rate>0 and frames>0, 'unreadable PCM recording')
                require(isinstance(c['recording'],str) and c['recording'].strip() and
                        type(c['start_frame']) is int and type(c['end_frame']) is int and
                        c['start_frame']>=0 and c['end_frame']-c['start_frame']==frames, 'unreadable capture interval')
                intervals.setdefault((c['recording'],rate),[]).append((c['start_frame'],c['end_frame']))
                pcm=w.readframes(frames)
                require(len(pcm)==frames*channels*width, 'truncated audio recording')
                silent=not any(b!=128 for b in pcm) if width==1 else not any(pcm)
            if silent and not c['arm'].endswith('_muted') and c['arm']!='stall':bad.append(c['arm']+': digital silence')
        for spans in intervals.values():
            spans.sort()
            require(all(a[1]<=b[0] for a,b in zip(spans,spans[1:])), 'same recording interval reused for different regimes')
        result.update(worst=len(bad),cases=len(clips))
        if bad:return dict(result,outcome='FAIL',why='; '.join(bad))
        if not sealed(p):return dict(result,why='no matching explicit sealed listening PASS for wind_audio and wind_sound')
        return dict(result,outcome='PASS',why='original audio plus matching sealed listening verdict')
    except (OSError,ValueError,KeyError,TypeError,AttributeError,ImportError,wave.Error,EOFError) as exc:
        return dict(result,why='unreadable audio evidence: '+str(exc))
