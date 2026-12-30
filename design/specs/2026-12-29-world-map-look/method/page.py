O='../'
P='<b class="p">PAINTING</b>'; R='<b class="r">REAL TEXTURES</b>'
D=[('sat','1. From orbit','A satellite photograph of a real desert world. Fine ridges, real tree cover, thin worn tracks.',True,True),
('lowsun','2. Low sun','A film painting. The sun stands low: warm slopes, long shade, dust in the plains.',True,False),
('relief','3. Painted relief','A museum relief map. Soft light, cool shade, smooth washes of colour.',False,False),
('ink','4. Explorer\'s chart','Pen and watercolour on old paper. Fine lines, faded inks.',False,False)]
V=[('fever','Fever Wood'),('red','The coast of the Scald')]
def fig(n,c): return f'<figure><a href="img/{n}.jpg"><img src="img/{n}.jpg" alt=""></a><figcaption>{c}</figcaption></figure>'
h=['''<!doctype html><html lang="en"><meta charset="utf-8"><title>A better look for the world map</title><meta name="viewport" content="width=device-width">
<style>
:root{color-scheme:dark}body{margin:0;background:#15161a;color:#e8e4da;font:18px/1.5 "Segoe UI",system-ui,sans-serif}
main{max-width:2560px;margin:0 auto;padding:28px 32px 80px}h1{font-size:34px;margin:0 0 6px}h2{font-size:28px;margin:56px 0 6px}h3{font-size:21px;margin:26px 0 10px;color:#cdbf9f}
p{margin:0 0 14px;max-width:1100px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:18px}.why{display:grid;grid-template-columns:repeat(4,1fr);gap:18px}
figure{margin:0 0 18px}img{width:100%;display:block;border-radius:6px}figcaption{padding:8px 2px;font-size:17px;color:#cfcabd}
b.p,b.r,b.t{font-size:13px;letter-spacing:.06em;padding:3px 9px;border-radius:4px;margin-right:8px}b.p{background:#5a4a86}b.r{background:#2f6d4a}b.t{background:#6b3a34}
.pick{border-left:6px solid #e0b04a;padding:14px 20px;background:#23221f;border-radius:6px;margin:14px 0 8px;max-width:1100px}.pick strong{color:#f0c566}
nav a{color:#9fc4e8;margin-right:22px}@media(max-width:1100px){.pair{grid-template-columns:1fr}.why{grid-template-columns:1fr 1fr}}
</style><main><h1>A better look for the world map</h1>
<p>Four directions. Each one shows the same two views as your screen today. Click a picture for full size.</p>
<nav>'''+''.join(f'<a href="#{k}">{t}{" ★" if pk else ""}</a>' for k,t,_,_,pk in D)+'''</nav>
<div class="pick"><strong>★ My pick: 1. From orbit.</strong> It looks like a real planet, and each region still reads at one glance.</div>
<p><b class="p">PAINTING</b> shows the aim. <b class="r">REAL TEXTURES</b> is put together from texture files and your planet\'s own tiles, the way the game draws them. It is not a game screen yet.</p>
<h2>Why today looks cartoonish</h2><div class="why">''']
for n,c in (('mount','Mountains: flat paper facets, two shapes, one stamp per tile. They never join into a range.'),('road','Roads: thick black edges, wide, with sharp corners. Rivers: one flat blue with a hard rim.'),('ground','Ground: a soft two-colour blur with no real land in it, and small clip-art trees on top.'),('icon','Places: the same few outlined pictures, again and again.')): h.append(f'<figure><img src="img/why_{n}.jpg" alt=""><figcaption>{c}</figcaption></figure>')
h.append('</div>')
for k,t,d,real,pk in D:
    h.append(f'<h2 id="{k}">{t}{" ★ my pick" if pk else ""}</h2><p>{d}</p>')
    for v,vn in V:
        h.append(f'<h3>{vn}</h3><div class="pair">'+fig(f'today_{v}','<b class="t">TODAY</b>Your screen on Dec 29.')+fig(f'paint_{k}_{v}',P+'The aim.')+'</div>')
        if real: h.append(fig(f'real_{k}_{v}',R+'What the game could draw, once the new drawing code is written.'))
    if real: h.append(fig(f'tex_{k}',R+'The new textures: Fever Wood, Greentide, Contagion, Stillsand, mountains.'))
    if real: h.append('<p>In the real-texture pictures, Fever Wood, Greentide, Contagion, Stillsand and the mountains have their own new textures. The other regions borrow and recolour, so they are still rough. The two small islands at the top left of Fever Wood are not drawn yet.</p>')
    if k=='ink': h.append('<p>The burnt paper edge is only in the painting. A turning globe has no edge.</p>')
h.append('<h2>What stays the same in all four</h2><p>Your borders, rivers, roads and places stay on their tiles. The marks of the settlements and the names stay. The sea is a separate job, so the real-texture pictures show today\'s sea. Some hills in the west of the coast view are new to the eye only: they are on your map today, hidden behind the lake pictures.</p></main></html>')
open(O+'look.html','w').write('\n'.join(h))
