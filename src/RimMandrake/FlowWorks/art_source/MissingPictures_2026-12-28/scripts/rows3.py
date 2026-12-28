import json, rows2 as Q
R = Q.R; src = Q.src; R.rows.clear(); R.nodef.clear()
R.row('LiquidDrill_Scrapper_r2', "The attached picture shows a drill rig. Draw the SAME rig again, with the same frame, colours, patches, size and camera, but with another part in its middle: in place of the hanging tank stands an old electric motor, an upright drum with cooling fins and a cable box, with a big toothed gear under it that turns a thick drill pipe with a coarse screw thread. Fewer ropes. " + R.CAM + 'Draw only this one machine.', 512, 2, 13, R.board('LiquidDrill_Scrapper_r2', None, 'Scrapper', [src('LiquidDrill_Scrapper')]), 'RM_LiquidDrill', oversize=R.O2)
R.machine('LiquidTap_X', 'RM_LiquidTap', None, "a bleed well, the simplest thing of all: one thick upright pipe that has been hammered into the ground, standing in a small ring of broken earth and stones; its top end is battered and closed by a plain flat cap; half way up, a short bent spout comes out to the front and points down, with one small lever tap on it. Short, stout and wide, so that the pipe takes half the width of the picture. No big wheel and no flange plate.", R.LOOKS, 256, 1, 13)
for r in R.rows:
    if 'LiquidTap_X' in r['id']: r['id'] = 'fwpic_LiquidTap_' + r['id'].rsplit('_', 1)[1] + '_r2'
json.dump(R.rows, open(f'{R.W}/rows3_def.json', 'w'), indent=1); print(len(R.rows))
