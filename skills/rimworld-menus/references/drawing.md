# The game's drawing calls: numbers and traps

Read in the code of 1.7.5028 unless a line says otherwise. 1.7 runs without Unity: `UnityStubs` gives the same names, and
a few calls behave in another way. The lines marked (1.7) are such.

## Text

- `GameFont.Small`: one line is 22 high; each further line of a wrapped text adds about 16 (measured on a screenshot).
  `Medium` is about half again as tall.
- `Text.Font = GameFont.Tiny` gives Small when the language's `canBeTiny` is false, when the player switched tiny text off,
  or on the Steam Deck.
- `Text.CalcHeight` and `CalcSize` use the font and the wrap of this moment. Set them first, then measure. Both leave
  colour tags out.
- `Widgets.LabelCacheHeight` caches nothing and ignores a changed width. Use `CalcHeight`.
- `Truncate`, `TruncateHeight` and `ClampTextWithEllipsis` measure letter by letter. Pass the cache dictionary. Its key is
  the text alone, so clear it when the width changes. A cut name needs the whole text in a tooltip.
- `Widgets.LabelFit` falls to Tiny. Do not use it.
- `"...".GetWidthCached()` keeps the width of each text and is emptied when the interface scale changes. It measures in the
  font of this moment: set Small first.
- At the end of a frame, an anchor other than UpperLeft or a wrap left off logs one error. Nothing checks `GUI.color`: a
  forgotten colour tints what is drawn next.
- `using (new TextBlock(font, anchor, wrap))` puts all of it back, also after an exception.
- Languages: a short English label can take two to three times its length in another language, a long text about a third
  more. Other scripts are taller. Chinese and Japanese write no spaces: look whether the wrap is right. Our mods ship
  English only today, so only a test with long texts shows a fault now.

## Buttons and controls

- `Widgets.ButtonText` turns the wrap off when the button is lower than two lines: long words run out at both sides.
  Measure.
- `ButtonText` is drawn with rest, hover and click pictures and the mouseover sound. `ButtonInvisible` gives the sound and
  no picture. `ButtonTextSubtle` moves its text 2 units on hover.
- `Listing_Standard.CheckboxLabeled` measures the label on the full width and draws it 24 narrower, so a label that just
  fills the line is cut. The overload with `tabIn` forgets the indent in the same way. Measure and draw it yourself.
- `Listing_Standard` starts a second column out of sight when the content is taller than its rect. Set
  `maxOneColumn = true`.
- `ButtonTextLabeledPct` shortens the words of the button. `SubLabel` and `SelectableDef` use Tiny.
- `Widgets.HorizontalSlider` and text fields know themselves by their place on the screen. A slider that moves loses its
  drag. Give a text field a name with `GUI.SetNextControlName`, and draw it in every event while it has the focus.
- A float menu costs two clicks and hides the choices. For two or three choices draw them side by side, each with its
  meaning.

## Boxes and pictures

- (1.7) `GUI.DrawTexture` with a border width or a radius draws a plain rect. For round corners use a nine-part picture and
  `Widgets.DrawAtlas`, whose corners are a quarter of the picture.
- `DrawBox` and `DrawAtlas` snap to whole screen pixels at each interface scale. `DrawLineHorizontal` does not: at a scale
  such as 1.25 a line of one unit can look thick or thin. Draw a box of one unit.
- These set `GUI.color` back to white: `DrawMenuSection`, `DrawWindowBackground(rect)`, `DrawOptionBackground`,
  `ButtonImage`, `ThingIcon(rect, thing)`, a disabled checkbox, `HorizontalSlider`, `NoneLabel`,
  `DrawHighlight(rect, opacity)`. So a fade or a tint over a group breaks halfway: draw a veil.
- Colours of the game (0 to 255): window 21,25,29 with edge 97,108,122; menu section 42,43,44 with edge 135; chosen option
  82,71,54 with edge 147,128,96; highlight white at 10 in 100, light highlight at 4; mouseover text yellow.
- A tooltip is at most 260 wide and comes after 0.45 s. Pass `new TipSignal(() => text, id)`: the text is then built only
  when it shows. A string tip uses the text as its id, so the wait of a text that changes each second starts again and
  again.
- A long weapon fills a square icon when it is turned: `Widgets.DrawTextureRotated`.

## Portraits

- `PortraitsCache.Get(pawn, size, Rot4.South, cameraOffset, zoom)` keeps one picture for each size, offset and zoom. A size
  that is animated makes a new render picture in every frame. Fix the size and stretch the rect that you draw into.
- A portrait that nobody asks for is dropped after a second and made again. A page with 30 portraits draws only those in
  sight.
- The picture is drawn anew when the pawn's look changes, so it lives: new clothes and wounds show.

## Scroll views

- The inner rect is 16 narrower than the outer one (`GenUI.ScrollBarWidth`) when the content is taller.
- Inside a scroll view the mouse position is that of the content. `Mouse.IsOver` is false outside the visible part.
- (1.7) The scroll view is known by its outer rect on the screen. When the rect moves or changes its size, turns of the
  wheel are lost. Let the content grow, not the view.
- Draw only rows with `y + h > scroll.y && y < scroll.y + view.height`. `Dialog_Trade` does the same.
- One wheel step moves 40 units (1.7). A view inside a view fights for the wheel: use one scroll for each page.

## Windows

- Inside margin 18. Close button 120 x 40, footer 55.
- `closeOnAccept` is true: Enter closes the window. Set it to false when the page has a text field or an answer.
- A main tab stands at the bottom left, over the bar of 35. Its default size is 1010 x 684. `RequestedTabSize` is cut to the
  screen.
- The page of Mod Settings gets 864 x 584. The game draws the title and the Close button, and saves when the dialog closes.
- The game refuses an interface scale that would leave less than 1024 x 768 units. So this is the smallest screen to
  design for.
- `soundAppear` and `soundClose` belong to the window. `CommsWindow_Open` fits a trade.
- Keep the page, the scroll and the open row in static fields or in the game component, so that they survive a close. A
  static field that holds a pawn or an offer is wrong after another save is loaded: clear it when a game loads.

## When drawing throws

- The game catches an exception of `DoWindowContents` and logs "Exception filling window for ...", again in each event: a
  red flood, and the player sees half a page.
- An exception inside `BeginGroup` or `BeginScrollView` leaves the group open. What is drawn next then stands in the wrong
  place, or the log says "Mouse position stack is not empty". A `finally` for each `Begin` prevents it.
- What throws most often: a pawn who died or left, a def of a mod that is gone, a list changed in the loop, a tooltip on a
  null. Check once, when the page's list is built.
- Catch once at the top, log once, show one sentence, and keep the old way open (a float menu, the plain window).

## Time

- `OnGUI` runs several times for one frame: layout, input events, repaint. Work that must happen once for a frame looks at
  `Time.frameCount` or runs on `EventType.Repaint`.
- `Time.realtimeSinceStartup` and `Time.unscaledDeltaTime` run on while the game is paused.
  `Find.TickManager.TicksGame` does not.
- After a stutter a step can be long. A motion computed from its start time simply ends; a motion that adds steps must cap
  them.

## Drag

- `ReorderableWidget.NewGroup` answers -1 in every event but Repaint. Keep the id in a field.
- The index "to" counts before the old row is taken out: insert first, then remove (`patterns.md`).
- A drag ends when the number of rows changes. Do not add rows while `ReorderableWidget.Dragging`.
- Show that a row can be dragged: the handle `TexButton.DragHash` at its left.

## Cost

- A closed window costs nothing. An open one costs its whole price in each event. The camera and the mouse then feel a slow
  page.
- Costly: `CalcHeight` on many long texts, `Translate` with arguments, LINQ and string building for each row, a search
  through all pawns or things. Do these when the page opens, when an answer changed something, or once a second.
- Measure with a stopwatch around the page's draw method, with 30 rows. Our aim is under 1 ms for a frame; that number is a
  wish, not a measurement.
