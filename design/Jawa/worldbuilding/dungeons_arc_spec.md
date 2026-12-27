<!-- status: live -->
# The dungeons arc — Assailant complex + six Forsaken vaults

> 🔶 **BUILD SPEC, not final creative lock-in.** `FUTURE_VECTORS.md` names this arc
> explicitly "Assailant flesh dungeon + Forsaken vault design **with the owner**" —
> full creative lock-in (exact map authoring, dialogue/letters, hand-finish
> set-pieces) stays a bench sitting, not a solo pass. What follows consolidates
> everything already RULED across `ASSAILANT_FLESH_DUNGEON_1` and
> `VAULT_DUNGEON_CONCEPT_1` (both closed 2026-08-30) into one buildable spec, adds
> the technical route (KCSG via the bridge, confirmed available), drafts the safe
> pieces for real, and marks every remaining creative call HELD FOR OWNER.
> Build items: `ANCIENT_WAR_LAB_1` (§2) and `VAULT_DUNGEON_BUILD_1` (§3), in
> `infrastructure/state/items/`.

Sources this leans on, not restated in full: `reconciled_lore/03_deep_history.md`
(the canon triad, the Assailant, the vaults), `infrastructure/state/canon.yml`
(`rakata.*`, `assailant_reveal_arc`, `cradle_memory`, `anomaly_content`),
`ANCIENTS_AS_RAKATA_SPEC.md` ("the dark half"), `vault_siting_prep.md` (the six
sites), and `review/assailant_flesh_sheet.decisions.json` +
`review/assailant_flesh_sheet.html` (the 70-def content palette, owner-ruled
keep-for-dungeon 2026-08-30). Register: `Rakata` endonym, **`the Forsaken`**
exonym in all authored player-facing text.

## 0. Ruled vs drafted here vs held for the owner

| | source |
|---|---|
| **RULED** (owner sittings, do not re-litigate) | site families, thaw-gate concept, guardian register, learning chain/endgame, vault count+siting+type mix, concentric grammar doctrine, wake/loot/leave payoff ladder, LARGE maps, template-then-hand-finish authoring route — all cited below with their canon.yml/item-history source |
| **DRAFTED FOR REAL, this pass** | this doc's narrative/site writeup for both dungeons; the content-palette-to-defName assignment (§2.3, §3.4); the map-layout CONCEPTS (§2.4, §3.3); one illustrative KCSG `StructureLayoutDef` skeleton (§3.5); the quicktest-proven verify bar (§3.6) |
| **RULED 2026-09-01** (owner, via BENCH cards) | thaw trigger = QuestNode + map signal; power core = vanilla `AIPersonaCore`; vaults 325×325; V5 gets a new organic landmark; `RUT_` tier for all dungeon defNames; KCSG pawn symbol = `SymbolDef`+`pawnKindDef`; territories mod = Faction Territories (§2.7, §3.8, §3.9) |
| **RULED 2026-10-12** (owner, ledger; §2.1, §2.6) | the Cradle strike and the lab dive are either/or, and the hook for going in is an ancient Rakatan hyperdrive that fits the Utinni; the breakout always starts and the specimen choice sets how bad; a failed containment spreads reinfection. **Replaced in part 2026-12-26** (§2.6): Archon's own bomb destroys the lab from outside and is Archon's wish; to take the drive lets the enemy out into the world. Open parts: §2.9; the specimen design is delegated, §2.10 |
| **HELD FOR OWNER** | exact KCSG authoring of all templates and all seven maps; dialogue/letters for the reveal beat, the wake/loot/leave branches, and the ship-claim thread; per-vault hand-finish set-pieces; the territorial-access conflict mechanic (its own item); the bridge placement writes for the seven sites |

## 1. Shared spine

Both dungeons are the same reveal economy wearing two faces (canon.yml
`assailant_reveal_arc`, owner ruling on point 4 of `VAULT_DUNGEON_CONCEPT_1`):
ship memory-fragments triangulate, the Forgotten Arsenal/Free Droid Enclave
(FDE) trust chain gates what the ship will reveal, and both site families sit
in the Umbra: the Assailant complex IS the ancient war lab beneath the Chill
(§2.2, `ANCIENT_WAR_LAB_1`; access crag tile 5873), and vault V6 is tile 20853
on the same nightside. **The frozen Rakata and their frozen killer sleep in
the same dark — one pilgrimage, two revelations.**

- **Register guard** (canon.yml `rakata.victims_and_tyrants`): the Rakata are
  victims AND were themselves tyrants; the Assailant is never named, never
  sympathetic, and its horror is that it could do this even to the Rakata.
  Tyranny is REVEALED content — never ambient in a pre-reveal bio, label or
  tooltip, in either dungeon.
- **The Anomaly exception** (canon.yml `anomaly_content`): zero ambient Anomaly
  content in v1, except — the Assailant dungeon may use the Anomaly
  fleshmass/entity toolbox, and the sarlacc's own design (separate item) may
  draw on it too. Nothing else touches Anomaly content. The vault dungeons are
  NOT covered by this exception (per `VAULT_DUNGEON_CONCEPT_1`'s sitting brief:
  type-② vaults were describable without it).
- **No-worldgen doctrine** (`CLAUDE.md`, `the_one_map.md`): Ash'karr is the one
  frozen map. Nothing here generates a new planet or a new map layout at
  runtime from a seed — every site below is a FIXED tile on the existing,
  already-painted world, authored in place via the bridge's KCSG tools
  (§3.5) exactly the way every other piece of Ash'karr content is authored.

## 2. `ANCIENT_WAR_LAB_1` — the impact site: the war lab

### 2.1 What it is

**The Assailant's one and only impact site, and the ancient war lab built over
it, are the same place.** Owner, 2026-10-10 (story sitting card 5, typed):
*"It's the same location. It landed, secretly, and unfortunately immediately
sent out some scouts that infected other regions. The Rakata thought they came
and contained it immediately, built the war lab over it, and eventually
excavated a huge site around the impact crater in their efforts to study,
control, and contain it. But before that could ever succeed or fail it became
clear the original scouts were replicating all over the planet and the war was
on. Eventually containment breach in the War Lab triggered emergency statis
systems that froze them there, and they waited out armageddon in suspended
animation. Eventually the Chill propane liquid body filled in over the War Lab
and forgot their story from the world... until now."*

So this dungeon is the war lab (`ANCIENT_WAR_LAB_1`, `biomes/the_propane_lakes.md`
§8) and the huge excavated crater the Rakata dug around the impact point. It
was "unknown and undetected at the time, and triangulated far too long after
all hope of response had been lost" (canon.yml `assailant_reveal_arc`). It is
not a routine map-embedded ancient horror (those occur on regular maps per the
Arsenal/Rakata/Assailant background hum); it is *the* site, the one place the
whole war traces back to.

What waits inside, owner 2026-10-10 (card 1, typed): the Assailants elsewhere
*"have effectively been neutralized by time and the slow efforts of the rust
cathedral over millennia already … Except the original assailants left in the
war lab. They remain fully armed and capable of reinfecting the entire planet
just like before and starting it all over again."* Its register (card 2,
typed): *"Horrible experiments frozen in progress against the Assailants,
hideous mutations and adaptations the other way too. Two immoral forces locked
in lethal combat, and an emergency system activation that froze the whole
place a LONG time ago when containment was detected... but it was far too
late."* The specimens (card 3, typed): *"Player decides what to do. Then there
is the start of a breakout. Then a chance to recover or fail."*

**The breakout, RULED 2026-10-12** (owner, by question card, ledger
`WARLAB_SPECIMENS_DESIGN_BREAKOUT_CHOICE`): *"Specimen choice vs breakout →
Breakout always starts; choice sets how bad; If containment fails →
Reinfection spreads"*. The option text recorded with the ruling: *"failure =
reinfection spreads from the lake across the world over seasons, game
continues harder."* So the player's choice never prevents the breakout; it
sets its severity. A failed recovery does not end the game: the Assailant
spreads outward from the lake over seasons and the game goes on, harder.
What the choices are, what starts the breakout and what a recovery leaves
are set by §2.10 (delegated, PROVISIONAL).

### 2.2 Site — beneath the Chill, in the Umbra

The war lab lies beneath the Chill (the propane lake, `RM_TheChill`) in the
Umbra region, under the island crag at tile **5873** that reads as the lab's
access (`the_propane_lakes.md` §8; `the_chill_warlab_routes_spec_2026-09-27.md`).
Region **The Umbra** is the named gazetteer region (`ASHKARR_WORLD_DEFINITION.md`
§3). Vault V6 (tile 20853) is a separate site on the same nightside. The FDE's two deep-nightside refugee seats (Coldfire,
The Cracking Station) are "the last waypoint, rumor carriers" (owner ruling,
`ASSAILANT_FLESH_DUNGEON_1` history 2026-08-30). The
entry gate is the war lab's, not a separate one (§2.3). The lake's ending is also when the Fever Wood's sekkulaath rises; its damage is confined
to its own region, permanently (owner by question card 2026-10-12: *"How far
does the sekkulaath rising reach? → Its region only, permanently"*; design in
`sekkulaath_rising_crater_event_2026-11-01.md`). Bridge
placement stays HELD FOR OWNER/FOUNDRY at a down-window
(`rimworld-world-editing`'s `world_commit`, one driver at a time).

### 2.3 The thaw-gate

Owner ruling verbatim (`ASSAILANT_FLESH_DUNGEON_1` history, point 4): *"a
really huge complex with meaning and powerful knowledge, weaponry, defenses,
and a reason to have remained. Perhaps utterly frozen in the cold depths until
the players begin to wake/thaw it by bringing an old power core to its hidden
location."*

**Mechanical reading (drafted here, not yet built):**

- **Pre-thaw state**: the complex is inert on arrival — dormant fleshmass
  terrain/growths present as set-dressing (no guardian spawns, no hostile
  faction), the frozen witness scene visible but unreachable/sealed, a single
  legible objective (a socket requiring "an old power core") at the inner wall
  of the approach band (§2.4), the one warm chamber of §2.8. Its hiding place
  is the sealed door itself: no one reaches it without passing gates 1 to 3
  below.
- **Trigger**: the player HAULS/DELIVERS a power-core item (`AIPersonaCore`,
  §2.7) to that socket.
- **Thaw = activation**: delivering the core flips the complex from dormant to
  hostile — guardians come online (the register below), previously-sealed
  passages open, and the reveal beat (§2.6) becomes reachable. This is a
  one-way state change, a QuestNode + map signal (§2.7). `RUT_VaultHeart` is
  the proven socket: a refuelable that takes one `AIPersonaCore` and never
  gives it back (`vault_thaw_quest_family.md` §2.1, §6).
- Gating context: entry itself is mid-campaign, after the sleeper-sympathy arc
  is established (owner ruling point 5, `ASSAILANT_FLESH_DUNGEON_1`) — the
  quest chain that leads a crew here is downstream of droid trust → Cathedral
  trust (§2.6), not an early-game find.

**The gate order — the one place it is written.** Delegated design (`delegation_policy.md` §1;
item `ASSAILANT_WARLAB_BUILD_MERGE`; record and judge status `infrastructure/state/delegated/2026-11-01/warlab_merge_gate_order.json`), JUDGE-KEPT 2026-11-25 on every hard read (ban #8 by his card of 2026-11-02).
The core socket and the two-key gate do not compete: **the two keys let you in; the core wakes
what you came in to.** The socket is inside the door, so the order is forced.

| # | gate | what passes it | what it changes | source |
|---|---|---|---|---|
| 1 | **Reveal** (the ground key) | a route opens the ground: the lake's ending, an early blast, or Routes 2 to 5 | `groundOpen`; the door can be seen | 2026-09-12 and 2026-09-27 rulings; `the_chill_warlab_routes_spec_2026-09-27.md` |
| 2 | **Garrison, if early** | beating it. Only a blast with no codes in hand posts one | nothing, until the last guard is down | card 8; `warlab_garrison_early_blast_2026-11-01.md` §4 |
| 3 | **The codes** (the door key) | `RUT_RakatanCommandCodes` used at the lab | the door opens. The crew stands in the approach band, and the complex is still dormant | 2026-12-01: codes open the intact door. An Imperial breach (Route 6) gives access without them. |
| 4 | **The core socket** (the wake) | an `AIPersonaCore` seated. One-way | inner passages open, guardians wake, and the 15-day stasis clock of §2.10 starts. Everything past here is §2.10 | 2026-08-30 and 2026-09-01 rulings |

- **Why the wake starts the clock.** Nothing here is a third key to the lab. Gate 4 is the
  deliberate step the 2026-08-30 ruling asked for, the same one the vaults use. The stasis has
  run for an age on the drive alone (§2.10); powering the complex on draws on it. A crew that opens
  the door and leaves has broken nothing, and no clock runs.
- **Route 6 replaces gate 3 only.** The door is broken and *"exposing the War Lab for player entrance
  without action"* is about the entrance, so the approach band stands open, with Imperial dead in it.
  The socket still stands sealed and unwoken behind it, the player still decides whether to seat a
  core, and no clock starts until then. *"Nothing the player does bypasses the door"* is unaffected;
  gate 4 is not a door. What overran the Empire is the last watch at the inner wall, which goes back
  to its posts.
- **The strike branch** (since 2026-12-26 this is Archon's bomb, §2.6; whether the ship's own weapon still strikes is open) skips all of this: it ends the lab from outside (§2.6). Gate 4 is the wake,
  which is the dive, so by *"strike OR dive, never both"* no strike follows gate 4. **RULED 2026-11-02** (owner, by card: "Up to what point can the player still call the Cradle strike? → At the wake, gate 4"; §2.9 question 2): the
  point of no return is seating the core. Before it, even after the codes open the door (gate 3), and even
  when Route 6 opened it, the crew may enter and scout the dormant approach band, leave, and still call the
  strike. Route 6 needs no special rule.

**Who stands where, and when (the §2.5 roster against hard ban #8). RULED 2026-11-02** (owner, by
card: "Does ban #8 bind the lab site too? → Biome map only"; the gloss is in `the_propane_lakes.md`
§6 #8). The ban binds the biome map only. On the lab's site map, Assailant creatures appear only as
specimens, and only after the wake; the mechanoids stay the lab's only guards. So the last watch is
the only thing that ever guards the lab, and the §2.5 roster is what the lab guards and studies, not
a guardian of it: it goes live on this site map only, after the wake. The 2026-09-07 gloss draws the
same line: *"live and dangerous under containment is not the same as resident weapon-fauna roaming
the biome map."* So neither the ban nor the §2.5 roster changes:

| who | where | before the wake | after the wake |
|---|---|---|---|
| **The last watch**: `Mech_Lancer`, `Mech_Centurion`, the turrets | interior band, behind the inner wall | on post behind a sealed wall, unseen; never in the approach band | active, and hostile to crew and flesh alike |
| **The §2.5 guardians**: the frozen mutations of card 2, the Assailant's fabric and growths | interior and core bands | inert in the stasis, set-dressing; no live pawn | live hostiles, this site map only |
| **The originals**: the four specimens | the four `RUT_WarLabContainmentCell` | props | props until the §2.10 breakout, then live |

No `wildAnimals` row and no biome spawn for any of them, before or after. The criterion *"no guardian
spawns before the trigger"* means none the crew can meet: the approach band stays empty and no flesh
pawn exists. *"The last watch"* stays continuously on duty, behind the wall.

### 2.4 Layout concept (drafted, not authored)

One dungeon, not six — no concentric-grammar requirement here (that's the
vault doctrine, §3.3). Proposed three-band structure keyed to the thaw state:

One three-band dungeon: this one and `gen_war_lab_layout.py`'s approach, interior
and core are the same bands.

1. **Approach / outer galleries** — behind the door, frozen, inert, Rakatan
   shielding dressed in dormant fabric (Floor/wall-fabric + Growths groups,
   §2.5): the complex reads as ancient and sealed, not yet dangerous. The socket for the power core sits at the
   transition into band 2, so delivering it is a deliberate, irreversible step
   inward, not something a crew stumbles into by accident.
2. **Interior — the digested works** — post-thaw, guardians online. Set-pieces
   built from the `VFEI2_InfestedShip{Chunk,Module,Part}` family: "a Rakatan
   structure being DIGESTED — the only place tyranny and victimhood are shown
   in one image" (owner ruling point 4). This band carries the bulk of the
   Guardians group.
3. **Core** — the embedded witness + `FleshmassHeart`/`FleshmassNucleus` as the
   reveal-beat centerpiece; ship memory-fragment loot lives here (canon.yml
   `assailant_reveal_arc`: "loot recovered here triggers ship memory-surfacings
   — the dungeon feeds the ship its own past").

### 2.5 Content palette (drafted for real — the actual 70-row sheet, not invented content)

Owner ruling (`ASSAILANT_FLESH_DUNGEON_1` history, 2026-08-30, point 2): **ALL
70 rows of `assailant_flesh_sheet.html`** are the fabric/guardian roster,
frozen in `assailant_flesh_sheet.decisions.json` (`blanket: keep-for-dungeon`,
`decidedCount: 70`). Three rows get a **site-only exception** to their
campaign-wide cut (un-cut for this dungeon's placement only, cut everywhere
else): `DeadColumnMod`, `Trispike`, `Metalhorror`.

| group | count | representative defNames | role |
|---|---|---|---|
| Floor / wall fabric | 8 | `Flesh` (terrain — the dungeon floor), `Fleshmass` (corner-linked wall/floor atlas), `AA_BlackJellyWall`, `HorrorHive`, `VFEI2_HiveDoor`, `VFEI2_InsectJellyWall`, `VFEI2_KemianHive`, `AA_BlackCreep` (terrain) | the complex's own substance |
| Growths | 16 | `FleshmassHeart` (reveal-beat centerpiece candidate), `Fleshbulb`, `FleshSack`, `HorrorCrysalisVisceral`, `VFEI2_Hivenode`, `VFEI2_Jellyspreader`, glow-pod family | ambient life/set-dressing between bands |
| Guardians | 35 | Anomaly entities (`Bulbfreak`, `Chimera`, `Devourer`, `Dreadmeld`, `Fingerspike`, `FleshmassNucleus`, `FleshmassSpitter`, `Ghoul`, `Gorehulk`, `Noctol`, `Revenant`, Shambler family, `Sightstealer`, `Toughspike`, `Metalhorror`⚑, `Trispike`⚑) + Black Hive family (`AA_BlackDefiler`⭐, `AA_BlackScarab`, `AA_BlackSpelopede`, `AA_BlackSpider`, `AA_AcanthamoebaGiganteaHuge`, `AA_FoamBelcher`) + VFEI2 apex insectoids (`VFEI2_Empress`, `VFEI2_Patriarch`, `VFEI2_Gigalocust`, `VFEI2_Gigamite`, `VFEI2_Ironclad`, `VFEI2_Hellbeetle`, `VFEI2_Megawasp`, `VFEI2_Acidspitter`) + Horrors bonus find (`BroodLord`, `Terrorworm`, `Visceral`) | the body-horror core. ⭐ `AA_BlackDefiler` is already canon-assigned "The Assailant's flesh" on the turret register — the first hardware of this register. ⚑ site-only exceptions |
| Set-dressing | 11 | `VFEI2_InfestedShip{Chunk,Module,Part}` (★ direct match for the digested-Rakatan-works image), `AA_BlackCreeper`, `AA_BlackHiveMound`, `TrapIED_Deadlife`, `DeadColumnMod`⚑, `VFEI2_{Creeper,JellyFarm,LargeBurrow,Petroglypher}` | the reveal-beat set-pieces + hazard dressing |

**Guardian register split** (owner ruling point 3): Anomaly fleshmass/entity
toolbox = the body-horror core; **ONE sickly-pale reskin pass** over the
Geonosian living turrets (thornspitter/worm/vilelobber) = the Assailant's OWN
emplacements, visually distinct from the Hive so a player never confuses
Assailant guardians with ordinary Geonosian ones. The reskin pass itself is
new art work, not scoped/drafted here — a `generating-rimworld-sprites` job
for a future build session.

### 2.6 Learning chain / endgame (RULED)

Owner ruling verbatim (canon.yml `assailant_reveal_arc`): the ship "remembers
how to talk to the Rust Cathedral, only to discover it's been talking to the
FDE and no longer trusts the Cradle." Chain: **earn droid trust → earn
Cathedral trust → Cathedral reveals "Where the infection started... and
remains to this day" (the war lab) → the Cathedral wants the Cradle as its
pyrrhic surgical strike against the Assailant → releasing that knowledge to
the Hutts requires a deal protecting the Cathedral's "beautiful young
children," the droids.**

2026-10-10 story sitting, binding on this chain:

- **Cathedral trust opens the Spire, not the war lab** (card 7, typed):
  *"Earning the Cathedral's trust allows you to enter the Spire to obtain the
  codes needed to get into the War Lab"*. Crew-led route: Cathedral trust → Spire entry
  → codes → War Lab. Route 6 admits the crew through the Empire's breach without codes. The Cathedral still never grants the codes themselves
  (`ashfall_research_base.md` §6).
- **The strike target is the war lab: the frozen original Assailants** (card
  11, decision taken by question card). Why the Cathedral wants it (card 1,
  typed): *"The rust cathedral wants to complete its revenge: destroy them
  once and for all. Only the sad shattered remains of the assailants will
  survive as homages to patient hatred. Then there is the fear that the empire
  might get ahold of it and use it against civilian populations like they did
  with the Death Star."*
- **Strike OR dive, never both — RULED 2026-10-12** (owner, ledger
  `CRADLE_STRIKE_RECONCILE_WITH_LAB_DIVE`, his words): *"You're right. (2) and
  now we need to build a hook as to why the players would go in there.
  Rakatan technology I'd say. It's got the Hyperdrive needed for the Utinni to
  finally leave the planet, an ancient Rakatan one that will fit the Utinni."*
  Option (2), as the ledger records it: *"one or the other — strike (full
  Cathedral trust, lab lost) OR go in and defy the Cathedral."* So the player
  chooses. Letting the Cradle strike keeps the Cathedral's full trust and
  loses the lab and everything in it. Going in defies the Cathedral, and the
  reason to go in is an ancient Rakatan hyperdrive inside, the one that fits
  the Utinni and is what it needs to leave the planet. Open parts: §2.9. (Replaced in part 2026-12-26: the next point.)

- **Archon presses the crew to destroy the lab — RULED 2026-12-26** (the user, by card): in its hall Archon offers the
  crew the destruction of the War Lab. If the crew agrees, it gives *"the access codes to allow them to enter the
  Spire... where they must confront the military-mind that remains there with the access key needed for the War Lab
  itself."* Then it asks the crew to scout the bottom of the Chill, and only after that speaks of the bomb that leaves *"a huge
  crater where the Chill used to rest"*. **His cards of that evening:** *"The bomb should destroy the place completely and is the wish of archon."* The ship finds the drive by its own scan just before the drop. The crew then drops the bomb (the lab, the drive and the garden are gone, and the crew stays), or keeps the bomb and opens the ice with the Sarlacc's core or a gentle way to go in, or leaves by the portal in the asteroids.
  *"Going for the star drive also starts the walking cycle for the enemy causing the release on the world but allowing the players to leave."* So once the drive is lifted, something gets out; an agent's reading, not his: the seals and the picks of §2.10 then decide how many. **At 10:35 PM:** after the drive the crew should drop the bomb all the same, *"And it will seem like it ends the enemy and all is well"*, until it shows *"that something has survived and escaped"*. Archon *"Turns it's forces on the enemy, broadcasts to the rest of the planet that the enemy has arrived"*, the Empire fights it too, and Archon *"never trusts the Utinni again"*. A crew inside that leaves the drive can plant the bomb by hand; to get out *"isn't guaranteed"*. Open: whether the ship's own strike stays. The
  whole road: `design/truestore/the_road_to_the_war_lab.md`; the page for a builder: `/home/mandrake/hansolo/concepts/SpireAndWarLab/DESTROY_THE_WARLAB.md`.

Register: the Rust Cathedral SPEAKS (has a voice, treats the droids as its
children); FDE nightside refugees are the last waypoint before the site.
Quest-chain authoring for this arc rides `rimworld-quests` and is
HELD FOR OWNER/build.

### 2.7 Rulings landed 2026-09-01, and what is still held

**RULED (owner, 2026-09-01, via BENCH cards):**
- **Thaw trigger = QuestNode + map-trigger signal.** Delivering the power-core
  item to the marked point flips the map state. Vanilla quest vocabulary, no
  custom C#. If at build time a node is genuinely missing, that is a finding
  to file, not a licence to write a DLL.
- **The power core = vanilla `AIPersonaCore`.** No new item, no new art. It is
  already in the campaign's salvage set (`design/Jawa/art/salvage_palette.tsv`);
  the fiction is that only an archotech core runs hot enough.
- **Naming tier: `RUT_`.** Every StructureLayoutDef / QuestScriptDef for this
  complex is campaign content (`design/NAMING_SCHEME_PLAN.md` tier test).

**Still held for the owner:**
- The actual KCSG `StructureLayoutDef`(s) for all three bands, authored and
  placed via `jawa/kcsg_place`.
- The pale-Geonosian-turret reskin art.
- All dialogue/letters for the reveal beat and the Hutt-knowledge-deal thread.

### 2.8 Assailant complex text — drafted 2026-09-11, owner AGREED (PROVISIONAL)

Written under the three-voice law recorded the same sitting (canon.yml
`narrator.butler_register_src`, `game_fact_voice`, `cathedral_voice`).
Provisional per the owner's standing word on dungeon text ("This will likely
change in the future and that's ok").

**The Cathedral reveals the location** — ships the owner's own calibration
burst VERBATIM (canon.yml `cathedral_voice` src), the coordinates beat wired
to the quest at build.

**Arrival** —
- Game: "The complex is dormant. Nothing inside is active. One chamber, deep
  in the structure, is warmer than the rest."
- Narrator: "And so they came to the oldest door on this world, and knocked. In
  the old crew's day, no one knocked here. In the old crew's day, no one came
  here at all."

**The socket** —
- Game (owner verbatim): "There is a socket. You have seen its shape before:
  the ancient power cores and mind cores."
- Game: "Seating a core will activate the complex. This cannot be undone."

**Thaw** —
- Game: "The core is seated. The complex is powering on. Hostiles are waking."
- Narrator: "The enemy's house drew its first breath in an age. The ship
  remembers that sound, and had gone a long while without it. The visitors,
  naturally, went further in."

**The witness, at the core** —
- Narrator: "Here are the works of the masters of the ship's makers — glyph and
  girder, first-rank and pitiless — and here is what became of them: swallowed
  slowly, without malice, without hurry, the way sand takes a wreck. They ruled
  a world and were eaten by something that never learned their name. It has
  never been settled which half of that sentence is the sadder."
- Game: "Fragments recovered. The ship will react to these."

**Memory surfacing** (the Narrator IS the lore channel, `cradle_memory`) —
- Narrator: "Ah — the fragment has opened a channel. The ship remembers this
  sky: black with lift-smoke, every voice on every band counting losses, and the
  count never finishing. There. It is closed. It would be kind not to ask for it
  again tonight."

### 2.9 Open questions from the 2026-10-12 rulings (for the owner, not decided)

These are agent-drafted questions. Nothing below is ruled unless marked RULED.

1. **What does defying the Cathedral cost?** (Since 2026-12-26 to defy it is to go for the drive against its wish; the cost, ruled that night: "Archon never trusts the Utinni again and tells them so", and it does not turn on the crew.) Trust lost, hostility, the droids' standing, the Hutt-knowledge deal (§2.6 chain)?
2. ~~Where is the choice made?~~ **RULED 2026-11-02** (owner, by card: "Up to what point can the player still call the Cradle strike? → At the wake, gate 4"; `WARLAB_DIVE_DECIDE_JUDGES_STUCK_AT_THREE`). The point of no return is seating the core (gate 4, the wake). Before that, even after the codes open the door and even when Route 6 opened it, the crew may enter and scout the dormant approach band, leave, and still call the strike. Once the core is seated, no strike (§2.3, §2.10). Route 6 needs no special rule.
3. ~~Is the hyperdrive the only way off the planet?~~ **RULED 2026-12-24**: no. There are many ways (`design/truestore/ways_to_win.md`), so the strike branch keeps the others.
4. **Does leaving the planet end the game?** v1 is ruled open-ended, nothing rolls credits (`design/Jawa/campaign/CAMPAIGN_ARC_GATHER.md` G14). What happens after the hyperdrive is fitted is unruled. So is how it relates to the older "punch through the orbital blockade" endgame (`desert_world_design.md` §4-Orbital).
5. ~~Does the breakout happen on the strike branch?~~ **RULED 2026-11-02** (owner, by card: "Does the Cradle strike skip the breakout? → Strike ends it, no breakout"; `WARLAB_STRIKE_DECIDE_JUDGES_SPLIT_TWO_ONE`). No: the strike ends the lab outright, and *"Breakout always starts"* applies to the dive. §2.10 carries it.

The specimen choices and what a recovery leaves are in §2.10.

### 2.10 The specimens: the choice, the breakout, recover or fail (REPLACED IN PART 2026-12-26: a crew that lifts the drive lets some of the enemy out, §2.6) — DELEGATED 2026-11-01, SHAPE KEPT BY HIM 2026-11-02, STRIKE CUTOFF OWNER-RULED 2026-11-02, JUDGE-KEPT 2026-11-02 (ROUND 6), NUMBERS PROVISIONAL

Delegated design (`delegation_policy.md` §1, class `design`; item
`WARLAB_SPECIMENS_DESIGN_BREAKOUT_CHOICE`; judge record
`infrastructure/state/delegated/2026-11-01/warlab_specimens_breakout.json`). Three fresh opus rounds
said REDO, the last finding only mechanics gaps and no ruling contradiction. He then ruled on the
shape (owner, by card, 2026-11-02: "What should happen to the dive design? → Keep shape, fix, 4th
judge"; `WARLAB_DIVE_DECIDE_JUDGES_STUCK_AT_THREE`): the five console choices, the breakout and
recover or fail stand; round 3's gaps are fixed below (seals work from either side, a stated pace
and hold time, the Held Lab's kill outcome); one more fresh judge was authorized past the
three-round stop. Round 4 (2026-11-02, GPT via `gpt_consult.py`) found round 3's four gaps fixed
and one new defect, the late-strike carve-out. Round 5 (fresh opus) said REDO on the same point:
where the strike stops being callable. He ruled it (the wake, gate 4; below), which closed
`WARLAB_DIVE_DECIDE_JUDGES_STUCK_AT_THREE`. Round 6 (fresh opus, the whole section with his
rulings landed) said KEEP. The judge record holds every round and its verdict. It
works inside his rulings of 2026-10-10, 2026-10-12 and 2026-11-02 (§2.1, §2.6) and overturns none. The detail is not his, and any line falls to his word.
All numbers are PROVISIONAL.

**The shape, from his three sentences:** *"Player decides what to do. Then there is the start of a
breakout. Then a chance to recover or fail."* The stage is the lab core: the four built
`RUT_WarLabContainmentCell` tanks, the archive and the reactor (§2.4 band 3).

**Why the choice is forced: the hyperdrive is holding the stasis.** The emergency stasis of card 5
has run for an age on the one source big enough to carry it, the ancient Rakatan hyperdrive that
fits the Utinni (§2.6). So the reason to go in and the thing holding the door shut are one object,
and the player cannot take the prize and leave the lab as it was. This is an invention of this
section, not a ruling. The drive sits in a bay in the core, and the containment console stands
beside it.

**What starts the breakout: the first of three things.** On the dive it always starts: no path that
wakes the lab avoids it. The strike has none (ruled, its own paragraph below).

1. The player's choice finishes at the console.
2. The hyperdrive is lifted from its bay, with no choice made. That counts as *Leave them* below.
3. The stasis decay runs out, also as *Leave them*. Seating the core (§2.3, gate 4)
   started a 15-day clock, shown as a plain game-fact countdown. A crew that
   walks away from the lab therefore still gets a breakout, on a map it may not be standing on: an
   unattended breakout runs on its schedule (below) and fails when its first specimen passes the
   outer gate, as the window closes. A crew that never wakes the lab
   never starts the clock and has not made the dive.

**The choices.** One pick, made once at the console. Each sets how bad the
breakout is, never whether it comes. The price of the milder picks is what the lab would otherwise
have given.

| choice | what is done | cells that fail | seal window | what it costs or pays |
|---|---|---|---|---|
| **Burn the cells** | the lab's own purge fires through the tanks | 1 of 4 | 5 days | mildest. Burns the archive, the study records and the frozen experiments with them, and burns out the seated core |
| **Hold them** | the core is cross-fed to the stasis to take the drive's load | 2 of 4 | 4 days | keeps the records. The originals stay alive under seal for good |
| **Loose the experiments** | the frozen Rakatan experiments are thawed at the specimens | 2 of 4, plus experiments | 3 days | a third side on the map: the experiments hunt specimens and crew alike. Keeps the records. This is the tyrants' own answer, chosen knowingly |
| **Take a specimen** | one tank is drawn into a sealed casket, the other three fail | 3 of 4 | 3 days | pays the Specimen Casket (below). Worst of the deliberate picks |
| **Leave them** | no pick; the default of triggers 2 and 3 | 4 of 4 | 2 days | the worst breakout, and the only one that came from not deciding |

The hyperdrive is never a stake of the choice: every pick leaves it obtainable, as the strike is
the branch that loses it (§2.6). A pick takes the load off the drive for good: the console moves
what stasis remains to the reactor, and under Hold them and Take a specimen to the seated core. So
lifting the drive after a pick starts nothing and fails no further cell.

> **REPLACED 2026-12-26: the ship refuses a sample.** The user, on a card, asked if a player may carry a frozen sample out:
> *"Can try, but the ship would actually refuse it at a distance. The Narrator himself would speak something like, but the
> creatures surely knew that their vessel itself would rebel against such an atrocity being ferried away, and they shunned
> as the traitors helping it escape."* So the pick below stays as a thing to try, and it pays nothing: no casket comes
> aboard, none is studied, and no tool comes from it. A node is cleared by assault. The paragraph below is the older design.

**The Specimen Casket.** One sealed casket item, carried as cargo. While held it raises Empire heat
through the existing machinery (`warlab_garrison_early_blast_2026-11-01.md` §2: no second meter); this
is the fear of card 1, *"the empire might get ahold of it"*. Studied once, it unlocks one tool that
kills a reinfection node outright. It never opens by itself and is never a pet or a colonist.

**The breakout (start of the third act).** Failing cells release live originals into the core. They
move outward band by band, core to interior to approach to the outer gate, the way they moved
once before. The lab's mechanoids, the last watch (`the_propane_lakes.md` §8), attack them
as readily as the crew: two immoral forces, with the player between them.

**Recover or fail: one check, at the seals.** The band boundaries carry three bulkhead seals, the
last at the outer gate. Their relays are dead until the breakout starts and wake in order from the
core out: the first at the start, each later one when the seal before it is shut or a specimen has
passed it. **Every seal works from either side:** it has a panel on each face, and either panel
opens or shuts it. So no seal can lock the crew out: whoever stands on the far side of a shut seal
can always open it again, and a pawn shut in can always open its way out. Opening takes a moment.
**Shutting takes one pawn 8 in-game hours of work at a panel** (the hold time; a Mod Settings
number). A pawn hurt or attacked breaks off; the work done stays, and any pawn can take it up. A
shut seal stops everything behind it, and opening it lets that out again. A failed cell opens at
once. A cell that did not fail stays shut, its specimen still in stasis: it counts as sealed, and
the crew can open it to kill what is inside.

**The pace is a schedule, not a pawn's speed.** The originals come out of an age of stasis slow to
rouse, and the breakout is held at game level as a schedule. With W the table's seal window, a
released specimen stays in the band it is in for W/3, then crosses the next boundary; its lord keeps
it inside its band until then. So an unopposed specimen passes the outer gate exactly as the window
closes, W after the start, and the window is that moment, not a second condition. Two things cut
across the schedule. A crew pawn in a specimen's band, or a panel being worked on that band's outer
seal, draws it at full speed to attack. And a specimen in a fight does not advance: its band clock
pauses, and if a fight carries it across a boundary it is in the new band from then, its clock
starting again. So each seal is a fight: 8 hours at a panel while every live specimen in that band
comes for the pawn working it, and the more cells failed the harder that is. With the map unloaded
nothing fights, and the schedule runs alone.

- **Recover:** before anything below happens, every live specimen is dead or behind a shut seal.
  Whatever is sealed in is then settled by the choice.
  - Under Burn the cells, Leave them and Loose the experiments, the purge settles it. It warns
    the moment the check is met, and one hour later fires through every sealed band, in the cells
    and out of them: every specimen there dies, and so does every pawn, crew included. It kills and
    burns nothing else; the drive survives it. A pawn shut in has the hour to open its seal and walk
    out, but opening any seal in that hour calls the purge off, and the breakout goes on until the
    check is met again. Recovery latches when the purge fires.
  - Under Hold them and Take a specimen, recovery latches at once: the core's feed puts every
    sealed specimen back in stasis, in the cells or out of them. A pawn shut in comes to no harm
    and opens its way out. From that moment one telegraphed Imperial attempt on the site is owed
    within a year, and nothing the crew does afterwards calls it off (only a defeated Empire sends
    none, as at the garrison). The records are the archive in the core,
    read at its console and never carried off; what has been learned from them stays learned. The
    core runs the stasis and the archive on one circuit: when the last held specimen dies, at any
    time and by any hand, the feed burns out and takes the archive and the seated core with it, and
    the lab is the Shattered Lab. The owed attempt still comes; against a lab with nothing alive in
    it, it is a fight on the site that can start no failure. If the crew killed every original
    before the check was met, the lab latches as the Shattered Lab the same way, and the attempt is
    still owed. So the records last only as long as the originals live, and the attempt is paid
    either way: the Hold price cannot be dodged by killing what it kept. The Specimen Casket is
    cargo, not a live specimen, for this check.
  - Recovery latches in every case: seals may be reopened afterwards, because everything behind
    them is then dead or in stasis, so the drive stays reachable in every end state.
- **Fail:** a specimen passes the outer gate, or
  the crew leaves the map with one loose (alive and not behind a shut seal). That last case is the run with the drive, and it is
  allowed: the player may take the prize and let the planet pay. One specimen out is enough. That
  is how it went the first time: *"immediately sent out some scouts that infected other regions."*

Failure latches the moment it happens and nothing undoes it: killing everything afterwards is part
of the road to stopping the spread (below), not a recovery. Sealing alone stops nothing after a
failure: a sealed specimen is still alive, and no purge or stasis comes to settle it.

Leaving does not freeze the lab: the breakout's state is held at game level, so it resolves whether
or not the map is loaded.

**What a recovery leaves.** A recovery itself spreads nothing. What stays on the planet is the site,
in a state set by the choice. The one later road to reinfection after a recovery is the Held Lab's
Imperial attempt, below, and only if the crew loses it:

| choice recovered | the lab afterwards | on the planet |
|---|---|---|
| Burn the cells | **the Shattered Lab**, cold and safe; the originals are dead, and only *"the sad shattered remains"* stay as set-dressing | the threat is over for good |
| Hold them | **the Held Lab**, sealed, the originals alive, on the core's own feed | no spread. One telegraphed Imperial attempt on the site comes later, whatever the crew does; stopped, it never recurs, and if it succeeds while an original lives the failure below begins. The price of keeping the records. Killing the last original makes it the Shattered Lab, records and core burnt, and the attempt still comes |
| Loose the experiments | **the Feeding Lab**, the originals dead, the experiments loose in it; a permanent danger site. If no experiment survived, it is the Shattered Lab instead | they do not replicate and do not leave; the site stays hostile for good |
| Take a specimen | as the Held Lab | as the Held Lab; the ship refuses the casket (2026-12-26), so none is in the hold |
| Leave them | **the Emptied Lab**, a ruin; the originals dead, the records wrecked in the fight | the threat is over for good |

**What a failure leaves (ruled; the detail delegated).** His ruling: *"failure = reinfection spreads
from the lake across the world over seasons, game continues harder."*

- A **reinfection node** is a world site. The first opens the moment failure latches, so no failure
  passes without one: a specimen that reaches the gate leaves the map and is that node. Any specimen that reaches the gate after that opens the next listed site at once, ahead of the season. Another
  opens each season after that, walking outward from the crater along a fixed, hand-authored list
  of sites. Nodes replicate, as the scouts did: the second and third open in the next two seasons
  whatever has been cleared by then, so a failure always spreads over seasons. Tiles are named at the one painting
  (§1 no-worldgen doctrine). The spread adds and removes sites only: it never rewrites a tile or a
  biome and rolls nothing. A node's assault map is one fixed, hand-authored layout, the same at every
  node, and the same failure runs the same way in every game.
- A node closes the world site it sits on (trade, quests, landing) until cleared, and sends raids
  at the nearest colony map. It never ends the game, and there is no win or lose state on it (G14).
- Its palette is the Black Hive and VFEI2 rows of §2.5 only. Anomaly content stays inside the lab
  (canon.yml `anomaly_content`), and the lake's biome stays free of resident Assailant fauna (hard
  ban #8): a node is a site, never ambient wildlife.
- **It can be pushed back.** A node cleared by assault (the casket tool is gone since 2026-12-26)
  stays cleared until the list runs out, and its site reopens scarred. After the third node, the list stops advancing for good only when every node is
  cleared and every specimen left in the lab is dead. Both stay possible all game. While either
  remains, a new node opens each season. When the list runs out, the next node retakes the site
  cleared longest ago. With every listed site taken, no node opens: the spread is saturated and the
  raids go on. So failure is a long
  war the player can finish, at a price: every season spent is more of the list closed, and nothing
  undoes the raids already survived.
- **The game stays harder after the war is won.** Every open node adds 5% to the threat points of
  all raids, capped at +40%, and the peak reached is a floor that clearing nodes never lowers, so every failure leaves at least +5% for good.

**The strike branch (Archon's bomb since 2026-12-26, §2.6): RULED 2026-11-02** (owner, by card: "Does the Cradle strike skip the
breakout? → Strike ends it, no breakout"; §2.9 question 5). The strike ends the lab outright, with
no choice, no breakout, no recovery and no reinfection, and the drive is lost (§2.6). *"Breakout
always starts"* is the dive's. His words on the strike: *"destroy them once and for all. Only the
sad shattered remains of the assailants will survive as homages to patient hatred."* Everything else
in this section is the dive, and the dive begins at the wake (gate 4, §2.3). By his *"strike OR
dive, never both"*, no strike can be called once the lab is woken, so nothing in this section is
conditional on one. **The cutoff: RULED 2026-11-02** (owner, by card: "Up to what point can the player still call the Cradle strike? → At the wake, gate 4"; §2.9 question 2). A strike can be called up to the wake, even after the door is open and even when Route 6 opened it; such a strike ends the lab before any of this starts. Seating the core is the point of no return.

**Player-facing text (three voices, never mixed; canon.yml `game_fact_voice`, `narrator`,
`cathedral_voice`).** The word for the player is "specimens"; the enemy stays unnamed.

- Game, at the console: "The hyperdrive is powering the stasis field. If it is removed, the stasis
  fails. The containment system accepts one instruction."
- Game, at the start: "Containment is failing. Seal the bulkheads before a specimen reaches the
  outer gate."
- Game, on failure at the gate: "A specimen has left the complex."
- Game, on failure by leaving: "Containment has failed. Specimens are loose in the
  complex."
- Narrator, on recovery: "And so the scavengers shut the door behind them, which
  is more than their betters managed. It is not to be called a victory. That
  word has been used in this building before."
- Rust Cathedral, on failure: "You went in, you went in, little ones, I said WHERE and you heard
  WHEN... it walks. It walks again. All the long patient years... the great work... how long...
  how long..."

**Build notes (not built by this item; owed under `WARLAB_BREAKOUT_BUILD_SEALS_HOLD_THE_LINE`).**
Live specimens need a confirmed PawnKindDef: none exists, and the cell's props-only shape stays
right until the breakout (the `RUT_WarLabContainmentCell.xml` header says what to change). The ban
on live specimens before the breakout (the same header) holds; after it, his ruling puts them on the
map. Who counts as a guardian in the lab is §2.3. Mod Settings owe a spread-pace knob and the seal hold time. The first functional script ships with
the build.

## 3. `VAULT_DUNGEON_BUILD_1` — the six Forsaken vaults

### 3.1 What they are

The "breached vaults" `03_deep_history.md` already names as containing the
self-replicating flesh — plus the other two triad members. Canon triad
(`03_deep_history.md` "The vaults — three things inside"): **① mechanoid
garrisons** (the vault held, everything still switched on), **② the enemy's
flesh weapons loose** (the vault was breached and lost), **③ frozen Rakata**
(the rare emotional scene).

### 3.2 The six sites — RULED, restated from `vault_siting_prep.md`

Owner ruling (`VAULT_DUNGEON_CONCEPT_1` history, point 1): **all six candidates
as proposed.** `vault_siting_prep.md`'s own header called every row a
PROPOSAL — that flag is now stale; the table below is the accepted siting.

| id | tile | region | type | landmark | siting notes |
|---|---|---|---|---|---|
| V1 | ~~678~~ **11353** | Rust Cathedral (core) | ① garrison | `AncientGarrison` (stays recorded at 678 — see note) | inside the 236-tile Cathedral biome, Arsenal's densest ground; 9.4° from **No Owner** (FDE) — desecration risk. **Re-sited 2026-09-18, `VAULT_THAW_FIXED_TILES_UNFIREABLE_1`** (defect, not a design change): tile 678 measured `biome=Ocean, waterCovered=true` live — a land dungeon site cannot generate there. 11353 is the nearest tile in the same 236-tile `RUT_RustCathedral` cluster (1.45° away, elev/temp essentially identical), settlement-free. Live-reconfirmation that 11353 itself is still land is owed — the CSV this table was built from has now been shown able to drift from the live/frozen world. The pre-authored `AncientGarrison` landmark is unmoved at 678 and is now decoupled from the site tile; see `gen_vault_quests.py`'s header comment. |
| V2 | 4000 | Scorch (Cathedral halo) | ① outer works | `AncientLaunchSite` | pollution-halo ring; 3.1° from **No Owner** — the vault the Enclaves actively contest; pairs with V1 as an outer-works/core demo if wanted |
| V3 | 9167 | Fall Line | ① garrison, route-spread | `AncientGarrison` | 49° of arc from V1, independent of the Cathedral trip; sits on the Empire's Ashgarrison chokepoint — Imperial patrol territory |
| V4 | 17461 | Deadstone | ② flesh loose | `AncientWarehouse` | Nightside ground reachable without a deep-nightside trip; 15.0° from Site Aurek. |
| V5 | 37 | Slough | ② flesh loose, second instance | none pre-placed | `AB_GelatinousSuperorganism`, exactly on the terminator (arc 90.0°) — a second ② from the opposite play route; 10.4° from Dripstone (Homestead Defense League); needs a landmark authored |
| V6 | 20853 | **Umbra** | ③ frozen Rakata (the one) | `AncientWarehouse` | deepest nightside of all six (−70.2 °C, arc 159.7°); farthest from any road/settlement (20.3°) — the rare scene is not a stop on the way to anywhere. Adjacent to the Assailant complex (§2.2) |

Mix: ①×3 (V1–V3), ②×2 (V4–V5), ③×1 (V6). All six independently verified
settlement-free by tile id against the live 121-tile settlement set
(`vault_siting_prep.md`). **Bridge placement not yet done** — same down-window
pass as the Assailant complex, HELD FOR the actual write.

### 3.3 Structure — one concentric grammar, varied per type (RULED)

Owner ruling (`VAULT_DUNGEON_CONCEPT_1` history, point 2): **ONE concentric
grammar, varied per type** — outer ring states the vault's condition at a
glance, then a garrison ring, then the core payoff. Partial raids are viable
(a crew can hit the outer ring and leave); the core always costs. Players
learn the vault language across all six.

| ring | type ① (garrison held) | type ② (flesh loose) | type ③ (frozen Rakata) |
|---|---|---|---|
| **outer** (state warns) | disciplined, powered — walls intact, lights on, patrol routes legible | torn open from inside — breach visible, wreckage, the thing that got out left a trail | dark, frost-locked — cold-damage terrain, silence, no power |
| **garrison** | the fight — Arsenal mechanoids at density, doctrine turrets (grav-rail artillery, Singularity Cannon class per the canon turret roster — vault doors guarded by world-enders, which IS the promise of the loot) | Anomaly-adjacent bioweapon guardians per the §6c contamination/bioweapon split — **not** the Assailant dungeon's Anomaly exception; use the campaign's existing bioweapon-class roster (`HorrorWastes`/`AB_GelatinousSuperorganism` native threats), confirm exact roster at build time | thin — this ring is mostly silence, a handful of dormant Arsenal units on standby, not a fight |
| **core** | tech/parts payoff — Forgotten Arsenal materials/weapons (never chassis: mechanoid tech is canonically incompatible with droid parts, `03_deep_history.md`) | survival + the route to ③ knowledge — no direct loot ladder of its own | **the scene**: wake / loot / leave (§3.4) |

### 3.4 Payoff ladder — RULED, restated

Owner ruling (`VAULT_DUNGEON_CONCEPT_1` history, point 3): ① = Forsaken
matter/weapons; ② = survival + the route to knowledge; ③ offers three real,
authored-consequence choices:

- **WAKE** — sleepers join the world, believing the war is still on (ties to
  the VQE Rakata sleeper backstories). Owner ruling on the consequence
  (canon.yml `rakata.woken_brutality`, verbatim): *"The brutality of the Rakata
  should be very plainly visible when they wake... they have no gratitude for
  the Jawa and consider them lesser beings... 'And hey... isn't that a
  colonizer ship you're riding in?! What are you doing with that?'"* Woken
  sleepers are the tyranny made present in dialogue, and waking them opens a
  **claim-conflict thread over the Utinni itself** (`VAULT_DUNGEON_BUILD_1`
  history: "the 3-vault wake branch carries this in its authored
  dialogue/letters and opens the ship-claim thread" — the "3-vault" reference
  is V6, the one ③ site).
- **LOOT** — kills them, the game says so plainly, Rakatan tech as the reward.
- **LEAVE** — the Narrator remembers the choice (ties to the Narrator's
  cross-session memory register, `cradle_memory`/Narrator voice doctrine).

All three real, all three HELD FOR OWNER on the actual dialogue/letters.

### 3.5 KCSG technical route — confirmed available

Checked against the vendored source, not assumed: **KCSG ships bundled inside
`VanillaExpandedFramework-main`** (vendored at
`vendor/mod_sources/VanillaExpandedFramework-main/Source/KCSG/`), and the
bridge already exposes it —
`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchKcsgTools.cs`,
tool `jawa/kcsg_place`. `layoutType='structure'` fills a `rect` with a named
`KCSG.StructureLayoutDef` via the exact call sequence KCSG's own debug menu
uses (`GetAllMineableIn` → `CleanRect` → `Generate`). Real precedent for the
grid format exists in the mod list itself:
`vendor/mod_sources/DragonsDescent_src/1.6/Defs/Custom Structure
Generation/Structures/StructureLayoutDef_Dragon_lair_1.xml` — a
`StructureLayoutDef` is `layouts: List<List<string>>` (a list of full-grid
*variants*, KCSG picks one at random; each variant is a list of comma-joined
rows; each cell is a bare ThingDef/TerrainDef defName, or `.` for empty),
plus separate `terrainGrid`/`foundationGrid`/`roofGrid` fields for floor/roof.
**This is the answer to the "does a ring-layout framework already exist"
question — yes, and it is already wired into this project's bridge tooling.**
No new C# is needed to place a template; the parameterized-template authoring
itself is the FOUNDRY build work.

### 3.6 Draft skeleton (drafted for real — illustrative, not a finished vault)

A first-draft fragment of a type-② ("torn open") outer-ring segment, to prove
the grid format against the approved content palette before FOUNDRY commits to
full templates. 12×8 cells, `Flesh` terrain underfoot, `Fleshmass` breach
scarring through a broken `AA_BlackJellyWall` perimeter, `VFEI2_InfestedShipPart`
wreckage where the thing got out:

```xml
<Defs>
  <KCSG.StructureLayoutDef>
    <defName>RUT_VaultType2_OuterRing_Skeleton</defName>
    <spawnConduits>false</spawnConduits>
    <terrainGrid>
      <li>Flesh,Flesh,Flesh,Flesh,Flesh,Flesh,Flesh,Flesh,Flesh,Flesh,Flesh,Flesh</li>
    </terrainGrid>
    <layouts>
      <li>
        <li>AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall,.,.,AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall</li>
        <li>AA_BlackJellyWall,.,.,.,.,.,.,.,.,.,.,AA_BlackJellyWall</li>
        <li>.,.,.,VFEI2_InfestedShipPart,.,.,.,.,.,.,.,.</li>
        <li>.,.,Fleshmass,Fleshmass,Fleshmass,.,.,.,.,.,.,.</li>
        <li>.,.,Fleshmass,.,Fleshmass,.,.,.,.,.,.,.</li>
        <li>.,.,.,VFEI2_InfestedShipChunk,.,.,.,.,.,.,.,.</li>
        <li>AA_BlackJellyWall,.,.,.,.,.,.,.,.,.,.,AA_BlackJellyWall</li>
        <li>AA_BlackJellyWall,AA_BlackJellyWall,.,.,AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall,AA_BlackJellyWall</li>
      </li>
    </layouts>
  </KCSG.StructureLayoutDef>
</Defs>
```

⚠️ **Skeleton, not shippable.** Guardian PAWN placement (not a `ThingDef`) may
need a `SymbolDef` indirection rather than a bare defName in the grid — the
Dragon lair precedent only demonstrates buildings/terrain/items, not a live
pawn spawn in the grid itself. Confirm the pawn-spawn symbol shape against
`KCSG.SymbolDef`/`SymbolUtils.Generate` before FOUNDRY builds the real
templates; not resolved this pass.

### 3.7 LARGE maps and the quicktest-proven bar

Owner ruling verbatim (`VAULT_DUNGEON_CONCEPT_1` history, point 3): *"those
vault maps should be LARGE, to add to their impressiveness (in terms of X Y
size)."* This project's standard site map is **250×250** (`row8_build_order.md`
— the ship-origin convention assumes it, verified via `mapSize` off the game,
never off a note). **Proposed LARGE floor for the six vaults: 300×300
minimum**, custom dimensions per site if a specific vault's layout wants
bigger — exact number HELD FOR OWNER, this is a floor proposal only.

**"Quicktest-proven" as a verify step (drafted here, per
`rimworld-debug-testing`):**

1. Each of the three parameterized templates (type ①/②/③) is placed via
   `jawa/kcsg_place` on a throwaway quicktest map at the proposed LARGE
   dimensions — ~30 seconds, belongs to nobody, no cold load needed.
2. **Judged by LOOKING**: `take_screenshot`, read the image (never trust a
   clean log alone). Pass bar, per `rimworld-layout-layers`: power/roof
   circuits sane if any exist, no floating/unreachable guardians, the core
   room is reachable exactly through the ring (not skippable by a straight
   line), no gaps letting a raider path around the garrison ring entirely.
3. Only after a template clears step 2 does it get hand-finished and placed on
   one of the six real sites (`world_commit`, one bridge driver at a time).
4. This bar is what `VAULT_DUNGEON_BUILD_1`'s eventual `verify` section should
   cite — it is not run this pass (no build has happened yet to test).

### 3.8 Territorial access — the mod is identified; the mechanic is still open

Owner ruling (`VAULT_DUNGEON_CONCEPT_1` history, point 4), verbatim: *"We must
look back into the territories mod that introduced custom raids in proportion
to settlements!"* — for the conflict/negotiation layer where a vault sits
inside an existing faction's ground (V1/V2 on Cathedral-FDE ground, V3 on the
Empire's Ashgarrison chokepoint).

**The mod is Faction Territories (`jaeger972.factionterritories`)** — active in
the live `ModsConfig.xml`, vendored at
`vendor/mod_sources/FactionTerritories_decompiled`; its
`ForcedAmbushFactionScope` / `TerritoryOwnershipCache` machinery is the
"raids in proportion to settlements" behaviour. Assessing it for the
conflict layer is its own item, not part of either dungeon build.

### 3.9 Rulings landed 2026-09-01, and what is still held

**RULED (owner, 2026-09-01, via BENCH cards):**
- **All six vaults are 325×325** — the vanilla `initialMapSize` ceiling, still
  warning-free (`SCENARIO_SETTINGS_SPEC.md` §B12; `MapSizePerformanceWarning`
  fires only above 325).
- **V5 gets a NEW organic landmark** (working name `RUT_Slough_GelatinousBreach`),
  not a reused garrison landmark — V5 is the second type-② vault and must
  read as a breach, distinct from V4.
- **Pawn-spawn symbol (§3.6) = `KCSG.SymbolDef` with `<pawnKindDef>`**, never a
  bare ThingDef in the grid (precedent:
  `vendor/mod_sources/DragonsDescent_src/1.6/Defs/Custom Structure Generation/Structures/SymbolDef.xml`).
- **Naming tier: `RUT_`** for every vault StructureLayoutDef; the §3.6 skeleton
  `RUT_VaultType2_OuterRing_Skeleton` is renamed `RUT_VaultType2_OuterRing_Skeleton`.

**Still held for the owner:**
- Per-vault hand-finish pass (set-pieces, the casket hall for V6) — "every
  vault then gets a bench hand-finish pass with the owner" (owner ruling,
  point 5).
- Wake/loot/leave dialogue and letters for V1–V5, the Assailant reveal beat,
  and the ship-claim thread's continuation. **V6's five core text units are
  drafted and owner-accepted-for-now (§3.10) — no longer held, but not
  frozen.**
- The six bridge placement writes.

### 3.10 Vault text — drafted 2026-09-11, re-registered same day (PROVISIONAL)

Owner: *"That is good for now. This will likely change in the future and
that's ok."* — accepted as working text, explicitly revisable. Re-cast the
same sitting under the three-voice law (canon.yml `narrator.butler_register_src`,
`game_fact_voice`): facts dry, atmosphere on the Narrator's speakers, named
speakers in their own voice. Register guards: "the Forsaken" exonym in
narrator/game text, Rakata endonym only in their own mouths; tyranny surfaces
only AT the reveal.

**V6 — arrival:**
- Game: "The vault is intact and unpowered. The doors are sealed from both
  sides. Interior temperature is far below survivable."
- Narrator: "They stood a long while at the coldest door on the world. Doors
  sealed from outside keep something in, they reasoned. They did not ask what a
  door sealed from both sides keeps."

**V6 — the casket hall:**
- Game: "The hall contains occupied cryptosleep caskets. The occupants are
  alive. They can be woken, harvested for their cold-cores, or left
  undisturbed."
- Narrator: "Rows of caskets, fogged from the inside, ticking slower than any
  living pulse. People, of a kind — the masters of the ship's makers, asleep at
  the moment their war still seemed worth surviving. The clan walked between
  them and said nothing. Even they knew to be quiet here."

**V6 — WAKE:**
- Game: "The caskets are opening. The Forsaken are waking. They are not
  grateful."
- Narrator: "They woke badly — coughing, furious, ordering the air itself to
  report. Gratitude was never in them. The ship remembers that much too well."
- First words (a woken commander, own voice, per canon.yml
  `rakata.woken_brutality`): "Rakata do not thank tools. Stand aside —
  report: what year, what front, who holds the sky? … Speak slowly. You are
  a *scavenger*. Scavengers opened the caskets?" *(a beat)* "And that hull
  outside. That is a colonizer ship of the Rakata. What, exactly, is it
  doing under *your* feet?"

**V6 — LOOT:**
- Game: "Stripping the cold-cores will kill every occupant. The cores are
  Forsaken technology of the first rank."

**V6 — LEAVE:**
- Narrator: "They closed the hall and sealed the door behind them, and took
  nothing. Nothing on this world knows what was chosen there. The ship knows. It
  will be remembered kindly, for as long as anything here remembers."

**Ring letters — type ① (V1/V2/V3, the vault held):**
- Outer, Game: "The vault's defenses are intact and powered. Patrols are
  active. The garrison will engage intruders."
- Outer, Narrator: "Walls whole, lights burning, sentries walking lines
  nobody living drew. Nothing here has ever failed. To anyone who lives on what
  has failed, that is more frightening than any ruin, and rightly."
- Core, Game: "The inner stores hold Forsaken materials and weapons in
  sealed racks. None of it is compatible with droid parts."
- Core, Narrator: "The garrison kept its treasury through the end of the
  world, and did not notice the end of the world. There is a lesson in that, and
  even the Jawas have left it where it lay."

**Ring letters — type ② (V4/V5, the flesh got out):**
- Outer, Game: "The vault is breached from the inside. No defenses are
  active. The occupant is gone."
- Outer, Narrator: "The breach faces outward. Whatever left took its time
  with the door — and the door was the strongest thing on this ground. The
  trail is old. Old, as someone learns every time, is not the same as finished."
- Survival beat, Game: "The vault's stores are destroyed. Records remain,
  indicating what was held and the direction of the breach."
- Survival beat, Narrator: "No treasure — only the shape of where it slept,
  and the direction it went. Some inheritances one is glad to miss."

**Per-vault Narrator asides:**
- V1: "The Cathedral's ground hums underfoot. The garrison answers a
  standing order from no living mouth."
- V2: "The Enclaves watch this vault the way heirs watch a will."
- V3: "Imperial patrols pass within sight of the walls. The garrison does
  not acknowledge them. The Empire has noticed being unacknowledged."
- V4: "The trail runs toward the warm edge of the band, where things can
  live. That is the trouble with warmth."
- V5: "The breach here is younger, and on the terminator the ground itself
  has begun digesting the doors."

## 4. Cross-links

- **The quest layer on top of §3 is `vault_thaw_quest_family.md`**
  (`VAULT_THAW_QUEST_FAMILY_1`, 2026-09-05): reveal via CARTOGRAPHY, the six
  vaults as quest Sites at the fixed tiles (so §3.9's six `world_commit`
  placements are now only for V5's landmark and hand-finish), the V6 thaw as a
  vanilla refuelable heart taking the same `AIPersonaCore` as §2.3, the
  wake/loot/leave branches, the ship-claim thread and the Reclamation.
- `design/Jawa/reconciled_lore/FUTURE_VECTORS.md` — "the dungeons arc" bullet
  now points here.
- `infrastructure/state/items/ANCIENT_WAR_LAB_1.md` — spec/verify point
  here.
- `infrastructure/state/items/VAULT_DUNGEON_BUILD_1.md` — spec/verify point
  here.
