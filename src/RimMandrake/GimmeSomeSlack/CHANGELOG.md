# Changelog

Version here must match `<modVersion>` in `About/About.xml`. Never deployed (`.md` is skipped by deploy_custom_mods.py).

## Unreleased

- Overhead power lines draw thinner: Scrapper, Industrial and Modern spans draw at the width the Futuristic lines had (0.095 cells; Scrapper was 0.14, Industrial 0.10), and Futuristic lines draw thinner still (0.0665 cells). A fallen wire stays at 0.6 of its span's width, but never under 0.057 cells, so a fallen Futuristic wire draws as an unbroken line (his walk of 2026-12-15).
- A wall lamp (or any wall-mounted powered device) hung on a wall that holds a power conduit of its net in the wall cell behind it draws no cord and no wall plate: it takes its power from the conduit inside its wall. A wall device on a wall with no conduit in its cell keeps its cord, into the device. A cord brought out of a wall is never brought out at another wall device's spot, so no wall plate is drawn under a lamp (his walk of 2026-12-15).
- A cord or a pole's drop wire into a standing lamp (of any look) ends under the middle of the lamp's base, not on its stem. Where a one-cell building's base stands is read from the picture it draws (its look and facing, its draw size and offset), so a lamp of another mod with a tall stem on a plate is treated the same (his sitting of 2026-12-14).
- A battery in one of the four looks draws its charge bar in the small gauge window of its art, in every facing, filling along the window (vanilla's large bar covered most of the pack). A battery drawn with any other art keeps vanilla's bar (his sitting of 2026-12-14).
- A fallen overhead wire drops from its insulator in one round curve onto the ground, with no V where it touches down: the touchdown may move on along the wire, and the drop may lean toward it or swing to one side, until the turn is round; a coil lies clear of the foot of the drop. A wire broken under 3 cells from its mast may still curl at its foot when it falls up the screen (KNOWN_LIMITS.md).
- A cord whose run ends inside a wall or rock, or at a device it slides under, is laid again as soon as its net turns live or dead (its cord kept the old state until an unrelated change redrew the map, so a fresh build after a reload differed from the running cords by that one edge).
- A device of any mod may declare where a cord enters it (`RimMandrake.GimmeSomeSlack.CordEntryExtension`, `entry` Side or Corners; none = Side). A Corners device takes its cord at a corner of its footprint on a diagonal, on every path, a conduit run under it included, never through a pipe port on the middle of a side (owner, his FlowWorks walk of 2026-11-29). FlowWorks' pumps, pumping stations and liquid works declare Corners. `selftest_gss_cord_entry_census.py` checks every pipe device on a list with both mods.
- A cord that goes through a wall leaves its wall plug or outlet straight, on both sides of the wall, and does not bend sharp past it; a plug facing a power strip lines up with its socket; a device standing against the wall takes the cord straight in under it.
- A wall lamp on the far side of a wall wears its plug at the lamp, not on the wall plate its cord comes through by, and a cord leaves a wall plug or outlet on the fitting's line and slope on both sides of the wall (in-game visit 1 of 0.2.0).
- Every look in a look menu (the build menu's look choice and the Restyle menus) shows its own icon, the same picture in every menu; a Modern colour choice shows the Modern icon and names its colour.
- The vanilla wall lamp takes the four looks as the standing lamp does: pick its look in the build menu or with Restyle, it follows the cable run it is hooked to on "All connected", and with the master switch off it draws the vanilla wall lamp.
- The style button is now "Restyle...", on every conduit cell, switch, pole, bracket and floor lamp. It asks how far first: this item only, all connected, or all on the map (your own things; every faction in god mode), with the number of pieces each will repaint, then the look. A run can now hold more than one look: joining runs settles a look only when both runs have one look each, a piece built onto a mixed run takes the look of the piece it touches, and "All connected" makes a run one look again. The god-mode button "DEV: switch ALL to..." is gone; "All on map" does its job.
- Overhead wires sway in the Gust look by default (Pendulum and Rope stay in Mod Settings).
- A cord end that turns live or dead off screen is laid again at once (it kept its old cord until that part of the map was next redrawn).
- The same rule under every look and default look: a heap's junction boxes draw only the arms in use; a device's power strip points its lead the way the conduit comes, and gives way to the small box where a cut end shares its cell; a strip's plug points at water, a wall or a machine in its own cell; a box beside a pole brings its lead down to the pole's foot in one turn; a tied slack loop keeps off the far fitting's own run.
- Every cord end at a fitting leaves it on the fitting's line and slope, in crowded rooms too (in-game visit 1 read 19 of 399 joins off slope on the owner's review map; 0 of 393 now): one lay for every fitted end, run last, the live cut end's own. A junction box draws only the arms its cords leave by (two conduits side by side, a box in a crowd). A machine with conduit running under it is connected by that conduit, with no second lead. A conduit run that turns a corner into a machine enters its small box from the side. A machine or lamp standing at the tip of the box arm its lead leaves by takes the lead straight in. In a heap of power strips every strip is plugged into another by its own lead. A needless spur's spare loop leaves its box by an arm of its own.
- The setting "Live wires hanging out of walls drip sparks in bursts" is gone: no cord hangs out of a wall since the owner's ruling of 2026-11-16, and the switch did nothing.
- A texture asked for by a path no file system takes is refused with its text in the log instead of throwing inside the game's loader.
- A live cut end is laid to whatever stands close by: a machine, lamp, plate or box beside, ahead of or right behind the end (the lay had three rules of its own that left such cords kinked at their fitting). A join keeps off fittings it does not end at, never comes back over the one it left, and never coils at a doorway.
- A live cut end is laid by one rule and whips as a bend running out along a cord that cannot stretch: it leaves the conduit end straight, joins its cord by a round bend (broad where there is room), and never folds at the join. A short pigtail whips whole, right from its fitting; one with no room for a whipping tail lies still and only sparks (owner 2026-11-16). A lone conduit cell beside a machine ends facing away from that machine. A short lead whose fittings hold most of its cord takes its slack as a wire-tied loop.
- A run of conduit that ends inside a wall or rock enters the face exactly as a run through it does (plate, hole or outlet), with no loose or sparking end; power switch cords come in straight along the switch's stubs (owner 2026-11-16).
- Every cord leaving a plug (every wall face, device and pile plugs) or a strip plug leaves along the plug's own axis, read from one per-art stub table that the acceptance check also reads (owner 2026-11-16).
- One connection draws one cord by default: `cordsPerConnection` ships at 1, stays a slider (owner 2026-11-07).
- A live floor end's glow and thrown sparks follow its whipping tail (owner 2026-11-07).
- A fallen overhead wire lies in a slack S, so a cut span reads as down.
- Modern junctions draw the long power strip; a machine wired to conduit inside a wall draws its cord from the face; cords no longer fold into spikes.

## 1.0.0 — 2026-10-15 (release candidate, not published; repackaged 2026-10-16)

Package DLL: `Assemblies/RimMandrakeGimmeSomeSlack.dll` sha256 `5e523c88…cbce6fa3` (its `.srchash` `# dll:` line),
built from 2b215d4589. A DLL whose hash differs from this line is not the packaged one: repackage.

- 2026-10-16 repackage: every Harmony patch belongs to a Mod Settings feature, and a patch that fails to apply
  switches only its feature off (the player's own choice is kept in the settings file); Harmony applies after both
  settings files load; with Overhead lines off the anchor style menu no longer opens; a conduit end beside a powered
  device draws one cord, not a second sparking end.

- First packaged release: player-facing description, `About/Preview.png` (built by
  `src/RimMandrake/Utils/build_mod_previews.py`), modVersion, and Harmony plus all five expansions declared as requirements.
