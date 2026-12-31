#!/usr/bin/env python3
"""looks.py: draw the same three screens in the three looks. python3 looks.py [A B C] [droids bills bar]

The words and the layout are code (HTML, the game's own Arial); only materials are pictures. skin.css decides how each part looks.
"""
import os, subprocess, sys
S = '/mnt/d/ClaudeWork/rimmandrake/scratch/jawa-ui'
OUT = S + '/out/'
CH = os.path.expanduser('~/.cache/ms-playwright/chromium_headless_shell-1254/chrome-headless-shell-linux64/chrome-headless-shell')
NAME = {'A': 'wall', 'B': 'panel', 'C': 'scope'}


def P(x, y, w, h, inner='', cls='', st=''):
    return f'<div class="p {cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{st}">{inner}</div>'


def T(x, y, w, s, cls='', st=''):
    return f'<div class="p t {cls}" style="left:{x}px;top:{y}px;width:{w}px;{st}">{s}</div>'


def I(src, x, y, w, h, cls='', st=''):
    return f'<img class="p {cls}" src="../assets/{src}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{st}">'


def M(src, x, y, w, h, color='var(--ink)', st=''):
    """A picture used as a stencil: only its shape, in one colour of the look."""
    return P(x, y, w, h, '', 'ico', f'-webkit-mask-image:url(../assets/{src});background:{color};{st}')


def BTN(x, y, w, h, label, kind=''):
    return P(x, y, w, h, label, 'btn ' + kind)


def LAMP(x, y, n, c=''):
    return P(x, y, n, n, '', 'lamp ' + c)


def SVG(w, h, inner, st=''):
    return f'<svg class="p" width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="left:0;top:0;pointer-events:none;{st}">{inner}</svg>'


TARGET = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2" fill="currentColor"/><path d="M12 1v5M12 18v5M1 12h5M18 12h5"/></svg>'

BURST = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M2 22L10 14M12 2v6M22 12h-6M19.5 4.5l-4.5 4.5M5 9l3 1M15 19l-1-3"/><circle cx="12" cy="12" r="2.4" fill="currentColor"/></svg>'

DEFS = '''<svg width="0" height="0" style="position:absolute"><defs>
<filter id="chalk" x="-3%" y="-3%" width="106%" height="106%"><feTurbulence type="fractalNoise" baseFrequency="0.75" numOctaves="2" seed="4" result="n"/>
<feDisplacementMap in="SourceGraphic" in2="n" scale="1.6" result="d"/><feColorMatrix in="n" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 -3.2 2.75" result="m"/>
<feComposite in="d" in2="m" operator="in"/></filter>
<filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs></svg>'''


def rr(x, y, w, h, r):
    return f'M{x + r},{y}H{x + w - r}Q{x + w},{y} {x + w},{y + r}V{y + h - r}Q{x + w},{y + h} {x + w - r},{y + h}H{x + r}Q{x},{y + h} {x},{y + h - r}V{y + r}Q{x},{y} {x + r},{y}Z'


def chalk(x, y, w, h, d=9, r=20, tabs=True, badge=False, sw=3.2, opening=0):
    """The chalk outline round a plate, as on the red wall of reference 1: a rounded line, a pill tab above and below, a slashed badge."""
    X, Y, W, H = x - d, y - d, w + 2 * d, h + 2 * d
    cx = X + W / 2
    g = 44 if tabs else 0
    if tabs:
        top = f'M{cx - g},{Y}H{X + r}Q{X},{Y} {X},{Y + r}V{Y + H - r}Q{X},{Y + H} {X + r},{Y + H}H{cx - g}'
        top += f'M{cx + g},{Y}H{X + W - r}Q{X + W},{Y} {X + W},{Y + r}V{Y + H - r}Q{X + W},{Y + H} {X + W - r},{Y + H}H{cx + g}'
        s = f'<path d="{top}" fill="none" stroke="#f2ede1" stroke-width="{sw}" stroke-linecap="round"/>'
        s += f'<rect x="{cx - 30}" y="{Y - 4}" width="60" height="8" rx="4" fill="#f2ede1"/><rect x="{cx - 30}" y="{Y + H - 4}" width="60" height="8" rx="4" fill="#f2ede1"/>'
    elif opening:
        s = f'<path d="M{X + opening},{Y}H{X + W - r}Q{X + W},{Y} {X + W},{Y + r}V{Y + H - r}Q{X + W},{Y + H} {X + W - r},{Y + H}H{X + r}Q{X},{Y + H} {X},{Y + H - r}V{Y + r}" fill="none" stroke="#f2ede1" stroke-width="{sw}" stroke-linecap="round"/>'
    else:
        s = f'<path d="{rr(X, Y, W, H, r)}" fill="none" stroke="#f2ede1" stroke-width="{sw}"/>'
    if badge:
        bx, by = X + 120, Y + H - 15
        s += f'<path d="M{bx + 8},{by}h18l8,15l-8,15h-18l-8,-15z" fill="#f2ede1"/><path d="M{bx + 10},{by + 22}l6,-14M{bx + 18},{by + 22}l6,-14" stroke="#7b2a23" stroke-width="3.4"/>'
    return f'<g filter="url(#chalk)" opacity=".93">{s}</g>'


def trace(pts, dots=(), sw=1.5, col='#e3e7e6', op=.9):
    s = f'<polyline points="{" ".join(f"{a},{b}" for a, b in pts)}" fill="none" stroke="{col}" stroke-width="{sw}" opacity="{op}"/>'
    for a, b in dots:
        s += f'<circle cx="{a}" cy="{b}" r="2.6" fill="{col}" opacity="{op}"/>'
    return s


def rings(cx, cy, r, col='#ffab2b'):
    """The dial rings of the old tactical screen (reference 3): circles, a tick ring, cross lines."""
    s = f'<g fill="none" stroke="{col}" filter="url(#glow)">'
    s += f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke-width="1.3" opacity=".8"/><circle cx="{cx}" cy="{cy}" r="{r * .72}" stroke-width="1" opacity=".42"/>'
    s += f'<circle cx="{cx}" cy="{cy}" r="{r + 9}" stroke-width="5" stroke-dasharray="2 5" opacity=".5"/>'
    s += f'<path d="M{cx - r - 16},{cy}H{cx + r + 16}M{cx},{cy - r - 16}V{cy + r + 16}" stroke-width=".8" opacity=".35"/></g>'
    return s


# ---------------------------------------------------------------- window chrome, per look
def window(look, W, H, inner, adobe=False):
    """A window whose content is W x H. Returns (html, total width, total height)."""
    if look == 'A':
        f = 0
        bolts = ''.join(P(x, y, 11, 11, '', 'bolt') for x, y in ((7, 7), (W - 18, 7), (7, H - 18), (W - 18, H - 18)))
        return P(0, 0, W, H, inner + bolts, 'win'), W, H
    if look == 'B':
        m = 30 if adobe else 0
        f = 21
        c = 26
        clip = lambda k: f'clip-path:polygon(0 0,calc(100% - {k}px) 0,100% {k}px,100% 100%,{k}px 100%,0 calc(100% - {k}px));'
        TW, TH = W + 2 * f, H + 2 * f
        body = P(0, 0, TW, TH, '', 'frame', clip(c))
        body += P(f - 3, f - 3, W + 6, H + 6, '', 'gap', clip(c - 5))
        body += P(f, f, W, H, inner, 'face', clip(c - 7))
        body += P(TW - 16, 27, 9, 9, '', 'screw') + P(6, TH - 36, 9, 9, '', 'screw') + P(6, 6, 9, 9, '', 'screw') + P(TW - 15, TH - 15, 9, 9, '', 'screw')
        if adobe:
            return P(0, 0, TW + 2 * m, TH + 2 * m, P(m, m, TW, TH, body), 'adobe'), TW + 2 * m, TH + 2 * m
        return P(0, 0, TW, TH, body), TW, TH
    f = 20
    TW, TH = W + 2 * f, H + 2 * f
    body = P(0, 0, TW, TH, '', 'house', 'border-radius:30px')
    body += P(f, f, W, H, inner + P(0, 0, W, H, '', 'scan', 'border-radius:16px'), 'glass', 'border-radius:16px;overflow:hidden')
    body += ''.join(P(x, y, 10, 10, '', 'screw') for x, y in ((9, 26), (TW - 19, 26), (9, TH - 36), (TW - 19, TH - 36)))
    if adobe:
        m = 30
        wires = I('wires.png', TW - 330, -52, 520, 146, '', 'transform:rotate(9deg);filter:drop-shadow(0 6px 5px rgba(0,0,0,.8)) brightness(.9)')
        return P(0, 0, TW + 2 * m, TH + 2 * m, P(m, m, TW, TH, body) + wires, 'console', 'overflow:hidden'), TW + 2 * m, TH + 2 * m
    return P(0, 0, TW, TH, body), TW, TH


def plate(look, x, y, w, h, inner='', outline=True, badge=False, tabs=True):
    s = P(x, y, w, h, inner, 'plate')
    return s


# ---------------------------------------------------------------- screen 1: the Droids first page
CHART = ('<svg width="172" height="176" viewBox="0 0 172 176" fill="none" stroke="#49d6cf" stroke-width="1" opacity=".55">'
         + ''.join(f'<path d="M{x},0V176"/>' for x in range(22, 172, 32)) + '<path d="M0,60H172M0,128H172" opacity=".6"/>'
         + '<ellipse cx="86" cy="96" rx="78" ry="30"/><ellipse cx="86" cy="96" rx="46" ry="70" transform="rotate(24 86 96)" opacity=".7"/>'
         + '<circle cx="150" cy="40" r="5" stroke="#e8f6f4" stroke-width="1.6"/><path d="M4,4h14M4,4v14M168,172h-14M168,172v-14" stroke-width="1.6"/></svg>')
CONSOLE = (''.join(f'<i style="left:{8 + i * 15}px;top:6px;width:9px;height:16px;background:{"#f4f2ea" if i in (1, 2, 5) else "#0c0d0f"}"></i>' for i in range(7))
           + ''.join(f'<i style="left:{128 + i * 13}px;top:9px;width:8px;height:4px;border-radius:2px;background:{"#ffd45a" if i not in (2, 6) else "#3a3320"};box-shadow:{"0 0 5px #ffc83a" if i not in (2, 6) else "none"}"></i>' for i in range(8))
           + ''.join(f'<i style="left:{128 + i * 13}px;top:17px;width:8px;height:4px;border-radius:2px;background:#0c0d0f"></i>' for i in range(8)))
BENCHES = {
    'A': P(288, 568, 252, 40, LAMP(16, 14, 12, 'w') + LAMP(38, 14, 12, 'y') + T(64, 9, 190, '1 of 2 benches is free', '', 'font-size:16px'), 'label'),
    'B': LAMP(296, 583, 11, 'w') + LAMP(316, 583, 11, 'y') + T(340, 578, 300, '1 of 2 benches is free', '', 'font-size:16px'),
    'C': LAMP(296, 583, 11, 'w') + LAMP(316, 583, 11, 'y') + T(340, 578, 300, '1 of 2 benches is free', '', 'font-size:16px'),
}


def droids(look):
    W, H = 1282, 642
    s = ''
    sx, sy, sw, sh = 22, 64, 900, 470          # the shop picture
    px, py, pw, ph = 941, 64, 319, 470         # the new droid side
    line = {'A': '#f2ede1', 'B': '#e3e7e6', 'C': '#ffab2b'}[look]
    if look == 'A':
        s += T(40, 26, 400, 'WHO NEEDS YOU', 'cap') + T(px + 16, 26, 300, 'A NEW DROID', 'cap')
    elif look == 'B':
        s += T(28, 26, 400, 'WHO NEEDS YOU', 'cap') + T(px + 6, 26, 300, 'A NEW DROID', 'cap')
    else:
        s += T(30, 26, 400, 'WHO NEEDS YOU', 'cap') + T(px + 8, 26, 300, 'A NEW DROID', 'cap')
    s += T(520, 24, 400, '<span class="acc b">2 d 6 h</span> before Mara leaves', 'r', 'font-size:16px')
    # the shop
    scene = I('bay.png', -18, -28, 936, 527)
    scene += I('d_ASP7.png', 165, 68, 150, 351, 'spr') + I('p_griz_cut.png', 318, 204, 126, 205, 'spr')
    scene += I('d_SalvageAssist.png', 430, 172, 200, 238, 'spr') + I('d_Treadwell.png', 690, 215, 178, 199, 'spr')
    s += P(sx, sy, sw, sh, scene, 'scene')
    # call-outs: a ring at the part, a thin leader to the plate with the droid's name (the cutaway plan of the R2 unit)
    marks = [(322, 322, '2', 'y', 322), (198, 318, '1', 'rd', 198), (563, 360, '1', 'y', 563), (818, 431, '1', 'rd', 818)]
    lead = ''
    for bx, by, n, c, lx in marks:
        col = {'y': '#ffc24a', 'rd': '#ff5a44'}[c] if look != 'C' else {'y': '#ffab2b', 'rd': '#ff4a36'}[c]
        lead += f'<polyline points="{bx},{by + 14} {lx},484" fill="none" stroke="{col}" stroke-width="1.6" opacity=".95"/><circle cx="{lx}" cy="484" r="3" fill="{col}"/>'
    s += SVG(W, H, lead, 'filter:drop-shadow(0 1px 1px rgba(0,0,0,.8))')
    for bx, by, n, c, lx in marks:
        s += P(bx - 14, by - 14, 28, 28, n, 'badge ' + c, 'font-size:16px')
    tug = T(14, 9, 40, '<span class="b">Tug</span>', '', 'font-size:16.5px') + LAMP(52, 13, 12, 'rd') + T(74, 9, 100, '<span class="bad">1 arm short</span>', '', 'font-size:16.5px')
    tug += LAMP(176, 13, 12, 'y') + T(198, 9, 110, '<span class="acc">Mara\'s quote</span>', '', 'font-size:16.5px')
    s += P(140, 486, 304, 40, tug, 'label')
    for lx, lw, name, what, c in ((452, 210, 'Red', 'Pick a drive', 'y'), (700, 204, 'Wed', 'Needs a cell', 'rd')):
        inner = LAMP(14, 13, 12, c) + T(38, 9, lw - 44, f'<span class="b">{name}</span>&ensp;<span class="{"bad" if c == "rd" else "acc"}">{what}</span>', '', 'font-size:16.5px')
        s += P(lx, 486, lw, 40, inner, 'label')
    # the new droid side
    side = T(0, 9, pw, '3 heads wait for a body', 'c', 'font-size:15.5px')
    heads = (('head_asp.png', 20, 78, 54), ('head_sal.png', 114, 92, 50), ('head_r2.png', 220, 84, 47))
    if look == 'A':
        for src, hx, hw, hh in heads:
            side += I(src, hx, 92 - hh, hw, hh, 'spr')
        side += P(12, 92, pw - 24, 7, '', '', 'background:linear-gradient(180deg,#9d9a8d,#55534b);border-radius:2px;box-shadow:0 3px 5px rgba(0,0,0,.7)')
        side += P(26, 99, 6, 10, '', '', 'background:#3b3a35') + P(pw - 32, 99, 6, 10, '', '', 'background:#3b3a35')
        side += LAMP(53, 104, 10, 'y') + LAMP(155, 104, 10, '') + LAMP(257, 104, 10, '')
    else:
        for i, (src, hx, hw, hh) in enumerate(heads):
            cx = 14 + i * 99
            side += P(cx, 34, 93, 72, I(src, (93 - hw * .84) / 2, (72 - hh * .84) / 2 + 2, hw * .84, hh * .84, 'spr'), 'well' if i else 'well selcell')
    # the missing droid, drawn the way each look draws a thing that is not there yet
    dx, dy, dw, dh = {'A': (119, 120, 82, 168), 'B': (122, 120, 77, 158), 'C': (126, 136, 68, 140)}[look]
    if look == 'C':
        side += SVG(pw, ph, rings(160, 204, 78))
    if look == 'B':
        side += P(74, 112, 172, 176, CHART, 'chart')
    side += I('cradle.png', 106, 296, 108, 80, 'spr')
    if look == 'A':
        side += M('line_asp.png', dx, dy, dw, dh, '#f2ede1', 'filter:url(#chalk) drop-shadow(0 0 1px rgba(0,0,0,.6));opacity:.95')
    elif look == 'B':
        side += M('line_asp.png', dx, dy, dw, dh, '#eef1f0', 'opacity:.95')
    else:
        side += M('line_asp.png', dx, dy, dw, dh, '#ffb640', 'filter:drop-shadow(0 0 5px rgba(255,160,30,.95))')
    # the missing arm is named on the drawing itself
    acol = '#ff5a44' if look != 'C' else '#ff4a36'
    arm = f'<path d="M126,166 h-58" stroke="{acol}" stroke-width="1.6" fill="none"/><circle cx="126" cy="166" r="3" fill="{acol}"/>'
    side += SVG(pw, ph, arm)
    side += P(30, 152, 28, 28, '1', 'badge rd', 'font-size:16px') + T(14, 184, 90, 'arm', 'bad', 'font-size:14.5px;width:60px;text-align:center')
    ly = 386
    for i, c in enumerate(('w', 'w', 'w', 'rd')):
        side += LAMP(20 + i * 20 + (8 if i == 3 else 0), ly + 4, 11, c)
    side += T(112, ly - 9, 200, '<span class="good">Frame, legs, servo ready</span>', '', 'font-size:14.5px') + T(112, ly + 8, 200, '<span class="bad b">1 arm short</span>', '', 'font-size:14.5px')
    s += P(px, py, pw, ph, side, 'plate')
    s += BTN(px + 18, py + ph - 52, pw - 36, 42, 'Build a droid', 'pri')
    # the foot of the page
    s += BTN(22, 566, 251, 44, TARGET + 'Go to the bench') + BENCHES[look]
    s += BTN(1008, 566, 252, 44, 'The other 8 droids &#9656;')
    # what only this look has
    if look == 'A':
        o = chalk(sx, sy, sw, sh) + chalk(px, py, pw, ph)
        s += SVG(W, H, o)
    if look == 'B':
        o = trace([(196, 36), (500, 36)], [(500, 36)]) + trace([(22, 50), (22, 56), (sx + sw, 56), (sx + sw, 50)])
        o += trace([(px + 150, 36), (px + pw - 46, 36)], [(px + 150, 36)]) + trace([(px, 50), (px, 56), (px + pw, 56), (px + pw, 50)])
        o += trace([(516, 589), (990, 589)], [(516, 589), (990, 589)], op=.55)
        o += trace([(px + 10, py + 395), (px + 10, py + ph - 31), (px + 18, py + ph - 31)], [(px + 10, py + 395)], op=.7) + trace([(px + 10, py + 395), (px + 16, py + 395)], op=.7)
        s += SVG(W, H, o)
        s += P(px + pw - 40, 20, 30, 30, '', 'hexglow', 'left:%dpx;top:%dpx;width:44px;height:44px' % (px + pw - 43, 14)) + P(px + pw - 34, 24, 26, 24, '<i></i>', 'hex bl')
    if look == 'C':
        o = f'<path d="{rr(10, 10, W - 20, H - 20, 20)}" fill="none" stroke="#ffab2b" stroke-width="1.2" opacity=".5" filter="url(#glow)"/>'
        o += ''.join(f'<rect x="{620 + i * 16}" y="12" width="9" height="4" rx="2" fill="#ffab2b" opacity=".75"/>' for i in range(3))
        s += SVG(W, H, o)
    return window(look, W, H, s, adobe=True)


# ---------------------------------------------------------------- screen 2: a plain window with a list and buttons
BILLS = [('i_leg.png', 'Make droid leg', 'Do until you have 4', '2 of 4', .5, 'w', ''),
         ('i_servo.png', 'Make servo', 'Do 3 times', '1 left', .66, 'y', 'sel'),
         ('i_cell.png', 'Charge power cell', 'Do forever', 'Running', 1, 'w', ''),
         ('i_bolt.png', 'Make restraining bolt', 'Do 2 times', 'Paused', 0, 'rd', ''),
         ('i_cloth.png', 'Cut droid wrap', 'Do until you have 10', '10 of 10', 1, 'w', '')]


def bills(look):
    W, H = 900, 580
    s = T(26, 20, 400, 'Droid bench', 'med b') + T(162, 26, 400, 'Griz works here now', 'onwall')
    s += BTN(W - 26 - 34, 18, 34, 32, '&#10005;', 'small')
    # tabs
    tx = 26
    for i, (name, w) in enumerate((('Bills', 96), ('Storage', 110), ('Power', 100), ('Info', 90))):
        on = i == 0
        if look == 'B':
            s += P(tx, 62, w, 34, P(0, 6, 22, 20, '<i></i>', 'hex ' + ('w' if on else ''), 'position:relative;left:0;top:0;flex:none') + name, 'tab ' + ('on' if on else ''))
        else:
            s += P(tx, 62, w, 34, (LAMP(0, 0, 10, 'y' if on else '').replace('class="p ', 'class="').replace('left:0px;top:0px;', '') if look == 'A' else '') + name, 'tab ' + ('on' if on else ''))
        tx += w + 6
    lx, ly, lw, lh = 26, 96, 560, 396
    rows = ''
    for i, (ic, name, mode, state, frac, lamp, sel) in enumerate(BILLS):
        r = I(ic, 12, 10, 50, 50, '', 'object-fit:contain') + T(76, 9, 300, name, 'b', 'font-size:16.5px') + T(76, 32, 220, mode, 'quiet')
        r += P(76, 55, 170, 5, P(0, 0, int(170 * frac), 5, '', 'fill'), 'rail')
        r += LAMP(304, 15, 12, lamp) + T(326, 11, 90, state, 'bad' if lamp == 'rd' else ('acc' if lamp == 'y' else ''), 'font-size:14.5px')
        r += BTN(302, 37, 28, 26, '&#8722;', 'small') + BTN(334, 37, 28, 26, '+', 'small')
        r += BTN(412, 20, 88, 32, 'Details', 'small' + (' sel' if sel else '')) + BTN(506, 20, 32, 32, '&#10005;', 'small dng')
        rows += P(0, i * 72, lw - (24 if look == 'C' else 16), 72, r, 'row ' + sel)
    rows += P(lw - 13, 6, 8, lh - 12, P(0, 0, 8, 190, '', 'thumb'), 'rail')
    s += plate(look, lx, ly, lw, lh, rows)
    # details of the chosen bill: the small parts of the kit
    dx, dw = 606, W - 606 - 26
    d = T(16, 12, dw, 'MAKE SERVO', 'cap') + T(16, 38, dw - 30, 'Take parts from', 'quiet')
    for i, (name, on) in enumerate((('Scrap heap', True), ('Salvage of the day', True), ("The customer's own", False))):
        d += P(18, 66 + i * 28, 14, 14, '', 'chk ' + ('on' if on else '')) + T(44, 62 + i * 28, 200, name, '' if on else 'quiet')
    d += T(16, 156, 200, 'Look for parts within', 'quiet') + T(dw - 76, 156, 60, '24 cells', 'r')
    d += P(18, 186, dw - 36, 6, P(0, 0, 130, 6, '', 'fill'), 'rail') + P(18 + 122, 180, 18, 18, '', 'knob')
    d += T(16, 214, 200, 'Who makes it', 'quiet')
    for i, (name, on) in enumerate((('Any Jawa', False), ('Griz only', True))):
        d += P(18, 242 + i * 28, 14, 14, '', 'chk ' + ('on' if on else ''), 'border-radius:50%') + T(44, 238 + i * 28, 200, name, '' if on else 'quiet')
    d += T(16, 304, 200, 'Its name on the list', 'quiet') + P(16, 328, dw - 32, 32, T(10, 6, 200, 'servo for Tug<span class="acc">|</span>'), 'well')
    s += plate(look, dx, ly - 34 + 34, dw, lh, d)
    s += BTN(26, H - 26 - 44, 190, 44, 'Add a bill &#9662;', 'pri') + BTN(226, H - 26 - 44, 120, 44, 'Paste') + BTN(W - 26 - 150, H - 26 - 44, 150, 44, 'Close')
    s += T(360, H - 58, 220, '5 bills, 1 paused', 'onwall')
    if look == 'A':
        s += SVG(W, H, chalk(lx, ly, lw, lh, tabs=False, d=7, r=18, opening=432) + chalk(dx, ly, dw, lh, d=7, r=18))
    if look == 'B':
        s += P(W - 26 - 34 - 14 - 240, 20, 240, 28, CONSOLE, 'consolestrip')
        o = trace([(26 + 96 + 6 + 110 + 6 + 100 + 6 + 90 + 10, 79), (W - 26, 79), (W - 26, 90)], [(26 + 418, 79)])
        o += trace([(lx + 48, 92), (lx + 48, 96)]) + trace([(dx + 10, 50), (dx + 10, 79)], [(dx + 10, 50)], op=.5)
        s += SVG(W, H, o)
    if look == 'C':
        o = f'<path d="{rr(10, 10, W - 20, H - 20, 18)}" fill="none" stroke="#ffab2b" stroke-width="1.2" opacity=".45" filter="url(#glow)"/>'
        o += f'<path d="M300,10H{W - 120}" stroke="#ffab2b" stroke-width="7" stroke-dasharray="1.5 6" opacity=".55"/><path d="M40,{H - 10}H{W - 40}" stroke="#ffab2b" stroke-width="5" stroke-dasharray="1.5 9" opacity=".4"/>'
        o += ''.join(f'<rect x="{W - 104 + i * 16}" y="8" width="9" height="4" rx="2" fill="#ffab2b" opacity=".8"/>' for i in range(3))
        s += SVG(W, H, o)
    body, TW, TH = window(look, W, H, s)
    if look == 'C':
        body += I('wires.png', TW - 300, -66, 430, 121, '', 'transform:rotate(7deg);filter:drop-shadow(0 6px 5px rgba(0,0,0,.8)) brightness(.9)')
    # behind it: the map, dimmed, as the game shows a window
    CW, CH_ = TW + 120, TH + 90
    back = I('map.jpg', -200, -120, 1600, 900, '', 'filter:brightness(.55) saturate(.8)')
    return P(0, 0, CW, CH_, back + P(60, 45, TW, TH, body), '', 'overflow:hidden'), CW, CH_


# ---------------------------------------------------------------- screen 3: the bottom bar over a real map
def bar(look):
    W, H = 1600, 900
    s = I('map.jpg', 0, 0, W, H)
    # the chosen droid on the ground
    s += I('d_ASP7.png', 792, 300, 44, 103, 'spr')
    s += SVG(W, H, '<path d="M778,300v-10h10M850,300v-10h-10M778,400v10h10M850,400v10h-10" fill="none" stroke="#fff" stroke-width="2"/>', 'filter:drop-shadow(0 1px 1px #000)')
    # the people at the head of the screen
    for i, (f, n) in enumerate((('p_jawa1.png', 'Griz'), ('p_jawa2.png', 'Nik'), ('p_jawa4.png', 'Sela'), ('p_jawa5.png', 'Oto'))):
        x = 696 + i * 62
        s += P(x, 12, 48, 48, I(f, 0, 0, 48, 48), 'pface', 'overflow:hidden') + T(x - 8, 64, 64, f'<span class="nm">{n}</span>', 'c read sm')
    barh = 38
    by = H - barh
    # the inspect panel and its tabs
    iw, ih = 432, 168
    iy = by - ih - (0 if look == 'A' else 4)
    insp = T(18, 12, 300, 'Tug', 'med b') + T(72, 19, 300, 'ASP-7 labour droid, bolted', 'quiet')
    insp += T(18, 50, 300, 'Carries steel to the droid bench') + T(18, 74, 80, 'Charge', 'quiet') + P(84, 81, 190, 7, P(0, 0, 118, 7, '', 'fill cool'), 'rail') + T(284, 74, 60, '62%')
    insp += LAMP(20, 107, 12, 'rd') + T(44, 102, 300, '<span class="bad">1 arm short</span>&ensp;<span class="quiet">it works at half speed</span>')
    insp += LAMP(20, 133, 12, 'y') + T(44, 128, 340, '<span class="acc">Mara waits for her quote</span>&ensp;<span class="quiet">2 d 6 h</span>')
    tabs = ''
    for i, (name, on) in enumerate((('Parts', True), ('Trust', False), ('Health', False), ('Log', False))):
        tabs += BTN(i * 80, 0, 76, 30, name, 'small' + (' sel' if on else ''))
    if look == 'A':
        s += P(0, iy - 8, iw + 8, ih + 8, P(16, 16, iw - 24, ih - 24, P(-12, -12, iw, ih, insp), 'plate'), 'pane')
        s += SVG(W, H, chalk(16, iy + 8, iw - 24, ih - 24, d=6, r=17, tabs=False, sw=2.4))
        s += P(8, iy - 39, 400, 30, tabs)
    elif look == 'B':
        body, TW, TH = window('B', iw - 26, ih - 30, P(-6, -15, iw, ih, insp))
        s += P(2, iy - 4, TW, TH, body)
        s += P(26, iy - 35, 400, 30, tabs)
    else:
        body, TW, TH = window('C', iw - 30, ih - 26, P(-12, -14, iw, ih, insp))
        s += P(2, iy - 8, TW, TH, body)
        s += P(26, iy - 38, 400, 30, tabs)
    # the command buttons
    gx = iw + 16
    for i, (ic, name, key) in enumerate(((TARGET, 'Bench', 'B'), ('ic_DesirePower.png', 'Plug in', 'P'), ('ic_Halt.png', 'Off', 'O'), (BURST, 'Attack', 'A'), ('ic_Install.png', 'Fit part', 'F'))):
        icol = {'A': '#efe8d6', 'B': '#ffffff', 'C': '#ffb640'}[look]
        ifx = 'filter:drop-shadow(0 0 4px rgba(255,160,30,.8))' if look == 'C' else 'filter:drop-shadow(0 1px 1px rgba(0,0,0,.7))'
        pic = M(ic, 21, 12, 34, 34, icol, ifx) if ic.endswith('.png') else P(23, 14, 30, 30, ic.replace('width="20" height="20"', 'width="30" height="30"'), '', f'color:{icol};{ifx}')
        g = ('<div class="gs"></div>' if look == 'C' else '') + pic
        g += T({'A': 15, 'B': 9, 'C': 12}[look], {'A': 13, 'B': 7, 'C': 10}[look], 20, key, 'key b', 'font-size:12.5px') + T(0, 49, 75, f'<span>{name}</span>', 'c gl', 'font-size:13px')
        s += P(gx + i * 82, by - 75 - 10, 75, 75, g, 'giz')
    # the main bar
    names = ['Architect', 'Work', 'Schedule', 'Assign', 'Animals', 'Wildlife', 'Research', 'Quests', 'World', 'Droids', 'History', 'Factions', 'Menu']
    bw = W / len(names)
    if look == 'A':
        s += P(0, by, W, barh, '', 'pane', 'border-radius:0')
        for i, n in enumerate(names):
            s += P(round(i * bw) + 4, by + 5, round(bw) - 8, barh - 9, n, 'mb ' + ('on' if n == 'Droids' else ''))
    elif look == 'B':
        s += P(0, by - 3, W, barh + 3, '', 'frame', 'filter:none')
        for i, n in enumerate(names):
            lamp = '<span class="lamp %s" style="width:9px;height:9px;display:inline-block"></span>' % ('y' if n == 'Droids' else '')
            s += P(round(i * bw) + 2, by + 1, round(bw) - 4, barh - 4, lamp + n, 'mb ' + ('on' if n == 'Droids' else ''))
    else:
        s += P(0, by - 4, W, barh + 4, '', 'house', 'box-shadow:inset 0 2px 1px rgba(255,255,255,.14)')
        s += P(6, by + 1, W - 12, barh - 6, '', 'glass', 'border-radius:9px')
        for i, n in enumerate(names):
            s += P(6 + round(i * (W - 12) / len(names)), by + 1, round((W - 12) / len(names)), barh - 6, n, 'mb ' + ('on' if n == 'Droids' else ''), ('border-radius:9px 0 0 9px;' if i == 0 else '') + ('border-right:none;' if i == len(names) - 1 else ''))
    # the readouts at the right: they stay words on the map, in the look's colours
    ry = by - 150
    s += P(W - 176, ry - 4, 170, 112, '', 'readbox') + P(W - 198, ry - 82, 192, 58, '', 'readbox')
    for i, (txt, cls) in enumerate((('Droid needs a cell', 'bad b'), ('A customer waits', 'acc b'))):
        s += LAMP(W - 190, ry - 76 + i * 26 + 4, 11, 'rd' if i == 0 else 'y') + T(W - 170, ry - 76 + i * 26, 160, txt, 'read ' + cls)
    for i, txt in enumerate(('07:03', '7th of Aprimay, 5500', 'Permanent summer', 'Outdoors 41C', 'Clear')):
        s += T(W - 216, ry + i * 21, 200, txt, 'r read sm')
    for i, g in enumerate(('&#10074;&#10074;', '&#9654;', '&#9654;&#9654;', '&#9654;&#9654;&#9654;')):
        s += BTN(W - 12 - (4 - i) * 46, by - 40, 42, 28, g, 'small' + (' sel' if i == 1 else ''))
    return P(0, 0, W, H, s, '', 'overflow:hidden'), W, H


SCREENS = {'droids': droids, 'bills': bills, 'bar': bar}


def render(look, screen):
    body, w, h = SCREENS[screen](look)
    w, h = int(w), int(h)
    html = f'<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="../gen/skin.css"></head><body class="{look}" style="width:{w}px;height:{h}px">{DEFS}{body}</body></html>'
    name = f'{look}_{NAME[look]}_{screen}'
    with open(OUT + name + '.html', 'w') as f:
        f.write(html)
    r = subprocess.run([CH, '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files', f'--screenshot={OUT}{name}.png', f'--window-size={w},{h}',
                        '--virtual-time-budget=3000', 'file://' + OUT + name + '.html'], capture_output=True, text=True, timeout=600)
    ok = os.path.exists(OUT + name + '.png')
    print(name, w, h, 'ok' if ok else 'FAILED ' + r.stderr[-300:])


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description="Draw the mock screens of the three interface looks (HTML and CSS, then a headless browser picture).")
    ap.add_argument("names", nargs="*", help="looks (%s) and screens (%s) to draw; none means all" % (" ".join(NAME), " ".join(SCREENS)))
    args = ap.parse_args().names
    looks = [a for a in args if a in NAME] or list(NAME)
    screens = [a for a in args if a in SCREENS] or list(SCREENS)
    os.makedirs(OUT, exist_ok=True)
    for lk in looks:
        for sc in screens:
            render(lk, sc)
