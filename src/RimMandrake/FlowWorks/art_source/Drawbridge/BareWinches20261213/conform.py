#!/usr/bin/env python3
"""Conform generator outputs without changing their painted shapes."""
import hashlib
import json
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent

def resize_alpha(im, size):
    return im.convert('RGBa').resize(size, Image.Resampling.BOX).convert('RGBA')

def main():
    final = HERE / 'final'
    final.mkdir(exist_ok=True)
    report = []
    sources = {p.name: p for p in (HERE / 'raw').glob('RM_*.png')}
    sources.update({p.name: p for p in (HERE / 'round2').glob('RM_*.png')})
    if len(sources) != 32:
        raise ValueError(f'Expected 32 generated source sprites, found {len(sources)}')
    for source in sorted(sources.values()):
        im = Image.open(source).convert('RGBA')
        size = (384, 384) if 'Winch_' in source.name else (256, 384)
        if 'Winch_' in source.name:
            if im.width != im.height:
                raise ValueError(f'Winch generation changed aspect: {source.name}: {im.size}')
            out = resize_alpha(im, size)
        else:
            bbox = im.getchannel('A').point(lambda a: 255 if a > 16 else 0).getbbox()
            if not bbox:
                raise ValueError(f'Empty peg: {source.name}')
            crop = im.crop(bbox)
            factor = min(224 / crop.width, 352 / crop.height)
            crop = resize_alpha(crop, (round(crop.width * factor), round(crop.height * factor)))
            out = Image.new('RGBA', size)
            out.alpha_composite(crop, ((size[0] - crop.width) // 2, size[1] - 16 - crop.height))
        alpha = out.getchannel('A').point(lambda a: 0 if a < 16 else a)
        out.putalpha(alpha)
        target = final / source.name
        out.save(target)
        corners = [out.getpixel(p)[3] for p in [(0,0), (out.width-1,0), (0,out.height-1), (out.width-1,out.height-1)]]
        assert corners == [0,0,0,0], (source.name, corners)
        assert alpha.getextrema()[0] == 0 and alpha.getextrema()[1] >= 240, source.name
        report.append({'file': source.name, 'canvas': list(out.size), 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
                       'alpha_bbox': list(alpha.getbbox()), 'transparent_corners': True})
    (HERE / 'integrity.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'{len(report)} conformed sprites; exact canvas, RGBA and transparent corners checked')
if __name__ == '__main__':
    main()
