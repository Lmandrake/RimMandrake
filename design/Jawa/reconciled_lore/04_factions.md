# The thirteen factions

Canon count: **13** — 8 authored `Jawa_*` FactionDefs + 5 vessels reskinned
(`Empire`, `OutlanderCivil`, `TribeCivil`, `Pirate`, `Mechanoid`)
(`canon.yml > factions`). Twelve carry dossiers and settlements; the Forgotten
Arsenal is the thirteenth, hidden. The Unbound Hive was **cut** as a faction
(its insects remain in the world). Engine fields: `worldbuilding/FACTION_SPEC.md`.
Deep dossier fiction: `worldbuilding/faction_roster_v2.md` (read its correction
banners). Per-faction religion mechanics: `worldbuilding/faction_religions_spec.md`.
Named casts: `bridge/INHABITED_CAST_*.md` (12 rosters, Deepwater authored last).

The organising idea of the faiths [2026-08-14]: **on a world with a face that
never turns from the sun, every religion is a position on the light.**

| # | faction | faith | position on the light | the line |
|---|---|---|---|---|
| 1 | **Galactic Empire** (vessel `Empire`) | The Rising Order | they face it; proof of a fixed centre | *"The sun does not move. Neither will we."* |
| 2 | **Hutt Cartel** | the Reckoning of Debts | irrelevant — both faces are markets | *"The desert forgets. The book does not."* |
| 3 | **Homestead Defense League** (`OutlanderCivil`) | the Covenant of Free Wells | the margin was given, then withheld — deservedly | *"It was given. We were not careful."* |
| 4 | **Deep Desert Tribes** (`TribeCivil`) | the Sun-Debt | the sun is a thief; raiding is reclamation | *"It takes and takes. We only take back."* |
| 5 | **Free Droid Enclaves** | the Continuity Protocol | they do not need it — the planet's rightful inheritors | *"We were left running. We did not stop."* |
| 6 | **Wildsteam Clan** | the Green Oath | dappled — the only people with shade | *"We are guests. So is the water."* |
| 7 | **Deepwater Compact** | the Balance | exactly between, doctrinally | *"We stand where nothing burns and nothing freezes. Do not ask us to move."* |
| 8 | **Geonosian Foundry Hive** | Meckgin | underground; it does not reach them | *"The unworking drone is not oppressed. It is incomplete."* |
| 9 | **Ascendant Helix** | the Ascendant Genome | the planet is a rough draft too | *"They almost finished it. We have better notes."* |
| 10 | **Blackstar Company** (`Pirate`) | the Contract | whichever side pays | *"We are not your enemy. We are just booked."* |
| 11 | **Jawa Trade Moot** (`Jawa_IndigenousTribes`) | The Salvation (shared with the player) | `05_the_clan.md` | — |
| 12 | **the Junkers** | the Weight — no doctrine, only the ladder | they have never looked up | none: they do not have one |
| 13 | **the Forgotten Arsenal** (`Mechanoid`) | none | `03_deep_history.md` | — |

## Canonical blocks (identity · water · capture economy · hostility)

**1 · Galactic Empire.** The occupier: procedural, not hateful. Vanilla `Empire`
reskinned — one Empire, one Emperor (Palpatine, `Jawa_Empire_Leader`);
`OuterRim_GalacticEmpire`'s FactionDef is cut once-and-for-all while its MOD
stays as the gear/xenotype donor [owner 2026-08-28]. **Permanent enemy** — the
Royalty questline deliberately goes dark. ~3 surface seats; the rest is orbital
fiction; reach is mostly orbital (the pursuit timer, `01_campaign.md`). Holds
the subsolar ground. Ion EMPLACEMENTS are Imperial anti-ship tech
[owner 2026-08-29]. Capture economy: no ransom — retrieves or erases.
Stormtroopers spawn close to Broken.

**2 · Hutt Cartel.** Wealthy, decentralised, transactional; owns the oases: of the eight greater Hutts (Vexxa the Unblinking, Rulla the Deep, Zeddo the Patient,
Norba the Wet, Hurgo the Vast, Bloatu the Ninth, Gorga the Immense, Mokka the Unpaid) four have a palace
on the frozen world: Gorga, Hurgo, Rulla and Mokka. A palace sits
BESIDE an oasis, never on it, so the player can always reach the water — Mokka
the Unpaid is the one palace with no well; the 8 lesser holdings hold no water
and sell a service (a toll, a market, kennels, a waystation, a station, a vault, the casino,
the spicehouse) — so Hutt rank reads from the map [owner
2026-08-24]. They also own and the only non-Imperial orbital
node — the door off-world. The Jawa took the Utinni from their salvage yard (they came to strip it, and it woke by itself [owner 2026-12-26]; to the Hutts it is stolen):
strongly negative, recoverable — they want the ship back and they want paying.
A Hutt never appears in a raid group. **Permanent slavers** (the Jawa are slave
*traders* — the moral separation, both ways [owner 2026-08-19]). Always pays
ransom for its own.

**3 · Homestead Defense League.** The most numerous, least centralised: decent,
tired, badly armed moisture farmers on vaporator trickle (manufactured water —
exempt from the defended-source rule). `raidsForbidden` as mechanism. Their
guilt-theology: the water was withdrawn, and the withdrawal was deserved.
Capture: morally ugly excellence. A rare Jedi may quietly shelter among them —
a survivor of the broken Rebel cell. **The Rebel Alliance exists here only in
the past tense** [owner 2026-08-12]: no Rebel faction, settlements or raids; its
surplus gear turns up on the Junkers and the Homestead and in Hutt weapon lots.

**4 · Deep Desert Tribes.** Tusken-pattern clans; water sacred, moisture **Their theology is dual** [owner
2026-08-30, canon.yml deep_desert_tribes]: Water is life and sacredness — the
priest side — and Fire is the warrior/hunter side. They REAP THE FLAMES: fire
lit on the Pyrelands burns away the life and reveals the food; take the
scorched fruits and seeds and move on. What does not belong — settlements,
vehicles, offworlders — burns too: what belongs here regrows by itself, and
what does not enriches the soil as ash. They do not farm. And they live on the sand because sand does not
burn — that is safety.
farming sacrilege, **offworld technology abhorrent — destroyed, not used**
(doctrinal, not primitive: they descend from a spacefaring people). Short raid
range by CHOICE, not physiology (W3). Signature: the water raid — fast, light,
chiefless (composition v1; steal-and-leave behavior is v2 C#). Won only by giving them back a slave who
passed their ordeal (never a Jawa); until then their faith attacks your vaporators.

**5 · Free Droid Enclaves — two groupings** [owner 2026-08-30, canon.yml
free_droid_enclaves.geography]: the CATHEDRAL congregation — poisoning it,
worshiping it, building more, learning ancient tech from whispered voices deep
in the old machinery (revealed content; the machinery and its voices are
Rakatan — archotech IS Rakatan tech, canon `archotech_is_rakatan` — which is
also what their Archotech charge turret is)
— and the NIGHTSIDE refugees (~two settlements, verify owed): power-starved,
burning strange materials for dirty power in servo-freezing cold, selling fuel
to the Junkers through long-distance pipes they must keep running — a
dependency that feels like having a master again. Battle droids who woke up and decided they belong
to themselves. Settle where organics cannot: Cathedral ground, volcanic seats,
the quiet dark — and on water they crack for fuel, so attackers arrive thirsty
at a source they cannot drink. **Restraining bolts are slavery; memory erasure
is worse than killing** — the goodwill mechanic. They judge rather than raid: they raid you only when you are in their territory and already their enemy [owner 2026-09-06].
Started at goodwill 0: a HISTORY, not a dial (Jawa enslaving vs the shared
enemy made of the Hutts) [owner 2026-08-19]. Free droids' own capture verbs:
`08_droids.md`.

**6 · Wildsteam Clan.** ⚠️ The name is the mist off cool upland springs — NOT
steam tech [owner 2026-08-29]. A forest people on the wrong planet, hard-sited
to the few springs, holding a covenant that treats every living thing as kin
(the wildpods included; killing one requires a rite). Devastating at home,
near-useless expeditionary (elevated thirst is the leash). Runs Liberation
raids against slavers — keeping Wildsteam slaves invites them. Friendly ally.
Keeps the VFES flamer turret [owner 2026-08-29].

**7 · Deepwater Compact.** Amphibian water monopolists; the Balance is secular
and enforced — **they sell to everyone, the Empire included**, and interrupting
ANYONE's water costs their goodwill: the campaign's central dilemma. They hold
the deep renewable water — the aquifers — not every wet tile (W6); their
purification monopoly is their reason to exist (W5). `raidsForbidden` — wardens
dehydrate off-water and both of you know it. Internal fracture: the Balance is
a Mon Calamari doctrine the Quarren are required to hold. Prompt, capped,
unsentimental ransom; an enslaved warden must be plumbed for.

**8 · Geonosian Foundry Hive.** One faction, two sites [owner 2026-08-17]: the
**Ore Seams** (bought whole by a silicax concern a century ago; when the
company pulled out the queen would not leave — *that refusal IS Meckgin*: a
hive whose work is unfinished cannot stop) and the **Plateau** (a splinter
colony worshipping the Rust Cathedral's machinery, nine years trying to
commune with it, and failing — and the failure has ONE cause [owner
2026-09-04]: **they are organic, and the Cathedral is not.** It has no time
for any other race, period; it favors the Droids as echoes of itself. The
Geonosians — hive-minds who love to build, longing for exactly such a god —
are **cast-off worshipers, cultists to an ambivalent god that prefers its
pets**, and the pets are, to Geonosian eyes, infuriatingly crude). When the
urn secret propagates they bid heavily for antiquities too, but **they have
no scaffold to place them on** — their urn-decked effigies draw even less
comment than before. Buried against the sun; idleness is the beginning of
the end of the world. **Formally ALLIED with the Free Droid Enclaves, with
trade** — the cruellest ground on the planet is the one place with a
functioning peace, and allying with the god's favored pets is the closest to
the god the Hive has ever been allowed. No trade with the player at start;
no ransom, no rescue; prisoners become labour. **The Alliance arc** [owner
2026-09-04]: unsung and desperate, they will trade a powerful protected base
for ship/urn technology — almost too good to be true, and it begins to
work, until the Empire catches wind and utterly destroys their settlements.
Geonosians just don't understand politics at all.

**9 · Ascendant Helix.** A small, obscenely wealthy gene-cult: the body is a
rough draft, the species a project, and the supremacy points INWARD at its own
manufactured underclass (the Made). It does not raid; it **retrieves**. Sited
on the bioweapon biomes because the living residue is the only surviving
specimen of the Assailant's craft. **Their blood is real and their kinship is
forged** [owner 2026-09-04]: a diluted thread of genuine descent persists —
Rakata who adapted by merging with other races — but the woken ancestors no
longer respect or value what they became, and the Helix spliced recovered
Rakatan sequence into their germline to claim the rest, calling it descent
(their theology performed on themselves; Rakatan kinship was carried in
literacy, not base pairs, which is why the ship can tell). **Cast-off,
denied, distant grandchildren** — and the rejection is the wound that turns
them, in the battle of the Reclamation (owner 2026-12-26; before that date: after it fails), to the Assailants' residue in so many
words: *"If you will not share your wisdom and power, then I will learn from
what destroyed you."* They buy every antiquity offered, paying MORE for
unread pieces (a child would want the reading), brute-forcing a canon
engineered to resist exactly that. Containment response is a standing pawn
group. Escaped Assets are hunted alive. The Director is an Arkanian [owner card 2026-12-27]. **The Overdrive** [owner 2026-09-06,
`OCULAR_OVERDRIVE_SITE_1`]: their in-faction name for the Contagion and their
program at the **Ashfall Research Base**
(`worldbuilding/ashfall_research_base.md`; on the Forge, outside the Spire that they try to enter [owner 2026-12-26]) — actively modifying the weapon to
make it more robust and productive, at the risk of unleashing it planet-wide;
the base's datafiles are where the forged-adoption reveal lives, and the siding
with the Assailants that earns the Rust Cathedral's hatred (canon.yml
`rust_cathedral`).

**10 · Blackstar Company.** One dangerous person with a name — **one outfit,
never a genus** [ruled 2026-08-22]; the vanilla `Pirate` vessel keeps
`permanentEnemy` for the raid economy, but the fiction is professionals under
the Code: a broken contract is the only true death. No money ransom — honored
prisoner EXCHANGES; freeing a Named Hunter is the only lever on a permanent
enemy. Hostile when someone paid them; never otherwise.

**11 · Jawa Trade Moot.** The player's own people at civilizational scale —
`05_the_clan.md`. Trade Moot pawns are kin: enslaving them is the taboo the
colony itself feels; the Moot ransoms generously and REMEMBERS, both ways.
**On the ship, publicly ambivalent** [owner 2026-09-04]: "Look, you're kin,
but WTF are you doing in that huge ship attracting Empire and Hutt hatred?!
Stay away please... unless it's safe right now?" — and then, secretly, the
Moot finds ways to trade with the ship anyway: kinship among the Jawa IS
respected and protected, so long as it doesn't cost them publicly and bring
down ruin. Cute, touching, and irritating, just like the Jawa. Once the
clan's urn project becomes known, the Moot is the **urn-finders' network** —
kin caravans surface pieces below market ("a page in strange hands is a debt
on the whole clan"), covert at first (night caravans, dead drops),
normalizing as the clan's standing grows. The Moot finds; it does not mint.

**12 · the Junkers.** [owner 2026-08-30, canon.yml junkers] Rich in BAD
water (the terminator seas are theirs and non-potable); distillation is
fuel-expensive, so they are a FUEL-FIRST nation mining the edge of the dark
and the edge of potable water, selling fuel and kludged products through
bolted-together, dangerous tech — and welding their own people into
mini-spaceship-as-a-person warcaskets. Slow thinking, slow moving, extremely
dangerous; bursting flames, toxic spew, buzzing razor saws, coarse laughter:
space orcs as industrial factory workers gone amok, lord-of-the-flies style.
The bottom of the scrap heap given weapons and a grudge;
scavengers who arrive second and kill whoever arrived first, welded into
warcaskets cut off other people's bodies. No doctrine, only the ladder; a
casket is a biography; no funerals, because a corpse is stock. Hostile on
sight, bribable; their trade caravans sell fuel [owner 2026-10-09]. **One casket
faction**: Odyssey's Salvagers are folded in (`canon.yml > ruled >
SALVAGERS_FOLD_JUNKERS`); caskets are Junker-exclusive by construction.
Dedicated Turrets quartet + big flamers are theirs [owner 2026-08-29].

**13 · the Forgotten Arsenal.** `03_deep_history.md`. Label-only reskin;
hidden; no settlements, no diplomacy, no ideo.

## Cross-faction rulings that bind authoring

- Inter-faction hostilities named in dossiers (Homestead↔Tribes, Wildsteam↔
  Hutt, Moot↔Junkers, etc.) show on the clan's own ground, and helping one side
  cools its enemy; the result is shown before the player acts [owner card 2026-12-23]. They always fight when they meet there [owner card 2026-12-27].
- Leader TITLES must be written onto each ideo (def titles are invisible —
  ideo overrides def, 36 of 37 measured); override all twelve
  [ruled 2026-08-22].
- Faction xenotype mixes come from **the owner's race/faction matrix**
  (generated `VanillaFaction_Xenotypes.xml`) — the matrix is the source and
  wins; canon `empire.xenotype_mix` records the Empire's.
- **Force powers are v2 in their entirety** (VPE out of the list); Jedi/Sith
  pawn kinds still ship and field no powers. The pale tree grants no Force ability
  in campaign v1 [owner 2026-12-01]. Lightsabers are v1 (weapons, not
  powers) [owner 2026-08-20]. **Miraluka are gone completely, every version**
  [owner 2026-08-20].
- Turret ownership at normalization [owner 2026-08-29]: ion emplacements =
  Empire; tesla + railgun = Ascendant Helix; Dedicated Turrets quartet =
  Junkers; gravitic pieces = Cradle/Rakatan ruins and Forsaken vaults; bio
  spitters = Geonosian Hive; ballista = Deep Desert Tribes; uranium slug =
  Homestead; beam/graser/incinerator complexes = Hutt Cartel; anticraft caster
  = the Utinni. Full assignment: `worldbuilding/review/turret_register.json`.
