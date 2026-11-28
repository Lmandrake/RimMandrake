# The Sump: old text carried verbatim before the old files were deleted (2026-11-28)

The owner chose by card on 2026-11-28 to delete the old Sump design files. Their choices page
(`design/concepts/TheSump/rewrite_choices.md`) said that the sections below had no other home and must move before the files went.
They are copied here unchanged. Each old file's path and last commit are in
`design/RimMandrake/old_biome_files_deleted_2026-11-28.md`; read the whole old file with `git show <commit>:<path>`.

---

## From the old Sump bedazzle review: 6. The tar offerings

(last commit `c2b72f3b2c`)

## 6. The tar offerings: two rites (ruled)

The owner's first rite (turn 1, typed) asked for one object of value plus an effigy of something
hated. At turn 2 he split it, typed:

> *"I could see two rites here. Throwing one thing in the tar of value lowers heat, erases ownership
> as part of RimProperty (perhaps of something you still keep...), and lowers raid frequency.
> Whereas throwing in one good thing and one hated effigy to Mob'Unloo brings about unfortunate
> consequences on someone else, paid for by you."*

Both are campaign-tier Salvation rites, found at the Sump, learned through the Rites tab's
found-rites row (`mandrake.rut.rites`), performable after at any tar: the mere, a pond, a poured
moat, a tar vault. Both keep the laws: **cohesion, never a material reward**; **favour shows only
through events, world state and subtle odds**, told by the Narrator; a risky world event is welcome.
Nothing living or dead is ever thrown in.

### Rite A, the Sinking (one thing of value; god Ishko)

- **Found:** at a Junker barrel yard, a sunk ring of tar where the stations throw a thing of worth
  before a hard season; a tally board lists what went down, and no owner is written beside any of it.
- **Asks:** one object of value, thrown into the tar by the participants and gone for good. Its
  value sets the rite's quality with attendance and roles. A market-value floor is a Mod Settings
  number.
- **God: Ishko** (god of hiding; decision taken by question card, 2026-10-02).
- **Effect 1, the next Imperial probe or raid is pushed 5x further away.** His words, typed: *"We already
  ruled this I thought. It doesn't actually reduce heat, it just pushes the next Imperial probe or raid
  away x5"*. Imperial Heat is untouched: the K2 rule that Heat is *"never scrubbed by success"*
  (`kyber_trade_plot_spec.md`; `cathedral_surveyor_misdirection_quest.md`) stands with no override. The
  mechanism is the hold-off Rite B's Empire effigy uses (`RUT_ImperialHoldOff`, this map's
  orbital-detection time multiplied by 5), built once and shared by the two build items. The real
  constants are placeholders in `src/RimMandrake/Utils/gm_blackboard_shadow.py`; the vanilla-side Empire
  raid gate is UNMEASURED and rides M4.
- **Effect 2, ownership erased (RimProperty, measured).** RimProperty (`mandrake.rm.property`,
  `src/RimMandrake/RimProperty/`) is a decaying-claim engine. Every Thing can carry recorded claims,
  each a (claimant, strength 0–1, basis, timestamp). The recorded bases are `Stolen`, `Purchased`,
  `ClaimFeePaid`, `Gifted`, `Inherited`, `Looted` and `BattleLootOrigin` (the pre-loot owner's
  record, kept alongside the looter's at about 1.0); `Territorial` and `Situational` are computed
  live, never stored (`ClaimBasis.cs`). A claim decays linearly to zero over a lifetime set by the
  Thing's **recognizability** (quality, market value, a persistent name, mechanoid identity;
  `RecognizabilityUtility.cs`): *"a steel bar's stolen-claim dies in days; a named astromech's never
  does."* Separately, each faction keeps a **FactionRecord** of witness entries against individual
  pawns (suspicion that propagates "to the top"). The Bazaar's ruled stolen-goods trade reads these
  claims (`bazaar_trade_window_design.md`, *"this may be stolen"*).
  - **So "erase ownership" means:** strip every **other party's** recorded claim off one item the
    colony keeps (its `Stolen`, `BattleLootOrigin`, and any rival `Purchased`/`Gifted`/`Inherited`
    records), leaving only the colony's own. The thing is now plainly the colony's: its old owner
    cannot recognise it, a fence or registry scan reads it clean, and no recovery or bounty can
    point at it. That is *"perhaps of something you still keep"*: the tar takes the offering, and
    the **kept** thing's history goes down with it. It is laundering a stolen item's provenance, and
    it is exactly what makes a high-recognizability theft (a named droid, a legendary weapon) safe.
  - **Built today:** `GameComponent_PropertyLedger` exposes `TryGetRecords` and `RecordClaim` only;
    there is **no remove or clear call**, and nothing reads `FactionRecord.GetSuspicion` yet (the
    consequence layer is unbuilt). The rite needs one new ledger method (clear the records of other
    claimants on a Thing).
  - **Ruled 2026-10-02 (typed):** *"I like Vault forgets, but it should be true about almost
    anything you own"*: other parties' claims are wiped on almost everything the colony owns, not one
    chosen item (§9). Whether the faction's suspicion of the thief is erased too is not ruled; the
    build leaves `FactionRecord` alone.
- **Readable signs:** the offering sinking with a slow bubble; a letter naming the cleansed item and
  whose claim was wiped; the pushed-back probe or raid voiced by the Narrator, shown as a map
  condition with its days left.
- **Collision check:** the Unburdening (Ozzik) destroys wealth to vent pride, with no effect on the
  world's attention; the Cold Ledger (Mob'Unloo) seals a counter-gift to pay one dead man's debt.
  The Sinking hides the colony: from the Empire, from raiders, from its own thefts.

### Rite B, Mob'Unloo's Price (one good thing plus one hated effigy; RULED)

- **God: Mob'Unloo** (his words). Debt and exchange; his devotion "the Collected Grudge" is this
  rite's plainest form. Kind: settlement. *"Unfortunate consequences on someone else, paid for by
  you."*
- **Found:** at a Junker station's edge, a sunk ring of effigies half-swallowed by the black,
  straw-and-rag figures in half the planet's colours, one still holding a carved stormtrooper's
  helmet above the tar; a tally board names what each cost.
- **Asks:** one good thing (the price, destroyed) and one effigy (the curse), both thrown in. The
  effigy is a cheap craftable item whose target is picked when it is made ("effigy of the Galactic
  Empire"). ⛔ Never a god (no god is evil or an enemy; the effigy cannot be made with one).
- **The Empire effigy (RULED, turn 2):** his words, *"(3) but it effectively holds off the Empire for
  x5 the normal time on this map"*. Imperial Heat is untouched (so this rite never launders Heat:
  Rite A does not either: it only pushes the next Empire probe or raid away). Instead the Empire's pressure on **this map** is held off for five times its
  normal interval. The "normal time" is the GM layer's **orbital-detection timer**, which drains
  toward the Empire finding the colony (placeholder start 60,000 ticks, about a day, in
  `gm_blackboard_shadow.py`); the curse multiplies the time left on this map's timer by 5 and holds
  any Empire raid or inspection off this map for the same span. ⚠ The real constants are still
  placeholders, and the vanilla-side Empire raid gate is UNMEASURED; it rides M4.
- **A faction effigy (RULED, turn 2):** **all** members of the next group of that faction seen on any
  map the player sees (raid, caravan, visitors, quest camp) arrive covered in tar: the moved
  `RM_Tarred` condition (slowed, stinking, filthy), black-coated, leaving a tar trail. One curse, one
  appearance. Goodwill untouched; they never learn who did it. The Narrator names it when they arrive.
- **A beast effigy** (proposed at turn 1, not ruled): the next of that species to wander in arrive
  tarred. Carried as a card option only if the owner wants it.
- **Readable signs:** the effigy sinking; the Narrator's line when the cursed group arrives; the
  black coats and trails; for the Empire, a map condition with its days left.

### What else could go in the tar: round 2, things a player on THIS map cares about

Round 1 (`sump_tar_rite.md`) missed. His words, typed: *"These are all really poignant, but they're
just not hitting. But so close! Try again, and try to make it something a player on THIS map would
care about. Really close though."* Round 1 reached outward (a faction's officers, a visitor, the
Narrator's past, a distant Junker station). Round 2 (`sump_tar_rite_r2.md`, prompt beside it, model
`gpt-5.6-sol`, his feedback quoted to GPT verbatim) asked for offerings from this colony with
consequences on this map within a day or two. The rule BENCH added on top: **the offering decides
where the rite's gamble lands**. Each is a further offering inside Rite A or B; the thrown thing is
destroyed, nothing comes back out.

| # | Offering | Rite | What happens on this map | BENCH's assessment |
|---|---|---|---|---|
| 1 | **The beast turns over:** the colony's ground-penetrating scanner, still holding its last survey | A | Within a day and a half the mice run outward from the tar beast's bulge and the Narrator marks a radius. The beast does not wake: it rolls once in its sleep, sending two or three slow pressure rings across the ground that crack glasswalk, collapse dig shafts and damage whatever was built in reach. | **Strongest:** it uses the giant he just ruled, on his own map, and punishes building where you knew you should not. L. |
| 2 | **The pump pays backward:** a sealed barrel of a day's output from the busiest pump | A | Within a day the pump's gauges reverse, the mice abandon its pipe route, and tar floods back out of its own barrel yard and pump shed. Depowering slows it; it cannot be stopped. | **The Sump's industry turned on itself**, and layout decides the damage. M. |
| 3 | **The empty stall:** the bed a bonded animal last slept in (never the animal) | A | Next night a thin ring of tar closes slowly around that animal's pen; the animal is named and visible, and the colony has hours to rope the herd out or lay duckboards across. The ring slumps back after a day. | **A beloved animal at stake** without sacrificing it; a rescue scene. M. |
| 4 | **The grudge at the table:** the best dining table as the price, and an effigy of a colonist another colonist truly hates | B | At the next meal, tar handprints appear at the gathering place, the hated pawn and up to four colonists with real grudges against them gather, and a visible lottery gives accusations, a social fight, or smashed furniture. All of it through ordinary social mechanics. | **The most personal**: the colony's own people. ⚠ It breaks BENCH's turn-1 line "no effigy of your own colonist"; that line was BENCH's, not his, and the card asks. M. |

Not carried: GPT's fifth (*the field keeps one candle*: a wick harvest thrown in, and a fire walks
the wick-garden's exact footprint), small and good, but it overlaps the seep-flame work already
ruled; kept in the consult file.

---

## From the old Sump bedazzle review: 9. Turns 2 and 3 ruled

(last commit `c2b72f3b2c`)

## 9. Turns 2 and 3 ruled (2026-10-02) and ticket-out

OWNER and BENCH notes on `SUMP_BEDAZZLE_SITTING_1`, 2026-10-02. The offerings card was built from
`Transient/bedazzle_gpt_enrich_2026-10-01/sump_tar_offerings_redo_2026-10-02.md` (the redo), not from
§6's round-2 table.

| Subject | Ruling |
|---|---|
| Rite A, the Sinking | One thing of value into the tar: other parties' ownership claims are erased through RimProperty (typed). **God: Ishko**, decision taken by question card. **Empire effect (turn 3, 06:24 PDT), typed:** *"We already ruled this I thought. It doesn't actually reduce heat, it just pushes the next Imperial probe or raid away x5"*: Imperial Heat is not lowered; the next Imperial probe or raid is pushed 5x further away, the same hold-off as Rite B's Empire effigy. **Raid lull kept** (question card 06:28 PDT): other factions' raids also come less often on this map for a while. |
| Rite A offerings | By card: **the beast sleeps a season** (pitch thrown in: bulges ignore building, digging and pumping for a season; explosions still wake it) and **the ancient traps fizzle** (a dig find thrown in: the next three era traps the shafts roll click and go out harmlessly). Typed: *"I like Vault forgets, but it should be true about almost anything you own"*: the ownership wipe covers almost everything the colony owns, not only the tar vault. |
| Rite B, Mob'Unloo's Price | A good thing plus a hated effigy, consequences on someone else, paid by you (typed). **Empire effigy:** Heat untouched, the Empire held off this map for 5× the normal time (typed). **Faction effigy:** all of the next group of that faction arrive tarred (card). None of the redo's three further Rite B offerings taken. |
| Solvent wake | Typed: *"Oh! Throwing solvent into the pit should INSTANTLY wake the beast in Manhunter"*. By card: a deliberate player **weapon**, a scorched-earth last resort, not a rite and not a passive hazard; it serves **both** Sh'kaar and Zizzik at once (a rare shared offering). |

FOUNDRY items, each `--caused-by SUMP_BEDAZZLE_SITTING_1`:

| Unit | Item |
|---|---|
| RimProperty clear-claims call | `PROPERTY_CLAIM_ERASE_API_1` |
| Rite A with its two riders | `SUMP_SINKING_RITE_BUILD_1` |
| Rite B, the effigy and both effects | `SUMP_EFFIGY_RITE_BUILD_1` |
| The solvent wake | `SUMP_SOLVENT_WAKE_BUILD_1` |

They rely on `SUMP_TAR_BEAST_BUILD_1`, `SUMP_FREE_TIER_MOVE_BUILD_1`, `SALVATION_RITES_UNIFICATION_1`
and `GM_BLACKBOARD_SHADOW_M4_1`. Art owed: the effigy item and the two rites' inscriptions (the
Sinking's tally ring, the effigy ring); the solvent already has art.
