#!/usr/bin/env python3
"""make_page.py: the owner's two-minute eye test, one HTML file with the real game pictures inside.

    python3 src/RimMandrake/Utils/item_size/make_page.py <page_scenes folder> <scenes folder, scored> <out.html>

The pictures of `shoot.py --page` stand at one picture pixel for one screen pixel, also on a screen that Windows enlarges. He clicks each
thing that he sees, then asks for all the answers at the end; the end gives what he found at each size beside what the judges found.
"""
import argparse
import base64
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seen_number import FLOOR  # noqa: E402

BORING = ("Knife", "Pistol", "Hammer")
WORD = {"Knife": "knife", "Pistol": "pistol", "Hammer": "hammer", "Glow": "glowing crystal", "Grub": "grub", "Plate": "meal tray"}
LIGHT = {"day": "by day", "shade": "under a roof", "dark": "at night"}


def build(scenes: Path, judged: Path) -> str:
    rows = json.loads((scenes / "manifest.json").read_text())
    order = ["sand", "rough stone", "tiled floor", "flagstone", "dark soil"]
    rows.sort(key=lambda r: order.index(r["ground"]))
    judges = {}
    for s in json.loads((judged / "scored.json").read_text()):
        if s["ppc"] == 38 and s["item"] in BORING:
            c = judges.setdefault(s["feet"], [0, 0])
            c[0] += s["seen"]
            c[1] += 1
    data = [{"where": "%s, %s" % (r["ground"], LIGHT[r["light"]]), "w": r["size"][0], "h": r["size"][1],
             "src": "data:image/png;base64," + base64.b64encode((scenes / r["file"]).read_bytes()).decode(),
             "items": [{"n": WORD[i["item"]], "b": i["item"] in BORING, "f": i["feet"], "u": i["u"], "v": i["v"]} for i in r["items"]]} for r in rows]
    return PAGE.replace("@DATA@", json.dumps(data)).replace("@JUDGES@", json.dumps({"%g" % k: round(100 * v[0] / v[1]) for k, v in judges.items()})).replace("@FLOOR@", str(FLOOR))


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><title>How small can an item be and still be seen?</title>
<style>
body{background:#161513;color:#e9e4d8;font:17px/1.45 "Segoe UI",sans-serif;margin:0 0 60px;padding:18px 22px}
h1{font-size:25px;margin:0 0 6px}h2{font-size:20px;margin:34px 0 8px}p{margin:6px 0;max-width:1000px}
.s{position:relative;cursor:crosshair;display:block}.s img{display:block;position:absolute;inset:0;width:100%;height:100%}
.m{position:absolute;border-radius:50%;transform:translate(-50%,-50%);pointer-events:none;box-sizing:border-box}
.c{width:26px;height:26px;border:2px solid #ffd54a}.r{width:44px;height:44px;border:3px solid}
.l{position:absolute;transform:translate(-50%,24px);font-size:14px;background:#000c;padding:1px 6px;border-radius:4px;white-space:nowrap;pointer-events:none}
button{font:inherit;background:#e0a83c;color:#1a1408;border:0;border-radius:6px;padding:9px 18px;margin:10px 12px 0 0;cursor:pointer}button:disabled{opacity:.4;cursor:default}
table{border-collapse:collapse;margin:12px 0}td,th{padding:7px 16px;border-bottom:1px solid #4a453b;text-align:right}th:first-child,td:first-child{text-align:left}
.f td{background:#4b3a12;font-weight:600}
</style>
<h1>How small can an item be and still be seen?</h1>
<p>Five real pictures of the game, drawn as large as your game window draws them at its normal zoom. <b>Click each thing that somebody could pick up, and each small creature.</b>
Look as you look in play: about 15 seconds for each picture, and do not hunt. Stone chunks, pebbles, plants, people, the wall and the table do not count. A second click on a mark takes the mark away. One button after the last picture shows all the answers.</p>
<div id="all"></div><button id="go">Show all the answers</button><div id="end"></div>
<script>
const D=@DATA@,J=@JUDGES@,FLOOR=@FLOOR@,px=1/window.devicePixelRatio,feet=f=>f+(f==1?' foot':' feet'),pc=q=>Math.round(100*q[0]/q[1])+'%';
const add=(p,c,x,y,t)=>{const e=document.createElement('div');e.className=c;e.style.left=x*px+'px';e.style.top=y*px+'px';if(t)e.textContent=t;p.append(e);return e};
D.forEach((d,k)=>{d.clicks=[];
 const h=document.createElement('h2');h.textContent='Picture '+(k+1)+' of '+D.length+': '+d.where;
 const s=d.s=document.createElement('div');s.className='s';s.style.width=d.w*px+'px';s.style.height=d.h*px+'px';
 const i=document.createElement('img');i.src=d.src;i.draggable=false;s.append(i);d.t=document.createElement('p');
 s.onclick=e=>{if(d.done)return;const r=s.getBoundingClientRect(),x=(e.clientX-r.left)/px,y=(e.clientY-r.top)/px;
  const near=d.clicks.find(c=>Math.hypot(c.x-x,c.y-y)<16);if(near){near.e.remove();d.clicks=d.clicks.filter(c=>c!==near);return}
  d.clicks.push({x,y,e:add(s,'m c',x,y)})};
 document.getElementById('all').append(h,s,d.t)});
const hits=(a,b)=>a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom;
function answer(d){d.done=true;d.s.style.cursor='default';
 const pairs=[];d.items.forEach(it=>d.clicks.forEach(c=>{const q=Math.hypot(c.x-it.u,c.y-it.v);if(q<40)pairs.push([q,it,c])}));
 pairs.sort((a,b)=>a[0]-b[0]).forEach(([q,it,c])=>{if(!it.hit&&!c.used){it.hit=true;c.used=true;c.e.remove()}});
 const taken=d.items.map(it=>{it.r=add(d.s,'m r',it.u,it.v);it.r.style.borderColor=it.hit?'#63d471':'#ff6b57';return it.r.getBoundingClientRect()});
 d.items.forEach(it=>{const l=add(d.s,'l',it.u,it.v,it.n+', '+feet(it.f));l.style.color=it.hit?'#9df0a8':'#ffb3a8';
  for(const at of ['translate(-50%,24px)','translate(-50%,calc(-100% - 24px))','translate(26px,-50%)','translate(calc(-100% - 26px),-50%)','translate(-10%,24px)','translate(-90%,24px)','translate(-10%,calc(-100% - 24px))','translate(-90%,calc(-100% - 24px))']){
   l.style.transform=at;const r=l.getBoundingClientRect();if(!taken.some(q=>hits(q,r)))break}
  taken.push(l.getBoundingClientRect())});
 const n=d.items.filter(it=>it.hit).length,no=d.clicks.length-n;
 d.t.textContent='You found '+n+' of '+d.items.length+'. Green ring: you found it. Red ring: you missed it.'+(no?' Yellow ring: your mark on nothing ('+no+').':'')}
document.getElementById('go').onclick=e=>{e.target.disabled=true;D.forEach(answer);
 const c={},o={};D.forEach(d=>d.items.forEach(it=>{const q=it.b?(c[it.f]??=[0,0]):(o[it.n+', '+feet(it.f)]??=[0,0]);q[0]+=!!it.hit;q[1]++}));
 const sizes=Object.keys(c).map(Number).sort((a,b)=>a-b);
 let mine=null;for(const f of sizes.slice().reverse()){if(c[f][0]/c[f][1]>=.8)mine=f;else break}
 document.getElementById('end').innerHTML='<h2>Your eye beside the judges</h2><p>This table counts only the dark, dull items: knife, pistol, hammer. The judges are AI models (Claude and Gemini) that read pictures. Together they looked for about 75 dull items at each size in other pictures of the same kind, with no hint and no clock. You had 5 at each size, so one item moves your number by 20 points.</p><table><tr><th>drawn length</th><th>you found</th><th>the judges found</th></tr>'+
 sizes.map(f=>'<tr'+(f==FLOOR?' class="f"':'')+'><td>'+feet(f)+(f==FLOOR?' (the proposed floor)':f==1?' (your guess)':'')+'</td><td>'+c[f][0]+' of '+c[f][1]+' ('+pc(c[f])+')</td><td>'+J[f]+'%</td></tr>').join('')+
 '</table><p>Small bright items, drawn at a small true size: '+Object.entries(o).map(([n,q])=>n+': you found '+q[0]+' of '+q[1]).join('; ')+'.</p>'+
 '<p><b>'+(mine===null?'You missed two or more of the five dull items even at 3 feet, so by your eye the floor is above 3 feet.':'By your eye the floor is '+feet(mine)+': from that size up you found at least 4 of 5 at every size.')+'</b></p>'+
 '<p>The proposal: a dull item is never drawn shorter than '+feet(FLOOR)+' (0.30 of a square; a person is 1.15 squares tall). At 1.25 feet the judges still missed about one dull item in seven; '+feet(FLOOR)+' is the first size at which they found more than nine in ten. '+
 'An item that stands out keeps its true size. Nothing is drawn smaller than it truly is. Insects that are meant to be tiny stay tiny.</p>'+
 '<p>To decide, tell me one number in feet. '+(mine===FLOOR?'Your eye and the judges agree on <b>'+FLOOR+'</b>.':'The judges say <b>'+FLOOR+'</b>; your eye says <b>'+(mine===null?'more than 3':mine)+'</b>. Your eye counts more than theirs, but it had only 5 items at each size, so its bar here is 4 of 5; by that bar the judges would say 1.25. Any number is a good answer.')+'</p>';
 document.getElementById('end').scrollIntoView({behavior:'smooth'})}
</script></html>"""

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("page_scenes", "scenes", "out"):
        ap.add_argument(name, type=Path)
    o = ap.parse_args()
    o.out.write_text(build(o.page_scenes, o.scenes), encoding="utf-8")
    print(o.out)
