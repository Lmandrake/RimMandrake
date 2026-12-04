import json,sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0,"/mnt/d/ClaudeWork/scratch/nswfree/bin")
REPO=Path("/home/mandrake/rm/runs/clones/RIMMANDRAKE_REDRAW_NARROW_BACK_VIEWS_OF_UNKEPT_CREATURES.det")
rows={r["texPath"].split("/")[-1]:r for r in json.load(open("/mnt/d/ClaudeWork/scratch/nsw/free_gate_before.json"))}
T=220; BG=(93,76,62,255)
names=sys.argv[2:]; out=sys.argv[1]
img=Image.new("RGBA",(T*4+15,len(names)*(T+16)),(40,40,40,255)); d=ImageDraw.Draw(img)
for j,n in enumerate(names):
    r=rows[n]; y=j*(T+16); d.text((2,y+2),n+"  S | E | old N | new N (true scale)",fill=(255,255,255,255))
    paths=[r["files"]["south"],r["files"]["east"],r["files"]["north"],REPO/"Transient/nsw_free_candidates"/(r["texPath"]+"_north.png")]
    for k,p in enumerate(paths):
        c=Image.new("RGBA",(T,T),BG)
        try: c.alpha_composite(Image.open(p).convert("RGBA").resize((T,T),Image.LANCZOS))
        except Exception: pass
        img.alpha_composite(c,(k*(T+5),y+14))
img.save(out); print(out)
