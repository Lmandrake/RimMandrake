"""Per detached run: context and cost curve from its Claude session transcript.
usage: python3 sess.py <runs.json> > sess_out.json   (reads ~/.claude/projects/*/<session>.jsonl)"""
import json, sys, os, glob, re
W={"in":1,"cw5":1.25,"cw1":2,"cr":0.05,"out":5}   # Opus 5.5 weighted_v2 (models.json: 4/5/8/0.20/20 per MTok over 4)
WS={k:v/2 for k,v in W.items()}                    # Sonnet 5.5 is half
TOUCH=re.compile(r"art\.py|artledger|art_eval|artpipe|\.png|facing_|truth\(|tweak|deploy_custom_mods|winbuild")
rows=json.load(open(sys.argv[1]))["rows"]
idx={}
for p in glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl")):
    idx[os.path.basename(p)[:-6]]=p
out={}
for r in rows:
    s=r.get("session"); p=idx.get(s or "")
    if not p: continue
    seen=set(); cum=0; ctxs=[]; first=None; t0=None; images=0; compacts=0; touch=None
    w=WS if (r.get("model")=="sonnet") else W
    for line in open(p,errors="replace"):
        try: e=json.loads(line)
        except Exception: continue
        ts=e.get("timestamp")
        if t0 is None and ts: t0=ts
        if e.get("type")=="system" and "compact" in json.dumps(e)[:400].lower(): compacts+=1
        if e.get("type")=="user":
            c=(e.get("message") or {}).get("content")
            if isinstance(c,list):
                for b in c:
                    if isinstance(b,dict) and b.get("type")=="tool_result" and isinstance(b.get("content"),list):
                        images+=sum(1 for x in b["content"] if isinstance(x,dict) and x.get("type")=="image")
        if e.get("type")!="assistant": continue
        m=e.get("message") or {}
        u=m.get("usage") or {}
        mid=m.get("id")
        if mid and mid not in seen:
            seen.add(mid)
            cc=u.get("cache_creation") or {}
            c5=cc.get("ephemeral_5m_input_tokens",0); c1=cc.get("ephemeral_1h_input_tokens",0)
            if not cc: c5=u.get("cache_creation_input_tokens",0)
            ctx=u.get("input_tokens",0)+u.get("cache_read_input_tokens",0)+u.get("cache_creation_input_tokens",0)
            cum+=u.get("input_tokens",0)*w["in"]+c5*w["cw5"]+c1*w["cw1"]+u.get("cache_read_input_tokens",0)*w["cr"]+u.get("output_tokens",0)*w["out"]
            ctxs.append((ts,ctx,cum))
        if touch is None:
            for b in (m.get("content") or []):
                if isinstance(b,dict) and b.get("type")=="tool_use" and TOUCH.search(json.dumps(b.get("input"))):
                    touch=(ts,cum,len(ctxs),ctxs[-1][1] if ctxs else None); break
    if not ctxs: continue
    out[r["unit"]]=dict(t0=t0, start_ctx=ctxs[0][1], peak_ctx=max(c for _,c,_ in ctxs), end_ctx=ctxs[-1][1],
        main_w=round(cum), msgs=len(ctxs), images=images, compacts=compacts,
        touch_ts=touch and touch[0], touch_w=touch and round(touch[1]), touch_msg=touch and touch[2], touch_ctx=touch and touch[3], ctx_series=[c for _,c,_ in ctxs], w_series=[round(w) for _,_,w in ctxs], tend=ctxs[-1][0])
json.dump(out,sys.stdout)
print(len(out),"sessions read",file=sys.stderr)
