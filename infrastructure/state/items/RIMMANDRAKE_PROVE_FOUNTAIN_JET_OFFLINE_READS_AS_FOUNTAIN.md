# RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN

Prove offline, in Python, the moving picture of the FlowWorks fountain, before any C#. The design, with the owner's
words of 2026-11-30, is `design/concepts/FlowWorks/version/next_version/fountain_design_2026-11-30.md`. Read it whole
first. His order: "Yes, let's look for highly efficient algorithms in Python first. It must read as a fountain, not a
blue droplet mass."

## spec

Build an offline renderer in `src/RimMandrake/FlowWorks/art_source/Fountain/` that draws short animated previews of the
three fountain designs (A, B, C; pictures and spout notes in `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/fountain_three_aligned/`).

- The picture at a moment is a pure function of: the time, the flow drawn (0 to full), the wind (direction and
  strength), the temperature, the liquid and the design. No particle state is carried from frame to frame.
- Near each spout the liquid is a continuous ribbon along its arc; the ribbon breaks into pieces near the top and on the
  way down. Compare at least two algorithms for this (for example: closed-form pieces only; ribbons plus closed-form
  pieces). Report for each: the count of drawn quads per fountain at full flow, and the time to compute one frame.
- One thickness number per liquid drives the look. Show three liquids: water (thin), mucus (clumps and splatters), tar
  (oozes, with occasional sputters).
- Show the flow as a gauge: the jet climbing, at full height, sagging and sputtering, and backed up.
- Show the wind at three strengths, and the frozen jet.
- Show one lit chemfuel fountain and one lit tar fountain (flame along the stream and in the basin; tar slower and
  smokier).
- Every preview is drawn at the game's true scale (the fountain is 1 cell wide, 1.5 cells tall, 64 px a cell at the
  closest zoom) and also at 4x for a close look, on the ground colour of a map, beside a vanilla human for scale.

Also check in the code as it is, and report with file and line: can a pipe or a hose that pumps out chemfuel be lit
today, and does the spill burn while it is fed? The same for tar. Read the code; run no game.

Not here: C#, defs, the buried pipe, pipes at canals and pits, sound, the rainbow.

## verify

- A selftest of the renderer: the same inputs give the same frame, bit for bit; frame t and frame t plus one loop
  period are equal; at flow 0 no liquid is drawn; a planted fault (a carried particle state) makes the first check red.
- A judge that did not make the previews (the art pipeline's judge route or `gpt_consult.py`) answers one question for
  each preview at true scale: does this read as a fountain of that liquid, yes or no, and why. A preview with a no is
  reworked once, then shown with its verdict.

## criteria

- Previews as animated files (GIF or APNG, and one MP4 sheet) in
  `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\`, each named by design, liquid and case.
- One page `design/concepts/FlowWorks/version/next_version/fountain_offline_proof_2026-11-30.md`: the algorithms
  compared with their numbers, what reads and what does not, the chemfuel and tar finding, and the picks that the owner
  must make, each with the full Windows path of its preview.
- `./publish` prints PUBLISHED. Close this item with the sha of the commit that lands that page.

## refs

file: design/concepts/FlowWorks/version/next_version/fountain_design_2026-11-30.md
file: src/RimMandrake/FlowWorks/art_source/Fountain/guide.py
