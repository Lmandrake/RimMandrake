import json,sys,datetime as dt
from zoneinfo import ZoneInfo
P=ZoneInfo("America/Los_Angeles")
def ts(s): return dt.datetime.fromisoformat(s.replace("Z","+00:00"))
for line in open(sys.argv[1]):
    m, u, p = line.rstrip().split(maxsplit=2); pend={}; out=[]
    for l in open(p,errors="replace"):
        try: d=json.loads(l)
        except: continue
        t=d.get("timestamp"); c=(d.get("message") or {}).get("content")
        if not t or not isinstance(c,list): continue
        for b in c:
            if b.get("type")=="tool_use": pend[b["id"]]=ts(t)
            elif b.get("type")=="tool_result" and b.get("tool_use_id") in pend:
                a=pend.pop(b["tool_use_id"]); z=ts(t)
                if (z-a).total_seconds()>=60: out.append((a.astimezone(P).strftime("%Y%m%dT%H%M%S"),z.astimezone(P).strftime("%Y%m%dT%H%M%S")))
    print(json.dumps({"mod":m,"unit":u,"windows":out}))
