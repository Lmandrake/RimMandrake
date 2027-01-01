# One skin for the whole interface: how it reaches everything

Lines: RIMMANDRAKE_ONE_JAWA_AND_STAR_WARS_LOOK_FOR_THE_WHOLE (0.1.0, the reach, before his pick) and
RIMMANDRAKE_PAINT_THE_JAWA_INTERFACE_AS_THE_OLD_SCOPE (0.2.0, his pick painted). Design Version: Jawa interface 0.2.0.

The user, 12:44 PM PST Dec 31 2026: "Yes, the interface should be quite Jawa and Star Wars from the get-go. That
actually does open up making the whole interface of such a kind together... deeply atmospheric and Jawa/Star Wars
related. We did a bunch of work on this already with a mod's help in previous sessions months ago. Maybe time to find
that and connect it to your interface work right about now please."

The user, 1:00 PM PST Sep 5 2026: "I think the console should be more like the ancient ship controls than the rusty
scavenger look. The whole UI should look like you are at the helm of the Utinni. So it can look old and worn but not
brown rusted."

## The law for every window of the whole game

The user picked look C on 2026-12-31, 6:40 PM PST: "jawa interface, option (C) all the way!" At 6:43 PM PST he made the pick the
law for every interface: "And we need to capture this for all other UI's we're developing in the game, for the whole game, so
it's all of one cloth."

Look C is **the old scope**: an amber screen in a grimy housing with loose wires, lines of light on dark glass. Each window,
page, button, tab, bar, picker and settings screen of ours takes this look.

- Take each colour, frame and lamp from `src/RimUtinni/MenuShell/Textures/Skin/skin.xml`. Write no colour of your own in a window. C# reads the file through `src/RimMandrake/_Shared/Skin/SkinHome.cs`; a drawn mock reads it through `skin_home.py css`.
- Draw a mock of a new window in this look, never in the plain grey of the game or in a style of its own.
- The bright amber marks what matters, and the soft amber carries the rest. Long text is calm and sharp. The meaning colours of the game (danger, good, quality) stay readable.
- No Earth object, no brown rust, and no Aurebesh as interface text.
- A mod that runs without the Menu Shell falls back to the plain windows of the game.
- This law wins over an older house look, for example the one in HanSolo `concepts/MenuCraft/DESIGN.md`. That page still holds for layout and for how a window behaves.

Pictures of the look: `D:\ClaudeWork\rimmandrake\art\jawa-interface-2026-12-31\C_scope_droids.png`, `C_scope_bills.png` and `C_scope_bar.png`.
Enforced by: `src/RimMandrake/Utils/interface_colour_check.py` (red when a C# file of ours that draws an interface gets a colour of its own; `./publish` runs the check on the changed files). A colour that must stay carries `// SKIN_COLOUR_WHY: <reason>` on its line. The lines from before the law stand on `own_colours_owed.md` beside this page, and each one goes when its file is next touched.

## What this version is for the player

1. From the first screen on, each window of the game looks like an old scope of the Utinni: lines of amber light on dark glass, in a
   grimy housing with loose wires. Nothing looks like a desktop program, and nothing is brown and rusted.
2. The look is the same in the game's own windows, in the windows of our mods, and in the windows of other mods.
3. Text stays as easy to read as in the plain game. Aurebesh is ornament only, never interface text.
4. One switch gives the plain game look back at once.
5. One file holds each colour and each picture of the interface. A change in this file changes all of them.

Bars of 0.1.0 (the part that all three looks share): the home is one file with a check; the game's fields hold the
home's values in a running game; each window of the game draws the skin's frame; the switch gives the game's own values
back; RustChrome is gone.

Bars of 0.2.0 (his pick, look C): each part of the interface that the game draws by itself wears the old scope (list in the
section "How the skin reaches everything"); text has a contrast of 4.5 to 1 or more at each size; danger is red and good is
green on the glass; no flicker and no scan line over text; one setting for how strong the glow is; no frame costs more than
the scatter of the machine.

## The pictures he picked from (his pick: C)

Three looks of the same three screens (the Droids page, a plain window with a list and buttons, the bottom bar over a
real map) are on one page: `D:\ClaudeWork\rimmandrake\art\jawa-interface-2026-12-31\look.html` (on Archmagi and on
Guardian). The generator of the pictures is in `mocks/` beside this page. Its seven reference pictures are in
`design/Jawa/worldbuilding/ui_references/`.

| look | what it is | from which reference pictures |
|---|---|---|
| A, the wall | a worn red crawler wall, sunk dark plates, chalk outlines, square lamps | 1 and 2 |
| B, the helm panel (our pick then) | a dark slate face in a thick grey-green frame with two cut corners, thin white lines, hex and square lamps, a lit white key as the main button, a small teal chart screen | 2 and 4 |
| C, the scope | an amber screen in a grimy housing with loose wires | 3 and the cockpit screen |

Before he chose, our pick was B, because his words of Sep 5 2026 name it: the helm, old and worn, not brown rusted. A fresh picture
judge chose B in two passes. A is the look that his words of Sep 5 turned down (the rusty scavenger look). C's amber
screen is good for a machine's own screen (a droid that is not built yet, a scanner) inside look B.

## What was found of the earlier work

| what | where | state |
|---|---|---|
| the seven reference pictures that he shared | `design/Jawa/worldbuilding/ui_references/` | live; all three looks are drawn from them |
| the shell spec with his pivot of Sep 5 2026 | `./old-designs show design/Jawa/worldbuilding/ui_shell_spec.md` | left the live tree; its facts are in this page |
| the tech panel that he loved ("I love love love the tech panel you made. Rusty buttons are out.") | style `D_helm` in `src/RimUtinni/MenuShell/_artsrc/gen_textures.py` | live: it is the button of the Menu Shell and of look B, and the Droids window already draws with it |
| the Menu Shell mod: a RimThemes theme, menu backgrounds, loading tips | `src/RimUtinni/MenuShell/` | live; it is now the home of the skin |
| RustChrome: brown buttons by texture path, six window colours by reflection | `src/RimMandrake/RustChrome/` | deleted in this line, as he ordered on Sep 5 2026; its method is kept (see below) |
| the MenuCraft kit for our own windows | `~/hansolo/concepts/MenuCraft/DESIGN.md` | a design; no code is built; it draws with the game's slate and brass today |

## How the game draws its interface (measured in the code of RimWorld 1.7)

- A window's ground is one call. `Window.InnerWindowOnGUI` calls `windowDrawing.DoWindowBackground(rect)`
  (`Verse/Window.cs:214`); the default is `DefaultWindowDrawing.DoWindowBackground`, which calls
  `Widgets.DrawWindowBackground`. That function draws a flat colour and a one-pixel box: `WindowBGFillColor` on a white
  texture, then `WindowBGBorderColor`. The game has no window frame picture.
- The game has about 147 window classes (443 result lines of the class search, 3 lines for each class). 8 of them
  switch their ground off (`doWindowBackground = false`): right-click menus, the credits, two debug dialogs, the style
  picker, a profiler window, a cinematic.
- `Widgets.DrawWindowBackground` is also called from about 30 other places that are not windows: gizmos with a readout
  (the slider gizmo, the mech power cell, psychic entropy), alerts, the long-event box, the main menu's boxes, the mods
  page. These small readouts take the colours, and they must not take a thick frame: each one is small.
- A sunk pane is `Widgets.DrawMenuSection`: a flat colour and a one-pixel box again (`MenuSectionBGFillColor`,
  `MenuSectionBGBorderColor`), called from about 40 places (tabs, listings, the thing filter, the health card, research,
  quests).
- Buttons, tabs, check boxes, command squares and tooltips are 9-slice atlases that the game loads once into static
  fields: `Widgets.ButtonBGAtlas` (and `Mouseover`, `Click`), `Widgets.ButtonSubtleAtlas`, `Widgets.CheckboxOnTex`,
  `TabRecord.TabAtlas`, `Command.BGTex` and `BGTexShrunk`, `Command_Ability.BGTex`, `ActiveTip.TooltipBGAtlas`.
  `Widgets.DrawAtlas` keeps a corner of a quarter of the atlas's width and stretches the edges and the middle.
- The colours are static fields that the game reads at each draw: six on `Widgets`, `GenUI.MouseoverColor`, five on
  `FloatMenuOption`. `InspectPaneUtility.InspectTabButtonFillTex` is a one-colour texture.
- A texture path of the game can be overridden by a mod's file at the same path: `ContentFinder<Texture2D>.Get` looks in
  the running mods from the last to the first, then in the game's own resources.

## The one home

`src/RimUtinni/MenuShell/Textures/Skin/skin.xml` is the one home. The home sits under `Textures/` because each deploy tool of ours carries that folder (the script `~/hansolo/harness/run_tools/deploy.sh` copies only the game's own folder names), and the game's texture loader reads only picture files there. The home names each colour once (`face`, `plate`, `plateChosen`,
`line`, `ink`, `quiet`, `accent`, `bad`, `good`, `hover`, ...) and each texture once (`button`, `command`,
`windowFace`, ...), and it lists the game's static fields with the named colour or texture that goes into
each. Three readers take from it, and nothing else holds a colour of the interface:

| reader | what it does with the home |
|---|---|
| `src/RimMandrake/_Shared/Skin/SkinHome.cs` | the one C# reader, linked as source into each mod that draws with the skin. It finds `Textures/Skin/skin.xml` in the running mods (the last one wins), and answers `Colour(name, fallback)`, `Texture(name)`, `Number(name, fallback)`. With no skin mod in the list it answers the fallback, so a window of ours then draws in the game's own look. No mod needs a reference to the Menu Shell, and neither names a defName of the other. |
| `src/RimUtinni/MenuShell/Source/SkinReach.cs` | the reach: it sets the game's fields from the home and draws the window frame (next section). |
| `src/RimUtinni/MenuShell/skin_home.py` | the Python reader: `check` (the home is whole, each picture is there, the frame fits), `sync` (writes the colours into the RimThemes theme's `meta.xml`), `css` (the colours as CSS variables for a mock page). |

The RimThemes theme folder still holds copies of nine colours and four pictures, because RimThemes reads only its own
files. `skin_home.py check` fails when a copy differs from the home.
Enforced by: `src/RimUtinni/MenuShell/selftest_menushell.py` (five planted faults of the home, each one caught).

The values of 0.1.0 were the helm look. Two values changed in this line: the sunk pane and
the chosen row were brown (38,28,24 and 74,44,30) and are now gunmetal (30,35,33 and 64,71,68), by his words "not brown
rusted". The values of 0.2.0 are the old scope.

## How the skin reaches everything

The home's `<game>` list sets 101 static fields of the game (colours, pictures, one-colour textures). What no field reaches is
one of 27 small Harmony patches in `Source/SkinPatches.cs`, `Source/SkinHousing.cs` and `Source/SkinOnWaylith.cs`. Each patch does nothing while the
switch is off. Everything in this table is built and was seen live.

| what | how the skin reaches it |
|---|---|
| the glass and the line of each window of the game and of each mod | the prefix on `DefaultWindowDrawing.DoWindowBackground`: one draw of the dark glass, a shade at its rims, and the amber line with its light, 18 px deep at most, so it stays in the window's own margin. A window whose own margin is under 18 px (the inspect pane, the architect tab, a pawn table) gets a line of 2 px, for it lays its content to its edge. A window with a side under 96 px keeps the plain ground and line. A window over 420 px wide has ticks and three dashes on its upper line. |
| the grimy housing with its screws | `SkinHousing.cs`: 20 px of cast metal OUTSIDE the window, so it takes no room from the content. The engine cuts each window off at its own rectangle, so the housing is a layer of its own that goes to the engine just before its window. It is taken out again before the engine looks for the window under the mouse, so it takes no click (row `housings_are_drawn_and_take_no_click`). The housing of the inspect pane is drawn before the tabs that stand on it, and each housing ends where the bottom bar begins. |
| loose wires | a part of the same layer: they lie on the upper edge of the housing and hang over its right side. Only on a window over 380 px wide that leaves room above and at its right |
| the words of a key, the main key | a key is black glass with a line of light and amber words; the one key that carries a window's act (Accept, Add bill, OK) is lit, with dark words. An answer under a letter is a key too, where the game has bare text. |
| titles | amber, where the game sets its large letter |
| small signs (copy, paste, bin, search, info, arrows, plus, minus, pause), the boxes, ticks and flames of the Work tab | fields, and one patch for the strength of the flames |
| bars with words on them | a calm amber that is lit along both edges. A schedule or an area with a colour of its own keeps it. |
| the clock, the letters, names on the map | dark plates behind the words |
| the bottom bar | a lip of metal above it, amber words and signs |
| buttons, command squares, check boxes, radio buttons, tooltips, sliders, the speed keys, the close X, the portraits of the colonist bar, the title of the main menu | one line of the `<game>` list and one picture each |
| tabs of a window, keys of the bottom bar | the resting ones by a field; the open one is a lit key with dark words, by a patch |
| sunk panes | `Widgets.DrawMenuSection`: a plate with a rounded line |
| the research tree | fields: a finished project is filled amber, the one under work brighter, a locked one dim; a missing part keeps the game's red. Its boxes are whole pixels of the screen, because under an interface scale of 1 the game's own lines vanish on some sides. |
| the cards of an ideoligion's precepts, the ground, lines and numbers of the history graph | two patches, for the game writes these colours in its code |
| text | the ink, by `GUI.contentColor` (next section) |
| scroll bars and text fields | two patches on the engine's own drawing (next section) |
| the windows of our mods | they draw with the game's widgets, so they wear the look with no work. What the look adds (lamps, leader lines, the lit key) a window takes from `SkinHome` by name. |

What the skin cannot reach, and what to do about each:

- A window that draws its own pictures or its own colours. Ours: `own_colours_owed.md` lists 76 lines in 22 files; each one
  takes its colour from `SkinHome.Colour(...)` when its file is next touched. Parts of other mods (RimHUD, Character Editor's own
  art): leave them; a patch for each mod is a cost with no end.
- The Droids window of Droidworks 0.2.0 draws the earlier helm look by itself. Its run knows the pick and the home.
- A window of the game's developer tools (the debug log, the debug menus) passes its own drawing (`DevWindowDrawing`),
  so it keeps the game's look. No player sees these windows in play.
- The font. The game's font stays: it is easy to read, and a font needs a Unity asset bundle that we cannot build
  today (see RimThemes below).
- The pictures on orders and the signs of xenotypes, ideoligions and medicine are content of the game with a meaning in their
  colours. They keep their colours.
- The layout of a window. A skin changes the surface. The trade window keeps the game's layout. The window of a work bench has a layout of its own: `bench_window.md`.

## RimWorld 1.7 does not run on Unity: what its interface ignores

RimWorld 1.7 carries an engine of its own (Waylith). Its copy of Unity's `GUI` class is in `UnityStubs.dll` in the game's root
folder. Read there on 2026-12-31 in 1.7.5041, and seen live:

- A label is drawn with `GUI.contentColor` alone. The text colour of a `GUIStyle` is never read. The engine sets the content
  colour back to white for each event and for each window, so the ink is set at both places.
- A scroll bar and a text field are fixed grey rectangles (`GUI.HandleScrollbars`, `GUI.DrawTextFieldChrome`). The pictures of a
  `GUIStyle` are never read, so the skin draws over them.
- A field that "holds" a skinned style therefore proves nothing. The proof counts the bars and text fields that were drawn
  (row `scrollbars_and_text_fields_are_drawn`).
- `GUI.Window` only puts a window in a line. The engine draws the line in order, each window cut off at its rectangle, and gives
  a click to the last one under the mouse. That is how the housing can stand between a window and the one behind it.
- The engine puts each picture on whole pixels of the screen. Pieces of a frame must be whole pixels long at the player's
  interface scale, or the line jumps at each joint (`SkinReach.WholePixels`).
- A picture that is drawn at half its size loses the colour of its thin parts. The wires have one picture pixel for one of the interface.
- `Source/SkinStyles.cs` does the same work through styles for RimWorld 1.6, which runs on Unity. It was not run on 1.6.

## One colour of light, and the eye

The danger of this look: "One colour of light for every line can tire the eye over a whole game." What guards against it:

- Three strengths: `accent` marks what matters, `line` and `quiet` rest, and `ink`, the colour of long text, is nearly white.
- Nothing flickers, and no scan line crosses text. The glass is flat and dark behind words. (The drawing that he picked shows scan lines over the whole glass. They stay out on purpose.)
- The Mod Setting "Glow of the lines" goes from 0 to full; it ships at 60%. The switch "Jawa interface" gives the game's own look back.
- Meaning keeps its own colours: danger red, good green, the colours of quality.

| text on ground | contrast (WCAG 2; 4.5 is the bar for text, 7 the strict bar for small text) |
|---|---|
| long text on glass, on a sunk pane, on a chosen row | 17.6, 17.2, 10.2 |
| quiet facts on the same three | 9.5, 9.3, 5.5 |
| danger on glass and on a sunk pane | 8.6, 8.4 |
| good on the same two | 14.4, 14.1 |
| a title on glass, the words of a key | 13.2, 11.9 |
| dark words on a lit key, at its upper and its lower edge | 11.4, 9.0 |
| words on a calm bar, on a finished project, on the project under work, on a locked project | 9.1, 8.7, 5.7, 6.4 |

Enforced by: `skin_home.py check` (the least contrast of each pair, the order of the strengths, and the brightest place of the glass).

## RimThemes: what it gives, what it cannot, and whether we own the skin

RimThemes (`aRandomKiwi.RimThemes`, Workshop 1668983184) is a theme manager. Read on Archmagi: version "NX Rev 11.1",
a `1.7/Assemblies` folder with `RimThemes.dll` (3.0 MB) and `LibAPNG.dll`, licence GPL v3.

| | RimThemes | our own reach |
|---|---|---|
| colours of windows, panes, rows, hover, menu rows | yes (keys in a theme's `meta.xml`) | yes (the home's `<game>` list) |
| button, tab, check box, command, tooltip pictures | yes (`Textures/<Class>.<Field>.png`) | yes (one line and one picture each) |
| a real frame around each window | no: one stretched or tiled picture behind a window (`Misc/Tapestry.png`) and a border colour | yes: a 9-slice frame with cut corners, and a tiled face |
| one home that our own windows also read | no: a theme is read by RimThemes only | yes: `SkinHome` |
| the look is on from the first start | no: the player picks the theme in RimThemes' own list | yes |
| a switch back to the plain look | its own settings page | one Mod Setting of ours |
| fonts | yes (a font as a Unity asset bundle in the theme) | no (we have no Unity editor in the build today) |
| loading screen picture and bar, moving main menu background, cursor, music, sounds | yes | no; the still menu background is ours by texture path |
| size and weight | 3 MB of code, patches on `Widgets.DrawWindowBackground`, `Window.WindowOnGUI`, `WindowStack.Add`, `Window.Close`, the main menu and the mods page | 27 small patches and 101 field sets, a DLL of 54 KB |
| at the first start | a window of its own opens over the main menu ("Dialog_Update", its news), and its own picture replaces the main menu background (measured live) | nothing opens |
| the switch back to the plain look beside the other | not measured for its own switch | with RimThemes loaded, our switch gives the 15 fields back (15 of 15 read) but the buttons keep our plates in the picture: RimThemes draws buttons from a copy it took at its start [cause: guess ~70%]. Without RimThemes the switch gives the plain look back. |
| known faults with our list | with a theme on, the main menu background of Vanilla Backgrounds Expanded is black (found Sep 5 2026, mended by a second copy of the picture inside the theme) | three faults seen live on Dec 31 2026 and repaired in this line (next section); open: the weak close X, the quiet button |

Verdict: we own the skin. The parts that make the interface look like a helm (the frame, the face, the one home that
our own windows read, the look from the first start) are the parts that RimThemes cannot give. The parts that only
RimThemes gives (the loading picture, the moving menu background, a font) are not needed for the look on a window, and
each one is a small build of its own when he wants it. So the Menu Shell no longer needs RimThemes: its hard dependency
is removed, and the theme folder stays for a player who runs RimThemes, with colours that `skin_home.py sync` writes
from the home.

## Measured in a running game

`prove_skin_live.py` (what is set, patched and drawn) and `prove_skin_windows.py` (a picture of each window, and the time of a
frame) run in a game that the run holds. Readings of 0.2.0 on Dec 31 2026, 10:40 PM PST, game Steve1 of Guardian, RimWorld 1.7.5041,
31 mods, window 1516 x 920:

| question | reading |
|---|---|
| is each field and each patch in place, and does the switch give the game's own values back | 101 of 101 fields hold the skin; off, 101 of 101 the game's own; on again, 101 of 101; 27 of 27 patches; each glow picture mixed; 9 of 9 rows pass |
| which windows were looked at | options, our Mod Settings, map, inspect pane, gear, architect, work, assign, research, bills, trade, alert letter, a menu of orders, Droids, ideoligions, history: each at his interface scale 0.75, at scale 1, and with the skin off |
| time of a frame on the map, skin on and off | 16.7 and 16.7 ms; 12 pairs, median difference 0.0 ms, middle half -0.2 to 0.2 |
| processor work of a frame on the map | 5.4 and 5.0 ms; median difference 0.1 ms, middle half -0.6 to 0.6 |
| the same with the research window open | frame 16.7 and 16.7 ms, median difference -0.1; processor work 6.0 and 7.4 ms, median difference -0.8 |

So the skin costs no frame time that this machine can show. Other games ran on the machine at the time.
The full mod list, once, on ArchBig (2027-01-01, 311 mods loaded, interface scale 1.5): 101 of 101 fields, 27 of 27 patches, 9 of 9
rows; 14 of 16 windows read. Not read: Droids (the full list holds no Droids tab) and ideoligions (the game did not open the tab).
Windows of other mods (the research page, the policy columns, the trade buttons) take the skin.

Fresh judges that saw only the pictures, four rounds (`scratch/old-scope/judge/` of agent storage on Guardian). Legibility: long text
"reads calmly and sharply"; "the amber does not tire the eye, because long text stays off-white". Look, beside the three pictures
of C: 4 of 10 for the first build, 6 of 10 for each later one. The first mark moved the housing out of the window and gave it weight,
screws, black keys, amber words and the calm bars. What the last judge still misses: scan lines (out on purpose), a wider and rougher
housing, and the blue, green and white signs of the game's own orders and lists.

Faults that only the running game showed, in 0.1.0 and 0.2.0, each repaired:

| fault seen in the pictures | cause | repair |
|---|---|---|
| a window let the scene behind it show through | the face colour had alpha 235 of 255 | the home's `face` is opaque |
| long streaks on each large window | a draw with picture coordinates over 1 does not repeat the picture on this engine | every draw stays inside 0 to 1 (row `the_face_is_drawn_inside_the_picture`) |
| the frame's band under the content of tight windows | those windows have a margin of 0 px or 6 px | the reach reads the window's margin; a tight window gets the thin frame (row `windows_with_room_get_the_frame_and_tight_windows_get_the_line`) |
| white text and grey scroll bars, though each style held the skin | the engine reads no style (section above) | `SkinOnWaylith.cs` |
| a slider with no rail | `Widgets.DrawAtlas` shows only the upper and the lower quarter of a 32 px picture at 8 px height | the rail is painted in those quarters |
| a category of the architect with nothing to build in it was lost in the dark | the game draws it at alpha 26 of 255 | the home's `off` is 130 |
| the amber line jumped one pixel beside a corner | pieces that were not whole pixels long at scale 0.75 | `WholePixels` |
| the housing of the inspect pane covered the first order and the top of the bottom bar | 20 px of metal where the game leaves 14, and a bar that was drawn before | the orders start 10 px further right; the housing ends at the bar |
| the plate behind the clock was not drawn | its height was forgotten in the engine's layout pass | the height stands until the next one |
| the history graph stayed grey-blue | the patch sat on a call that the history tab does not make | the patch sits on `DrawCurveMeasures` |

Pictures: `D:\ClaudeWork\rimmandrake\art\jawa-interface-2026-12-31\final\look.html` on Guardian and on Archmagi, before and after.
The pictures of 0.1.0 are in the folder `live` beside it.

## Where he meets the look

The Menu Shell is in each list of a game that he walks, with no staging. HanSolo's `harness/menu_shell.sh` puts main's build into the
game and names it in the list, at each deploy of a run and at the start of each walk; a headless game gets nothing. The list step is
`every_list_mods.py walk`. Off: `RM_MENU_SHELL=0`. Tests: `harness/selftest_menu_shell.py` and `selftest_every_list_mods.py`.

## The paintings

Codex painted the materials: the metal of the housing (taken from the picture that he picked), the dark glass, the key, the screws
and the loose wires. `_artsrc/cut_old_scope.py` cuts them to `_artsrc/old_scope/`; `_artsrc/gen_skin.py` makes each picture from them
with the colours of the home. After a change of a colour run `gen_skin.py`, then `skin_home.py sync`, then `skin_home.py check`.

## The deleted RustChrome

He ordered the deletion on Sep 5 2026 (his card answer "Delete it (Recommended)", after "Rusty buttons are out"). No
other mod loaded it: no `About.xml`, project file, load folder or def under `src/` named it. The mod RustChrome was a part of the big
mod Graffiti and Looks, whose parts are not merged into one mod yet. Taken from it: the method (keep the game's own value of a static
field, set ours, give the game's value back when the switch goes off; keep one one-colour texture for the life of the
game), and the names of the game's interface textures, which are in the section "How the game draws its interface".
