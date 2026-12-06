# Explosive Knockback: the vision (0.1.0, and the 0.2.0 delta below)

Written only from the root paragraph he approved (`record.json` root, OWNER:1794468835221748501, his card "Approve as written"), `sheet.md` and his quoted words there, including his cards of 2026-11-13 on mass and blast power. No sentence is inferred. Convergent and Divergent are measured against this text.

1. Every harmful explosion in RimWorld now throws what it hits, other mods' explosions included and fire at half strength; melee and bullets move nobody.
2. A mortar shell beside a colonist hurls them about three cells straight away from it, clean over sandbags, until a wall, a closed door or another pawn stops them hard; they land alive, briefly stunned, and go back to work.
3. Heavier flies less and a bigger blast throws farther: one blast throws a rat farther than a colonist and a colonist farther than a muffalo, and no living creature over the mass limit flies at all.
4. Anything light goes too: loose goods and corpses fly wild through the air, spinning and rebounding off walls, and no open shelf keeps them safe, while closed containers keep their goods and may themselves be shoved a little.
5. When a flammable gas cloud catches, it goes off clump by clump, each burst scattering what lies near it and shoving people one cell unhurt, the Cauldron's gas included.
6. Where a blast meets a pit, its cover breaks and whoever it throws in falls, and goods thrown into a pit can be fetched back out.
7. A shield belt that absorbs the blast keeps its wearer in place, at extra charge.
8. It is judged first on his flagship: a bomb in a storeroom with people in it beside a pit, some goods and some people falling into the pit.
9. Every new part switches off cleanly in Mod Settings; there is no worldgen and no multiplayer support.

## 0.2.0: the vision delta (MINOR, opened 2026-11-24)

Divergent additions, each from his own words of 2026-11-24 (OWNER:1795565769863524396, on the item
RIMMANDRAKE_OPEN_KNOCKBACK_ZERO_TWO_BLAST_SHOW_HE_SAID_GET_CREATIVE); lines 1 to 9 above stay as they are. Every 0.1.0 bar
is kept. His word that it goes to this version: *"Both of these re-openings will of course go to the NEXT version of the
mod."* (OWNER:1795565863812726726).

10. What a thrown colonist carries leaves their hands and flies on its own path (*"Thing thrown colonist carries flies on
    own arc: YES."*). This replaces "for today have them hold it" of line 2's 0.1.0 build; a hose end still drops where
    the carrier stood.
11. A thrown pawn that meets another pawn bruises both, each by the size of the other (*"Thrown pawn lands on another
    bruises both, and the bruising should be proportional to the size of the thing that hit you (BIG creature on small
    creature really hurts small creature, big creature relatively unaffected, tune to common sense elephant/rat, person on
    dog or dog on person, etc.)"*).
12. A blast is our own show, and no other mod's (*"Our own blast show YES. They look horrible right now. Let's drop all
    those mods and replace them with SO MUCH BETTER stuff. Screen shake, bright fiery explosions. Air distortion ripples.
    Proportional to the damage done. Realistic and wonderful. Smoke that looks like smoke, not rotating cartoon cotton. Ugly
    crater scars that look like ugly crater scars. Black soot like Pyrelands (black paint left on things). Soot on affected
    pawns."*). The show changes no damage and no throw. Its design, with what it couples to and what waits for a later
    version: `design/specs/2026-11-24-knockback-blast-show/design.md`.
13. Three polish lines join as work of this version, judged relevant by the Conductor on his word (*"Include all polish
    items too, but judge each of them first as relevant or not"*): a burning gas burst also shoves a person on an intact
    pit cover; a pawn that a sandbag stops short of another pawn hits nobody; each rebound of a thrown good visibly carries
    it on for only part of the way the throw still had left, so the bounces die away.

The bars of the delta are the fourteen new rows of `../record.json` (`carried_thing_own_arc`, `collision_bruise_by_size`,
the nine `blast_show_*` rows, `gas_shoves_pawn_on_pit_cover`, `no_impact_without_contact`, `rebound_goes_shorter`).


## 0.3.0: the vision delta (MINOR, opened 2026-12-06 on his scope card OWNER:1796542557322476758)

Opened on his card of about 11:35 PM PST 2026-12-05 ("Handoff now, wave next", `OWNER:1796542557322476758`), carrying
out his 2026-12-01 rulings `HIS-2` and `HIS-4`. Builds as soon as part one of Ignition 0.2.0 has green offline tests on
main, and goes with Ignition 0.2.0 and Pyrelands 0.3.0 to one joint walk.

14. **Smoke and soot move to Ignition** (bars `blast_show_smoke`, `blast_show_soot_on_things` and
    `blast_show_soot_on_pawns` leave to Ignition 0.2.0 with their tests; new bar `blast_smoke_and_soot_are_ignitions`).
    Explosive Knockback keeps its flash, fireball, sparks, debris, ripple, craters, screen shake and every throw, and
    does **not** require Ignition: with Ignition loaded a blast shows Ignition's smoke and soot once; with Ignition
    absent it leaves no smoke and no soot and logs no error. Its three smoke/soot settings switches leave to Ignition
    and its duration slider covers scars alone.
15. **Landing impact survives a reload** (bar `landing_impact_survives_reload`): saving and reloading while a thrown
    pawn is in mid-flight preserves `landingImpactFactor`, so a no-impact throw still lands without bruising anyone.
16. **Work that adds no bar:** shared test hooks (`RMTestHooks.cs`, reset/digest/trace in RELEASE), `Rules()` settings
    mapping check, rebound scene UNLAID classification, walk sign wording fix, removing the stale comment in
    `RM_KnockbackScenes.cs`, and carrying the disappearing-goods hunt logging into a regular visit.
17. **Kept until 0.4.0:** the reach into the Cauldron's gas by name (`RM_KnockbackCompat.cs`) stays in 0.3.0 because
    the Cauldron is held and cannot yet publish gas flashes through Ignition. The expanding air wave (`RM_KnockbackWhoosh`)
    and reading Ignition's flash signal wait for Explosive Knockback 0.4.0 (`next_version/README.md`).

The bar count moves from 73 to 72 (70 kept from 0.2.0, 3 moved to Ignition 0.2.0, 2 new).
