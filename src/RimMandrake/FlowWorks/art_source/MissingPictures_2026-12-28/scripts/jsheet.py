"""A judge's sheet: top rows close, bottom rows at 64 and 32 px a cell. jsheet.py out.png cols cell id|path@cells[=label]..."""
import sys, json, os
from PIL import Image, ImageDraw, ImageFont
W = os.path.dirname(os.path.abspath(__file__)); T = os.path.expanduser('~/hansolo/runs/FlowWorks-20261218T055626Z/mod/FlowWorks/Textures/')
ix = json.load(open(W + '/final/index.json')); out, cols, cell = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 14); it = []
for a in sys.argv[4:]:
    a, _, lab = a.partition('=')
    if a in ix: it.append((lab or a, Image.open(f"{W}/final/Textures/{ix[a]['file']}").convert('RGBA'), ix[a]['cells']))
    elif '@' in a:
        p, c = a.split('@'); it.append((lab or 'IN GAME: ' + os.path.basename(p), Image.open((p if p[0] == '/' else T + p) + '.png').convert('RGBA'), float(c)))
    else: print('no', a)
rows = -(-len(it) // cols); G = (118, 100, 76)
width = cols * cell
y = rows * (cell + 20)
headings, thumbnails = [], []
for px, title in ((64, 'AT PLAY SIZE, 64 pixels a square, same order'), (32, 'FAR ZOOM, 32 pixels a square')):
    headings.append((y, title))
    y += 24
    x, row_height = 6, 0
    for _, sprite, cells in it:
        w = max(1, int(cells * px))
        h = max(1, int(cells * px * sprite.height / sprite.width))
        if x > 6 and x + w > width:
            x = 6
            y += row_height + 6
            row_height = 0
        thumbnails.append((sprite, (w, h), (x, y)))
        x += w + 12
        row_height = max(row_height, h)
    y += row_height + 8
width = max([width] + [x + w for _, (w, _), (x, _) in thumbnails])
im = Image.new('RGB', (width, y), G)
d = ImageDraw.Draw(im)
for n, (l, s, c) in enumerate(it):
    x, y = n % cols * cell, n // cols * (cell + 20); d.rectangle((x, y, x + cell, y + 19), fill=(25, 25, 25)); d.text((x + 4, y + 2), l[:int(cell / 8.6)], font=F, fill=(255, 255, 255))
    b = s.crop(s.getbbox()); k = min((cell - 10) / b.width, (cell - 10) / b.height); b = b.resize((int(b.width * k), int(b.height * k)), Image.LANCZOS); im.paste(b, (x + (cell - b.width) // 2, y + 20 + (cell - b.height) // 2), b)
for y, title in headings:
    d.rectangle((0, y, im.width, y + 19), fill=(25, 25, 25))
    d.text((4, y + 2), title, font=F, fill=(255, 230, 120))
for sprite, size, position in thumbnails:
    preview = sprite.resize(size, Image.BOX)
    im.paste(preview, position, preview)
im.save(out)
