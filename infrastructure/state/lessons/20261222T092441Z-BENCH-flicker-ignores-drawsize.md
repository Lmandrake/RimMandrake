Graphic_Flicker ignores graphicData.drawSize: a flame def without a fire-overlay comp is drawn 0.83 cell wide whatever its drawSize says (RM_LiquidFlame_Inferno asks 2.4, measured 0.83 on Steve2, 2026-12-22). To draw a bigger flame give the def a comp that derives from CompFireOverlayBase, whose FireSize is the width in cells, or draw the flame in code.
item: RIMMANDRAKE_REDRAW_FIRE_LESS_CARTOONISH_IN_IGNITION
home: skills/rimworld-modding/references/project-engine-facts.md
