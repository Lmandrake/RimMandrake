# Ignition: Fire & Air

Read the wind and the air to fight a fire, find shelter and reclaim what the ash covers.

The advancing head has a direction the player can read. A gust carries smoke and real sparks across prepared ground. A door or chimney makes a practical difference. After the wind and smoke pass, the colony can clear a path and find its stored goods.


## 0.2.0: the vision delta (MINOR, opened 2026-12-06 on his scope card OWNER:1796542554096423798)

Opened on his card of about 11:35 PM PST 2026-12-05 ("Move-in, storm and hot walls", `OWNER:1796542554096423798`). Every
bar of 0.1.0 stays with its words unchanged. Built in two parts: Explosive Knockback 0.3.0 and Pyrelands 0.3.0 start to
build as soon as part one has green offline tests on main, and all three versions go to one joint walk.

**Correction to the card:** Ignition 0.1.0 already passed hot stone walls, deep ash over paths and supplies, sweeping,
and small-plant cover on fixtures (`hot_wall` and `ash` in `previous/0.1.0/bars.md`). Part two therefore adds the ash
storm as a real weather rule with its look, the fire-start map mark, and a live scenario/walk station showing the hot
wall behind a real wind-driven Burn.

### Part one: the move-in (7 new bars)

1. **Blast smoke** (`blast_show_smoke`, from Explosive Knockback, HIS-4): after a hot blast the player sees one smoke
   that reads as smoke (dark at the root, rolling upward, thinning to grey, leaning with the wind outdoors, not
   spinning, not hiding thrown pawns or goods).
2. **Soot on things** (`blast_show_soot_on_things`, from Explosive Knockback, HIS-2): a blast leaves black soot on
   walls, doors, furniture and built floors, strongest at the centre; removing or repainting restores the prior paint.
3. **Soot on pawns** (`blast_show_soot_on_pawns`, from Explosive Knockback, HIS-2): a person or animal caught near a
   blast is visibly blackened with soot; it wears off and washes off sooner in rain or water, harming nobody.
4. **Each effect once** (`each_effect_once`): beside Explosive Knockback and Pyrelands, the player sees one blast smoke,
   one blast soot, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire
   (Mandrake Patches removes "Set fire to") and one smoke column over a large fire (Environmental Hazards removes its
   decorative smoke column).
5. **Foam path** (`foam_path_through_fire`, from Pyrelands, card 2026-12-05 "Foam to Ignition, soil stays"): a colonist
   carrying the firefoam sprayer into a live fire on an ordered job foams a way through, finishes the job and comes back
   unburned; automatic foam switches off cleanly (stopping a shot in aim), a sleeping colonist does not fire it, and its
   description notes that a shield belt blocks it.
6. **Fire sense** (`fire_sense`, from Pyrelands): a person steps off ground fire has reached or is about to reach, and a
   starving colonist eats before fire duty, on any map.
7. **Incoming fire** (`incoming_fire_from_upwind`): when a mod announces an incoming fire, it starts on the upwind edge
   through fuel (with a declared prevailing bearing when present) and the warning points at the fire that took; with no
   safe upwind edge it waits. Plus a **Fire pace** tuning slider in Mod Settings, one ash store (taking over saved
   Pyrelands ash once at load), and visible smoke banks for declared smoke weather.

### Part two: the storm, the wall behind the Burn, the fire-start mark (2 new bars)

8. **Ash storm** (`ash_storm`): an ash fall in a hard wind drives windblown ash sheets across the map, buries open paths
   and loose supplies outdoors while roofed ground stays clear, and colonists sweep the paths and supplies clear after
   it (Pyrelands' Ash fall weather is the first real source).
9. **Fire-start mark** (`fire_start_mark`): after a large fire a map mark shows where it started and what lit it, fading
   with the scar.
10. **Hot wall behind the Burn** (extends `hot_wall` with a real wind-driven front scenario and walk station; no new bar
    words).

### Not in 0.2.0

A field burned intentionally for farming (owner's words, 2026-12-05), Explosive Knockback's air wave (0.4.0), FlowWorks
liquid fuel/tar smoke/tossed flame (FlowWorks 0.3.0), faction work, held biome mods, and the remaining entries of
`next_version/README.md`.
