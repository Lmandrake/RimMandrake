# Graffiti 0.2.0: scope proposal

Written 2026-12-14 by the Designer for this page (detached BENCH helper of
`RIMMANDRAKE_BRING_HIM_GRAFFITI_S_NEXT_VERSION_SCOPE_PROPOSAL`). Nothing on this page is decided. The user picks the scope: his words of 2026-12-14, 11:23 AM PST: "Make sure to ask me design decisions to pick the next versions. That is not an automated process."
Until his pick, `VERSION.json` stays at 0.1.0 and no bar moves.

## Why this version, and why now

The user, 11:12 AM PST 2026-12-14: "let's design the next versions of working mods with meaningful tests in place so we
can validate that we still can do what we used to succeed at. It's possible the crystallization hurt our process
somehow. Let's design the next versions of those three done mods and let them take the time instead."

Graffiti 0.1.0 passed at the user's walk on 2026-12-06 ([pass record](../passes/0.1.0.json): "all remainders pass, art
looks great. full pass!"). Its last in-game visit ran 30 live checks and 29 passed; the one refusal (four marks lost at
play zoom) has its redraw built since ([visit 2](../in_game/visit_2/SUMMARY.md)). So Graffiti is the best control the
project has: a mod that is known to pass. 0.2.0 is therefore two things at once:

1. **For the player:** the four repairs and clearer marks that 0.1.0's own tests and visits found, all small.
2. **For the project:** a run of today's pipeline over a mod that passed under the older pipeline. Every one of the 47
   old bars is proven again on today's machinery: the 30 live checks live, the other bars by their offline checks
   and looks. A failure of an old check that passed on 2026-12-06 is
   evidence about the pipeline, not about Graffiti, unless the version's own change touches it.

**Version number: 0.2.0.** The scope takes one Divergent entry from the [next-version list](README.md) (the any-mark
order width, which changes what bar `player_orders` promises), so it is MINOR, not PATCH (`standing_rulings.md` §Mod
Design Versions use Semantic Versioning).

## The recommended scope, in one view

| block | the player sees | size | new art | only the user decides | recommend |
|---|---|---|---|---|---|
| Baseline: the old checks on today's live range | nothing new; the proof that 0.1.0 still passes | medium | no | no | **IN, first** |
| An "Any mark" order keeps its neighbours | two orders side by side give two marks | small | no | no | **IN** |
| A weathered scrawl stays uglier than its tally | the beauty number agrees with the picture as paint ages | small | no | no | **IN** |
| A grudge waits for a painter who cannot answer | the confrontation comes when the painter is free | small | no | no | **IN** |
| Four clearer marks and a gallery with makers | four marks read at play zoom; sigils show their faith | small (built) | made already | no | **IN** |
| Four caller tests from past live bugs | nothing; four regressions caught before a game loads | medium | no | no | **IN** |
| Repairs that add no bar | nothing, or no NaN raids from a hand-edited config | small | no | no | **IN** |
| Coverage judged again by a calibrated judge | nothing | small | no | no | **IN** (his card) |
| The vandal set without its brown smudge | six vandal marks read as paint, not overpaint | medium | **yes** | **yes** | LATER |
| A second picture for 34 single-picture marks | more variety on a big wall | large | **yes** | no | LATER |

Which blocks go in is the user's pick. The column "only the user decides" names a choice inside a block beyond that
pick. The recommended version is the eight IN blocks. It is worth playing because the player's own orders and the
ugliness promise stop failing in the two cases that tests found, and four marks that read as blobs now read as
pictures. It is small: the mod changes are four small code edits (one of them a cherry-pick of a tested fix), no new
mechanic, no new art to make. It can pass in days: the last full live pass of these checks took about 50 minutes on
one game ([visit 2](../in_game/visit_2/SUMMARY.md): 28 chains, 14:38 to 15:27 PST).

## Order of work (the control comes first)

1. **Port and rehearse on the unchanged 0.1.0 build.** The live gate of any next version reads the quiet range
   (`report_cards.py` → `range_live.read_gate`; today `range_live.py check Graffiti` reads "no range.json"). Do the
   port before any mod change, and rehearse it on the 0.1.0 build. That rehearsal is the baseline: the same mod that
   passed on 2026-12-06, on today's machinery. A check that fails here is a pipeline or range fault, never a mod fault.
2. **Make the mod changes**, each with its offline test red first.
3. **Run the live pass** of the new build on the range: all old checks plus the changed ones.
4. **The blind round** challenges only the three changed bars (`standing_rulings.md` §One blind round per mod version).
5. **The user's walk**: the old stations plus one station for each changed bar.

## Offline simulation: yes, for the rules; no, for the looks and the giver

**Yes** for the three rule changes and the four caller tests:
- **Form:** the shipped code compiled against fakes. `GraffitiFuzz` compiles the shipped `RM_GraffitiKernel.cs`
  (`Source/SelfTest/RimMandrakeGraffiti.SelfTest.csproj`). The caller harness compiles the shipped
  `ThoughtWorker_ViewedGraffitiMark.cs` against stub game types
  (`design/RimMandrake/2026-11-07-pocock-design/trial1_scenario/`).
- **What it covers:** order reach over every wall room 1 to 7 cells, every pending-order layout and every mark width
  in the pool (fuzz family `orders`, 4000 cases); craft x form x fade x day for the ugliness order; non-finite and
  out-of-range push values; four caller scenarios (an Artistic-disabled pawn, a weak and a strong hand over three
  days, a faith sign seen once, a save holding edge-on marks).
- **What it leaves out:** the real job queue, real rooms, rendering and Scribe save and load. The live scenes check
  those.

**No** for the four redrawn marks and the gallery: art, and one live look decides it. **No** for the grudge that
waits: the decision is three reads of a live pawn's state in a giver, and one cheap live probe decides it.

## The blocks

### Baseline: the old checks on today's live range

**The player sees:** nothing new.

**What it is:** `RIMMANDRAKE_PORT_GRAFFITI_SCENES_ONTO_QUIET_RANGE` (open, kind fix). Graffiti's five scenarios and 30
live runs ([live plan](../live_plan.md)) move onto the quiet range: `range.json`, a stage and read adapter on the scene
library, the old staging code deleted, and a rehearsal published as `range_rehearsal.json`. Scenes that walk the same
code path as another are cut (the four rules of a live scene).

**Size:** medium, the biggest block. Five ported mods are the templates (DirectSun, Ignition, LeaningScrub,
UtilityCreatures, WreckedMachines each hold a `range.json`).

**Recommendation:** IN, and first, on the 0.1.0 build. This is the control experiment the user asked for.

**How it is tested:**
- **Experience that passes:** every bar that passed on 2026-12-06 reads the same on today's range.
- **PASS reading:** `range_live.py check Graffiti` exits 0, and the rehearsal on the unchanged 0.1.0 DLL records every
  ported check `SUCCESS`.
- **FAIL reading:** a ported check reads `MOD FAILURE` on the build that passed. Because the mod did not change, the
  steward classifies that run's cause before any rework (`standing_rulings.md` §Broken tests are expected): a range,
  adapter or pipeline fault is fixed there, and the result is written down as the answer to the user's question.
- **UNDECIDED:** `APPARATUS FAULT` or `COULD NOT LOOK`: the port is not done.
- **Offline check:** the adapter's offline selftest (part of the port's acceptance).
- **Live scene:** every ported scene. The 30 live checks in `test_table.json` carry no kind tag, so each is kind A;
  `sc_own_fun` is kind A in name only until the repair below fixes its opportunity. Cheapest test: the rehearsal
  itself; it costs the same game time as one pass.
- **Old checks it could break:** all of them, by staging. That is the point of running it first.

### An "Any mark" order keeps its neighbours

**The player sees:** two "Any mark (painter's pick)" orders side by side give two marks. Today the painter may pick a
wide mark for the second order, which paints over the first: the player gets one mark of two. An any-mark order two
cells from a named 2-wide throw-up can also come out 3 wide and erase the throw-up.

**What it is:** the next-version entry "An 'Any mark' paint order reserves the width the painter can pick". The fix
exists and was tested: commit `eb541a2734` (`RM_GraffitiKernel.OrderReach`, `OrdersCollide`,
`GraffitiPool.WidestDesignatorEligible`, fuzz family `orders`), reverted out of 0.1.0 at `4de049a8a6`. Read today:
the mod code applies cleanly to main; the two test files (`GraffitiFuzz.cs`, `Program.cs`) have changed since and
need a hand merge (`git apply --check -3`, 2026-12-14).

**Size:** small. Cherry-pick, merge two test files, rebuild with `winbuild.py Graffiti`.

**Recommendation:** IN. It is Divergent: bar `player_orders` today promises three named marks; 0.2.0's bar adds the
any-mark case.

**How it is tested:**
- **Experience that passes:** the player places an any-mark order beside another order and gets both marks.
- **PASS reading:** after the orders end, each ordered cell holds a mark that matches its order, and no mark placed
  before the orders is gone (painted = ordered, erased = 0).
- **FAIL reading:** fewer marks than orders, or a mark that stood before the orders is gone.
- **Offline check:** `python3 src/RimMandrake/Graffiti/selftest_graffiti_fuzz.py --fuzz-only orders`. The list entry
  reads it exiting 1 on main ("unknown --fuzz-only family"; not rerun for this page). After the fix: 4000 cases, 0
  failures. Red-seen on the planted fault already
  recorded in the list entry (`OrderReach` returning 1: 4 failures).
- **Live scene:** `sc_player_orders`, kind A, with one any-mark order placed beside a named order and one beside a
  standing mark. Cheapest test: one run on the range bay that already stages the three named orders.
- **Old checks it could break:** the kernel and `JobDriver_PaintGraffiti` change, so every check that reads the
  kernel; `maturation.py next` read all 30 visit-1 checks as touched by this change. The baseline and the full live
  pass cover them.

### A weathered scrawl stays uglier than its tally

**The player sees:** an awful hand's scrawl always inspects as uglier than the same hand's tally of the same age, as
the picture shows. Today, as paint weathers, a scrawl can inspect less ugly than a fresh tally (-5.23 against -6.0 at
day 9.5, [polish list](../polish.md)), because `Filth_Mark.NetBeauty` scales all beauty by one wear factor
(`1 - 0.6 * Fade`), and vandalism fades with the paint.

**Size:** small. One rule in the kernel: the vandalism part of a mark's beauty does not wear away faster than the
craft part.

**Recommendation:** IN. It closes a hole in bar `ugliness_visible` ("an ugly scrawl looks worse than a tally: stat
and picture agree") that 0.1.0's tests did not reach because they compared fresh marks.

**How it is tested:**
- **Experience that passes:** at any age, the player inspecting an awful hand's scrawl and its tally reads the scrawl
  as the uglier.
- **PASS reading:** for every craft, form pair and day of life, the scrawl's inspected beauty is below the tally's of
  the same age and hand.
- **FAIL reading:** any day at which the scrawl reads less ugly than the tally of the same age.
- **Offline check:** `selftest_graffiti_ugliness.py` (row `T_UGLINESS_OFFLINE`) extended across fade and day, red on
  today's build at day 9.5.
- **Live scene:** `sc_beauty_pair`, kind A, with the pair read again after a clock jump past half the mark's life.
  Cheapest test: one more read in the existing scene.
- **Old checks it could break:** `sc_beauty_pair`, `sc_art_skill` (room beauty both ways), `sc_gallery`,
  `sc_weathered_raid_mark` and the weather fuzz (`selftest_graffiti_weather.py`), all of which read `NetBeauty` or
  the fade.

### A grudge waits for a painter who cannot answer

**The player sees:** a colonist with a grudge against a painter who is drafted, downed or in a mental state waits,
and confronts the painter once the painter is free. Today the giver hands out a confrontation job that the job driver
fails at once (`JobDriver_ConfrontPainter`'s `FailOn`: `Downed`, `InMentalState`, `Drafted`), and the same empty job
comes back every 2500 ticks ([polish list](../polish.md); seen on ArchBig in visit 1, 2026-12-06). Read today:
`JobGiver_AnswerMark.TryGiveJob` (`Source/JobDrivers_AnswerMark.cs`, line 23) checks the confronter only, not the
painter.

**Size:** small. The giver reads the painter's three gates and postpones without a job.

**Recommendation:** IN. It makes bar `fights_reasons` ("a fight has people and a reason") hold in play, not only in
a staged probe.

**How it is tested:**
- **Experience that passes:** the confrontation happens after the painter is undrafted, and no job starts while the
  painter cannot answer.
- **PASS reading:** while the painter is drafted, the subject holds no `RM_ConfrontPainter` job and the grudge stands;
  after undraft, a confrontation subject against painter with the mark as reason.
- **FAIL reading:** a `RM_ConfrontPainter` job started while the painter is drafted, downed or in a mental state, or
  the grudge lost without a confrontation.
- **Offline check:** none for the giver itself (it reads live pawn state; no stub of `Pawn` decides it). The fuzz
  family for fight chance (`fight_chance_bounded`) stays green.
- **Live scene:** `sc_fight_giver`, kind A, with a drafted-painter control added. Cheapest test: draft the painter,
  read the subject's job for one postpone period, undraft, read again.
- **Old checks it could break:** `sc_fight_giver`, `sc_answer_wall` (both read `JobDrivers_AnswerMark.cs`).

### Four clearer marks and a gallery with makers

**The player sees:** `warn_2`, `paste_flyer_0`, `paste_flyer_1` and `guilty_0` keep their subjects (a dripping skull,
two monster pastes, a bowed guilty figure) at play zoom. The gallery's three sigils show their maker's faith.

**What it is:** the next-version entry "Four clearer marks and a gallery with the maker's ideoligion", built and
closed offline by `RIMMANDRAKE_REDRAW_GRAFFITI_FOUR_MARKS_LOST_AT_PLAY_ZOOM` (art installed through `art.py install`,
independent offline judge passed all four at 64 px, staging fixed with red-first tests and a sealed fresh read:
[evidence](../../acceptance/four_marks_2026-12-10/README.md)). Only the live gallery look is owed.

**Size:** small; the work is done. **New art:** made already; nothing new to draw.

**Recommendation:** IN.

**How it is tested:**
- **Experience that passes:** every mark in the gallery reads at play zoom as a deliberate punk mark.
- **PASS reading:** a fresh judge's sealed look passes `reads_at_play_zoom` for every texture, the four redraws
  included, and keeps `punk_register`, `no_english`, `not_dirt` and `inv_mark_art_set`.
- **FAIL reading:** the judge names any texture that loses its subject at 64 px, or reads one as signage, English or
  dirt.
- **Offline check:** done (`sprite_validation.txt`, the independent offline art verdict).
- **Live scene:** `sc_gallery`, a look: `python.exe src/RimMandrake/Graffiti/stage_gallery_look.py`, then
  `python3 src/RimMandrake/rimflow/judge_beside.py look Graffiti live_game --scene sc_gallery`. Cheapest test: that one
  look.
- **Old checks it could break:** `sc_gallery`, `sc_sigil` (staging changed), `sc_spree_variety` (same art set).

### Four caller tests from past live bugs

**The player sees:** nothing. The project gets four offline tests that catch, before any game loads, four bugs that
were each found only live.

**What it is:** the next-version entry "Caller scenario tests from the mined live bugs": `gr_edgeon_migrate` (a save
with edge-on pictures loads with none left on an edge-on face; four fixes in one evening), `gr_disabled_paints` (an
Artistic-disabled colonist never starts a paint job), `gr_weak_hands_paint` (over three days a level-15 artist paints
more marks than a level-2 hand), `gr_double_please` (a faith sign seen once gives one mood line, not two). Trial 1
planted 11 faults in Graffiti callers and today's offline tests caught none
(`design/RimMandrake/2026-11-07-pocock-design/04-trial1-callers.md`).

**Size:** medium. The harness exists (`trial1_scenario/`, `pilot_realtypes/`). `gr_edgeon_migrate` is the hardest
(save and load of `Filth_Mark`); if it cannot be built against stubs on a real attempt, its kernel half (`PaintsEdgeOn`
on load) goes offline and `sc_marks_survive_reload` stays its live check, and the record says so.

**Recommendation:** IN. These are exactly the "meaningful tests in place" the user asked for, and they add no bar.

**How it is tested:**
- **PASS reading:** each scenario green on the build, and `maturation.py red-seen Graffiti <test id>` records it red on
  a planted fault that reverts its fix's caller line.
- **FAIL reading:** a scenario green on the planted fault (it reads nothing), or red on the build.
- **Live scene:** none; each sits beside the live scene that decides its bar today.
- **Old checks it could break:** none; tests only.

### Repairs that add no bar

**The player sees:** at most, no raid with NaN points after a hand-edited config. The rest is test repair.

**Size:** small, each a few lines.

**Recommendation:** IN, the first two; the third is LATER unless the ship gate is used. Each was checked against
today's code on 2026-12-14.
- **Clamp a non-finite raider push on load.** `RM_GraffitiMod.cs` line 69 loads `raiderPressurePush` with no clamp.
  `RM_GraffitiKernel.PressureFactor` clamps it to 1..`PushMax`, so a finite out-of-range value or an infinity is
  already held; only NaN passes the clamp (every comparison with NaN is false) and reaches the raid points. The fix: a
  NaN becomes `PushDefault` on load. Offline check: a fuzz case over NaN, red today; plus and minus infinity and
  out-of-range values are the cases that stay green. Old checks it could break: `sc_settings`, `sc_pressure_points_read`.
- **Hold the joy pick fixed in `sc_own_fun`.** The Conductor's call of 2026-12-06 ([polish list](../polish.md)):
  after the joy is set to 0.2, order the pick with `jawa/order level=giver giver=RM_PaintGraffitiJoy` so the mod's
  `CanBeGivenTo` and `TryGiveJob` decide. Today `scenes/dn_spree_corridor.py` holds no such order (grep, 2026-12-14),
  so a run can see no paint joy job in 30000 ticks and spend a run. This makes the scene kind A. Old checks it could
  break: `sc_own_fun` only. On the range, this goes into the adapter, not into the old staging file.
- **Mend `ship_check.py` only if the ship gate is used in this version.** It is not on the pipeline's path; LATER
  otherwise (see below).

### Coverage judged again by a calibrated judge

**The player sees:** nothing.

**What it is:** the next-version entry "Re-judge coverage under a calibrated brief when the next version opens". The
user's card of 2026-11-16 picked "Leave them, re-judge at next version". This is that time.

**Size:** small: one coverage judge run on 0.2.0's tree.

**Recommendation:** IN, because his card ties it to this opening.

**How it is tested:** the list entry's acceptance test: `refusal_contract.py calibrate --no-run` reads
`coverage_judge` CALIBRATED, and `coverage_judge.unproven_signatures('.')` no longer lists `design/concepts/Graffiti`.

### The vandal set without its brown smudge (LATER; new art; the user decides)

**The player sees:** the six vandal marks (`RM_Graffiti_Vandal/vandal_0..5.png`) without a blurred brown smudge
mid-mark that reads as overpaint at play size (blind look 2026-12-02,
`design/concepts/Graffiti/acceptance/vandal_signage_blind_look_2026-12-02.md`).

**Size:** medium: six redraws and a look. **New art:** yes.

**Only the user decides:** if the user kept these pictures, replacing them is one of the user's six acts. His walk
words of 2026-12-06 on the ugly marks: "The ugly marks are still more lovely than the dirt and muck of the game, no
concerns from me there." **The choice, in plain words:** redraw the six vandal marks in 0.2.0, or keep them as they are.

**Recommendation:** LATER. His walk passed them, and a new art look adds a judge round to a version whose job is to
be a clean control.

### A second picture for 34 single-picture marks (LATER; new art)

**The player sees:** two pictures where today 34 mark defs (27 meme glyphs, `Paste_Gig`, 3 stencils, 3 sigil frames)
have one, so a big wall repeats less.

**Size:** large: 34 new pictures and their looks. **New art:** yes.

**Recommendation:** LATER. The Conductor took the variant count out of `inv_mark_art_set` on 2026-12-06, and
`marks_various` passed on the experience.

## Other open work, read against today's code

| item or entry | reading on 2026-12-14 | recommend |
|---|---|---|
| `ship_check.py` stale clauses (polish list) | still stale; decides no bar; used only at a ship gate | LATER: mend before the ship gate is next used |
| `RIMMANDRAKE_REFUSE_HIDDEN_FACE_PAINT_ORDER_OUTLIVED_ITS_WALL` (built, owes live row A9) | `P_A9` folded into `sc_wall_closeup`'s south-only control, which passed in visit 2 | CLOSE on that evidence; the 0.2.0 live pass reads it again |
| `RIMMANDRAKE_PROVE_GRAFFITI_MARKS_RELOAD_AFTER_IDEO_LOST` (proposed) | `H1_IDEO_RELOAD` PASS in visit 2 | CLOSE on that row |
| `RIMMANDRAKE_PAINT_GRAFFITI_ROOFED_TWIN_RANDOM_ENEMY_WONT_DO` (proposed) | `scene_weathered_raid_mark` now lives in `scenes/dn_after_the_raid.py`, stages its roofed twin of the raid's faction and raises no MISSING TOOL; PASS in visit 2 | CLOSE as built |
| `GRAFFITI_SUITE_DIAGNOSE_QUIET_KILLS` (proposed) | from the retired GREEN-FULL north-star suite; visit 2 ran every chain on its own fresh map with no such death recorded | DROP as stale; the range port's death and arrival reads would see a repeat |
| `GRAFFITI_PUNK_ART_REVIEW_1` | Owner walk pass recorded at `aede2b25ef`, `OWNER:1796633045560229417`; gallery and social-wall grid key in the closed item | CLOSED on the recorded owner verdict; no further look owed by this item |
| `RIMMANDRAKE_APPLY_LONG_PLAY_CUTS_GRAFFITI_AND_SLACK_LOCKED` (ready) | Graffiti's half was done at `3afa74a53a`; 0.2.0's bars are drafted fresh from the cut text | no 0.2.0 work; the GimmeSomeSlack half is that mod's |
| The four kernel fuzz cases only blind lane 1 caught (polish list) | built: `GraffitiFuzz.cs` holds `VisitCharge` cap, `Combine` numb, `FitBudget` and `PaintsEdgeOn` checks (`RIMMANDRAKE_EXTEND_GRAFFITI_FUZZ_SIX_RULES_LANE_ONE_CAUGHT`) | DROPPED: done |
| The crimson tag under signed marks (visit 2) | traced 2026-12-11: each painter's own signature tag, by design | DROPPED: by design |

The closes and drops above are the Conductor's acts; this page makes none of them.

## What the user decides in this version

- **The pass at his walk**, as for every version (one of his six acts). The walk adds one station for each changed bar:
  the any-mark orders, the weathered scrawl beside its tally, and the confrontation after an undraft.
- **Which blocks go in**: the eight IN blocks, a smaller set, or more (his words of 2026-12-14).
- **The vandal redraw**, only if he brings it into scope (above).

Nothing else on this page waits for him.
