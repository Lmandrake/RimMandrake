# Judge record: bar rejoined_cut_wire_leaves_ground (Gimme Some Slack 0.3.0, station 48)

Judge: a fresh blind judge, 2026-12-01. I did not make this work. One inspection. I ran no command that changes the game.
Bar: "After the player links poles so that wire joins the two ends of a cut overhead wire again, none of that cut wire is left on the ground."

## 1. The bar, on the real run: PASS

Evidence read:
- live/real2/station_048_rows.json. A = 48635, C = 48636, B = 48944.
  - 48_cut_staged PASS: A holds [C, Cut] and C holds [A, Cut]; halfA 1, halfC 1; fallenLiveA true; 22 shock cells.
  - 48_unjoined_cut_stays PASS: after A-B only, A holds [C Cut, B Up], C holds [A Cut], and both halves are still there.
  - 48_rejoined_cut_cleared PASS: A holds [B Up] only, C holds [B Up] only, so no A-C link remains at either end. halfA, halfC, fallenA, fallenB and fallenC are all 0. shockInStation is [], shockOrphans 0, shockCellsFresh 0.
  - 48_links_up_nothing_else PASS: B holds [A Up, C Up]; fallenB 0.
- live/real2/48_rejoined_cut_wire_leaves_ground.png, downscaled to 1400 px, plus a full-resolution crop of the wire band. It shows three masts with spans up from A to B and from B to C. No wire lies on the ground anywhere in the station. The state reads and the capture agree.
- live/real/ (an earlier run of the same build, different thing ids 47159/47160/47359): the same four PASS rows with the same values, except 29 staged shock cells. Its capture matches real2. I cropped the one faint mark below B: it is a few orange spark specks on the soil, not wire.
- The source, read to check that the pass is not a special case:
  - CompAerialAnchor.TryLink calls ClearRejoinedCuts.
  - AerialMath.CutSpansRejoined takes down every Cut span whose two ends are joined by any path of Up spans.
  - So the clearing does not depend on the order of the links or on how many masts lie between the ends.
  - Unlink removes the fallen halves at both ends.

## 2. The scene as a test of the bar: PASS

Evidence read:
- The scene script src/RimMandrake/GimmeSomeSlack/review/station_048_rejoin.py, in the .det clone.
  - It uses AerialProbe link:, which is TryLink.
  - The cut is made at the middle, and both halves fall.
  - B is built at the cut and linked to A, then to C. Each link is followed by poll and 30 ticks.
  - The clearing row requires all of these: no A-C link at either end; halfA = halfC = 0; fallenA = fallenC = 0; no shock cell in the station rectangle; shockOrphans 0.
- The opportunity is real. In both real runs, row 48_cut_staged reads the A-C span as Cut at both ends, each end holding its fallen half, with the west half live (22 and 29 shock cells). Row 48_unjoined_cut_stays shows that the halves were still lying there after the first link. So the second link is what cleared them.
- It discriminates. live/planted/station_048_rows_planted.json was run with the switch rejoinClearsCut off:
  - 48_rejoined_cut_cleared FAILs. A and C still hold [the other end, Cut]. halfA 1, halfC 1, fallenA 1, fallenC 1. There are 52 shock cells in the station, because the east half is now live through B.
  - The other three rows PASS, so only the planted fault fails.
- The planted capture, live/planted/48_rejoined_cut_wire_leaves_ground_planted.png, shows both halves coiled on the ground between the masts, with live spark ends, beneath the new A-B and B-C spans. This is the owner's reported state.

## Polish (blocks nothing, no ticket)
- polish: 48_cut_staged had 22 shock cells in real2 and 29 in real and planted. The "deterministic" staging varies in the shape of the fallen wire. The row only needs more than 0, so the verdict is not affected.
- polish: there is no capture of the cut state before the links in the real run. The reads cover it, and the planted capture shows how it looks.
- polish: the script docstring's forbidden clause ("a span or fallen wire of another anchor changed") is wider than what row 48_links_up_nothing_else reads (the A/B/C spans and fallenB). The brief's contract ("a fallen wire on the middle mast") matches the code.
