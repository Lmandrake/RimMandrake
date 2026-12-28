---
name: rimworld-menus
description: Design and build a RimWorld menu that is beautiful, quick and never cut off — a main tab page, a Window or Dialog, a Mod Settings page, an ITab, an offer or trade or haggle window, a list whose rows open and are answered in place, tabs, cards with living portraits, side-by-side comparison, drag, search. Covers what makes a menu good (order, headings, spacing, fonts, colour, pictures, hover, press, motion, sound, empty states, ten answers in ten clicks), and how to do each in the game's immediate-mode drawing (measured text, scroll views, sliding and fading on the real clock while the game is paused, cached textures, interface scale, narrow screens, translation, cost for each frame, what throws or leaks when a window draws). Use before you write or change any DoWindowContents, DoSettingsWindowContents, FillTab or GizmoOnGUI; when a menu looks crude, cramped, cut or cryptic; when a window flickers, eats clicks, loses its scroll or logs "Exception filling window"; and before you review a menu. For defs, patches and builds use rimworld-modding.
---

# RimWorld menus

A menu of ours has two jobs: the player sees what matters at the first look, and answers without a detour. This file
holds the rules and the shape of the work.

| when you | read |
|---|---|
| write drawing code | `references/drawing.md`: the numbers and the traps of the game's drawing calls |
| need a list that opens in place, tabs, a comparison, drag, search, a setting | `references/patterns.md`: short code that compiles against 1.6 and 1.7 |
| review a menu, your own first | `references/checklist.md`: the list, with the command or the taste that decides each line |
| ask where a claim comes from | `references/history.md`: the sources |

The house look, its shared kit and true-size mock pictures: `~/hansolo/concepts/MenuCraft/DESIGN.md`. The script
beside it (`mocks/draw_mocks.py`) draws a mock of a page in the game's own fonts, art and colours. The script stops
when a text is cut.

## The order of the work

1. **Write the one sentence that the page answers.** "What do my people want to make, and do I say yes?" The block
   that answers it comes first. All else moves down, into a tab, or out.
2. **Count the clicks of the thing that the player does most.** Ten offers must take ten clicks, with the mouse at
   rest. A page that sends the player to the map to answer has failed at this step, whatever it looks like.
3. **Draw a mock at true size before you write code** (`draw_mocks.py`). Use the longest real sentence, not a short
   one. Show it to a reader who knows nothing about it, and ask what each symbol means and what it would click first.
4. **Build with the parts of the MenuCraft kit** (`~/hansolo/concepts/MenuCraft/DESIGN.md` names them). Add a part to the kit when a second window needs it, not before.
5. **Look at the menu in the game**, paused. Use interface scale 1, then the largest scale that the screen allows.
   Look with 0, 1 and 30 rows.
6. **Run `references/checklist.md`.**

## What makes a menu beautiful here

**Order.** What waits for the player comes first. Then who it is about, then the switches, then what was put away. A
block that is empty says so in one line, or folds shut.

**Headings.** Each block has a heading that a newcomer understands with no tooltip: "Ideas waiting for your answer",
not "On the page". A count belongs beside it. A quiet half line at the right may say what the block does. Use
`GameFont.Medium` for headings and `GameFont.Small` for all else.

**Fonts.** `GameFont.Tiny` is banned for sentences, names and numbers: the user called it crude, and the game itself
turns it into Small in some languages, on the Steam Deck and when the player asks. So a layout made for Tiny breaks
there. When a text does not fit in Small, the layout is wrong: give it room, cut words, or move it into a tooltip.
Quiet facts are grey, never small.

**Spacing.** Use few distances and keep them: 4 inside a part, 8 between parts, 12 inside a card, 24 between blocks.
Line up the left edges. A card needs air on all four sides. A menu that fills its width with pictures and cards reads
faster than an indented list.

**Colour.** The game is slate with white words. Add one accent (our gold: waiting, chosen, new). Green, amber and red
mean good, doubtful and bad, and each has a second sign: a tick, a cross, a height, a word. Keep contrast at 4.5 to 1
or more for any text; grey 172 on the window's ground gives 7.8, and white on a bright red gives only 3.5.

**Pictures.** Show the thing, the material and the person. A name with its picture is found at once; a name in a
column is read. Tint a piece with its own material. A picture that stands for an idea (a trait, a craft) always has
its word beside it: of five trait pictures that a fresh reader saw, three were misread.

**People.** A portrait is living (`PortraitsCache`), large enough for a face (44 at least, 84 for a speaker, 150 on a
stage) and next to the words that the person says. What a person says is in quotation marks.

**A record is seen before it is read.** Trust, health of a deal, wear: draw one mark for each event (tick or cross,
thick or thin), and put the number beside it or in the tooltip. A person with no record looks open (rings, dots),
never bad.

**Hover.** Anything that can be clicked answers the mouse within a tenth of a second: a lighter ground, a brighter
edge. What cannot be clicked does not. A tooltip adds; it never holds the only explanation of a heading or a button.

**Press.** The game's own `ButtonText` has rest, hover, press and sound. Use it for the main answer. One main button
for each card; the others are quieter. A button says what happens: "Shake on it: 388 silver", not "Accept".

**The way back.** A press that can be regretted has an undo or a place where the thing went ("Ideas you put aside"),
not a "Are you sure?" for each of ten answers.

**Motion.** Motion shows where a thing came from or went. Budget: 0 to 100 ms for hover and press, 150 ms for a row
that opens, at most 200 to 300 for a window; closing is shorter than opening; fast at first, then slow. The more often
a motion is seen, the shorter and smaller it is. Clicks count from the first frame of a motion. Nothing pulses, except
one thing that cannot wait. A setting turns motion off.

**Sound.** Use the game's own: `TabOpen`, `TabClose`, `RowTabSelect`, `Checkbox_TurnedOn/Off`, `DragElement`,
`DropElement`, `ExecuteTrade`, `ClickReject`. One sound for each act. Nothing that a repeated answer plays may be
long.

**Empty states.** Say what is missing, why, and what brings it: "No ideas are waiting. Your experts look at the store
each morning at 8."

**Speed of repeated answers.** After an answer the next item stands under the same mouse. The list keeps its scroll
and its open row when it is closed and opened again. No window opens, no camera moves, no confirmation comes.

**A menu sits beside the game's own.** Some players love the plain game look. Keep its slate, its brown buttons and
its font. We are richer in pictures and order, not in ornament. A page in a style of its own (paper, wood) reads as
another game.

## The ten rules of the code

1. **Measure, then draw.** `Text.CalcHeight(text, width)` in the font and with the wrap that you draw with. No label
   in a rect with a guessed height. Buttons with long words: measure with `GetWidthCached`, share the width, and stack
   them when they do not fit.
2. **Fit in 1024 x 768 interface units, and a main tab in 1024 x 733.** The game lets the player raise the interface
   scale until the screen is that small, and no smaller. Do not widen a page only because your own screen is wide.
3. **Every `Begin` has its `End` in a `finally`.** So do font, anchor, wrap and `GUI.color`: use `using (new
   TextBlock(...))`.
4. **Never change a list while you draw it.** Remember the answer and act after the loop.
5. **Time comes from `Time.realtimeSinceStartup`.** Ticks stand still in a paused game, and menus are mostly read
   while paused. Compute a motion from its start time; do not add a step in each `OnGUI` call, for one frame has
   several.
6. **Fade with a veil** (a box in the ground's colour, drawn over the content), not with `GUI.color`: half of the
   game's widgets set the colour back to white.
7. **Keep hit places still.** Animate the picture, not the rect that takes the click, the scroll or the slider: the
   engine knows a control by its place on the screen.
8. **Load textures once** in a class with `[StaticConstructorOnStartup]`. Ask for a portrait in one fixed size.
9. **Build lists, filters and long strings when something changes**, not in each event. Draw only the rows in sight.
10. **Every word is a key** in `Languages/English/Keyed`. A sentence is one key with places, never glued from pieces.
    Leave room: a short English label can triple in another language.

## A settings page

- A settings page is the most common menu of ours, and the most neglected. The master switch stands first, with one
  sentence that says what is true when the mod is off.
- Sections have a heading and stand in a list at the left, each with a mark when the player changed something in it.
  Search is at the top.
- One row: the label and one plain sentence at the left, the control in one column at the right. The sentence says
  what the player will notice, not what the code does.
- A slider shows its value and a mark at the shipped value. A changed setting has a small arrow that puts back this
  one.
- A setting that another one switches off stays in its place, grey, and says what it needs.
- The code in `~/hansolo/runs/*/mod/_Shared/SettingsKit/` draws search, folding and a tag that says when a change takes effect. Put new parts in
  new files. A change of an old file there makes every mod that links the file build again (its hash is in the DLL's
  stamp).
- Rules of content (plain switches, shipped defaults): `design/RimMandrake/standing_rulings.md` §Every mod ships
  superb Mod Settings.

## What is not proven

The code of `references/patterns.md` compiles against the DLLs of 1.6.4871 and of 1.7.5041. Nobody has run it in a
game yet. The first window that uses a pattern proves it there; then change this line.