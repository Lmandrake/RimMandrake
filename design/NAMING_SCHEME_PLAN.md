# The three-tier naming grammar

The migration is complete; this is the rule for new and renamed mods.

## 1. The tiers, with decision tests

| Tier | Definition | The test | Examples |
|---|---|---|---|
| **RimMandrake** | Fully generalizable to any RimWorld game | *Would a medieval-tribe player install this alone and understand it?* | Pits, Inhabited, WreckedMachines core, Visibility dial, art fixes for non-SW mods |
| **RimStarWars** | Generalizable within the Star Wars family — any future SW scenario | *Would a Hoth or Tatooine-smuggler campaign want this unchanged?* | Jawa xenotype/genes, Star Wars races, Droidworks platform, ion weapons, SW-mod fixes |
| **RimUtinni** | This scenario only — the Utinni campaign | *Does it name Ash'karr, the Utinni, the Nine, this clan, or this story?* | The Salvation, planetary lore/art, Jawa_Doctrine, EmpirePursuit config, pawn flavor, faction slates |

**Tie-break rules (canonized here):**
- **A fix mod takes the tier of the mod it fixes** (Cerean mane fix → RimStarWars; saurid frill fix → RimMandrake). **Functional fixes only — aesthetic reskins take the tier of the AESTHETIC, not the target** (owner, 2026-09-08: DesertVehicleReskin redraws a generic vehicle mod *for the Star Wars feel* → RSW, overriding review finding 1).
- **Engine vs. content**: when a system splits into a generic engine and campaign content (Pits precedent, ratified), the engine takes the highest tier it honestly passes, the content pack takes its own tier. One mod may not straddle; split it.
- **Species vs. clan**: the Jawa *species* (genes, body, voice, eggs) is RimStarWars (owner-explicit); *this clan's* culture, faith, backstories, and doctrine are RimUtinni.
- **Doctrine is Utinni even when it patches SW content** (the ion-over-explosives *rule* is theology; the ion *weapons* are RimStarWars).
- **Non-shipping tooling is EXEMPT** (Utils, rimflow, JawaBench companion, the `jawa/*` GABP tool prefix): the scheme governs shipping identity; renaming dev tooling breaks 56+ scripts and every skill doc for zero player value. Tooling keeps its names and paths.

## 2. The naming grammar

| Surface | Grammar | Examples |
|---|---|---|
| packageId | `mandrake.<tier>.<modname>`, lowercase — **author segment KEPT** (review finding 6: RimWorld resolves mods and MayRequire by packageId; third-party `rimstarwars.*`-style ids are plausible on Workshop and would collide silently; uniqueness beats prettiness) | `mandrake.rm.pits` · `mandrake.rsw.races` · `mandrake.rut.doctrine` |
| Mod display name | `RimMandrake: <Name>`; Star Wars or campaign mods may use `RimMandrake: SW — <Name>` on the storefront | `RimMandrake: Covered Pits` · `RimMandrake: SW — The Salvation` |
| defName prefix | `RM_` · `RSW_` · `RUT_` | `RM_PitCover` · `RSW_JawaEyes_Amber` · `RUT_SalvationRite_Landing` |
| Folder | `src/<Tier>/<ModName>/` | `src/RimStarWars/Droidworks/` |
| C# namespace | **nested under the RimMandrake root** (ruled 2026-08-31 on a peer stream's catch, owner: "Deploy this change. We believe in it."): `RimMandrake.<ModName>` / `RimMandrake.StarWars.<ModName>` / `RimMandrake.Utinni.<ModName>` — never the bare global `RimStarWars`/`RimUtinni` (type-name ambiguity with other SW mods' assemblies; ownership explicit in every stack trace) | `RimMandrake.StarWars.Droidworks` |
| texPath root | `<Tier>/<ModName>/…` inside each mod | moves with its mod, nothing cross-references |

Established sub-prefixes with real def counts (`Inhabited_`, `DW_`) MAY keep
their stem behind the tier prefix only if the migration cost of the tail
outweighs clarity — default is full conversion; the rename map decides per
mod and the owner signs the exceptions.


The accepted shipping groups are in `design/MOD_CONSOLIDATION_PLAN.md` and `src/big_mods.json`.

Collections are RimMandrake, RimMandrake: Star Wars, and RimMandrake: Utinni. A general mod whose name already starts with Rim displays that name alone (RimProperty, RimPursuit, RimChronicle); its packageId modname drops the Rim stem. Inhabited keeps its name and the established Inhabited_ stem.
