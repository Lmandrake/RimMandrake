# Nine Faults — the first permanent-choice rite (design exploration, 2026-10-01)

Item: `NINE_FAULTS_PERMANENT_RITE_1`. Status: **RULED** (owner, 2026-10-01). Build: `NINEFOLD_FAVOUR_ODDS_BUILD_1` (FOUNDRY); this doc is its spec.

## THE RULED DESIGN (owner, 2026-10-01, rounds 3 and 4, and the round-4 rulings)

### 1. His rulings

**Round 3** (ledger `5f9b8da6a`, typed): *"These aren't good. Carrying broken machinery forever is
too heavy, the player's choose the next landing site not the gods, and you're never allowed to just
write off a god as evil"* · *"It's only ok to leave behind something broken as an offering, and then
it is lost forever"* · by card: build Nine Faults together with real effects for god favour.

**Round 4** (ledger `566d2269a`, typed): *"You're right. Zizzik would be better served by breaking a
new piece of machinery you just found rather than leaving it behind. And leaving things behind that
work is more ta baa."* · *"Yes events and world and subtle probabilities. Thenjawa sjoild receive
very little concrete evidence of the gods remover, but to them it will feel certain they are there
and powerful. Nothing so coarse as hediffs of skill blessings."* · by card: remove "evil" from every
god, everywhere (`GODS_NOT_EVIL_SWEEP_1`, done in the same pass as this doc).

**What stands, together:**
1. **Nine Faults is Zizzik's:** the clan breaks a machine it **has just found**. It is not left
   behind.
2. **Leaving working things behind is Ta'Baa's:** the existing devotion, the Left Behind.
3. **Every offering is lost forever**, and it moves favour from one god to another.
4. **Favour shows only through events, the world, and subtle odds.** No hediffs, no skill or stat
   blessings. The Jawa get almost no concrete evidence, yet feel certain.
5. **The player chooses where the ship lands, never a god.** No god is evil, and no god is the
   clan's enemy.
6. **No breakdown is ever redirected or soaked up.** Nothing broken is carried along.

**Round-4 rulings** (ledger `bd9e58e0f`): by card, **Rekko loses the favour Zizzik gains**; by card,
**Nine Faults replaces the Gift of Working Things** (that devotion is deleted and its substance is
folded in below); and on signs, typed: *"The Narrator speaks of the gods with full living color. He
seems closer to them than to the "strange creatures that dwell within the vessel now.""*

**The Left Behind's cost** (ledger `ddb4b8d66`, typed): *"No... you are creating Salvage for
another, so Rekko is ambivalent. Ohm loses."*


### 2. Nine Faults (Zizzik): breaking the newly found machine

**The belief.** The first spark through a found machine is Zizzik's. A thing the clan has just
dragged out of a ruin has not yet been anyone's: not Ohm's, who wakes machines, and not Rekko's,
who restores them. Zizzik is the god of things coming apart, and he is owed the chance to take
it first. A clan that gives him its newest find, unused, has paid him before he comes to collect.
The rite is not a discovery reward from a biome.

**When "newly found" applies.** The machine must meet all three:
- **Found on this map.** It came into the clan's hands here, by claiming a ruin building,
  uninstalling one from a wreck or ancient site, or hauling in a minified machine that dropped,
  crashed or was dug up.
- **Never run by the clan.** It has not been switched on, powered or worked at since the clan took
  it.
- **Still on this map.** Once the ship lifts, the chance has gone: a find carried to the next map is
  simply the clan's machine.

The machine is marked "fresh find" when the clan takes it. The mark clears the first time the clan
uses it, or when the ship departs. The rite can target only eligible finds; no UI exposes god standings.

**The rite.** This is the general Salvation rite. Its Lantern Deeps discovery and ceremony are switched off (2026-12-22; `design/truestore/nine_gods.md`). Worshippers surround the find and
miswire it, nine faults in sequence, the nine bulbs failing one by one, in front of everyone.
- **What it costs:** the best thing the salvage gave up. The clan offers the machine it has not yet
  had the use of, and it is gone. The rite also takes the participants' hours.
- **Lost forever:** the ninth fault burns the machine out. It is destroyed and leaves a burnt-out
  hulk of slag where it stood, so the loss is readable on the ground.
- **Outcomes:** Poor, the miswiring catches early: a real fire and a smaller offering. Fair, the
  nine faults run true: a full offering. Good, plus a "we gave him the first spark" memory for the
  participants. Excellent, plus an art tale.

**Which favour it moves.** **Zizzik gains. Rekko loses.** A find is Rekko's by nature, because *"a
neglected machine wants the second hand that will wake it"*, and this one will never be woken. The
transfer is sized by the find's market value (Ninefold's Small 3 to Large 15), equal out of Rekko
and into Zizzik, and the outcome quality scales it.

**It is Zizzik's burnt offering.** Nine Faults is the one way the clan answers his M demand,
*"a burnt offering (destroy one working thing)"* (`old-designs:design/Jawa/divine_satiation_engine.md` §⑦), and calms the
curse that waits on it. It pays **the largest single bank payment outside a full rite**. It is a
devotion the clan can perform whenever a fresh find stands on the map, so it is always available.
Its sign: the nine bulbs fail, and the smoke from the burnt-out hulk curls *against* the
ventilation draft.

**What it is not.** Breakdowns are not redirected, and nothing broken is carried.


### 3. Leaving working things behind is Ta'Baa's: the Left Behind

**Home:** the Left Behind, `old-designs:design/Jawa/devotional_sacrifice_catalog.md` (Ta'Baa):
*"ACT: at launch, deliberately leave one VALUABLE thing on the old map — chosen, named at the
launch-rite, abandoned. COST: the thing, forever. BUYS: the launch spike enlarged; the next
rooted-clock runs slower (you have proven you can let go). SIGN: from the climbing ship, the left
thing glints once, like a wave."*

**As ruled** (the catalog entry carries the same):

- **What is left:** a **working** building of the clan's, off the ship, marked *"Leave behind"*
  before departure. It must be in working order: a working thing is a real letting-go, whereas a
  broken one is only rubbish left on the ground.
- **Lost forever:** VERIFIED that on a gravship departure Odyssey's `GravshipUtility.AbandonMap`
  sends off every pawn left behind and abandons the map (`Abandon(wasGravshipLaunch: true)`). The
  clan flies away from it, which is not magic. UNVERIFIED whether every departure goes through
  `AbandonMap`.
- **Which favour it moves:** **Ta'Baa gains and Ohm loses, always, whatever the machine.** A
  working machine walked away from is one the living machine's god has lost. **Rekko is
  unaffected:** the clan has *"created Salvage for another"*, and to Rekko that is neither loss nor
  gain. The machine's own god is not involved. The transfer is sized by market value (Ninefold's
  Small 3 to Large 15), equal out of Ohm and into Ta'Baa.
- **Sign:** one letter at departure names what was left; from the climbing ship, the left thing
  glints once, like a wave.


### 4. How favour shows: events, world and subtle odds

**The rule.** A god's standing **tilts the odds** of a few things in his domain coming to the clan's
map: incidents, traders, finds and weather. Nothing is labelled. No letter says "because Ohm is
pleased". No tooltip, hediff, stat or skill shows it. The player infers the standings from the Narrator, events and signs; no panel shows a number or band. The Jawa read
the eclipse, the trader and the short circuit as the gods, and nothing in the game contradicts
them.

**Size.** Per god band, applied as a multiplier on each listed incident's chance: Exalted ×1.35,
Content ×1.15, Neutral ×1, Slighted ×0.85, Wrathful ×0.7. Where the row says the reverse, the
factor is inverted. The tilts are subtle enough that no single event proves anything; over a
campaign the pattern is felt.

**The first table.** Every incident below is a vanilla `IncidentDef`, VERIFIED with RimSage in
`Defs/Core/Storyteller/` (Incidents_Map_Misc, Incidents_Map_Special, Incidents_World_Conditions,
Incidents_Map_Disease, Incidents_Map_Threats). Each god's row comes from his canon pleasures in
`old-designs:design/Jawa/divine_satiation_engine.md` §2.0b and §8b.

| God | When he is pleased, more often | And less often | Canon root |
|---|---|---|---|
| Ishko | `Eclipse`; sandstorm and fog weather; `SelfTame` | — | eclipse and sandstorm ↑Ishko (§8b.B); the patience to tame |
| Ohm | `ShipChunkDrop` (machine wreckage falls) | `ShortCircuit` | the living machine; breakdowns ↓Ohm |
| Oomo | `FarmAnimalsWanderIn` | `Disease_Flu` | a slighted Oomo *"lets sickness in"* (§8b.B) |
| Mob'Unloo | `TraderCaravanArrival`, `OrbitalTraderArrival` | — | the deal and the counter-gift |
| Rekko | `ResourcePodCrash` (salvage from the sky) | — | the second hand; things found |
| Ta'Baa | `TravelerGroup`, `HerdMigration` | — | the road, things on the move |
| Zizzik | `Flashstorm`, `SolarFlare` (small sparks, scattered) | `Infestation` | a fed Zizzik keeps his wakes small (§⑦); the starved slumber bank is unchanged |
| Sh'kaar | `HeatWave` | `Eclipse` | the one unsetting sun; an eclipse is his hiding |
| Ozzik | `VisitorGroup` (renown draws visitors) | — | pride is seen; *"a raid that arrives because you grew loud is Ozzik's bill"* stays a later step |

Nine gods and about fifteen tilts in all. **Not in the first pass:** raids and threat points (too
coarse to stay subtle), quests, and the M and L boons. Those are later steps once this one is
felt in play.

**What the Jawa have instead of evidence: the Narrator.** The world gives them almost no proof.
The Narrator's own voice is the opposite. Owner, 2026-10-01, typed: *"The Narrator speaks of the
gods with full living color. He seems closer to them than to the "strange creatures that dwell
within the vessel now.""* So his letters and landing reports speak of the nine vividly and
intimately, as kin he knows: their moods, their appetites, their quarrels. He speaks of the
colonists at a slight remove, as the strange creatures now dwelling in the vessel. The certainty
the Jawa feel comes from his voice, never from a labelled effect in the world. He still never
attributes a specific event to a god as proof. Voice authority: `design/Jawa/narrator_corpus/narrator_frame.md` §1.


### 5. What Ninefold needs

All small, and all behind Mod Settings (a master toggle and a strength slider, per the every-mod
settings rule).

- **A def type for tilts** (XML, data not code): `RM_GodFavourTiltDef { god, incident or weather,
  direction }`. The table in §4 becomes about fifteen of these, and BENCH can tune them without C#.
- **The incident hook:** a Harmony postfix on `StorytellerComp.IncidentChanceFinal(IncidentDef,
  IIncidentTarget)`. VERIFIED: it exists, is `protected`, and multiplies `BaseChanceThisGame` by
  the population factors and `ChanceFactorNow` before returning. The postfix multiplies the result
  by the tilt for that def, read from `GameComponent_Ninefold.GetBand(god)` (built).
- **The weather hook:** a postfix on `WeatherDecider.CurrentWeatherCommonality(WeatherDef)`.
  VERIFIED: it exists, and it is `private`, so it is patched by name.
- **The offerings:** two calls to the existing `ApplyDelta`, one per god, from the Nine Faults
  outcome worker (`RitualOutcomeEffectWorker_FromQuality.ApplyExtraOutcome`, VERIFIED) and from a
  prefix on `GravshipUtility.AbandonMap` (VERIFIED) for the Left Behind.
- **The "fresh find" mark:** a small Scribed comp or map-component set, written when the clan
  takes a machine and cleared on first use or at departure. UNVERIFIED: the cleanest seams for
  "taken" (claim, uninstall, haul) and "first use" (power on, first job at a bench).
- **Nothing new is Scribed in Ninefold** beyond what it already saves. The tilts read live bands.
- **Owed alongside, and small:** a Ninefold hook on `CompBreakdownable.DoBreakdown` so ordinary
  breakdowns move Zizzik and Ohm as §8b.B designs. It is not needed for either offering.


### 6. Questions for the owner

None open. Every question in this design is ruled (§1).
