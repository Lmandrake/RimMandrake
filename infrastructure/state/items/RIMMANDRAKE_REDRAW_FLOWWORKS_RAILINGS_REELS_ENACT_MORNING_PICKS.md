# RIMMANDRAKE_REDRAW_FLOWWORKS_RAILINGS_REELS_ENACT_MORNING_PICKS

His findings and picks of the morning of 2026-11-30 (5:22 to about 5:35 AM PST, at the keyboard) on the FlowWorks redraw
pick images in `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick_redraw`. FlowWorks art for the
next version. One worker, one context.

## His words (word for word; the OWNER notes on `RIMMANDRAKE_ENACT_FLOWWORKS_ART_PICKS_HIS_ELSE_THE_JUDGES`)

> I am at the keyboard, looking at the recent art redraws. Steel bridge: The chosen art is excellent. The railing is
> still not right. The southern railing on E/W bridges is now correctly shown to be over a crossing pawn, but the base of
> the railing should rest ON the bridge. Currently, it starts OFF the bridge and then extends upwards until it meets the
> bridge. It should start soundly on the southern edge of the bridge and then continue upwards/over the bridge to overlap
> it. So should the draw location of the Pawn. I cannot tell if this is an artifact of the art pre-render of whether this
> is impactful in the game itself. The futuristic bridge railings still do not show the correct depth relationship with
> the pawn. And the modern bridge is not shown and may need the same fix. Continuing...

> Tar body, pick A (short rounded). For the firehose, option C. And we likely should re-examine the art of what the Reel
> looks like in full deployment: typically a Pipe will be installed into the Reel (draws beneath it's central base, so
> connection is invisible), allowing the hose to extend outwards from the reel to the deployed location. We should
> re-investigate the art for the other Reel styles to ensure it matches, and it's worth a re-look in the FlowWorks next
> human walk to ensure they appear correctly in the game. That's either as part of its next cycle or a Polish pass we
> could complete earlier for art and tuning. Continuing...

> Steel drawbridge, modern: option B. Futuristic tank: Option A3. Fountain: Approved, these are all excellent and should
> be kept as valid variants for the fountain. We should do some design work to think about how we could animate the
> fountain beautifully in the game. It's something of a showpiece. I would like to know what code lay behind the fountain
> in FlowWorks so far. If none, I would like to do some of the designing with you now on it.

The fountain animation design is NOT in this ticket: he designs it with the Conductor.

## spec

Read first: `design/concepts/FlowWorks/version/next_version/art_redraws_2026-11-29.md` (how the redraws and their pick
images were made; commit `09fea3f4692f`), and the entry "The south railing of the steel bridge draws over a pawn on the
bridge" in `design/concepts/FlowWorks/version/next_version/README.md` (it holds his rule of this morning).

Part 1, a look in the game (do this first; it answers his question "pre-render or the game"):
- On a free game (ArchSmall first; `game_lock.py`), with FlowWorks' small list, stage one east-west steel bridge of
  each of the four looks (Scrapper, Industrial, Modern, Futuristic) over a pit, railings on, with one pawn standing on
  the deck. Capture each zoomed in, game paused, no hostiles.
- Report, per look, with the capture's full Windows path: does the pawn's body hang below the south edge of the deck
  picture in the game, as it does in the pre-render? Measure it (rows of the pawn below the deck's south edge row).
- If the pawn hangs below the deck in the game, say what would move it onto the deck (the deck picture's width, a draw
  offset, or the pawn's draw position on a bridge cell). Write that as an entry on the next-version README. Build no C#.

Part 2, the south railing redraw:
- The foot of the south railing stands on the south edge of the deck. The railing rises from there over the deck. It
  never starts below the deck.
- All four looks: Scrapper A, Industrial B, Futuristic B (his picks) and Modern (not shown before; show it).
- Futuristic: the pre-render must show the south railing over the pawn, as the other looks do. He saw no correct depth
  there.
- The pre-render places the pawn where Part 1 measured the game places it, or where the README entry says it will be.
  Say which on the image.
- One pick image per look through `src/RimMandrake/Utils/art/pick_image.py`, each with a 2x close-up of the deck round
  the pawn. Nothing of the railing is installed: the install needs the C# of the README entry.

Part 3, enact his picks (art that he picked; install through the art ledger's `art install` only, then `art.py enact`
where a sheet holds the decision):
- The sign over a body under tar: A (short rounded).
- The Modern hose reel ("the firehose"): C.
- The Modern steel drawbridge posts: B.
- The Futuristic tank: A3.
- The fountain: all three designs A, B and C are approved and kept as variants. No fountain building exists, so nothing
  installs; record his approval in the README entry "The fountain has three alternative designs".
- A pick whose install needs code or a design becomes, or updates, an entry on the next-version README, with his words.

Part 4, the reel in full deployment, every reel look:
- His description: a pipe is installed into the reel and draws beneath the reel's central base, so the connection is
  invisible; the hose extends outwards from the reel to the deployed location.
- For each reel look (Scrapper, Industrial, Modern with his pick C, Futuristic): compose the reel fully deployed (pipe
  under the base, hose paid out to a point a few cells away) from the art as it is, and judge it against his description.
- A look that does not match gets a redraw and one pick image. A mismatch that needs code, not art, is a README entry.
- Add one station "a deployed reel of each look" to the list of stations owed to FlowWorks' next walk (the README, or
  the file that the next-version walk stations are kept in; say where you put it).

Rules for every picture that he will see:
- A judge that did not make the picture checks each offered picture first, by `skills/rimworld-art-evaluation/SKILL.md`
  (this run launches no helper: use the pipeline's own judge route or `gpt_consult.py`). A picture that the judge calls
  bad is not offered. Level that is enough: each offered picture has a verdict with its reason. One inspection, then one
  check of the repairs, never a third. A flaw refuses; polish is one line in the verdict record, no ticket.
- Kept art changes only on his pick. His picks above are that word.

## verify

- Part 1: four captures exist and each row of the report carries a measured number, or COULD NOT LOOK with the reason.
- Part 2: `basin_measure.py`-style measurement from alpha, per look: the lowest opaque row of the south railing band
  is on the deck's south edge row (within 2 px), and the band is drawn after the pawn. Red on the pictures of
  2026-11-29 (the band starts below the deck), green on the new ones. Record both readings in the result page.
- Part 3: each install is on the art ledger; each README entry holds his words.
- Part 4: one composed picture per reel look, each with the judge's verdict.

## criteria

- A result page `design/concepts/FlowWorks/version/next_version/art_redraws_2026-11-30.md` with the four parts, every
  picture named by its full Windows path, and what he must still pick.
- Pick images in `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick_redraw\`.
- `./publish` prints PUBLISHED. Close this item with the sha of the result page.
- Not done here: C# for the railing, the fountain design, any walk.

## refs

file: design/concepts/FlowWorks/version/next_version/README.md
file: design/concepts/FlowWorks/version/next_version/art_redraws_2026-11-29.md
file: src/RimMandrake/Utils/art/pick_image.py
file: src/RimMandrake/FlowWorks/Source/Pits/Suspension/RM_DeckArt.cs
