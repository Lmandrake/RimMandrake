# Job: FlowWorks walk faults of look: the buried pipe at a pit, the network monitor, the fountain (Codex reviews and draws)

You are a worker of the Conductor. You start no workers. Read first: `skills/rimworld-modding/SKILL.md`,
`skills/generating-rimworld-sprites/SKILL.md`, `skills/rimworld-review-sheets/SKILL.md`,
`skills/clone-landing-commits/SKILL.md`, `src/RimMandrake/rimflow/roles/conductor_cards/art_review.md`, and
`design/concepts/FlowWorks/version/next_version/` `fountain_design_2026-11-30.md` if it is there. Run `./sync` first.
The user is walking FlowWorks 0.2.0 on ArchBig NOW: do not touch ArchBig.
Only Codex makes graphics, and Codex reviews them: `python3 src/RimMandrake/Utils/gpt_consult.py --prompt-file <F> -i <picture>`
for a review; the art pipeline (`python3 src/RimMandrake/Utils/art/art.py`, `artpipe_state.py find` first) for a drawing.

## The user's words (about 12:40 AM PST 2026-12-12, his walk of FlowWorks 0.2.0)
"Station 92: Buried pipe is working, but it looks odd in the pit. Brown "sleeves" are mysteriously around normal pipe.
And there's no "pipe gets buried" art currently, it just disappears. We need an image of the pipe descending.
The pipe network monitor art is absolutely ridiculous, some kind of smaller pipes on top of normal pipes? Also it has
no style selector. Fountains look ridiculous currently. Strange artifacts of permanent sheets of blue art having
nothing to do with the water, the water itself looks like little sprinkles rather than flowing water. And pouring out
of the fountain "triangular flow" looks absurd. Show this to CODEX to see what I mean and ask it for improvement."

His pictures, in `design/RimMandrake/validation_holding/flowworks_walk_20261212/`:
`9_st92_buried_pipe_brown_sleeves_no_descent_art.png`, `10_network_monitor_art_small_pipes_on_pipes_no_style_selector.png`,
`11_fountain_blue_sheets_sprinkles_triangular_pour.png`.

## Three pieces, in this order (the fountain first: he ordered the Codex review for it)
1. **Fountain.** Send picture 11 to Codex with his words and ask what is wrong and how a top-down RimWorld fountain's
   moving water should be drawn (a jet, a sheet falling from the upper bowl, the pour from the lip, the pool surface).
   Keep the answer in `design/concepts/FlowWorks/version/walk_looks_20261212/codex_fountain_review.md`. Then find in the
   code and textures what draws each thing that he names: the fixed pale-blue sheets on the bowls, the dotted streams,
   the triangular pour at the lip. Make offline picture options first (frames of the fountain with the new water,
   two or three options), on one sheet. The fountain's locked 0.2.0 bar stays: it jets by its supply, never above its
   maximum head.
2. **Buried pipe at a pit (station 92).** Find what draws the brown sleeves where the pipe crosses the pit wall, and
   why. Draw (through Codex) a "pipe descends into the ground" end piece for the place where a surface pipe becomes a
   buried pipe, in each pipe style that exists. Offline options first, on the same sheet.
3. **Network monitor.** Its art reads as small pipes laid on normal pipes. Draw options for a central monitor that
   reads as an instrument (gauges, a panel) on the pipe, and give it the style selector that the other FlowWorks
   buildings have (find how the bridges and pipes offer styles; use that mechanism, no new one).

## More pieces, from his next message of the same walk (about 12:55 AM PST), after the three above
"Wrecked pumping station should not have green terrestrial plants on it, inappropriate. Neither should Wrecked Detox.
The tar refinery is terribly stretched and the rotations are literal rotations, NOT redraws of a rotation. Ridiculous.
Desal plant (should be called Desalination) are also literal rotations, inappropriate. Station 83: the pipe between
the pump and the reel looks ridiculous. Should go to the middle of the reel base and should look closer to the actual
pipes. station 75: steel jetty looks wooden. Timber bridge fences look like they bend the wrong way, they should lean
"out" from the bridge rather than "in" I believe like the pit walls."
Pictures: `12_tar_refinery_stretched_rotations_are_literal_rotations.png`, `13_st83_pipe_between_pump_and_reel.png`,
`14_st75_steel_jetty_looks_wooden.png`, `15_st69_timber_bridge_fences_lean_in_not_out.png`.
4. **The four works.** The tar refinery is stretched (find the draw size against the texture's shape and fix the
   stretch: a fault with one answer) and its four facings are one picture turned. Draw (through Codex) true facings for
   the tar refinery and the desalination plant, each a redraw of the building seen from that side. Redraw the wrecked
   pumping station and the wrecked detox plant with no green land plants on them (rust, salt, tar stains, dead
   weed at most). Rename the player-facing label "Desal plant" to "Desalination plant" (label text only; no defName
   changes).
5. **Hose reel feed (station 83).** The pipe between the pump and the reel must run to the middle of the reel's base
   and look like the real pipes of its style. Find what draws that stub; options on the sheet.
6. **Bridges.** The steel jetty (station 75) shows a wooden deck: it must read as steel. The timber bridge's fence
   posts lean in over the deck; he believes they should lean out, away from the bridge, as the pit walls do. Options
   on the sheet for each; check the other bridge styles for the same lean.
Kept pictures of his are replaced only by his pick (his act): install nothing, show options.

## The sheet and the end
One clean sheet for his picks, in `D:\ClaudeWork\rimmandrake\showings\flowworks_walk_looks_20261212\`: for each piece,
what is in the game now (his picture) beside options A, B (C), large and labelled, at true size where size matters.
A judge that did not draw checks each option (`design/RimMandrake/art_judge_brief.md`); drop what it refuses. Look at
the sheet yourself. Install nothing and change no C# drawing before his pick, except a plain fault with one answer
(a sprite drawn where none belongs): fix that, test first, land with `./tweak`.
Other workers are on FlowWorks tonight (pit edge drawing; the mouse-over readout; the pit overflow). Stay out of
`RM_PitDrawMath.cs`, `RM_WallFaceMath.cs`, `model/pitdraw.py` and the readout patch. Sync before you build.
End when the sheet is built and looked at. Last message, plain: the sheet's full Windows path, what each option
changes, what you fixed without a pick (sha), what is untested.
Ledger writes take `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM --why "Conductor: faults of look of his FlowWorks walk of 2026-12-12, worked live, no ticket"`.
