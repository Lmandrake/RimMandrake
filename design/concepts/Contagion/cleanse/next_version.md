# Next version — disabled by default

> An entry marked `SWITCHED OFF BY THE USER, 2026-12-22` is out of the mod for good, not a next version: `design/RimMandrake/biome_switch_off_2026-12-22.md`.

All entries are Designer dispositions under this cleansing instruction unless an existing owner decision is named. These are not release commitments. Bodies stay rostered; optional behaviour/product does not. Built code/defs remain inert, with producer/acquisition gates and acceptance in tickets.md. Unbuilt extras remain unbuilt.

### repulsor — next version, off

What: Powered warmup, violet beam and sustained whole-map Burn on the Contagion; ordinary clear-sky condition on other surface maps; lapses after lost power.

Why: Designer call: Map-wide forced weather is an independent way to control the cycle; the natural cycle works without it.

Ticket: T1.

### repulsor_ship — next version, off

What: Gravship hardpoint variant uses the same powered repulsor comp. Its deck placement was re-checked by BIOME_SHIP_CONTRIBUTIONS_1 (9fe1f933f0).

Why: Designer call: A travelling forced-weather device adds a second interface; ordinary roofs and natural Burns already deliver the signature.

Ticket: T2.

### unfinished_mulch — SWITCHED OFF BY THE USER, 2026-12-22

What: Sterile fertilizer item drop from dead Unfinished only. Dissolution/remnant trace is retained separately by unfinished_life and readable_remains.

Why: Designer call: Death needs a readable trace, not a fertilizer payout; keep the dissolution and readable bodily trace while disabling the item drop.

Ticket: T3.

### coalescence_formation — next version, off

What: One stationary organism may form after long Bloom outside home area; requires Burns enabled; placement clears plants and announces threat.

Why: Designer call: Owner moved all Coalescence to the next version.

Ticket: T4.

### coalescence_growth — next version, off

What: Saved mass, passive growth, staged graphics, explicit walk-to-ring absorption and on-arrival consumption; own emitted manhunters excluded; inspect and diagnostic counts.

Why: Designer call: Owner moved all Coalescence to the next version.

Ticket: T5.

### coalescence_threat — next version, off

What: Stage-dependent manhunter emission with map-wide count cap.

Why: Designer call: Owner moved all Coalescence to the next version.

Ticket: T6.

### coalescence_payoff — next version, off

What: Any active Burn collapses organism into Monstrous samples plus mulch; combat destruction gives less mulch and no samples.

Why: Designer call: Owner moved all Coalescence to the next version.

Ticket: T7.

### grown_natural_limbs — next version, off (Grown Limbs)

What: RM_GrownArm/RM_GrownLeg items, their ordinary-batch producers and RM_InstallGrownLimbs.xml install recipes.

Why: OWNER:1794842455892769878 moved everything about Grown Limbs to next version; record.d_limbs_next_version and the inventory include the custom natural-arm/leg recipes. Kidney/liver/lung/heart already supply useful matched or sellable tissue. Keep code/defs and shared organ matching helpers; remove the two limb items from the default ordinary pool.

Ticket: T25; grownLimbsEnabled false for initializers, absent-config fallback, reset and producer/recipe gates.

### pillar_arm — next version, off

What: Pillar Arm: heavy melee/stun, reduced manipulation, slower movement and hunger/beauty costs; own directional body art

Why: Designer call: Deliberate exotic limb powers are the deferred laboratory system.

Ticket: T8.

### lash — next version, off

What: Lash: rapid stun melee with clumsy work, social-fight and beauty costs; twitching directional body art

Why: Designer call: Deliberate exotic limb powers are the deferred laboratory system.

Ticket: T9.

### eyeburst — next version, off

What: Eyeburst: eye efficiency and aim with pain, rest, break-threshold and beauty costs; inherited bionic-eye art

Why: Designer call: Deliberate exotic limb powers are the deferred laboratory system.

Ticket: T10.

### caudal_spring — next version, off

What: Caudal Spring: spine replacement, jump ability and lasting mobility/pain/cold costs; placeholder tentacle art

Why: Designer call: Deliberate exotic limb powers are the deferred laboratory system.

Ticket: T11.

### bellows — next version, off

What: Bellows: lung efficiency, toxin resistance and blind smoke ability with hunger/bleeding/beauty costs; no body render node

Why: Designer call: Deliberate exotic limb powers are the deferred laboratory system.

Ticket: T12.

### limb_removal — next version, off

What: Surgical removal/replacement spawns stunned then manhunter Unfinished and a threat letter; ordinary missing-part consequences remain.

Why: Designer call: Limb removal belongs with all deferred Grown Limbs; patched vanilla organ surgery stays.

Ticket: T13.

### draftprints — next version, off

What: Once-only scan of living Unfinished records rolled limbs, Monstrous status, extreme stat and failure; completed touch-range job may provoke; saved item label, inspect and market value.

Why: Designer call: Living scans exist for the deferred Helix contract economy.

Ticket: T14.

### helix_contracts — next version, off

What: Quest asks for combinations; matching print is transmitted/consumed for silver and optional device via drop pod; only offered with a Contagion home.

Why: Designer call: Owner deferred Helix trade.

Ticket: T15.

### helix_trade — next version, off

What: Curator caravan sells devices and buys appropriate goods; campaign patch owns actual Helix faction trader attachment. Since 2026-11-09 (9fe1f933f0) the curators stock the ship gift.

Why: Designer call: Owner deferred Helix trade; setting the scan flag alone does not gate trader stock.

Ticket: T16.

### mulched_soil — SWITCHED OFF BY THE USER, 2026-12-22

What: Sterile mulch item builds fertile soil at three mulch per cell; no raw/sunned states or infection.

Why: Designer call: Fertilizer construction is an economy beyond the warning, exposure and tissue journey; readable remains do not require fertile flooring.

Ticket: T17.

### legacy_placement_worker — RECOMMEND RETIRE

What: Biome scoring worker and rarity setting remain built in source; alternative-planet generation is outside project scope.

Why: Designer call: Alternative-world scoring is prohibited in every version. Recommend removing the binding and rarity UI, leaving dormant compatibility definitions until separately authorized; never park worldgen in next version.

Ticket: T18.

### rawshade — RECOMMEND RETIRE

What: Delegated designed false-shelter creature and living-canopy predicate, with filed build checklist; not implemented in source.

Why: Designer recommendation only: false-shelter predation duplicates the Danglemaw refuge hazard and its bespoke canopy predicate fights the shared-geometry direction. Not rostered in source, so no eviction. Pending owner decision it remains unbuilt and off.

Activation: absent/unbuilt; no default producers. Any future activation requires its own complete specification and review; this entry grants none.

### repulsor_warning — next version, off

What: Owed build: a whole-map warning shown when a Repulsor is powered on the Contagion, before warmup.

Why: Designer call: Warning is mandatory whenever the deferred Repulsor is enabled, but is not a separate default feature.

Activation: absent/unbuilt; no default producers. Any future activation requires its own complete specification and review; this entry grants none.

### zhool_conversion — next version, off

What: Turning other plants in zhool haze, including crop opt-in

Why: Designer call: An independently spreading plant rewrite is not needed for a flesh-plant roster, the pictured zhool, or the Burn/body journey. Keep visible haze, disable Scan and its messages.

Ticket: T19.

### sap_harvest — next version, off

What: Red sap item harvest and promised repellent/sealant use

Why: Designer call: Harvestable special medicine is a second utility mechanic; Sapblister remains as ordinary inedible flora without the product.

Ticket: T20.

### seed_fist_harvest — SWITCHED OFF BY THE USER, 2026-12-22

What: Seed-fist item harvest and promised fertilizer action

Why: Designer call: A second inert fertilizer item duplicates the deferred plain mulch economy; retain Bloody Fist plant and recommend retiring its product, not the plant.

Ticket: T21.

### legacy_unrostered_plants — RECOMMEND RETIRE

What: Unrostered donor-port plants including berries-yielding TentacularPlant

Why: Designer call: Dormant donor leftovers serve no current biome experience and could violate no-forage if reintroduced; retain save-resolving defs pending decision, prohibit acquisition.

Ticket: T22.

### canopy_ambush — next version, off

What: Danglemaw anchored canopy ambush

Why: Designer call: Existing slow high-damage lurker already supplies the ordinary canopy predator; cast bible explicitly waives true canopy AI for first version.

Activation: absent/unbuilt; no default producers. Existing first-version ambush waiver stays closed; no build ticket re-opens it.

### sparkleech_cycle — next version, off

What: Sparkleech electrical feeding, crop ruin and grub transformation

Why: Designer call: Browser and flying adult/grub bodies remain ordinary life; a bespoke energy/crop/life-cycle engine is unnecessary to the weather/body chain.

Ticket: T-spec-sparkleech_cycle.

### sloshbelly_water — SWITCHED OFF BY THE USER, 2026-12-22

What: Sloshbelly portable red-water harvest and fill states

Why: Designer call: Ordinary animal remains; a portable water purification economy is independent of the signature.

Ticket: T-spec-sloshbelly_water.

### doublemaw_infection — next version, off

What: Doublemaw custom infecting bite

Why: Designer call: Ordinary bite wounds already support infection in vanilla; a separate contamination vector would add another exposure system.

Ticket: T-spec-doublemaw_infection.

### meltgut_digestion — next version, off

What: Meltgut bespoke corrosive corpse-digestion stages

Why: Designer call: Vanilla scavenging and shared corpse handling supply its ordinary diet; custom digestive timing is another system.

Ticket: T-spec-meltgut_digestion.

### fleshsop_coordination — next version, off

What: Fleshsop coordinated shielding formation

Why: Designer call: Ordinary retaliation and pack combat retain the ruled weapon-system identity; bespoke formation AI is unnecessary. The word line is descriptive, not a geometric demand.

Ticket: T-spec-fleshsop_coordination.

### red_water_processing — SWITCHED OFF BY THE USER, 2026-12-22

What: Collected red water sunlight purification and downstream simulation

Why: Designer call: The fixed world already has authored clean downstream rivers; FlowWorks owns fluid taxonomy. No new purification economy is needed here.

Ticket: T-spec-red_water_processing.

### gestation_steering — next version, off

What: Using Draftprints to choose a gestation outcome

Why: Designer call: Optional suggestion never commissioned; would turn the retained uncertain batch into a new targeted factory.

Ticket: T-spec-gestation_steering.

### monstrous_injection_policy — next version, off

What: Monstrous-first sample choice, exotic gestation dispatch and limbs-off fallback

Why: Designer call: owner moved everything about Grown Limbs, including natural arms/legs; ordinary donors must not depend on Monstrous priority or its fallback. Keep shared pure arithmetic available without enabling scan or exotic production.

Ticket: T23.

### Kept exceptions and dependency boundaries

On 2026-10-16 OWNER:1792162786418789127 kept Dive and Bodyprints “this sprint.” Mapping that to 0.1.0 in d_dive_bodyprints_stay is delegated, speaker agent, not express owner version retention. This cleanse keeps Dive by delegated call because actionable pre-injury native refuge response needs it. Detailed Bodyprint phases, timed fade and bespoke eater arrival/consumption defer: readable native death needs only a recognizable corpse/remnant. Final sampling stays deferred with Draftprints. Ordinary kidney/liver/lung/heart follow d_other_tissue; all Grown Limbs, including natural arms/legs and install recipes, defer. Matched-mood feedback on patched vanilla organ recipes is delegated because it makes donor identity readable. Sunbeam arrest and ordinary acquisition are needed for the signature; Helix special commerce is not. Visible zhool haze remains ordinary appearance, Scan/conversion does not. Wombpod hatching supplies a real host; no target steering. Shared Rupture, acid death, ordinary wrecks, Bones and scanner integration stay on under their owners, not disguised as disabled extras. World-map weeping art is a neighbouring look-only commission and its rules wait for a separate ask; no planet-generation work belongs to any version.

### sunbeam_native_bonus — next version, off

What: the projector's additional damage multiplier against Contagion natives.

Why: holding the medical lens and ordinary damaging-hit arrest work without enhanced anti-native combat; this is an independent hunting advantage, not required treatment.

Ticket: T24.

### halfmade_front — next version, off

What: Halfmade Tree territorial advance during Bloom and retreat during Burn

Why: Designer call: Deleting this moving infection boundary leaves ordinary halfmade alien flora and the weather/body signature whole.

Ticket: T-spec-halfmade_front. Unbuilt; specification ticket grants no current implementation.

### lashgrass_footsteps — next version, off

What: Lashgrass actively flinches in a wave from footsteps

Why: Designer call: Removing the footprint-response animation leaves ordinary filament ground cover; it is an independent motion interaction, not the Burn tell.

Ticket: T-spec-lashgrass_footsteps. Unbuilt; specification ticket grants no current implementation.

### eyebark_tracking — next version, off

What: Eyebark eyes actively track passing pawns

Why: Designer call: Removing target-following eyes leaves the pictured eyed canopy and shade intact; ordinary tree appearance does not require a new tracking controller.

Ticket: T-spec-eyebark_tracking. Unbuilt; specification ticket grants no current implementation.

### sap_medicine — next version, off

What: Red sap used as insect repellent or wound sealant

Why: Designer call: pictured Sapblister and the sky/body/refuge cycle work without custom medicine; an item description is not a specified treatment.

Ticket: T-spec-sap_medicine. Unbuilt; specification ticket grants no current implementation.

### bodyprint_final_sample — SWITCHED OFF BY THE USER, 2026-12-22

What: A final sampling interaction on an uneaten Bodyprint supplies a Draftprint.

Why: Its defined consumer belongs to the deferred contract economy; the retained readable death sign works without a new sampling job or item, or the separately deferred Bodyprint phases/eater sequence.

Activation: absent/unbuilt; keep unbuilt on this pass. Any later implementation belongs behind the next-version Draftprints switch and must not gate the retained readable death sign. Detailed phases, persistence and eater arrival are separately deferred under bodyprints.

### bodyprints — SWITCHED OFF BY THE USER, 2026-12-22

What: Carcass/remnant -> collapsed skin -> anatomical print, ordinary-return-trip persistence, timed visible fade and bespoke physical Bloody Mess arrival/consumption.

Why: The 2026-10-16 “this sprint” retention became 0.1.0 only through delegated d_dive_bodyprints_stay. Under the later cleanse, deleting these extra phases/jobs leaves readable native death, ordinary life and the weather/body signature intact. The standing no-vanishing sign stays as readable_remains; final sampling remains separately deferred with Draftprints.

Activation: absent/unbuilt; remain unbuilt on this pass. Any later implementation needs a labelled next-version Bodyprints switch, default off, independent of readable death signs and the deferred sampling/trade switch.

Ticket: T-spec-bodyprints.
