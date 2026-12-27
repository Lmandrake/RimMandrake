# The water intake (RM_PoolIntake) in the four looks

For the FlowWorks builder. `<Look>/RM_PoolIntake.png` is 512 x 512, drawSize (1,1), `Graphic_Single`. `Scrapper` is the approved picture, byte for byte as the
mod ships it. No shipped mod file was changed.

The four pipe arms are the pixels of that look's own `RM_LiquidPump.png` at the same places (`cutout.py` prints the difference: 0), so pipes and the cap table of
`PumpSouthSocket.cs` meet it as they meet the pump of the same look. The rim, the eight lugs, the plate with nineteen holes and the weed follow the approved picture.

1. `guide.py`: the look's pump with the strainer drawn on its lid -> `<Look>/guide.png`.
2. `draw.py <Look> <out.png>`: one Codex picture; the prompt is kept in `<Look>/prompt.txt`, the chosen drawing is `<Look>/raw.png`.
3. `cutout.py [Look ...]`: `raw.png` -> the texture. The script never writes `Scrapper`.

The sheet and the judge's pictures come from `../Outlet/sheet.py`; the answers on the intake are object E in `../Outlet/<Look>/judge_2.txt`: PASS in all three looks. `Scrapper/source/` holds
the guide, drawing and scripts of the approved picture as they were.

Not tested: nothing here was seen in a game, on land or under water.
