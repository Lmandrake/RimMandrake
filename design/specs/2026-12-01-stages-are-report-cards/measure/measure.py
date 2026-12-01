import json,re,datetime as dt,sys
def P(s): return dt.datetime.fromisoformat(s)
PST=dt.timezone(dt.timedelta(hours=-8))
VERS=[('GimmeSomeSlack','design/concepts/GimmeSomeSlack/version/stage_record_0.2.0.json','2026-11-23T02:24:00-08:00','2026-11-24T15:02:00-08:00'),
      ('Pyrelands','design/concepts/Pyrelands/version/stage_record.json','2026-11-26T13:25:00-08:00','2026-11-29T18:06:00-08:00'),
      ('FlowWorks','design/concepts/FlowWorks/version/stage_record_0.1.0.json','2026-11-14T23:49:00-08:00','2026-11-29T15:16:00-08:00')]
verbose='-v' in sys.argv
for mod,rec,a,b in VERS:
    A,B=P(a),P(b)
    runs=[]
    for l in open(f'design/concepts/{mod}/version/run_spend.jsonl'):
        if not l.strip(): continue
        r=json.loads(l); end=P(r['at'])
        m=re.search(r'-(\d{10})$',r['unit'])
        start=dt.datetime.fromtimestamp(int(m.group(1)),PST) if m else end-dt.timedelta(seconds=r['wall_s'])
        if end<A or start>B: continue
        runs.append(dict(unit=r['unit'],stage=r['stage'],stages=r['stages'],start=start,end=end,wall=r['wall_s'],tok=r['tokens'],src=r['source']))
    runs.sort(key=lambda r:r['start'])
    d=json.load(open(rec)); moves=[m for m in d['moves'] if A<=P(m['at'])<=B]
    print(f'===== {mod} {d["version"]}: runs {len(runs)}, moves {len(moves)}, span {(B-A).total_seconds()/3600:.1f} h, run wall sum {sum(r["wall"] for r in runs)/3600:.1f} h')
    multi=[r for r in runs if len(set(r['stages']))>1]
    print('  runs that span >1 stage:',len(multi))
    gaps=[]
    for m in moves:
        t=P(m['at'])
        live=[r for r in runs if r['start']<=t<=r['end']+dt.timedelta(seconds=60)]
        nxt=[r for r in runs if r['start']>t]
        n=nxt[0] if nxt else None
        g=(n['start']-t).total_seconds()/60 if n else None
        # the run that made the move: live at t
        mover=live[-1]['unit'][-40:] if live else 'UNMEASURED'
        moverend=(live[-1]['end']-t).total_seconds()/60 if live else None
        gaps.append(g)
        print(f"  {m['at'][:16]} {m['from']:>16} -> {m['to']:<15} by {m['by']:<9} mover={mover} mover_ends_after={moverend if moverend is None else round(moverend,1)}m next_start_after={None if g is None else round(g,1)}m next={(n['unit'][-45:]+' '+n['stage']) if n else None}")
    if verbose:
        for r in runs: print('     ',r['start'].strftime('%m-%d %H:%M'),r['end'].strftime('%H:%M'),f"{r['wall']/60:6.0f}m",r['stage'],r['unit'][13:])
