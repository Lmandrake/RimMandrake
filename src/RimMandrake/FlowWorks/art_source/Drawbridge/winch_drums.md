# Drawbridge line attachments

The bare-drum redraw and five dedicated grounding pegs are recorded in [BareWinches20261213/PLAN.md](BareWinches20261213/PLAN.md).

The source measurements are [pixel_points.json](BareWinches20261213/pixel_points.json): 27 winch pictures and five peg pictures, with image hashes, canvas sizes, draw sizes and top-left pixel coordinates. The file gives drum centres, radius aids, visible upper attachment points, and each peg's ring and foot. West mirrors east. Three timber look end views need the visible off-centre attachment because a support covers the drum's top centre.

The game draws the hauling line. The winch pictures contain bare drums with no painted rope, cable or chain. The dedicated pegs contain an open metal ring with no line stub. The runtime coordinate table and peg placement consume these measurements; line geometry remains a separate check from the visual judgment of the PNGs.

The independent image verdict is [fresh_judge_art.md](BareWinches20261213/fresh_judge_art.md). The one pick sheet is built by [pick_sheet.py](BareWinches20261213/pick_sheet.py), using the bridge's own material and style at true scale beside a vanilla human.
