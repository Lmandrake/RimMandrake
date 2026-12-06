# Gimme Some Slack: the vision (0.1.0, and the 0.2.0, 0.3.0 and 0.4.0 deltas below)

Written only from the root paragraph he approved (`record.json` root, OWNER:1793895896496551063), `sheet.md` and his quoted words there. No sentence is inferred. Convergent and Divergent are measured against this text.

1. Gimme Some Slack hides the tidy conduit and draws what a scavenger base really looks like: too-long extension cords sprawling across the floor in loose slack loops and coils, curving slowly, avoiding sharp turns unless they must, and piling against walls.
2. At every three- or four-way junction the cords plug into a joining piece: the long power strip in the Modern look, a junction box in Industrial, connectors in the other two looks.
3. Sagging overhead lines are strung between masts and draw above pawns and buildings.
4. The mess is honest: it faithfully represents connectivity but not the precise conduit path, so every cord explains a real power connection and nothing is drawn that is not wired.
5. A cut line lies on the ground, sparking where it still reaches power and dead where it does not; a sparking end shocks anyone who crosses it on another job, while the colonist coming to fix it is safe, and one setting chooses None, Only downed lines or All.
6. A Wire down alert sends a colonist to re-string a cut span, and a clamp on a neighbour's line steals their power with a steady goodwill drain if they catch you.
7. Even a huge base with many wires and connectors shows no problematic delay when it is rewired.
8. It is judged first on one room of floor cords meeting at a strip, and one cut that leaves a sparking live end and a dead end, with the drawing true to the grid in both.
9. Four looks are told apart by eye, every feature has a working switch, and this mod draws no hoses (those are FlowWorks'); there is no worldgen and no multiplayer support.

## 0.2.0: the vision delta (MINOR, opened 2026-11-23)

Divergent additions, each from his own words; lines 1 to 9 above stay as they are. Every 0.1.1 bar is kept.

10. The look is chosen once for a whole line: All connected on any piece of a line repaints every Gimme Some Slack piece on
    it (floor cords, switches, poles, brackets, the overhead wires between them, and the lamps hooked to it), and nothing of
    another mod's (his words, 2026-11-22: *"GSS needs "change everything on this line" (for GSS items). They don't need to
    change each other's items though."*).
11. Every look menu shows each look with its own icon, the same picture in every RimMandrake mod with these looks (his walk,
    2026-11-20: *"the "change style" really needs some proper icons to represent the different options (true on ALL mods
    that use our style switches)"*).
12. The wall lamp takes the looks as the standing lamp does (his walk, 2026-11-20: *"the Wall Lamp doesn't even have any
    yet"*). The battery takes the looks too, in this mod, by his order of 2026-11-24 (`OWNER:1795546467448705900`, bar
    `battery_takes_looks`); the other machines go to a new mod, Machine Looks
    (`design/specs/2026-11-20-vanilla-electrical-art-home/design.md`).
13. When a gravship takes off, an overhead wire from the ship to an anchor left on the ground snaps (his words,
    2026-11-24: *"Yes, the wire should snap ship-to-ground. Of course it would."*).

What 0.2.0 does not change: no new mechanic, so `GUIDING_PRINCIPLES.md` entries 1, 3 and 5 add nothing here. The icons and
the wall lamp's looks show a real choice the player made (entries 2 and 4). Each look draws only what is wired (line 4).
Mod Settings: the wall lamp's looks ride the master switch, as the standing lamp's do (off: vanilla art, no restart); the
whole-line restyle and the icons are parts of the look picker and add no switch; every 0.1.1 switch stays.

## 0.3.0: the vision delta (MINOR, opened 2026-11-30)

A small increment on his scope answer (`OWNER:1796104415515303327`, about 9:53 PM PST 2026-11-30: *"Seems like GSS doesn't
need a full new version, it's more of an incremental improvement. Agree? If so, let's get that started right now.
EVERYTHING listed there, let's get it all in a small version increment. Or push back."*). Lines 1 to 13 stay. Every 0.2.0
bar is kept; `shock_reach_setting` loses its None value to the new switch (line 17).

14. Before a gravship launches, its launch dialog names each anchor left on the ground whose wire to the ship will snap,
    and where it stands, so the player can cancel and unlink it first. A cut wire and a wire between two anchors aboard are
    not named. The take-off and the dialog use one rule for which wires snap.
15. A fallen overhead wire curves down from its anchor and lies on open ground like a loose cable (his words on the fall:
    *"falls straight, turns by about 90 degrees on the ground, and runs straight again, so it reads as a bent rod"*); only a
    wall forces a tight turn, and a pawn is shocked only where the wire is drawn.
16. A power cord goes into a pipe device such as a pump at a corner, on a diagonal, never through a pipe port (his words,
    2026-11-29: *"The electric cables need to go into pipe devices like pumps that take pipe connections in all directions
    from diagonals... otherwise they look like they come in through a pipe connector and it looks very odd."*). Gimme Some
    Slack owns the contract; FlowWorks declares it on its own devices.
17. Mod Settings gains two plain switches, on by default: *Warn before wires snap at launch* (under Overhead lines) and
    *Live wires can shock* (the reach choice, Only downed lines or All, under it). With every switch off, a colony loads
    and uses vanilla power.

What 0.3.0 does not change: the cord's lay, the looks and the overhead lines' behaviour in play. The launch warning and the
shock switch read the conditions where they act (the ship's footprint and its links; the wire's power), never a biome
(`GUIDING_PRINCIPLES.md` entries 1 and 2). Work that adds no bar is listed in `VERSION.json` `work_no_bar`.

## 0.4.0: the vision delta (MINOR, opened 2026-12-06)

All five asks from his walk of 0.3.0 in one version, on his card answer (`OWNER:1796542560437770675`, about 11:35 PM PST
2026-12-05: picked **All five in one version**), plus the Ignition wind and spark-law conversion. Lines 1 to 17 stay. Every
0.3.0 bar is kept.

18. Any pole with broken wire has a **Safely retract wires** order. A colonist walks to the pole, works a while, and reels
    every broken wire of that pole back to it, even when the far pole is out of reach, gone, or flown away on a gravship.
    The colonist is not shocked by the wires being retracted.
19. Linking, unlinking and retracting pole wires are colonist jobs that take time, about as long as laying conduit along
    the same span. A planned wire draws faintly like a blueprint and carries no power until strung; an unlink keeps power
    until taken down; either order can be cancelled. Pole construction still strings its own auto-link.
20. A crude **shock floor** of frayed broken cable ends can be laid cell by cell on a powered grid, in the look of its run.
    While its grid has power it sparks and zaps what crosses it (drawing power on each zap); when power is cut it lies dead
    and safe.
21. One crude **zap rule** governs every live wire, shock floor and live liquid by the body it hits, never by map or
    faction: people and person-sized animals are thrown back, knocked out and lightly burned (only a weak heart dies, as a
    heart attack); very large animals are staggered and lightly burned; mechanoids and mechanical bodies are EMP-stunned and
    never knocked out. Every zap sparks, cracks, and messages for the player's own pawns. Three taste details wait on his
    decisions (`scope_proposal_0.4.0.md`).
22. A live wire end lying in conductive liquid makes the connected liquid live out to a reach set by the liquid's
    conductivity (salt water reaches farther than fresh water; fuel and oil carry none). Live liquid crackles over its
    whole reach and names its source wire on inspect; cutting the wire's power stops the crackle and the zaps. Gimme Some
    Slack owns the conductivity contract with its default (`IsWater` and `extinguishesFire`), so 0.4.0 ships and passes on
    vanilla water, vanilla sea and spilled fuel without waiting for FlowWorks' next version.
23. With Ignition loaded, live-wire fuel ignition routes through Ignition's ignition law (same player-facing outcome as
    before) and overhead wires lean the way Ignition's wind blows smoke and fire, hanging still in calm. Without Ignition,
    both behave as before. Mod Settings gains plain on/off switches, default on, for wire jobs, shock floors and electrified
    liquid.

What 0.4.0 does not change: floor-cord slack lay, junction strips, theft clamps, gravship launch warnings and the four looks'
palette. Every new mechanic reads its physical conditions (power, body, liquid conductivity, wind), never a biome
(`GUIDING_PRINCIPLES.md` entries 1–5; power draw and grid switches are the in-world brakes). Work that adds no bar is listed
in `VERSION.json` `work_no_bar`.
