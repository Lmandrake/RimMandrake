"""New looks of a machine that the game has already: as large as the picture in the game, on the same foot line."""
import os
from PIL import Image
import finish as Z
W = Z.W + '/final/Textures/'; T = os.path.expanduser('~/hansolo/runs/FlowWorks-20261218T055626Z/mod/FlowWorks/Textures/')
def one(files, form):
    s = Image.open(T + form + '.png').convert('RGBA'); b = [v / s.width for v in s.getbbox()]
    p = Image.open(W + files[0]).convert('RGBA'); w = p.width; q = p.getbbox(); k = min(1.04 * (b[3] - b[1]) * w / (q[3] - q[1]), 1.04 * (b[2] - b[0]) * w / (q[2] - q[0]), 1)
    cx = (b[0] + b[2]) / 2 * w; foot = b[3] * w
    for f in files:
        i = Image.open(W + f).convert('RGBA'); n = max(1, round(w * k)); j = i.convert('RGBa').resize((n, n), Image.LANCZOS).convert('RGBA'); o = Image.new('RGBA', (w, w))
        x = round(cx - (q[0] + q[2]) / 2 * k); y = round(foot - q[3] * k); x = max(-round(q[0] * k), min(w - round(q[2] * k), x)); y = max(-round(q[1] * k), min(w - round(q[3] * k), y))
        t = Image.new('RGBA', (w * 3, w * 3)); t.paste(j, (w + x, w + y)); t.crop((w, w, 2 * w, 2 * w)).save(W + f)
    return round(k, 2)
if __name__ == '__main__':
    for n in ('FueledStill', 'SunPanStill', 'DripFilter', 'ReactionVat'):
        for l in Z.L[1:]:
            d = f'{Z.FW}Machines/{l}/RM_{n}'; print(n, l, one([d + '.png'] + ([d + '_Fire.png'] if n == 'FueledStill' else []), Z.M + 'RM_' + n))
    for n in ('GasIntake', 'GasVent'):
        for l in Z.L: print(n, l, one([f'{Z.FW}GasPipes/{l}/RM_{n}.png'], f'{Z.FW}GasPipes/RM_{n}'))
