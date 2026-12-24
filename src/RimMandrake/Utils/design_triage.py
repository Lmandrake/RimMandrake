#!/usr/bin/env python3
"""design_triage.py: one page on which the user goes through many design passes fast, and the server that saves his clicks.

    python3 src/RimMandrake/Utils/design_triage.py add <entry.json>   add (or replace) one design, then build the page
    python3 src/RimMandrake/Utils/design_triage.py build              check designs.json and build the page
    python3 src/RimMandrake/Utils/design_triage.py start              start the server in its own systemd unit
    python3 src/RimMandrake/Utils/design_triage.py answers            what he answered, against my picks

All content is in design/specs/2026-12-23-design-triage/designs.json; an entry is one object of its `designs` list. A
question's `group` is `yours` (on the card), `canon` (folded on the card: a change to his lore, with `no`, what happens
if he refuses) or `settled` (the list at the end). A line break in its `text` or `why` shows. Optional:
  `new`    one line: the card stands at the top, marked New, before those with `start_here`; the last one added stands first;
           the key goes when he has seen it
  `more`   extra pictures, each with a line; one with `question` (the id of a `yours` question of this card) stands at it
  `lists`  a title and [name, line] rows
  `look`   the full page, else look.html
  `links`  a page in another art folder

The page folder (PAGE) stands alone: `build` puts a copy of this file there and the server runs from that copy, so no
clone is held. A reload of the page shows a new build; only a change of this program's server needs a restart. His
answers are in PAGE/answers.json (the state now) and PAGE/answers.log.jsonl (each click). No build writes either file.
"""
import argparse
import datetime
import html
import http.server
import json
import mimetypes
import os
import pathlib
import re
import shutil
import subprocess
import sys
import threading
import urllib.parse

HERE = pathlib.Path(__file__).resolve()
PAGE_NAME = "design-triage-2026-12-23"
DATA = HERE.parents[3] / "design/specs/2026-12-23-design-triage/designs.json" if len(HERE.parents) > 3 else None
PORT = 8797
UNIT = "rm-design-triage"
VERDICTS = ["Love it", "Fine, build it", "Change it", "Talk to me"]
MAX_WORDS = 60          # the user's limit for the idea, the play and the risk of one card, so that a card takes under a minute
MEANING = "A key that is not here was not touched: my pick stands."


def art_root():
    """<agent storage>/art, from the one helper that knows it."""
    helper = pathlib.Path.home() / "dev/Lodestar/bin/lib/agent_storage.py"
    r = subprocess.run([sys.executable, str(helper), "art"], capture_output=True, text=True, timeout=60)
    if r.returncode or not r.stdout.strip():
        raise SystemExit(f"design_triage: agent storage root not read: {r.stderr.strip()}")
    return pathlib.Path(r.stdout.strip())


# ---- the data ------------------------------------------------------------------------------------------------------
def faults(doc, art):
    """Every fault of the data file, as lines; empty = the page can be built."""
    own = {f"{e.get('id')}.{k}" for e in doc["designs"] for k in ("verdict", "note")}     # the keys of the card itself
    out, seen = [], own | {"page.note"}
    for e in doc["designs"]:
        n = e.get("id", "?")
        lost = [k for k in ("id", "name", "folder", "picture", "idea", "play", "risk", "questions") if k not in e]
        if lost:
            out.append(f"{n}: missing {', '.join(lost)}")
            continue
        words = len(f"{e['idea']} {e['play']} {e['risk']}".split())
        if words > MAX_WORDS:
            out.append(f"{n}: idea, play and risk hold {words} words; the limit is {MAX_WORDS}")
        for at in [art / e["folder"] / rel for rel in (e.get("look", "look.html"), *(p["picture"] for p in pictures(e)))] + \
                  [art / k["folder"] / k["file"] for k in e.get("links", [])]:
            if not at.is_file():
                out.append(f"{n}: no file {at}")
        asked = [q["id"] for q in e["questions"] if q.get("group") == "yours"]
        for p in e.get("more", []):
            if "question" in p and p["question"] not in asked:
                out.append(f"{n}: a picture names {p['question']!r}, which is no question in `yours` of this card")
        if any(len(row) != 2 for part in e.get("lists", []) for row in part["rows"]):
            out.append(f"{n}: each row of a list is [name, line]")
        for key in [n] + [q["id"] for q in e["questions"]]:
            if key in seen or not re.fullmatch(r"[a-z0-9_.-]+", key):
                out.append(f"{n}: the id {key!r} is used twice or is not plain")
            seen.add(key)
        for q in e["questions"]:
            if q.get("group") not in ("yours", "canon", "settled"):
                out.append(f"{q['id']}: group must be yours, canon or settled")
            if q.get("group") == "canon" and not q.get("no"):
                out.append(f"{q['id']}: a change to the lore says in `no` what happens if he refuses")
            if not 0 <= q.get("pick", -1) < len(q["options"]) or len(set(q["options"])) < 2:
                out.append(f"{q['id']}: needs two different options and a pick among them")
    return out


def pictures(e):
    """The pictures of one card: the first, then the `more` ones."""
    return [e, *e.get("more", [])]


def folders(doc):
    """Every art folder that the page may serve."""
    return {f["folder"] for e in doc["designs"] for f in [e, *e.get("links", [])]}


def build(doc, page, art):
    from PIL import Image
    bad = faults(doc, art)
    if bad:
        raise SystemExit("design_triage: the page was not built:\n  " + "\n  ".join(bad))
    (page / "img").mkdir(parents=True, exist_ok=True)
    for e in doc["designs"]:
        for i, p in enumerate(pictures(e)):
            im = Image.open(art / e["folder"] / p["picture"]).convert("RGB")
            x0, y0, x1, y1 = p.get("crop") or (0, 0, 1, 1)
            im = im.crop((round(x0 * im.width), round(y0 * im.height), round(x1 * im.width), round(y1 * im.height)))
            im.thumbnail((1300, 1000), Image.LANCZOS)
            im.save(page / "img" / (f"{e['id']}+{i}.jpg" if i else f"{e['id']}.jpg"), quality=88)
    blob = json.dumps(dict(doc, verdicts=VERDICTS), ensure_ascii=False).replace("</", "<\\/")
    text = HTML.replace("@@TITLE@@", html.escape(doc["title"])).replace("@@DATA@@", blob)
    (page / "index.html").write_text(text, encoding="utf-8")
    if HERE.parent != page:
        shutil.copyfile(HERE, page / HERE.name)


# ---- the server ----------------------------------------------------------------------------------------------------
class Answers:
    def __init__(self, page):
        self.path, self.log, self.lock = page / "answers.json", page / "answers.log.jsonl", threading.Lock()

    def read(self):
        """The answers on disk. No file = nothing answered yet; a file that cannot be read raises, never reads empty."""
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8"))["answers"]

    def write(self, key, value):
        at = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        with self.lock:
            a = self.read()
            a.pop(key, None)
            if value:
                a[key] = {"value": value, "at": at}
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"meaning": MEANING, "answers": a}, indent=1, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
            with self.log.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"at": at, "key": key, "value": value}, ensure_ascii=False) + "\n")
        return at


def make_handler(page):
    art, answers = page.parent, Answers(page)

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def send(self, code, body, kind="application/json; charset=utf-8", extra=()):
            body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            for k, v in [("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"), *extra]:
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self):
            path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
            if path == "/answers":
                try:
                    return self.send(200, answers.read())
                except (OSError, ValueError, KeyError) as e:
                    return self.send(500, {"error": f"answers.json could not be read: {e}"})
            if path in ("/", "/index.html"):
                f, root = page / "index.html", page
            elif path.startswith("/img/"):
                f, root = page / path[1:], page / "img"
            elif path.startswith("/art/"):      # only the folders that the data file names
                folder, _, rest = path[5:].partition("/")
                doc = re.search(r'id="DATA">(.*?)</script>', (page / "index.html").read_text(encoding="utf-8"), re.S)
                if folder not in folders(json.loads(doc.group(1))):
                    return self.send(404, {"error": "not a design of this page"})
                f, root = art / folder / rest, art / folder
            else:
                return self.send(404, {"error": "no such page"})
            f = f.resolve()
            if not f.is_relative_to(root.resolve()) or not f.is_file():
                return self.send(404, {"error": "no such file"})
            kind = "text/plain" if f.suffix in (".md", ".py") else mimetypes.guess_type(f.name)[0] or "application/octet-stream"
            kind += "; charset=utf-8" if kind.startswith("text/") else ""
            body = f.read_bytes()
            m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range") or "")
            if m and int(m[1]) < len(body):     # the films of the Stillsand loop only when a range is answered
                a, b = int(m[1]), min(int(m[2] or len(body) - 1), len(body) - 1)
                return self.send(206, body[a:b + 1], kind, [("Content-Range", f"bytes {a}-{b}/{len(body)}")])
            self.send(200, body, kind, [("Accept-Ranges", "bytes")])

        do_HEAD = do_GET

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            origin = self.headers.get("Origin")
            if origin and urllib.parse.urlsplit(origin).netloc != self.headers.get("Host"):
                return self.send(403, {"error": "another site may not write his answers"})
            try:
                d = json.loads(body)
                key, value = d["key"], d["value"]
                if self.path != "/answer" or not re.fullmatch(r"[a-z0-9_.-]+", key) or not isinstance(value, (str, type(None))):
                    raise ValueError("bad key or value")
            except (ValueError, KeyError, TypeError) as e:
                return self.send(400, {"error": str(e)})
            try:
                self.send(200, {"at": answers.write(key, value)})
            except (OSError, ValueError, KeyError) as e:
                self.send(500, {"error": f"not saved: {e}"})
    return Handler


def serve(page, port):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), make_handler(page))
    srv.daemon_threads = True
    print(f"http://localhost:{srv.server_address[1]}/", flush=True)
    srv.serve_forever()


def show_answers(doc, page):
    a = Answers(page).read()
    print(f"{page / 'answers.json'}: {len(a)} answers. {MEANING}")
    for e in doc["designs"]:
        got = [a[e["id"] + s]["value"] for s in (".verdict", ".note") if e["id"] + s in a]
        rows = [(q, a[q["id"]]["value"]) for q in e["questions"] if q["id"] in a]
        print(f"{e['name']}: {' | '.join(got) or 'not touched'}")
        for q, v in rows:
            print(f"   {'AGREES ' if v == q['options'][q['pick']] else 'CHANGED'} {q['text']} -> {v}")
    if "page.note" in a:
        print("On the whole page:", a["page.note"]["value"])


HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>@@TITLE@@</title><style>
:root{--bg:#15171b;--card:#1f2329;--line:#343a43;--ink:#eceae4;--dim:#a9aeb7;--go:#e0a63c;--ok:#5fb98a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.45 "Segoe UI",system-ui,sans-serif}
main{max-width:1500px;margin:0 auto;padding:18px 24px 80px}h1{font-size:28px;margin:0 0 4px}h2{font-size:23px;margin:34px 0 10px}
p{margin:0 0 8px}a{color:#8fc1ff}.dim{color:var(--dim)}
#bar{position:sticky;top:0;z-index:5;background:#101215;border-bottom:1px solid var(--line);padding:7px 24px;display:flex;gap:6px;flex-wrap:wrap;align-items:center;font-size:14px;max-height:134px;overflow-y:auto}
#bar a{color:var(--ink);text-decoration:none;border:1px solid var(--line);border-radius:12px;padding:1px 10px}
#bar a.done{background:#2b5a44;border-color:#2b5a44}#state{margin-left:auto;position:sticky;top:0;color:var(--ok)}#state.bad{color:#fff;background:#a32626;padding:3px 10px;border-radius:4px}
.start{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.start a{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--go);border-radius:6px;padding:10px 14px;color:var(--ink);text-decoration:none}
.start b{display:block;font-size:19px}
#fresh .start a{border-left-color:var(--ok)}#bar a.new{border-color:var(--ok)}.mark.fresh{background:var(--ok)}.q .pic{margin:6px 0 2px}.q .pic img{max-height:440px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;margin:18px 0;padding:14px;display:grid;grid-template-columns:minmax(0,54fr) minmax(0,46fr);gap:18px}.card,#settled{scroll-margin-top:142px}
.card .pic{align-self:start;background:#0c0d0f;border:0;padding:0;cursor:zoom-in;width:100%}.pic img{display:block;width:100%;max-height:min(66vh,620px);object-fit:contain}
.card h3{font-size:24px;margin:0 0 6px}.mark{font-size:14px;color:#15171b;background:var(--go);border-radius:4px;padding:1px 8px;margin-left:10px;font-weight:400;vertical-align:middle;display:inline-block}
.lab{color:var(--dim);font-size:14px;display:block}
.btns{display:flex;flex-wrap:wrap;gap:7px;margin:6px 0}.btns button{font:inherit;font-size:16px;color:var(--ink);background:#2b3038;border:1px solid #4a515c;border-radius:6px;padding:6px 13px;cursor:pointer;text-align:left}
.btns button:hover{border-color:#fff}.btns button.pick{border:1px solid var(--go)}.btns button.pick::after{content:"my pick";font-size:12px;color:var(--go);margin-left:8px}
.btns button.pick.soft{background:#453a22}.btns button.on{background:#2f7d57;border-color:#7fe0b0;color:#fff}.btns button.on::before{content:"\2713  "}.btns button.on.pick::after{color:#d8ffe9}
textarea{width:100%;font:inherit;font-size:16px;background:#14161a;color:var(--ink);border:1px solid #4a515c;border-radius:6px;padding:7px 9px;resize:vertical;min-height:40px}
.left>*+*{margin-top:12px}.left p{margin:4px 0 0}.fold{background:none;margin-top:10px;padding:8px 12px}.fold summary{font-size:17px;color:var(--go)}
.gods{display:grid;grid-template-columns:120px minmax(0,1fr);gap:5px 12px;margin:8px 0 0;font-size:16px}.gods b{color:var(--go);font-weight:600}
.q{border-top:1px solid var(--line);margin-top:10px;padding-top:9px}.q b.t{color:var(--go);font-size:14px;display:block}.q>span{white-space:pre-line}
details{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px}summary{cursor:pointer;font-size:19px}
.s{display:grid;grid-template-columns:150px minmax(0,1fr) minmax(0,1fr);gap:14px;border-top:1px solid var(--line);padding:7px 0;align-items:center}.s .btns{margin:0}.s .btns button{font-size:14px;padding:4px 10px}
li{margin:0 0 7px}#big{position:fixed;inset:0;z-index:9;background:#000d;display:none;overflow:auto;cursor:zoom-out}#big.open{display:block}
#big img{display:block;margin:auto;max-width:100vw;max-height:100vh}#big.real img{max-width:none;max-height:none}#big span{position:fixed;left:14px;top:10px;background:#000c;padding:3px 10px;border-radius:4px}
#big button{position:fixed;right:18px;top:10px;font:inherit;padding:5px 14px;cursor:pointer}
@media(max-width:900px){.card,.start,.s{grid-template-columns:minmax(0,1fr)}main{padding:12px}#bar{max-height:98px;padding:7px 12px}#count,#state{order:-1}.card,#settled{scroll-margin-top:106px}}
</style></head><body><div id="bar"></div><main>
<h1>@@TITLE@@</h1>
<p>Anything you do not touch stays on my pick. Every click and note saves by itself; click a button again to undo it.</p>
<p class="dim">The pictures are drawn plans that show layout and ideas, not finished game art. None of these designs has run in the game yet.</p>
<div id="fresh"></div>
<h2>Start here</h2><div class="start" id="start"></div>
<div id="cards"></div>
<h2 id="settled">Settled without you</h2><details id="sd"><summary></summary><p class="dim">Each line stands as marked. Click another answer to reverse it.</p><div id="srows"></div></details>
<h2>Where designs repeat or collide</h2><ul id="coll"></ul>
<h2>Anything else?</h2><textarea data-key="page.note" placeholder="A note on the whole set"></textarea>
</main><div id="big"><img alt=""><span>Click the picture for full size</span><button>Close</button></div>
<script type="application/json" id="DATA">@@DATA@@</script>
<script>
const D=JSON.parse(document.getElementById('DATA').textContent),$=s=>document.querySelector(s);let A={};
const el=(t,p={},...k)=>{const e=Object.assign(document.createElement(t),p);e.append(...k);return e};
/* saving: the newest value of each key waits in `pending` until the server says that it is on disk */
const LS='design-triage-pending';let pending={},busy=false,last='';try{pending=JSON.parse(localStorage[LS]||'{}')}catch(e){}
function save(k,v){if(v)A[k]={value:v};else delete A[k];pending[k]=v||null;localStorage[LS]=JSON.stringify(pending);paint();push()}
async function push(){if(busy)return;busy=true;let ok=true;
  for(const k of Object.keys(pending)){const v=pending[k];
    try{const r=await fetch('/answer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:k,value:v})});
      if(!r.ok)throw 0;last=new Date().toLocaleTimeString([],{hour:'numeric',minute:'2-digit'});if(pending[k]===v)delete pending[k]}catch(e){ok=false;break}}
  localStorage[LS]=JSON.stringify(pending);busy=false;state(ok);if(Object.keys(pending).length)setTimeout(push,ok?0:3000)}
function state(ok){const s=$('#state');s.className=ok?'':'bad';s.textContent=ok?(last?'Saved '+last:'Saves by itself'):'NOT SAVED: the page lost its server. Your clicks are kept here and I keep trying.'}
const val=k=>A[k]?A[k].value:null;
function buttons(key,opts,pick){const b=el('div',{className:'btns'});b.dataset.key=key;
  opts.forEach((o,i)=>{const x=el('button',{textContent:o,type:'button'});x.dataset.v=o;if(i===pick)x.classList.add('pick');
    x.onclick=()=>save(key,val(key)===o?null:o);b.append(x)});return b}
function note(key,ph){const t=el('textarea',{rows:1,placeholder:ph});t.dataset.key=key;return t}
function wire(t){let h;const go=()=>{clearTimeout(h);if((val(t.dataset.key)||'')!==t.value)save(t.dataset.key,t.value)};t.oninput=()=>{clearTimeout(h);h=setTimeout(go,500)};t.onblur=go}
function paint(){document.querySelectorAll('.btns').forEach(b=>{const v=val(b.dataset.key);b.querySelectorAll('button').forEach(x=>{x.classList.toggle('on',x.dataset.v===v);x.classList.toggle('soft',v===null)})});
  document.querySelectorAll('textarea').forEach(t=>{if(document.activeElement!==t)t.value=val(t.dataset.key)||''});
  D.designs.forEach(d=>{const v=val(d.id+'.verdict');document.getElementById('n-'+d.id).classList.toggle('done',!!v)});
  $('#count').textContent=D.designs.filter(d=>val(d.id+'.verdict')).length+' of '+D.designs.length+' rated'}
function zoom(src){$('#big img').src=src;$('#big').className='open'}
$('#big').onclick=e=>{if(e.target.tagName==='IMG')$('#big').classList.toggle('real');else $('#big').className=''};
addEventListener('keydown',e=>{if(e.key==='Escape')$('#big').className=''});
const fresh=D.designs.filter(d=>d.new),old=D.designs.filter(d=>!d.new),order=[...fresh,...old.filter(d=>d.start_here),...old.filter(d=>!d.start_here)];
if(fresh.length)$('#fresh').append(el('h2',{textContent:'New'}),el('div',{className:'start'},...fresh.map(d=>el('a',{href:'#'+d.id},el('b',{textContent:d.name}),d.new))));
$('#bar').append(el('span',{id:'count'}));
let ns=0;
for(const d of order){const base='/art/'+d.folder+'/';
  $('#bar').append(el('a',{id:'n-'+d.id,className:d.new?'new':'',href:'#'+d.id,textContent:d.name.replace(/^The /,'')}));
  if(d.start_here&&!d.new)$('#start').append(el('a',{href:'#'+d.id},el('b',{textContent:d.name}),d.start_here));
  const left=el('div',{className:'left'}),at={};
  [d,...d.more||[]].forEach((p,i)=>{const b=el('button',{className:'pic',type:'button',title:'Click to enlarge'},el('img',{src:'/img/'+d.id+(i?'+'+i:'')+'.jpg',alt:p.text||d.name}));
    b.onclick=()=>zoom(base+p.picture);const line=i?[b,el('p',{className:'dim',textContent:p.text})]:[b];
    if(p.question)(at[p.question]||=[]).push(...line);else left.append(...line)});
  for(const part of d.lists||[]){const g=el('div',{className:'gods'});for(const [who,what] of part.rows)g.append(el('b',{textContent:who}),el('span',{textContent:what}));
    left.append(el('div',{},el('b',{textContent:part.title}),g))}
  const lore=d.questions.filter(q=>q.group==='canon'),fold=el('details',{className:'fold'},el('summary',{textContent:'What it changes in your lore: '+lore.length+(lore.length===1?' thing':' things')+'. Each stands unless you say no.'}));
  const h=el('h3',{textContent:d.name});if(d.new)h.append(el('span',{className:'mark fresh',textContent:'New'}));if(d.mark)h.append(el('span',{className:'mark',textContent:d.mark}));
  const part=(l,t)=>el('p',{},el('span',{className:'lab',textContent:l}),t);
  const r=el('div',{},h,part('The idea',d.idea),part('What you do',d.play),part('Biggest risk or cost',d.risk),
    buttons(d.id+'.verdict',D.verdicts,-1),note(d.id+'.note','A note, if you want'));
  for(const q of d.questions){if(q.group==='yours')r.append(el('div',{className:'q'},el('b',{className:'t',textContent:'Yours to decide'}),el('span',{textContent:q.text+(q.why?' '+q.why:'')}),...at[q.id]||[],buttons(q.id,q.options,q.pick)));
    else if(q.group==='canon')fold.append(el('div',{className:'q'},el('span',{textContent:q.text+' If you say no: '+q.no}),buttons(q.id,q.options,q.pick)));
    else{ns++;$('#srows').append(el('div',{className:'s'},el('span',{className:'dim',textContent:d.name}),el('span',{textContent:q.text+(q.why?' '+q.why:'')+(q.agreed?' You agreed to this on December 23.':'')}),buttons(q.id,q.options,q.pick)))}}
  if(lore.length)r.append(fold);
  const link=(href,t)=>r.append(el('p',{style:'margin-top:10px'},el('a',{href,target:'_blank',textContent:t})));
  link(base+(d.look||'look.html'),'Open the full page with all its pictures');for(const k of d.links||[])link('/art/'+k.folder+'/'+k.file,k.text);
  $('#cards').append(el('section',{className:'card',id:d.id},left,r))}
$('#bar').append(el('a',{href:'#settled',textContent:'Settled'}),el('span',{id:'state'}));
$('#sd summary').textContent=ns+' smaller questions, each on my pick. Open to check or reverse one.';
(D.collisions.length?D.collisions:['None: no two designs use the same trick or contradict each other.']).forEach(c=>$('#coll').append(el('li',{textContent:c})));
document.querySelectorAll('textarea').forEach(wire);
addEventListener('pagehide',()=>{document.querySelectorAll('textarea').forEach(t=>t.onblur());for(const k in pending)navigator.sendBeacon('/answer',new Blob([JSON.stringify({key:k,value:pending[k]})],{type:'application/json'}))});
async function load(){try{const r=await fetch('/answers');if(!r.ok)throw 0;A=await r.json();for(const k in pending)if(pending[k])A[k]={value:pending[k]};else delete A[k];state(true);paint();push()}catch(e){state(false);setTimeout(load,3000)}}
paint();load();
</script></body></html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["add", "build", "start", "serve", "answers"])
    ap.add_argument("entry", nargs="?", help="add: a JSON file that holds one design")
    ap.add_argument("--data", type=pathlib.Path, default=DATA)
    ap.add_argument("--page", type=pathlib.Path)
    ap.add_argument("--port", type=int, default=PORT)
    a = ap.parse_args(argv)
    page = (a.page or art_root() / PAGE_NAME).resolve()
    if a.cmd == "serve":
        return serve(page, a.port)
    if a.cmd == "start":
        return subprocess.run(["systemd-run", "--user", "--collect", f"--unit={UNIT}", "-p", "Restart=on-failure",
                               sys.executable, str(page / HERE.name), "serve", "--page", str(page), "--port", str(a.port)], timeout=60).returncode
    doc = json.loads(a.data.read_text(encoding="utf-8"))
    if a.cmd == "answers":
        return show_answers(doc, page)
    if a.cmd == "add":
        if not a.entry:
            ap.error("add needs the entry file")
        new = json.loads(pathlib.Path(a.entry).read_text(encoding="utf-8"))
        ids = [e["id"] for e in doc["designs"]]
        if new.get("id") in ids:
            doc["designs"][ids.index(new["id"])] = new
        else:       # a new card stands before the older new ones; the page keeps the order of the data file
            doc["designs"].insert(0 if new.get("new") else len(ids), new)
    build(doc, page, page.parent)       # refuses a faulty entry before the data file changes
    if a.cmd == "add":
        a.data.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    qs = [q for e in doc["designs"] for q in e["questions"]]
    print(f"built {page / 'index.html'}: {len(doc['designs'])} designs, "
          f"{sum(q['group'] == 'yours' for q in qs)} questions in yours, {sum(q['group'] == 'canon' for q in qs)} lore changes, "
          f"{sum(q['group'] == 'settled' for q in qs)} settled")


if __name__ == "__main__":
    sys.exit(main())
