
<!-- Split from the 2026-09-12 build decomposition; standing constraints: arc spec section 'The law' (knowledge gate, bans 1/2/3/6, rationed patience, Oracle laws, no Force, no worldgen) bind this item. -->


## spec
Arc §6.1 as amended by A3+A6 (owner verbatim in §6.1: the Cathedral fights
and slowly falls, the planet becomes a warzone again, the Hutts can get the
players offworld "for the right price... Something ancient and wondrous is
gone forever, and the ship mourns."). Builds the completion, not just the
pressure (pressure + dark flip are item 1's):
- **Exposure-completes event chain** — GM-driven: threshold on item 1's
  pressure fires full Imperial discovery; the slow fall is *witnessed, not
  narrated* — staged events on/around Cathedral ground (§GM "losing battle"
  register), bans 2/3/6 holding throughout: no Sentinel-raid story against
  the player, no mercy/drill text even in death.
- **Warzone posture flip** — RULED (owner card, 2026-09-13, via
  CATHEDRAL_ARC_OPEN_CARDS_1: "And the mechanoids go all out hostile, plus all
  of the above"). The flip uses ALL of: (a) GM layer + existing pursuit/raid
  pacing surfaces, (b) faction-hostility flips — named factions re-align at the
  flip, scoped and reversible, (c) a harsher storyteller/difficulty swap, and
  (d) mechanoid factions go all-out hostile. Still no worldgen, no map
  regeneration. Edge the builder must hold: the arc law binds faction-13
  conduct throughout (bans 2/3/6, §8 seed 4 hysteresis — no authored
  Sentinel-raid story against the player), so the all-out-hostile arm is the
  mechanoid factions at large; if faction-13's own posture at the fall cannot
  be reconciled with seed 4, that single edge escalates back to the owner
  rather than being improvised.
- **Priced Hutt extraction window** — a real, losable campaign ENDING: offer
  rides Hutt Interest (kyber §4's fixer lane); price scales with Interest/
  standing; registration as a ruled campaign ending belongs to
  `CAMPAIGN_STORY_SITTING_1` — this item builds the mechanism and hands the
  ending shape to that pass.
- **Gravship mourning register** — the ship feels the loss, kin to A1's
  receiver lore (item 7's propagation): text register on ship-adjacent
  surfaces, §P discipline, Oracle-optional.
- Knowledge gate: opens for nobody but the player even in full discovery —
  the Empire finds a thing, never the truth the player was told.

## verify
Shadow-mode first: chain fires only past the ruled pressure threshold;
demotion/dark precedes it (no skip from VOUCHED straight to fall); every
authored consequence stays inside the faction-13 hysteresis (arc §8 seed 4 —
no raid/manhunt authored anywhere in the chain); all fall/mourning text
passes item 3's linter (`src/RimMandrake/RustCathedral/cathedral_arc_lint.py`, `--xml <file> --stage N` or `--text`); extraction offer priced and refusable; ending
reachable with the Oracle absent; post-fall world state carries no §GM truth
in any player-visible string.

## criteria
Full chain runs on a quicktest campaign in accelerated shadow mode; ending
handoff filed to CAMPAIGN_STORY_SITTING_1; mourning register shipped.

**Depends on:** item 1 (pressure + dark), item 3 (linter), kyber Hutt
Interest lane (M4), item 7 soft (reveal-state interaction: a revealed-then-
exposed Cathedral must still fall correctly; buildable before 7 with the
flag stubbed), `CAMPAIGN_STORY_SITTING_1` for ending ratification (mechanism
builds now, ending ships gated on that sitting). **Waited on by:** nothing.
**Seat/needs:** FOUNDRY; GM Python + event authoring + bridge; game-up for
the witnessed-fall staging. Posture-flip/ending plumbing may need C# — if so,
row-3, model per `infrastructure/agents/Agent_Policy.md` ladder.

## built (FOUNDRY, offline subagent, belt mode, 2026-09-17)

**Scope this pass: offline only** — bridge held by BENCH, so no live/
game-up work. **Dependency state actually checked before building** (not
assumed): item 1 (`CATHEDRAL_REGARD_BLACKBOARD_1`) is real, live-proven code
in `src/RimMandrake/Utils/gm_blackboard_shadow.py` (left `doing`, but its
`exposure_pressure`/`go_dark_flip_count`/`hutt_interest`/`knowledge_revealed`
numbers are genuinely live and shadow-tested) — buildable against. Item 3
(`CATHEDRAL_STAGE_COMMENTARY_POOLS_1`, the bans-2/6 linter) does **not**
exist — verified freshly tonight (grep clean for any `RUT_HumCommentary`
RulePack or committed linter script), and it is the exact reason three
sibling items (4/5/6/7) got BLOCKED by a peer FOUNDRY pass earlier tonight
(19:37–19:42, same ledger). Unlike those, this item's own text (fall-stage
letters, mourning register) doesn't route through the kit's droid-commentary
pools at all, so it was buildable by hand-checking every string against the sheet's
§6 ban wording directly (same discipline the kit's own droid-commentary
pass used before item 3 existed) — **not a substitute for item 3's linter**
(that run landed 2026-10-11, below).

**Extended `src/RimMandrake/Utils/gm_blackboard_shadow.py` in place**
(additive, clearly bounded, same file/process/poll as items M4 and 1 — not
a sibling script, same reasoning item 1 gave for not forking one):
- **Full-discovery threshold above go-dark**, gated so it can only fire
  after ≥1 go-dark flip this run — the run's first go-dark resets
  `exposure_pressure` to 0.0, so demotion always precedes the fall (no skip
  from VOUCHED straight to fall). The first build reset the pressure on
  every flip, which put the threshold out of reach; repaired 2026-12-23,
  below.
- **`CATHEDRAL_FALL_STAGES`** — a 4-stage "losing battle" register (first
  tremors → roads empty → hum silent → the fall), one stage witnessed per
  poll once full discovery starts ("witnessed, not narrated," per spec).
  Every line hand-checked: no §GM truth (ban 1 — none asserts the Cathedral
  is alive or explains what it is), no mercy explanation (ban 2 — not
  mentioned anywhere), no Sentinel-raid-against-the-player story (ban 3 —
  every line is ambient/observed, nothing attacks the player), no deep-drill
  explanation (ban 6 — not mentioned).
- **`compute_warzone_posture()`** — the Card-1-ruled four-part flip
  (pursuit pacing reusing the kyber §3 surface; named faction-hostility
  re-alignment, scoped + reversible; a storyteller/difficulty-swap
  placeholder; mechanoid-factions-at-large all-out-hostile). **The named
  edge, resolved rather than escalated**: faction-13's own posture toward
  the Empire flips all-out-hostile (satisfying Card 1), but its posture
  toward the *player* stays exactly the ruled vanilla −75/0 hysteresis,
  perimeter-defense-only, forever — because bans 2/3/6 already forbid any
  authored Sentinel-raid/pursuit story against the player, at any posture,
  in any register. Reconciled by **scope** (Empire-facing vs. player-facing
  are different axes), not by softening either ruling. This is this pass's
  own resolution, not literally specced — flagged here for a sanity check,
  not blocked on, since nothing in it contradicts a named ban or the seed-4
  hysteresis.
- **`compute_hutt_extraction_offer()`** — priced, refusable, gated on
  `hutt_interest` crossing the kyber §4 fixer-beat threshold; price falls as
  Interest/goodwill rise (kyber §4: "Interest is not friendship… it moves
  access: better prices"), floored so it is never free. Returns a mechanism
  dict only; explicitly stamps `ending_ratification_owner:
  CAMPAIGN_STORY_SITTING_1` rather than registering itself as a ratified
  ending.
- **`CATHEDRAL_MOURNING_REGISTER`** — 3 ship-adjacent lines (comms static,
  gravdrive off-tone, "something in the static" gone), kin to A1's dead-
  Rakatan-band receiver lore, §P discipline throughout: describes ship
  behaviour only, never confirms anything was alive or explains what it
  means. Fires once, the same poll the fall chain completes, alongside the
  warzone flip and the Hutt offer.
- New CLI flag `--exposure-full-discovery-threshold` (same pattern as the
  existing `--exposure-godark-threshold`) for cheap demo runs.

**Offline-tested, not committed** (scratch harness, no bridge/game touch):
pure-function checks on `compute_warzone_posture`/`compute_hutt_extraction_offer`,
plus a standalone replica of the poll-body sequencing arithmetic proving (a)
full discovery cannot fire before a go-dark flip even when exposure alone
would cross its threshold, (b) fall stages advance exactly one per poll, (c)
completion (warzone + extraction + mourning) fires exactly once and does not
re-fire or over-advance on later polls. All assertions passed. **Not
live-verified** — this pass touched no bridge and no game, per scope; a real
shadow-mode run (lowering both thresholds via the new/existing CLI flags)
is owed before this can move past `doing`.

**Explicitly still owed** (not done here, per scope or per real
dependency):
- Live shadow-mode run against a real bridge session (needs the bridge,
  currently held by BENCH).
- The fall-stage letters and mourning lines are Python string constants
  only; wiring them to an actual bridge-injection lane (kyber §2's CQF/
  letter pattern) is unbuilt — this item's own criteria call for a
  quicktest-campaign run, which is game-up work out of this pass's scope.
- Item 7's reveal-state interaction (a revealed-then-exposed Cathedral must
  still fall correctly) is stubbed only insofar as `knowledge_revealed`
  already exists and is untouched by this chain — no explicit interaction
  test was run since item 7 itself is still BLOCKED/unbuilt.
- The warzone posture's faction-13 reconciliation above is this pass's own
  call, not an owner ruling — worth a one-line confirmation, not a full
  card, since it doesn't contradict any named ban.
- Registering the Hutt extraction as a ratified campaign ending —
  `CAMPAIGN_STORY_SITTING_1`'s job, not started here.
- Posture-flip numbers (`pursuit_pacing_multiplier`, `threat_scale_multiplier`)
  are GM-tuning placeholders, same disclaimer as every other constant in
  this file — not ruled numbers.

Not closing: verify criteria require a live quicktest-campaign run and
`CAMPAIGN_STORY_SITTING_1`'s ratification, neither done this pass. Left
`doing`.

## built (FOUNDRY, offline, 2026-10-11)

- Item 3's linter run over every fall letter and mourning line at stage -1 (pre-reveal rules; the fall can come
  before the reveal). It failed **4 of 4 fall letters**: three named the place ("Cathedral") and one said
  "living memory" (agency before the reveal). Rewritten; the mourning register was already clean.
- The chain step is now `ShadowBlackboard.advance_fall_chain`, pure state with no bridge, so it is testable offline.
- Toggle: `--disable-cathedral-fall` (constructor `fall_enabled`) keeps the whole chain off; go-dark and the rest
  of the blackboard run unchanged, and the record carries `cathedral_fall_enabled`.
- `src/RimMandrake/Utils/selftest_gm_cathedral_fall.py`, 32/32: the strings lint clean (with failing controls);
  there is no full discovery without a prior go-dark at any pressure and none below the threshold; one stage
  advances per poll; completion fires exactly once; the extraction is gated, priced, floored and refusable and
  does not ratify itself; faction-13's posture toward the player is unchanged; the toggle holds.

## repaired (BENCH, offline, 2026-12-23)

- **The chain could not fire in play.** `poll()` reset the exposure pressure to 0 at every go-dark crossing (50), and
  full discovery needs 90, so the pressure never got past 50. Forty-eight sales on Cathedral ground gave five go-dark
  flips, a peak of 49.8 and no discovery. The selftest missed it because it set the pressure by hand.
- Now go-dark fires when the pressure enters the band over its threshold, and only the run's first flip resets the
  pressure. From the second flip the pressure stands and can climb to full discovery, or decay if the clan stops. The
  place stays WARY for as long as the pressure stands. With `--disable-cathedral-fall`, every flip resets, as before.
- A fallen place gives nothing more: posture stays WARY for good, so no request, gift or descent opens after the fall.
  Without this rule, posture climbs again as the pressure decays and the lost Cathedral asks for favours.
- A full-discovery threshold at or under the go-dark threshold is refused, by the constructor and the command line.
- Item 7's reveal-state interaction is tested: a revealed Cathedral still falls, and the reveal stands.
- `selftest_gm_cathedral_fall.py` now also drives the whole `poll()` at the shipped thresholds; the old code fails 6
  of those checks.

Still owed: the live shadow-mode run on a quicktest campaign (A2: `--exposure-godark-threshold 8
--exposure-full-discovery-threshold 16`, on Cathedral ground, with two separate sales of 20 and 40 kyber crystals; the
same run on a fixture completes the chain on poll 8), and wiring the letters to an injection lane (A3). The ending
handoff to CAMPAIGN_STORY_SITTING_1 is on that item's record (2026-09-13); that sitting closed on 2026-10-12, and none of
its 22 cards covers the extraction ending or the faction-13 scope split, so both stay unconfirmed (A4).

## audited and extended (BENCH, offline, 2026-12-25)

- Audited source revision `e5c636a5ca8f6423b197fd8a7467dbab9be2a7fc1181e5c128071adab08806a3` against current code and
  later ledger rulings (`CATHEDRAL_ARC_OPEN_CARDS_1`, closed `CAMPAIGN_STORY_SITTING_1`, 2026-12-24 owner descent ruling
  `S20261225T034737Z-84e3`, `mod:CathedralPass` not on `mod_pipeline.advancing`). Not superseded: A3/A6 (witnessed fall,
  warzone flip, priced Hutt extraction, gravship mourning, bans 2/3/6) stand intact.
- Wired the offline half of A3's letter-injection lane without weakening `gm_blackboard_shadow.py`'s read-only guard:
  - `gm_blackboard_shadow.py`: added §P-register `label` + `letterDef` to `CATHEDRAL_FALL_STAGES` and
    `CATHEDRAL_MOURNING_LABELS` so `cathedral_fall_stage` and `gravship_mourning_register` events carry structured
    `letter` dicts matching `jawa/send_letter`.
  - `src/RimMandrake/Utils/cathedral_fall_letters.py`: extracts and deduplicates the 4 fall-stage and 3 mourning
    letters from a shadow log, fail-closes on any `cathedral_arc_lint.py` stage `-1` finding before calling the bridge,
    prints a player-readable transcript under `--dry-run`, and posts each letter via `jawa/send_letter` under `--apply`.
  - `src/RimMandrake/Utils/fixtures/cathedral_fall_accelerated.json`: offline fixture reproducing the A2 accelerated
    recipe (thresholds 8/16, sales of 20 and 40 kyber crystals, completion on poll 8).
  - `src/RimMandrake/Utils/selftest_gm_cathedral_fall.py`: added label lint, Oracle-absent CLI run (empty `PATH`),
    `jawa/send_letter` schema + fake-bridge injection, fail-closed lint guard, and read-only guard checks.
- Still owed (live game/bridge + owner only, so this item stays open `built`): live quicktest accelerated shadow run
  (A2), live `cathedral_fall_letters.py <log> --apply` verifying all 7 letters are readable in game (A3), and owner
  confirmation of the Hutt extraction ending and faction-13 scope split (A4).
