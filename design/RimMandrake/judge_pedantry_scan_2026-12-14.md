# Judge pedantry scan, 2026-12-14

Decision on the twenty candidates: [2026-12-15 decision](judge_pedantry_decision_2026-12-15.md).
The counts below include that decision: fourteen NEITHERs, five candidates retained as CHECK, and one candidate already Polish.

## Bar words that may mislead a judge

Source: the direct line RIMMANDRAKE_RENAME_THE_PYRELANDS_BAR_TO_GRASS_CARPETS_AND, 2026-12-14. Trigger: the user's ruling of
2026-12-14 on Pyrelands' `grass_carpets_and_regreens` (the word "regreen" led a judge to read a colour; the bar is now
`grass_carpets_and_regrows`). Method: for each locked bar id of DirectSun, LeaningScrub, ExplosiveKnockback, FlowWorks,
GimmeSomeSlack and Ignition, the bar's `experience`/`red`/`what`/`text` in `tree.json` or `record.json` inventory was searched
for colour, shade and look words, then each hit was read in its sentence. This scan changed no bar. It did not read each
bar's check to the bottom, so each line is a candidate: the bar's own owner or the Conductor decides whether the check needs
the word. Not listed: a colour that IS the player's experience (weather names such as "gray pall", "black rain"; "green" meaning
a passing test in `LeaningScrub` `colony_walk`; "pale" meaning placeholder art in `quench`).

| mod | bar | the words | why they may mislead |
|---|---|---|---|
| FlowWorks | `water_based_liquids_dampen_ground` | "damp, darker ground" | the bar is that a liquid dampens or does not dampen ground (the inspect text says so); "darker" invites a judge to grade a shade |
| FlowWorks | `pour_spreads_inspect_tells` | "tar slow and dark beside water quick and clear" | the bar is spread over time with an inspect tell; "dark" and "clear" are art |
| FlowWorks | `canal_fire_burns_back` | "leave a spent dark channel" | the bar is the fire running back to the source; the channel's shade is art |
| FlowWorks | `swale_soaks_and_enriches` | "mulch over dark loam" | describes the floor's make; the check is soaking and enriching |
| FlowWorks | `pit_depth_reads_beside_pawn` | "one thin black line of even width" | the bar is that depth reads beside a pawn; a judge may fail a dark-grey line |
| FlowWorks | `tank_side_shows_fill_and_liquid` | "the liquid's colour on its side" | the bar is that fill and liquid show and change; which colour is art |
| FlowWorks | `hose_reads_as_hose` | "tinted with what it carries" | the bar is plump with flow, flat without; a tint is art |
| ExplosiveKnockback | `blast_show_fire_and_flash` | "a white flash", "bright fiery burst" | the bar is that a harmful blast shows a burst; white and bright are art |
| ExplosiveKnockback | `blast_show_crater_scar` | "a dark ragged rim" | the bar is a scar on the ground; the rim's shade is art |
| Ignition | `blast_show_smoke` | "dark at the root ... thinning to grey" | the bar is smoke that rolls up, thins and leans with the wind |
| Ignition | `blast_show_soot_on_things` | "turn charred black, strongest at the centre" | the bar is soot where the blast was; "black" invites a shade grade |
| Ignition | `blast_show_soot_on_pawns` | "visibly blackened with soot" | the bar is that a pawn near a blast carries soot |
| Ignition | `black` | "cooled black ground" | the bar is a retreat onto cooled, burned-out ground; "black" names the ground by its colour |
| Ignition | `red_sun` (name and text) | "warm toward red" | the bar is that sky and water light shift with smoke thickness; the name and "red" invite a judge to grade a hue |
| DirectSun | `mountain_band_drawn`, `inv_mountain_shade`, `inv_drawn_crown_shadow` | "a soft dark band", "a soft dark disc" | the bar is a shadow drawn where colonists feel shade; "dark" invites a shade grade |
| GimmeSomeSlack | `switch_light_reads_state` | "glows green when closed and red when open" | probably the state signal itself (keep if the check reads the colour); else the bar is that the light shows closed against open |
| GimmeSomeSlack | `four_styles` | "Modern multi-coloured extension cords" | the bar is four looks told apart |

LeaningScrub: no bar found that states a look its check does not need.

## Judge NO verdicts of the last 7 days, by ground

Source: the direct line RIMMANDRAKE_MAKE_JUDGES_FAIL_A_CHECK_ONLY_FOR_WHAT_ITS, 2026-12-14 (read only). The rule it
measures against: `design/RimMandrake/standing_rulings.md` §A judge says NO only for the bar's words or a fault a player
minds (program: `src/RimMandrake/rimflow/refusal_grounds.py`). Since this scan, the Pyrelands bar `grass_carpets_and_regreens`
became `grass_carpets_and_regrows` (scene `sc_grass_regrows`, commit ca7fad3549); the rows below keep the names that the
records used.

**Decision on the twenty candidates** (details and original look ids in the linked decision):
1. Thirteen whole NOs are withdrawn: twelve DirectSun timing-only refusals and one ExplosiveKnockback missing-room-input refusal. Pyrelands was already overruled by the user.
2. Three mixed NOs lose only their timing or obsolete-wording grounds: DirectSun's decoy and ExplosiveKnockback's two inventories retain their planted-fault CHECK grounds.
3. GimmeSomeSlack's confounded dead-floor plant and Ignition's missing after-fire proof are CHECK findings, already repaired and passed by later looks. LeaningScrub's lint entry was already Polish, with no bar.
4. Corrected totals: 230 NOs, including 54 CHECK and 14 NEITHER; the scan originally counted 231 NOs and called twenty NEITHER. All 133 walk-look NOs retain their standard. Whole-look costs below are not costs attributable only to pedantry.

Why this page exists: on 2026-12-14 the user overruled a blind judge on Pyrelands `sc_grass_regreens`. The grass grew back, but the judge said NO because it was grey. The user said: "Who cares that it grew back ash dusted or green? I never specified that, it can't be a fail, because it wasn't specified! ... It's ridiculously specific and isn't living up to the standards of 'would a player care?'"

The new standard: a judge may say NO only when (a) the bar's own stated experience is missing, or (b) the evidence shows a fault that a player would notice and mind in play. Standing rule 1(b) ("nobody would notice if a promise broke") stays. So a NO also stands when it shows that a check cannot see a broken bar.

Classes (each "(unsure)" call goes to the closer class):
- **BAR**: the bar's own words name what is missing.
- **PLAYER**: a fault that a player would see and mind.
- **CHECK**: a check that cannot see a broken bar. A planted fault breaks something the bar states, the check stays green, and the NO quotes the bar words that the check must prove. These NOs stand.
- **NEITHER** (pedantic):
  - a colour, shade, style or degree that no bar names;
  - a demand for more proof or more cases beyond a stated bar;
  - a check that is blind to something no bar states;
  - lint, wording or paperwork;
  - a timing assert on unchanged code.
- **Walk look**: every NO from a close-zoom walk look. The user ordered that standard, so these stand as PLAYER by rule. Section 4 lists the ones that look pedantic to us, for the user's eye.

### 1. Counts

#### Sources read

| Source | Records read | NOs found |
|---|---|---|
| `judge_looks/verdicts.jsonl`, DirectSun | 14 in-window non-spend records (26 lines) | 30 refusals |
| `judge_looks/verdicts.jsonl`, ExplosiveKnockback | 11 (21 lines) | 9 |
| `judge_looks/verdicts.jsonl`, FlowWorks | 14 (35 lines) | 13 |
| `judge_looks/verdicts.jsonl`, GimmeSomeSlack | 17 (63 lines) | 4 |
| `judge_looks/verdicts.jsonl`, Ignition | 50 (112 lines) | 34 |
| `judge_looks/verdicts.jsonl`, LeaningScrub | could not read: the file does not exist | n/a |
| `judge_looks/verdicts.jsonl`, Pyrelands | could not read: the file does not exist | n/a |
| Pyrelands ad-hoc judges (`in_game/visit_*/evidence/judges/*.txt`, `fcr_third/judges`) | 50 judge answers; 405 rows in `visit_1`..`visit_6/rows.jsonl` | 3 |
| Blind challenge faults in window (`blind_challenge/*/lane2/faults.json`) | LeaningScrub cycle_1 (7 faults, including lint Polish), ExplosiveKnockback cycle_1 (1 Polish, not a NO), FlowWorks cycle_2 (only records fixes) | 4 (LeaningScrub) |
| Walk looks (`walk_brief/walk_look_arrival_N.json`) | 7 files: Pyrelands 2, 3, 4; ExplosiveKnockback 2; FlowWorks 4; GimmeSomeSlack 2; Ignition 1 | 133 defects |

Not counted as NOs:
- Records with a verdict of COULD NOT LOOK, LATER STAGE or BAR FLAWED and no refusal.
- Pyrelands walk arrival 2: NOT READY because staging failed.
- GimmeSomeSlack `walk_second_look_030.json`: a brief with no verdicts.
- FlowWorks `walk_looks_20261212/`: the user's own walk plus a GPT review.
- Pyrelands visit_1 fcr rows whose fault was the capture rect or the site, not a judge NO.
- The out-of-window blind-challenge cycles: Pyrelands, FlowWorks cycle_1 and GimmeSomeSlack.
- DirectSun and Ignition: they have no blind_challenge folder.


#### NOs per mod and class

| Mod | Non-walk NOs | BAR | PLAYER | CHECK | NEITHER | Walk-look NOs (PLAYER by rule) | ...of which pedantic by our reading | All NOs |
|---|---|---|---|---|---|---|---|---|
| DirectSun | 30 | 3 | 0 | 15 | 12 | 0 | 0 | 30 |
| LeaningScrub | 4 | 2 | 0 | 2 | 0 | 0 | 0 | 4 |
| Pyrelands | 3 | 2 | 0 | 0 | 1 | 32 | 9 | 35 |
| ExplosiveKnockback | 9 | 0 | 0 | 8 | 1 | 6 | 2 | 15 |
| FlowWorks | 13 | 11 | 2 | 0 | 0 | 65 | 33 | 78 |
| GimmeSomeSlack | 4 | 2 | 0 | 2 | 0 | 23 | 9 | 27 |
| Ignition | 34 | 7 | 0 | 27 | 0 | 7 | 5 | 41 |
| **All** | **97** | **27** | **2** | **54** | **14** | **133** | **58** | **230** |

By source:
- **Verdict-file refusals (90):** BAR 23, PLAYER 2, CHECK 52, NEITHER 13.
- **Pyrelands ad-hoc judges (3):** BAR 2, NEITHER 1.
- **LeaningScrub blind-challenge NOs (4):** BAR 2, CHECK 2. The lint Polish entry is not a NO.
- **Walk looks (133):** all stand as PLAYER by rule. By our reading, 10 of them name a bar part, 65 show a real player fault and 58 are pedantic.

Most blind-round NOs are CHECK, not pedantry. These include planted faults that checks miss and evidence that cannot decide a stated experience. Examples: a second smoke producer passing the census for "each effect once", and a deleted settings slider passing the settings screen check. Fourteen NOs outside the walk looks fail the new standard, including the Pyrelands NO already overruled by the user.

The candidate table records whole-look costs. DirectSun rec18 and ExplosiveKnockback rec5 mix withdrawn grounds with grounded CHECK findings; GimmeSomeSlack rec35 and Ignition rec77 are CHECK. The scan does not isolate a cost for only the withdrawn grounds.

### 2. The twenty candidates, ranked by recorded whole-look cost

Cost is the look's own `spend_tokens`. A round that holds other classes too is marked "shared". The shas listed are in-window commits that name the check. "unknown" means no record gives the cost. VJ = `design/concepts/<Mod>/version/judge_looks/verdicts.jsonl`.

| # | Mod | Check | Date | The judge's words (cut short) | Decision and ground | Cost | Where |
|---|---|---|---|---|---|---|---|
| 1 | ExplosiveKnockback | inv_which_blasts #32, inv_weapon_ext_fields #33, gas_goes_clump_by_clump #35 (rec5) | 12-07 | "The bar reads 'Flame ... force 0' ... The shipped patch gives Flame '<force>0.5</force>'"; "The bar names 'immuneBodySizeOverride' ... RM_KineticArms_Damages.xml says 'creatureMassLimitOverride'"; "T_GAS_CLUMP_ORDER cannot run ... FileNotFoundError ... RM_VentGasKernel.cs" | PARTIAL for #32 and #33: stale wording withdrawn, Bomb and weapon planted-fault CHECK grounds retained. WITHDRAW #35: missing room inputs | 1,817,367 tokens, shared with 3 CHECK NOs | VJ ExplosiveKnockback |
| 2 | DirectSun | 13 bars at once (#15-#27, rec18): direct sun heat, wall lee, mountain shade, sand glare, and more | 2026-12-11 | "selftest_sun_heat.py exits rc=1 ... 'a 275x275 raster at Greentide density takes at most 15 ms: the raster took 17.14 ms'" | WITHDRAW twelve timing-only NOs; PARTIAL for inv_decoy_tarp: timing withdrawn, PF12 CHECK retained | 422,383 tokens; fix eb0ae156b9 | VJ DirectSun |
| 3 | GimmeSomeSlack | sc_shock_floor_live, SF1_unpowered_floor_harmless (#53, rec35) | 2026-12-10 | "SF1_unpowered_floor_harmless FAIL ... 'shocks': 2 ... 'shocks': 3 ... 'electrified water'" | RETAIN as CHECK: the red came from a different plant, so it did not prove the dead-floor detector; later isolated red and real-build green passed | 329,202 tokens; 6 commits (e.g. be46e21b96) | VJ GimmeSomeSlack |
| 4 | Ignition | fire_start_mark (#87, rec77) | 2026-12-12 | "at tick 2044 that cell shows only a flame, and no mark can be told apart" | RETAIN as CHECK: the scene omitted the promised after-fire look and its decider could not detect an invisible mark; later repaired and passed | 156,012 tokens | VJ Ignition |
| 5 | Pyrelands | sc_grass_regreens (regrow_v6) | 2026-12-14T11:07 | "VERDICT: NO / CONFIDENCE: high / WHY: Most of the patch remains grey and bare, especially across the broad center. Green vegetation is concentrated around the edges" | Colour that no bar names. The user overruled it. See the note below the table. | Fix 9a272ac658, a redeploy and a rerun (regrow_v6f; nobody read its verdict). The PASS at 16:46 is the user's ruling on the first run, not a rerun. Tokens unknown | `old-designs:design/concepts/Pyrelands/version/in_game/visit_6/rows.jsonl`; `.../visit_6/evidence/judges/regrow_v6.txt` |
| 6 | LeaningScrub | DEFS_LINT_MULTI_NAME_FIELDS_FALSE_ERRORS (Polish against the check) | 2026-12-12/13 | the fault id (lint false errors) | ALREADY POLISH: class Polish, bar null, bars empty; remove from NO counts | Fix c5c5e43071, shared with 2 BAR faults; tokens unknown (cycle_1 spent 2,828,695 + 495,600 tokens over 7 faults) | `old-designs:design/concepts/LeaningScrub/version/blind_challenge/cycle_1/lane2/faults.json` |

Note on row 5, regrow_v6:
- The bar says "largely green again within about a week", and the census read 0.781 regrown.
- The demand for "green, not grey ash over grass" came from an agent-written test_table `observes` line. That line is our own rule, not a bar.
- The chain: walk-look fix 42e58bda32 (RM_DeepAshPlantLook, for walk defects PY4#5 and PY3#7) drew the regrown grass ash-dusted, and that led to this NO.

### 3. CHECK NOs: a check that cannot decide a stated bar (54; these stand)

Each line gives the bar words that the NO quotes, from the refusal's `crit_why`.
- **DirectSun, 15.**
  - inv_decoy_tarp, #27: PF12 is an always-true false-shade guard that removes perceived shade while the old check still passes its own case. The timing ground is withdrawn; this CHECK ground stands.
  - T_PLANET_FIXED_SUN, #3-#13. The bar says "the glow replaces the borrowed tidal-lock light, the flare hides and the world view pins the sun". Planted faults in the sun math, the compile entries and the substellar point all passed.
  - Rounds rec6 (shared), 7, 8, 11, 13 and 14: 1,704,421 tokens plus the rec6 share. Commits: 76258dc84e, 8c4432ab2a, 368a22d1fc, b9e6e2598c, d60739b3b6, 1975cb1f3a.
  - inv_tree_crowns, #14. The bar "names the radius as 0.8 x drawn/2"; plant P10b set 0.5 and "ALL PASS". 1,213,609 tokens.
  - one_rule_every_map, #29: plant PF13, a condition that lengthens shadows, passed. Shared rec19.
  - inv_settings, #30. The bar "states plainly which rows ship on"; a planted `sandGlareEnabled = false` passed. 1,296,784 tokens.
- **ExplosiveKnockback, 8.**
  - #32 and #33: the stale wording grounds are withdrawn, but Bomb force 0.5, palm impactFactor 1 and grav-ram mass limit 100 passed the checks despite breaking their experiences.
  - #31: a Bomb force planted at 0.5 passed the lint.
  - #34 and #39: the settings sweep tests its own mirror; plant P7 passed.
  - #36: a planted `FleckMaker.Static` smoke passed.
  - #37: the deleted gas-shove record passed.
  - #38: the deleted heavy-threshold slider passed.
  - Rounds rec5 (shared), rec8 1,008,153, rec11 407,412.
- **GimmeSomeSlack, 2.**
  - #53: the dead-floor plant was not shown detected; an electrified-water co-plant supplied the red. The later isolated plant was red and the real build green.
  - #55 wall_lamp_takes_looks (unsure). The bar is "a clear ... visual claim about four looks in four facings", and the live scene staged only some looks and facings. There is no planted fault, but the gap is inside the stated bar. 124,237 tokens.
- **Ignition, 27.**
  - #87 fire_start_mark: the scene never captured after the fire and the decider could not see an invisible mark. The premature visual inference is discarded; the missing after-fire proof is CHECK, later repaired and passed.
  - each_effect_once (T_HANDOFF_CENSUS), 17 NOs. Planted second producers of one effect all read "HANDOFF_CENSUS: PASS". 15 rounds (rec32-rec63), 10,278,954 tokens, plus shares of rec24 and rec25; 17 commits.
  - #57: the bar says "the fire enters from the upwind edge and waits when that edge has no safe fuel", and the check never fuels a side-edge case. The same gap later showed as BAR NOs #67 and #68 against the mod.
  - #58 and #63, blast smoke "dark at the root" and "gone in a while": the limits move with the code under test.
  - #59: a planted change to soot wear-off passed.
  - #61: planted `hasStandardCommand=false`; the bar promises "the player can still aim the sprayer by hand".
  - #62: the step-away patch was removed and the check passed.
  - #65: plant FOAM_FARTHEST_FIRST passed.
  - #66 and #79, ash_storm: the burial rule is untested, and plant A1 passed.
  - Other rounds: rec22 1,560,967; rec24 3,385,862; rec25 1,493,209 tokens.
- **LeaningScrub, 2.**
  - ROUTE_DECIDER_MISSES_AUTO_HAZARD_PERMIT, bar route_observer. The plant "PF_ROUTE_ACCEPTS_AUTOMATIC_ON_HAZARD survived sc_route_observer"; only lane-1 R_CORRUPTIONS_REJECTED caught it. Fix fa723b45d1. Unsure: another row covered it.
  - PLANT_LEANINGSCRUB_GAME_SIDE_FAULTS_AT_STAGE_SIX, bar maker. "five game-side plants survived every offline suite" (e.g. PF_GS_WITNESS_SEES_THROUGH_WALLS). DEFERRED to stage 6.

### 4. Walk-look NOs: stand as PLAYER by rule; 58 pedantic by our reading

The user ordered the close-zoom walk-look standard, so all 133 walk-look NOs stand. The rows below are **walk look, pedantic by our reading (the rule keeps them; for the user's eye)**. The other 75 show a real fault (65) or name a bar part (10); section 5 lists them.

Cost per defect is unknown. A walk file records only the token total of its whole look (for example 8,217,881 for FlowWorks arrival_4 and 7,064,975 for GimmeSomeSlack arrival_2; none for ExplosiveKnockback arrival_2), not a cost per defect. WL = `design/concepts/<Mod>/version/walk_brief/walk_look_arrival_N.json`.

**Called out: GimmeSomeSlack GSS2#20 and #22 fail art that the same walk's brief calls deliberate.** In `walk_stage.json`, the LOOK lines of two other stations (fallen_wire_curves_onto_ground and live_wire_electrifies_water) say the Scrapper pole's "crossarm insulators are deliberately unmatched (green glass, white porcelain, rust-brown)". The judge failed the insulators for being mismatched at two stations whose own LOOK lines do not repeat that sentence. So the judge at those stations was not told.

The look's words are quoted as recorded. "c" means the defect was carried over from the earlier walk.

**Pyrelands** (WL arrival_3, 2026-12-14 03:17; WL arrival_4, 07:18)

| Id | Station | Words | Why pedantic by our reading |
|---|---|---|---|
| PY3#6 (c) | 06_one_spark | "about a dozen fires in a grid instead of one small spark" | Staging of the scene, not the mod |
| PY3#8 (c) | 02_creatures | "furnace-beast has no outline, unlike the ullai" | Style match between creatures; no bar names outlines |
| PY3#9 (c) | 02_creatures | "ashwallows have no outline, unlike the ullai" | The same |
| PY3#15 | 06_one_spark | "orange ring around only one fire mark" | Shade and style |
| PY3#19 | 03_scorch_fruit | "pods cast no shadow, look pasted on ash" | Style (unsure: a pasted-on look could count as PLAYER) |
| PY3#22 | 01_burn_front | "scorch-fruit plant missing from field" | Staging |
| PY3#23 | 07_grass_under_ash | "surrounding ground has no deep ash" | Staging |
| PY4#4 | 01_burn_front | "fire is a wide block, not a line on the west edge" | Staging of the start fire (unsure) |
| PY4#6 | 02_creatures | "ullai bodies warm tan, not pale cream" | Colour |

**ExplosiveKnockback** (WL arrival_2, 2026-12-14 00:50; the FAULT lines in `lines`)

| Id | Station | Words | Why pedantic by our reading |
|---|---|---|---|
| EK2-d | 2 Small and big blast | "The small crater (left) is painted in a different style from the big crater (right)" | Style match between variants |
| EK2-e | 5 Thrown onto a colonist | "drawn from behind, facing north, though it is being thrown east" | Facing during a short flight; a player is unlikely to mind (unsure) |

**FlowWorks** (WL arrival_4, 2026-12-14 10:28)

| Id | Station | Words (cut short) | Why pedantic by our reading |
|---|---|---|---|
| FW4#1 (c) | Very large pit | "ridge's foot ... has rounded lower corners, while every other block ... ends in a crisp 45-degree mitred bevel" | Style match between corners |
| FW4#7 (c) | Steel, Scrapper | "masts are clean pale white lattice that doesn't match the rusty Scrapper deck" | Colour and style match |
| FW4#9 (c) | N-S Futuristic | "X-braced frame sits at the pit end of the south landing slab but at the far north end of the north slab" | Mirror match |
| FW4#11 (c) | Three fountains | "power cable ends bare against the upper-right rim of the second pump's dome with no plug or fitting" | Fitting detail |
| FW4#14 | Dry 1 m hole | "west and east inner walls ... show as pale, lit strips while the north wall is dark" | Shade |
| FW4#15 | Dry 8 m hole | "two top corners are joined differently" | Corner style match |
| FW4#18 | The moat | "colonist is a bearded man labelled 'John', but the LOOK line says 'she stands'" | Wording of the brief |
| FW4#22 (c) | N-S Scrapper | "chain cables stop at the tops of the pale rim posts, and the landing's two grey corner tabs are not joined" | Fitting detail |
| FW4#23 (c) | N-S Scrapper | "rusty chains run past their post tops ... end at small grey anchor blocks" | Fitting detail |
| FW4#24 (c) | N-S Industrial | "rope railing runs past the landing onto the dirt to an outer post" | Fitting detail |
| FW4#27 (c) | N-S Futuristic | "side cables are thick braided bands ... over the pit but turn into thin single dotted lines over the landing slab" | Style match |
| FW4#28 (c) | Three fountains | "west pump's south port ends in a cap over bare ground ... connects to nothing" | A capped port; fitting detail |
| FW4#29 (c) | Works, three grades | "kludged pump has an extra open pipe mouth ... that neither the wrecked nor the repaired pump" has | Match between variants |
| FW4#30 (c) | Works, three grades | "wrecked pump has no pipe end on its east side" | Match between variants |
| FW4#34 (c) | Very large pit | "ridge's west-facing side face ... drawn the same lit mid-brown as its east-facing face" | Shade |
| FW4#36 | Very large pit | "black edge lines on opposite sides are offset by about a line-width" | Sub-cell degree |
| FW4#39 (c) | Very large pit | "east wall band is the same width north of the step ... as south of it" | Depth shading degree |
| FW4#40 | Very large pit | "wet pillar's south face ends at the waterline in soft rounded lower corners, unlike the crisp angled mitr[e]" | Corner style match |
| FW4#41 | Very large pit | "three beige pebbles ... sits right over the black edge line" | Placement of decoration |
| FW4#42 | Very large pit | "a faint pointed lighter tail" at the waterline | Sub-cell degree |
| FW4#43 | Very large pit | "north wall face ... is one even band from the higher 3.5 m ledge" | Depth shading degree |
| FW4#44 (c) | Dry 4 m hole | "two upper corners are built differently" | Corner style match |
| FW4#46 | The moat | "drawbridge's two hinge posts on the west bank do not match" | Match between variants |
| FW4#47 | The moat | "winch rope goes into the post's west side just below the cap, while the deck rope ... ties at the top" | Fitting detail |
| FW4#49 (c) | N-S Modern | "south landing has its X-braced crossbar at the pit end ... but the north landing" does not | Mirror match |
| FW4#51 (c) | Walk under and over a bridge | "towers are clean white, unrusted posts that do not match the rusty green deck" | Colour and style match |
| FW4#52 | Walk under and over a bridge | "north inner-wall strip runs straight over the east strip with no diagonal mitre, while the NW corne[r]" has one | Corner style match |
| FW4#53 (c) | Fill a hole yourself | "two top corners are drawn differently" | Corner style match |
| FW4#56 | Tank gauges | "gauge is a flat, straight-edged dark navy rectangle ... with none of the copper fittings" | Style (unsure: placeholder-like art would count as PLAYER) |
| FW4#59 (c) | Four fountain liquids | "colour-taped cord leaves the box's right side through a ferrule and loops back" | Fitting detail |
| FW4#61 | Works, three grades | "Only the kludged pumping station ... shows open flanged ports" | Match between variants |
| FW4#64 | Works turned four ways | "only fitting, the blue intake grate, sits at the south-east corner and sticks out past the frame" | Fitting detail |
| FW4#65 (c) | Works turned four ways | "east-facing desalination plant is not a mirror of the west-facing one" | Mirror match |

**GimmeSomeSlack** (WL arrival_2, 2026-12-14 11:20)

| Id | Station | Words | Why pedantic by our reading |
|---|---|---|---|
| GSS2#2 | wall_lamps_four_looks | "north-facing grey housing cord enters its west side with no fitting" | Fitting detail |
| GSS2#8 | ground_cords_modern | "frayed cut end is on yellow cord, not the blue cord" | Staging and colour |
| GSS2#10 | live_wire_electrifies_water | "pond shore pole feed cord enters trunk side, not beneath foot" | Holds to an earlier user ruling on the base-entry style, but outside this bar (unsure) |
| GSS2#11 | live_wire_electrifies_water | "sea shore pole feed cord enters trunk side, not beneath foot" | The same |
| GSS2#17 | ground_cords_modern | "straight blue cord drawn thinner than its curves" | Sub-cell degree |
| GSS2#18 | fallen_wire_curves_onto_ground | "left pole wires join insulators inconsistently" | Style match |
| GSS2#19 (c) | live_wire_electrifies_water | "shore pole feed cord base entry has no fitting, unlike span cords" | Fitting detail |
| GSS2#20 | rejoined_cut_wire_leaves_ground | "crossarm insulators in three mismatched colours" | **Fails deliberate art.** The walk's LOOK lines for two other stations say the Scrapper pole's "crossarm insulators are deliberately unmatched (green glass, white porcelain, rust-brown)". This station's own LOOK line does not say so. |
| GSS2#22 | wire_work_is_a_colonist_job | "mast crossarm insulators unmatched set" | **The same**: deliberate art (unsure: assumes this mast is the Scrapper pole); this station's LOOK line does not say so either |

**Ignition** (WL arrival_1, 2026-12-14 11:46)

| Id | Station | Words | Why pedantic by our reading |
|---|---|---|---|
| IG1#1 (c) | Whole fire | "fire-start mark is a flat red badge, not a scorched ember ring" | Style. The bar ("a mark on the map where the fire started and reads what lit it") names no ember ring |
| IG1#3 (c) | Plumes | "fire-start mark is a bright red badge, not a dark scorched ember ring" | The same |
| IG1#7 (c) | Fire-start marks | "fire-start mark drawn as flat red blotch/disc, not ember ring" | The same |
| IG1#5 | Whole fire | "extra colonist standing in fire path on grass bank" | Staging |
| IG1#6 | Blast | "faint see-through pebble spots on charred concrete" | Faint detail (unsure) |

### 5. BAR and PLAYER NOs per mod (walk-look ones included, as read by us)


- **DirectSun: BAR 3, PLAYER 0.**
  - #1 and #2 (inv_wall_lee, solid_things_cast_lee): `Math.Round` rounds halves to even, so the lee is lost at even columns. The bar: "a lee whose length is height x cot E".
  - #28: the mountain_long_shadow tuning (massif vs ridge).
- **LeaningScrub: BAR 2, PLAYER 0.**
  - ROUTE_OBSERVER_GAPPED_SAMPLING_SILENT_MIDDLE (fix c5c5e43071). The tree says "Only endpoints hide the dangerous middle."
  - WITNESS_NAME_ACROSS_ISOLATED_TRAIL_END (c5c5e43071; unsure, because the bound quoted from plan.md:89 is agent-written).
- **Pyrelands: BAR 4, PLAYER 21.**
  - BAR: fcr_c7 and fcr_f2. The "downwind front" was not seen. Both are unsure: c7 was caused by the capture apparatus (repaired in 969a5bbb06), and f2 may be judge noise among 4 YES answers.
  - BAR: PY3#7, light and deep ash drawn the same (sc_grass_seen_under_ash).
  - BAR: PY4#5, the same complaint carried over. It led to fix 42e58bda32.
  - PLAYER examples: PY3#2, fire drawn as flat placeholder sticker icons; PY3#3 and #4, dark stripe and halo framing the ash patch; PY3#5, a flame stacked on a flame disc; PY4#2 and #7, overruns.
- **ExplosiveKnockback: BAR 0, PLAYER 4.** All four are walk arrival_2 lines: white pin dots on the crater rim; a grey haze patch with a straight edge; white-hot specks on settled char; a dark streak in place of the flight shadow.
- **FlowWorks: BAR 18, PLAYER 27.**
  - BAR, verdicts: #40 and #47 (tank side fill and liquid), #42 (fountain liquid motion), #43 (tar look), #44 to #46 (stepped water seams), #49 (pipe does not follow the pit), #50 ("one thin black line of even width"), #51 and #52 (damp band absent).
  - BAR, walk: FW4 #3, 4, 5, 13, 35, 37 and 45 (damp band, depth look, edge-line break).
  - PLAYER: #41, a placeholder fountain graphic; #48, a NullReference flood on load; 25 walk defects, e.g. FW4#2, 6, 8, 10, 12.
- **GimmeSomeSlack: BAR 2, PLAYER 14.**
  - BAR: #54 ("fallen lay straight run and tight") and #56 (a sharp bend at touchdown). The bar asks: "Does the fallen wire curve naturally onto the ground?"
  - PLAYER: walk GSS2#1, 3-7, 9, 12-16, 21 (unsure) and 23.
- **Ignition: BAR 8, PLAYER 1.**
  - #67 and #68: side-edge ignition on incoming_fire_from_upwind.
  - #77: ash_storm upwind strip (unsure).
  - #86: a door 3 cells from the blast is mid grey. The bar says "turn charred black, strongest at the centre".
  - #88: no campfire plume.
  - #89: pawn soot not visible.
  - #90: the buried ash cache is invisible.
  - Walk IG1#4: ash fall not drawn.
  - PLAYER: IG1#2.


### 6. What this page does not do

The source verdicts, rows and faults remain historical evidence. The [decision on the twenty candidates](judge_pedantry_decision_2026-12-15.md)
withdraws thirteen whole NOs and the unsupported grounds of three mixed NOs; Pyrelands was already overruled by the user.
The five retained CHECK findings and the existing later PASSes keep their effect. The lint entry was already Polish.
