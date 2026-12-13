# Bare winches and styled far-shore pegs

Ticket: RIMMANDRAKE_REDRAW_DRAWBRIDGE_WINCHES_BARE_AND_PEGS_BY_STYLE.

Replace all 27 RM_DrawbridgeWinch pictures, including unused timber look variants. South, east and north are separate pictures; west mirrors east. Remove every rope, cable and chain from the pictures. Expose the upper drum rim for the line the game draws. Keep each picture's material, camera and machinery identity.

Draw five dedicated far-shore pegs: timber, scrapper, industrial, modern and futuristic. Each has a visible open ring and a bare post, matching its bridge's construction. Keep these separate from suspension-anchor pictures so removing line stubs cannot damage suspension art.

Before generation: artpipe_state.py find for each of the 32 named slots, including legacy records. Save the full search in the job folder. Existing winch art is not owner-kept. Install through art.py install with the worker's reason; record no owner keep.

The ticket has no executable art acceptance test. A fresh reader examines the drawings and the one true-scale sheet. Mechanical checks cover canvas, alpha and slot coverage. Compare each winch and peg beside its own bridge at true scale and beside a vanilla human. Record every drum centre, radius and exposed attachment and every ring centre in top-left image pixels, with image hashes, for RIMMANDRAKE_GIVE_DRAWBRIDGES_ONE_ORDER_RAILINGS_AND_TRUE_CABLE_ENDS. That direct line is already closed. This redraw item also wires the dedicated peg paths and new measurements into the renderer, so the new pegs are used in play.

PROVE: open the newly built, gated pick sheet with its served URL.
EXPECT: 27 bare winch pictures, five styled ring pegs, bridge context and true scale; every offered picture read by a fresh judge.
LIES: a large detail view can hide a peg that is illegible at play scale; a clean sprite can still connect wrongly until the code worker applies the measured endpoints.
