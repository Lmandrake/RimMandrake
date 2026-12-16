# Capped facing sets, 2026-12-15

The current commission names ten whole-set redraws: the Rat-path desiccated Irqit, Siezer, desiccated Sytheclaw,
Crimson Opee, swimming Blarth, swimming Bursa, and Dragonsnake A, B, C and D. Each candidate has a new east
master and separately drawn south and north views derived from that master. The installed art and each applicable
canon entry supply the anatomy, palette and markings. Dried-corpse and swimming states remain those states.

The later ticket split also names Huldu, alternate FalumpasetE and swimming Gullipud as unfinished sets without
kept pictures. These three sets are part of finishing the ticket. The remaining young fambaa pick belongs to the
owner; the existing sheet and its canon review are recorded in `design/RimMandrake/facing_capped_last_card_2026-12-12.md`.

The first acceptance reading was red: `python3 src/RimMandrake/rimflow/list_shape.py holds
FACING_CAPPED_REDRAW_STUBBORN_NORTHS` reported the fambaa route and an SSH connection refusal. The batch state
is available locally at `/mnt/d/ClaudeWork/rimmandrake/facing_backlog_20261026/batch/state.json`; the three unfinished
sets still read ESCALATE there. A local read can replace the stale SSH transport without changing the acceptance bar.

The build and checks proceed in this order:

1. Extract the exact installed views and applicable canon pictures from git; inspect the pictures before drawing.
2. Draw one whole candidate set per subject, with north and south derived from its new east master.
3. Check the shipping canvas, transparency, distinct facing images and cross-facing size. Inspect at game scale.
4. Run the existing art-eval policy with an independent Gemini first reader and the existing targeted Codex second
   reader when required. The existing runner supports injected reviewers; no Claude process starts.
5. Preserve the actual judge replies, image hashes, generation provenance, and any unresolved findings. The control
   store supplies the current regeneration limit. No hand-written ACCEPT replaces an art-eval verdict.
6. Publish each finished art unit. Install accepted free art only through the art ledger. Accepted replacements of kept art use the art-eval standing card only with its recorded revert and shadow-sheet
   notice (`design/RimMandrake/delegation_policy.md` §2.2). The explicit young fambaa pick remains with the owner.
7. Re-run the ticket acceptance command, keep any real owner hold visible, and write and check the required job result.

Offline simulation: yes. The sprite and facing checks, art-eval cards, and true-scale panels decide texture properties
without a game load. Motion in a live game is outside this art-only commission.
