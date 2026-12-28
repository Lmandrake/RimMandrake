"""jcut(raw, path, pred): delete the items of the object/array at path (keys) for which pred(key_or_index, value); keeps every other byte"""
import json,re
D=json.JSONDecoder(); W=re.compile(r'\s*')
def ws(s,i): return W.match(s,i).end()
def items(s,i):
    """-> [(key, start, valstart, end)] of the container at i, and its close index"""
    o=s[i]; i=ws(s,i+1); out=[]; n=0
    while s[i] not in ']}':
        st=i
        if o=='{': k,i=D.raw_decode(s,i); i=ws(s,i); assert s[i]==':'; i=ws(s,i+1)
        else: k=n
        vs=i; v,i=D.raw_decode(s,i); out.append((k,st,vs,i,v)); n+=1; i=ws(s,i)
        if s[i]==',': i=ws(s,i+1)
    return out,i
def find(s,path):
    i=ws(s,0)
    for p in path:
        it,_=items(s,i); i=next(x[2] for x in it if x[0]==p)
    return i
def jcut(s,path,pred):
    i=find(s,path); it,close=items(s,i); n=0
    keep=[x for x in it if not pred(x[0],x[4])]; gone=[x for x in it if pred(x[0],x[4])]
    for x in sorted(gone,key=lambda x:-x[1]):
        idx=it.index(x); 
        if idx+1<len(it): a,b=x[1],it[idx+1][1]          # through to the next item
        elif idx>0: a,b=it[idx-1][3],x[3]                 # last: from the previous item's end
        else: a,b=x[1],x[3]
        # when following items were already cut, the last kept item leaves a trailing comma: fixed below
        s=s[:a]+s[b:]; it=items_safe(s,i)
        n+=1
    return s,[x[0] if not isinstance(x[4],dict) else (x[4].get('key') or x[4].get('name') or x[0]) for x in gone]
def items_safe(s,i):
    return items(s,i)[0]
def cutfile(p,path,pred):
    raw=open(p,encoding='utf-8').read(); s,g=jcut(raw,path,pred); json.loads(s); open(p,'w',encoding='utf-8').write(s); return g
