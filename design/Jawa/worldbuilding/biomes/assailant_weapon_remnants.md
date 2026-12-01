# The Assailant weapon remnants — the triptych's third panel (not a biome)

> 🧊 **FROZEN — `BIOME_FREEZE_FABLE_REVIEW_1`, 2026-09-07.** The rulings in this
> sheet are frozen: **amendments add detail; they never change a ruling.** The
> unfreeze path is an owner ruling at a sitting, recorded on the item that
> changes it; contradiction cards from the freeze review amend under this rule.


_Owner + BENCH, 2026-09-06. This doc holds what `HorrorWastes` and `AB_OcularForest`
would have been, after the owner ruled that **neither becomes a biome**: their content is
pillaged into a faction, injected dungeon content, and one named site._

## The triptych, stated once

The Assailant bioweapon, left alone too long with nature, met three ends:

| panel | sheet | what happened |
|---|---|---|
| **The Rot** | `design/concepts/TheRot/design.md` | The Rot grew out of the ancient weapon. Players can infer this origin. Player-facing text never states it. |
| **The Slime** | `design/concepts/GelatinousSlime/rewrite_choices.md` (old Slime sheet; deleted 2026-11-28) | the weapon won, and victory unmade it — a living, flowing genetic database |
| **The remnants** | *this doc* | **neither side won — the weapon is still fighting**, in two failure modes by energy regime |

The two failure modes are the grammar's own logic (one anomaly, two regimes):

- **Starved-cold patrol** — the deep nightside (Deadstone → now the Blue Desert's ice,
  `design/concepts/BlueDesert/rewrite_choices.md` (old Blue Desert sheet; deleted 2026-11-28) §3). Starved of energy and prey, the weapon has **degraded LESS
  than anywhere else**: slow, patient, cold-adapted, dormant in crysalises, surfacing to
  hunt and to *collect* (the BroodLord still takes victims alive — samples for a master
  who no longer exists). 🔴 Owner, 2026-09-06: these are the weapon's **"spore forms" —
  hardened for siege, building and vehicle attack**, not the fleshy infectious forms of
  the warm sides; they emerge **after thawing or on trigger** (explosive release at
  proximity from stored energy — the ice's own butane chemistry). *Mining is warming.* *"A semi-live version of the
  weapon slowly operating on the frozen darkside, showing its complex, alien, weaponized
  behavior far from the dayside"* (owner).
- **Overdrive-hot contagion** — the Overdrive (§ below): ambient heat and energy drove
  the weapon into **biological overdrive** — frenzy, mutation, infection of other
  lineages, burning itself out. Yet-another-failed-weapon-biology.

🔑 **Mutual learning, mutual destruction** (owner, 2026-09-06, `the_propane_lakes.md` §3):
every interaction with the Assailants taught them to adapt and evolve to become more
efficient at destroying their studiers. The war lab beneath the propane lake — built to
study the weapon after it was already loose — is where that lesson was learned last.
*(Amendment 2026-09-11, `TERRAMANUFACTURE_CANON_1` — detail from the same §3, no ruling
changed: the lab **was never supposed to exist** — improvised by people who still felt
strong and had no time left, mid-collapse of the terramanufacture program the war
interrupted. The machine history itself lives in the propane sheet; this doc only points.)*

## 🔴 Rulings (owner, 2026-09-06)

1. **`HorrorWastes` leaves.** No sheet, no BiomeDef on the frozen world: its 1,711 tiles
   (MEASURED; Deadstone 1,457 + spills) **morph into their neighbors as usual** — the
   receiving def is ruled at the PropaneLakes sitting (Deadstone's other occupants:
   PropaneLakes 299, CrystalCaverns 194, IceSheet 49). Rides
   `HORRORWASTES_BIOME_DISSOLVE_1`.
2. **The Horrors become a RAIDING faction, not a settlement faction** — no bases, no
   settlements on the world. Players who land on the night side *encounter* them: the
   weapon on patrol comes out of the cold. Reach: a threat you walk toward, not one that
   finds you on the dayside (BENCH reading of the encounter framing; owner may widen).
   Rides `HORRORS_RAIDING_FACTION_1`.
3. **Horror lairs belong in nightside dungeons** — hives, dens, burrows, the sinkhole into
   the cave network, the molting crysalises, the mite-nest larders: injected onto
   nightside map tiles as Inhabited objects and dungeon templates (`fall_line.md`
   precedent: injection layer, no new BiomeDef). Digging in a Blue Desert quarry can also
   release a dormant Horror onto the surface (owner, 2026-12-01).
4. ~~The Ocular Forest stays as a named site~~ — **SUPERSEDED the same day: it is a BIOME
   again, `design/concepts/Contagion/rewrite_choices.md` (old Contagion sheet; deleted 2026-11-28) ("the Contagion")**, placed on the peaks above the green per
   the rain instrument; the custom dungeon becomes the **Ashfall Research Base**
   (`OCULAR_OVERDRIVE_SITE_1` carries it). The "Overdrive" name is retired.
5. **The Rust Cathedral hates it** (owner): a mechanoid cathedral and a biological weapon
   in frenzy are natural enemies. ⚠️ MEASURED: the Overdrive sits **45.5° of arc** from
   the nearest Rust Cathedral tile — the enmity is written as *ideological and strategic*,
   not adjacency. If the owner wants them neighbors, that is a tile move to rule.

## What is pillaged, and from where

**From Horrors (Continued)** (`Mlie.Horrors`, ws 3535224844): the Horrors FactionDef
(re-shaped: raiding only), the six monster kinds (Visceral, Bulwark, Terrorworm, Harvester,
Prowler, BroodLord), the nest buildings (HorrorHive/Den/Burrow, MaggotNest, the collapsible
Sinkhole), the per-species crysalises (⭐ the cold-dormancy mechanic, free), the glowing
firefoam pustule, the horrorweb plant. Reskin toward cold-adapted forms.

**From Alpha Biomes' Ocular Forest** (+ Alpha Animals' patch): the **red fog** weather
(accuracy + mood, standing), the alien/red flora suite (alien tree, tentacular and globular
aberrations, blood bouquet, red grasses — note the earlier HorrorWastes flora pass already
borrowed half of these: the two were merging before anyone said so), and the **contagion
fauna**: Ocular Jelly (2.0), Red Spore, **Red Goo** (Green Goo corrupted — the weapon
infecting the Slime's own lineage), **Infected Aerofleet**. The motif is infection of other
lineages; lifeforms "not entirely alive"; ground that "fights against the neighbouring
lands."

## Hard bans (linter-checkable)

1. 🔴 **No Horrors settlement, base, or world-map holding** — a Horrors settlement def or
   settlement-generation weight above zero is a violation.
2. 🔴 **No `HorrorWastes` tiles on the frozen world** after `HORRORWASTES_BIOME_DISSOLVE_1`
   closes; no sheet is ever written for it.
3. ~~The Overdrive stays a point~~ — struck 2026-09-06; the Contagion is a biome with its
   own bans (`design/concepts/Contagion/rewrite_choices.md` (old Contagion sheet; deleted 2026-11-28) §6), chief among them: **no green squares taken**.
4. 🔴 **The war-legacy split holds**: this material never enters the Wasteland (its bans
   1–2), and the Rot/Slime stay the *disarmed* siblings.
5. 🔴 **The recognizability rule applies**; the icon carve-out protects mynock and neebray
   (legacy cast) wherever they re-home.

## Owed

- `HORRORWASTES_BIOME_DISSOLVE_1` — re-biome the tiles; receiving def ruled at the
  PropaneLakes sitting; legacy `cast_assignment.csv` rows (29, incl. mynock/neebray)
  re-home with them.
- `HORRORS_RAIDING_FACTION_1` — faction reshape (raid-only, nightside-gated encounters,
  reach rule), injection objects → dungeon templates, cold-adapted reskins, crysalis
  dormancy wired.
- `OCULAR_OVERDRIVE_SITE_1` — the named landmark, the custom dungeon, the plot weave
  (Rust Cathedral enmity; what the Overdrive is *for* in the campaign), a real name.
- Whether the Horrors' reach is nightside-only (BENCH reading) — owner's confirmation.
