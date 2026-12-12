# Graphics review 2: the AFTER renders of the new pit-join rules (FlowWorks)

You reviewed six screenshots of a stepped pit earlier (your review is attached as `codex_review.md`). I have written new
rules offline, in Python (`pitedges.py`, attached; `plan_new`, `step_plan_new`, `floor_edge_span`, `closes_corner_new`,
`lip_polys_new`), and rendered them. Attached are the AFTER renders only:

- `after_kinds_a.png`: every join kind (rows) turned to face north, east, south and west (columns); heights: high 1 m,
  low 6 m, middle 4 m.
- `after_kinds_b.png`: the same kinds, high 0 m (undug ground), low 4 m, middle 2 m.
- `after_1.png` .. `after_6.png`: the places of the user's six pictures in the test pit, large (1 the island, 2 the L-shelf
  at the west rim, 3 the notch in the south rim, 5 the pillar, 6 the ridge; picture 4 is part of 2).

The renders are flat-shaded stand-ins for the game's look: floors toned by depth, faces lit by facing, the black outline,
and the pale lip band drawn as one translucent layer per piece (so a doubled corner would show brighter).

The rules, in short:
- faces: every size, joins included, is the drop law of its own wall (H(x), W(x) of the locked rule); a riser's top meets the
  side strip at W(riser top - wall top), its foot at the full strip; corner pieces (vertical corner edge, 45-degree foot) take
  W and H of the drop to the diagonal.
- outline: one width (0.035) for every piece; a line along an edge spans exactly where the HIGHER square's floor touches that
  edge (it stops at that floor's own side strip or corner piece, north and south alike); the 0.035 square closes the L the
  lines of two squares make round a higher diagonal square.
- lip band: on the higher (dug) floor along each edge with a deeper neighbour, over the floor only; the north and south bands
  take the corners, the west and east bands run between them; beside a corner piece the band follows the piece's mitred
  foot; an inside corner gets one square. Undug ground draws no lip band (as shipped).
- I kept the seam of a plain pit corner (the north band and the side strip meeting along one diagonal from the corner to
  the band's foot), which you suggested replacing with a straight run plus a 45-degree terminal mitre: that diagonal is
  where the vertical corner edge of the pit projects under this convention (each depth on it shifts by W and H of its own
  depth), the user's complaint did not name it, and it is the shipped look of every pit corner.

Please review these AFTER pictures as a graphics reviewer: for each picture and each join, say whether it reads right, and
REFUSE anything that is still wrong (a gap, a spur, an overlap, a notch, a face that stops at the wrong height, a piece
that does not meet its neighbours, a line of uneven width), naming the place in the picture and the rule that would fix it.
Say also whether keeping the plain corner's diagonal seam is acceptable. Be specific and brief; a list of refusals, then
the acceptable points in one line each.
