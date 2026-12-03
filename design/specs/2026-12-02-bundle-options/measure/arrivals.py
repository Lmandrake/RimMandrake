"""Run in the folder that holds all.json (report.py writes it). At each art-bundle launch, count art-group tickets that were open and not parked (wait/block), by mod and by kind.
Kind = the first work verb in the id (RESEAT, RESCALE, SPLIT, REDRAW, ENLARGE, FIX, ...)."""
import os, sys, json, re, collections, datetime
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
sys.path.insert(0, os.path.join(REPO, "src/RimMandrake/rimflow")); import model
ev = sorted(model.read(), key=lambda e: e.get("ts") or "")
VERBS = ["RESEAT","RESCALE","SPLIT","REDRAW","ENLARGE","INSTALL","WAIVE","RETIRE","FIX","CROP","SHRINK","TRIM","REPAINT","RECOLOR","DRAW"]
def kind(i):
    w = i.split("_")
    for v in VERBS:
        if v in w: return v
    return "OTHER"
art = {}   # id -> mod
for e in ev:
    if e.get("event") == "home" and e.get("group") == "art": art[e["id"]] = (e.get("home") or "").replace("mod:","")
def state_at(t):
    st = {}
    for e in ev:
        if (e.get("ts") or "") > t: break
        i = e.get("id")
        if i not in art: continue
        k = e.get("event"); s = st.setdefault(i, dict(open=False, wait=None, block=False, claimed=False))
        if k in ("file","spawn","reopen","raise"): s["open"] = True
        if k in ("close","drop","supersede"): s["open"] = False
        if k == "live" and e.get("result") == "broken": s["open"] = True
        if k == "wait": s["wait"] = e.get("until")
        if k == "unwait": s["wait"] = None
        if k == "block": s["block"] = True
        if k == "unblock": s["block"] = False
    for i in art:
        st.setdefault(i, dict(open=False, wait=None, block=False))
    ready = [i for i, s in st.items() if s["open"] and not s["block"] and not (s["wait"] and s["wait"] > t)]
    parked = [i for i, s in st.items() if s["open"] and (s["block"] or (s["wait"] and s["wait"] > t))]
    return ready, parked
A = json.load(open("all.json"))
launches = sorted({(datetime.datetime.fromtimestamp(r["at"], datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), r["bundle"])
                   for r in A["rows"] if (r["bundle"] or "").startswith("WB-art")})
print("art-group tickets ever homed:", len(art), "kinds:", collections.Counter(kind(i) for i in art).most_common())
for t, b in launches:
    ready, parked = state_at(t)
    bym = collections.Counter(art[i] for i in ready); byk = collections.Counter(kind(i) for i in ready)
    mod = b.split("-")[3]
    print(t[5:16], b[7:40], "ready", len(ready), "parked", len(parked), "| same mod", bym.get(mod,0),
          "| largest mod", bym.most_common(1), "| by kind", dict(byk))
