# One skin for the whole interface: how it reaches everything

Line: RIMMANDRAKE_ONE_JAWA_AND_STAR_WARS_LOOK_FOR_THE_WHOLE. Design Version: Jawa interface 0.1.0 (before his pick of
the look; the pick opens 0.2.0).

The user, 12:44 PM PST Dec 31 2026: "Yes, the interface should be quite Jawa and Star Wars from the get-go. That
actually does open up making the whole interface of such a kind together... deeply atmospheric and Jawa/Star Wars
related. We did a bunch of work on this already with a mod's help in previous sessions months ago. Maybe time to find
that and connect it to your interface work right about now please."

The user, 1:00 PM PST Sep 5 2026: "I think the console should be more like the ancient ship controls than the rusty
scavenger look. The whole UI should look like you are at the helm of the Utinni. So it can look old and worn but not
brown rusted."

## What this version is for the player

1. From the first screen on, each window of the game looks like a panel at the helm of the Utinni: worn ship metal, thin
   white lines, an amber glow. Nothing looks like a desktop program.
2. The look is the same in the game's own windows, in the windows of our mods, and in the windows of other mods.
3. Text stays as easy to read as in the plain game. Aurebesh is ornament only, never interface text.
4. One switch gives the plain game look back at once.
5. One file holds each colour and each picture of the interface. A change in this file changes all of them.

Bars of 0.1.0 (the part that all three looks share): the home is one file with a check; the game's fields hold the
home's values in a running game; each window of the game draws the skin's frame; the switch gives the game's own values
back; RustChrome is gone. The bars of the look itself (his pick, the final pictures, the font) belong to 0.2.0.

## The pictures he picks from

Three looks of the same three screens (the Droids page, a plain window with a list and buttons, the bottom bar over a
real map) are on one page: `D:\ClaudeWork\rimmandrake\art\jawa-interface-2026-12-31\look.html` (on Archmagi and on
Guardian). The generator of the pictures is in `mocks/` beside this page. Its seven reference pictures are in
`design/Jawa/worldbuilding/ui_references/`.

| look | what it is | from which reference pictures |
|---|---|---|
| A, the wall | a worn red crawler wall, sunk dark plates, chalk outlines, square lamps | 1 and 2 |
| B, the helm panel (our pick) | a dark slate face in a thick grey-green frame with two cut corners, thin white lines, hex and square lamps, a lit white key as the main button, a small teal chart screen | 2 and 4 |
| C, the scope | an amber screen in a grimy housing with loose wires | 3 and the cockpit screen |

Our pick is B, because his words of Sep 5 2026 name it: the helm, old and worn, not brown rusted. A fresh picture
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
  page. They take the colours, and they must not take a thick frame: they are small.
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

`src/RimUtinni/MenuShell/Textures/Skin/skin.xml` is the one home. It sits under `Textures/` because each deploy tool of ours carries that folder (the HanSolo `deploy.sh` copies only the game's own folder names), and the game's texture loader reads only picture files there. It names each colour once (`face`, `plate`, `plateChosen`,
`line`, `ink`, `quiet`, `accent`, `bad`, `good`, `hover`, ...) and each texture once (`button`, `command`,
`windowFrame`, `windowFace`, ...), and it lists the game's static fields with the named colour or texture that goes into
each. Three readers take from it, and nothing else holds a colour of the interface:

| reader | what it does with the home |
|---|---|
| `src/RimMandrake/_Shared/Skin/SkinHome.cs` | the one C# reader, linked as source into each mod that draws with the skin. It finds `Textures/Skin/skin.xml` in the running mods (the last one wins), and answers `Colour(name, fallback)`, `Texture(name)`, `Number(name, fallback)`. With no skin mod in the list it answers the fallback, so a window of ours then draws in the game's own look. No mod needs a reference to the Menu Shell, and neither names a defName of the other. |
| `src/RimUtinni/MenuShell/Source/SkinReach.cs` | the reach: it sets the game's fields from the home and draws the window frame (next section). |
| `src/RimUtinni/MenuShell/skin_home.py` | the Python reader: `check` (the home is whole, each picture is there, the frame fits), `sync` (writes the colours into the RimThemes theme's `meta.xml`), `css` (the colours as CSS variables for a mock page). |

The RimThemes theme folder still holds copies of nine colours and four pictures, because RimThemes reads only its own
files. `skin_home.py check` fails when a copy differs from the home.
Enforced by: `src/RimUtinni/MenuShell/selftest_menushell.py` (five planted faults of the home, each one caught).

The values in the home today are the helm look that already ships. Two values changed in this line: the sunk pane and
the chosen row were brown (38,28,24 and 74,44,30) and are now gunmetal (30,35,33 and 64,71,68), by his words "not brown
rusted". His pick changes the values and the pictures in the home, and nothing else.

## How the skin reaches everything

| what | how the skin reaches it | state |
|---|---|---|
| the ground and frame of each window of the game | one Harmony prefix on `DefaultWindowDrawing.DoWindowBackground` draws the home's tiled face and its 9-slice frame (two cut corners; the close button's corner stays square). A window with a side under 96 px keeps the plain ground and line. | built; UNMEASURED in a running game (see the last section but two) |
| the windows of other mods | the same prefix: a mod's `Window` goes through the same call. Its buttons, tabs, check boxes and panes are the game's widgets, so they take the home's pictures and colours. | built; UNMEASURED in a running game |
| buttons, command squares, the inspect tab fill, the six window colours, the hover tint, right-click menu rows | each is a line of the home's `<game>` list: the reach keeps the game's own value and sets the home's. This is RustChrome's method, with the fields and values read from the home. | built: 15 fields; UNMEASURED in a running game |
| tabs, check boxes, radio buttons, the quiet button, the ability square, tooltips, slider rail and handle, work boxes | one more line in `<game>` and one picture for each. No code changes. | not drawn yet: the pictures belong to the look he picks |
| sunk panes (`DrawMenuSection`) and the small readouts that call `DrawWindowBackground` | colours today (they are set). A thin plate picture for the pane is one more prefix of the same kind. | colours built; the plate waits for the pick |
| the main bar at the bottom, the architect's category buttons, the gizmo grid | they are the game's buttons and command squares, so they take the home's pictures. | built with the buttons |
| the main menu: background, title | the Menu Shell already overrides the planet picture by texture path (`Textures/UI/HeroArt/BGPlanet.png`). The title picture is one more texture path. | background built earlier; title waits for the pick |
| the windows of our mods | they draw with the game's widgets: of 3,628 C# files of ours, 180 draw interface, and only 20 of those hold a colour of their own (72 lines). So the game-level reach already covers them. What the look adds (lamps, leader lines, the lit key, plates with a title) comes from the MenuCraft kit, and the kit asks `SkinHome` for each colour and picture by name. | the reader is built; the kit is a design |
| the Droids window that is being built | its run has the colours of look B and the names of the home (three files in its inbox). It draws with the tech panel button already. | told |

What the skin cannot reach, and what to do about each:

- A window that draws its own pictures or its own colours (20 files of ours; parts of other mods such as RimHUD or
  Character Editor's own art). Ours: replace the 72 lines with `SkinHome.Colour(...)` when the file is next touched.
  Others: leave them; a patch for each mod is a cost with no end.
- A window with no margin (the architect tab, the inspect pane) draws its content up to the edge, over the frame's band.
  The frame's band is 10 px and a window's margin is 18 px, so a window with the standard margin is safe.
  Enforced by: `skin_home.py check` (a band over 18 px is a fault).
- The font. The game's font stays: it is easy to read, and a font needs a Unity asset bundle that we cannot build
  today (see RimThemes below).
- The layout of a window. A skin changes the surface. A window of the game that must look like a panel of the look
  (the trade window, the bills window) keeps the game's layout.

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
| size and weight | 3 MB of code, patches on `Widgets.DrawWindowBackground`, `Window.WindowOnGUI`, `WindowStack.Add`, `Window.Close`, the main menu and the mods page | 1 prefix and 15 field sets, a DLL of 26 KB |
| known faults with our list | with a theme on, the main menu background of Vanilla Backgrounds Expanded is black (found Sep 5 2026, mended by a second copy of the picture inside the theme) | UNMEASURED |

Verdict: we own the skin. The parts that make the interface look like a helm (the frame, the face, the one home that
our own windows read, the look from the first start) are the parts that RimThemes cannot give. The parts that only
RimThemes gives (the loading picture, the moving menu background, a font) are not needed for the look on a window, and
each one is a small build of its own when he wants it. So the Menu Shell no longer needs RimThemes: its hard dependency
is removed, and the theme folder stays for a player who runs RimThemes, with colours that `skin_home.py sync` writes
from the home.

## Measured in a running game

UNMEASURED at the first landing of this page. Cause: each game with a picture was held by another run from 1:31 PM PST
(Steve1, Steve3, Steve4, ArchSmall; Steve2 and ArchBig are kept for the user), and this run stood in the queue. What
the offline checks show: the reach builds against the 1.7 DLLs with 0 warnings; `selftest_menushell.py` is green with
five planted faults of the home caught; the frame picture was looked at on a mock window. What only a running game can
show, and the check for each:

| question | check |
|---|---|
| does the reach set each of the 15 fields, and does the switch give them back | chain `skin_reach_live` of `src/RimUtinni/MenuShell/validation.py` (`SkinReach.Proof`) |
| does each window draw the frame, and how does it look on the options window, the bills window, the architect tab, Character Editor's window | pictures on a small list (all five expansions, advanced zoom, Character Editor, Menu Shell) |
| does RimThemes 1.7 load with our theme, what does it paint, what does it add to the load time | the same list with RimThemes added, the same pictures |

## What is built in this line, and what waits for his pick

Built (the part that all three looks share): the home, its C# reader and its Python reader with checks, the reach (15
game fields, the window frame prefix, one Mod Setting), a first frame and face in the helm material, the deletion of
RustChrome.

Waits for his pick: the final frame, face, plate and lamp pictures; the pictures for tabs, check boxes, radio buttons,
tooltips and sliders; the values of the home; the MenuCraft kit parts that draw the look's own shapes; the main menu
title; whether a font is worth a Unity build.

## The deleted RustChrome

He ordered the deletion on Sep 5 2026 (his card answer "Delete it (Recommended)", after "Rusty buttons are out"). No
other mod loaded it: no `About.xml`, project file, load folder or def under `src/` named it. It was a part of the big
mod Graffiti and Looks, which is not joined yet. Taken from it: the method (keep the game's own value of a static
field, set ours, give the game's value back when the switch goes off; keep one one-colour texture for the life of the
game), and the table of the game's 14 interface texture paths with their sizes, which is in the facts above.
