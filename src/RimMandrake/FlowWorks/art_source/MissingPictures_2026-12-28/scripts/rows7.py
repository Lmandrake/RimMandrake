import json, rows2 as Q
R = Q.R; src = Q.src; R.rows.clear(); R.nodef.clear()
def two(name, a, b):
    im = R.Image.new('RGBA', (1536, 768), (150, 146, 138, 255)); R.put(im, R.load(a), (20, 20, 720, 728)); R.put(im, R.load(b), (796, 20, 720, 728)); im.paste((95, 92, 86, 255), (764, 0, 772, 768)); f = f'{R.W}/boards/{name}.png'; im.convert('RGB').save(f); return f
for l in R.NEW:
    R.row(f'SunStill_{l}_r3', "The attached image is a board. On its LEFT stands a sun still: a pot whose big round lens leans over it. On its RIGHT stands the same maker's field still, whose thick copper coil is held by a post. Draw the sun still of the LEFT once more, with the same pot, short feet, lens, lens ring and lens arm, the same colours and camera, "
          "but with the thick copper pipe, the copper coil, its post with clamps and the glass jar of the RIGHT picture. The lens is large, clear and calm: plain transparent glass with one soft white reflection, and the air under it is empty. The pipe leaves the lid beside the lens, not through it. " + R.CAM + 'Draw only one still.', 512, 1.6, 11, two(f'SunStill_{l}_r3', src(f'SunStill_{l}_r2'), src(f'FieldStill_{l}_r2')), None)
json.dump(R.nodef, open(f'{R.W}/rows7_nodef.json', 'w'), indent=1); print(len(R.nodef))
