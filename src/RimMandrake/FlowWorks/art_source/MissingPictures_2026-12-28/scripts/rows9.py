import json, rows7, rows2 as Q
from finish import pick
R = Q.R; src = Q.src; R.rows.clear(); R.nodef.clear()
one = lambda i, l, s: R.board(i, None, l, [src(s)])
for l, c in (('Industrial', 'dark steel with a bright worn cutting edge'), ('Futuristic', 'bright silver with one thin cyan line along its thread')):
    R.row(f'LiquidDrill_{l}_r2', f"The attached picture shows a drill rig. Draw the SAME rig again, with the same frame, motor drum, front pipe, colours, size and camera, but with a real drill: the motor drum is shorter and sits higher, and below it turns one very thick steel screw with a wide coarse thread, {c}, clearly seen, going down into the round collar. " + R.CAM + 'Draw only this one machine.', 512, 2, 13, one(f'LiquidDrill_{l}_r2', l, f'LiquidDrill_{l}'), 'RM_LiquidDrill', oversize=R.O2)
COIL = {'Scrapper': 'lashed to two short timber posts', 'Industrial': 'held by two black iron posts', 'Modern': 'held by two stainless steel posts', 'Futuristic': 'held by two slim white posts'}
for l, c in COIL.items():
    R.row(f'PoweredStill_{l}_r5', f"The attached picture shows an electric still. Draw the SAME still again, with the same boiler, coil guard, pipe stubs, cable box, colours, size and camera, but with a new top that tells what it is: in place of the finned drum, a very thick bright copper pipe rises from the middle of the lid and winds in three wide open turns above it, {c}, and its end bends down into the right-hand pipe stub. "
          "The coil is as wide as half the boiler. The heating coil in the guard at the foot is dark and cold. " + R.CAM + 'Draw only this one machine.', 512, 2, 11, one(f'PoweredStill_{l}_r5', l, pick(f'PoweredStill_{l}', latest=4)), 'RM_PoweredStill', oversize=R.O2)
for l, m in (('Industrial', 'one thick cast iron arm that rises from the ground behind the pot at the left'), ('Modern', 'the same blue steel arm at the left')):
    R.row(f'SunStill_{l}_r4', f"The attached picture shows a sun still. Draw the SAME still again, with the same pot, coil, post, jar, colours and camera, in a picture as high as it is wide, with the pot and the jar large. Its lens is now its great part: one very large round burning lens, wider than the pot's lid, held by {m} and by nothing else, high over the pot and tilted down at the lid. "
          "Its glass is thick, clear and see-through like a clean window, with a bright rim and one soft white reflection. " + R.CAM + 'Draw only this one still.', 512, 1.6, 11, one(f'SunStill_{l}_r4', l, f'SunStill_{l}_r3'), None)
for n, r in (('rows9_def', R.rows), ('rows9_nodef', R.nodef)): json.dump(r, open(f'{R.W}/{n}.json', 'w'), indent=1); print(n, len(r))
