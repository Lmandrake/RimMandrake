# MachineLooks 0.1.0 pipeline readiness

Read 2026-12-05 between 6:05 PM and 6:40 PM PST at origin/main `a72543356a`, by the BENCH helper of item
`RIMMANDRAKE_PREPARE_MACHINELOOKS_BY_HAND_SO_THAT_IT_CAN` (no mod build, no deploy, no game). MachineLooks stands at
Intake. It has no locked Design Version, no mod folder, no test table and no live plan. So the route that this page
reads runs from the switch, through the Designer's stages 0 to 5 and the 0.1.0 lock, to the first build. The later
stages (blind challenge, live plan, in-game acceptance, his walk) get their rows when the design is locked; until then
they are not looked at, and so they are not clean. The past faults read against this route:
`design/specs/2026-12-05-graffiti-adversary/predictions.md` and `design/specs/2026-12-05-in-game-acceptance-grill/adversary.md`.

## Verdict

**NOT READY for a build, because no design is locked.** This is the state of the mod, not a pipeline defect. No row
below reads BLOCKS for the next stage, the Designer (stages 0 to 5, design text only). Read this page again when the
Designer's stage 5 locks the tree.

The off on MachineLooks (act ct_000259) carries the end condition `ready:MachineLooks`: the tick lifts it by itself
when this page has a line that starts with the word READY (`pipe_off_end.READY_RX`). So this page must not say READY
before the build rows below are looked at. Otherwise the tick switches the whole mod on, and after the Designer locks,
the builder launches with no reading of the build path.

The smallest acts that let MachineLooks advance now (the Conductor):

1. Admit the Designer and keep every build, test, deploy and in-game run off, as for DirectSun (act ct_000303):
   `./pipe off MachineLooks --design-ok --end ready:MachineLooks --why "Designer only until readiness.md reads READY"`.
   Without `--design-ok`, the mod's off refuses the Designer's run too (`control.py`, the comment above
   `DESIGNER_ROLES`).
2. Start its first Designer run by hand: `python3 src/RimMandrake/rimflow/role_launch.py run-now --role Designer
   --concept design/concepts/MachineLooks --by Conductor --why "..." --apply`. The tick never starts a never-opened
   concept (`maturation_autonomy._designer_lane`, decision `designer_first_run`). A dry run of this command on Archmagi
   at 6:13 PM PST printed the request and no refusal.

The smallest acts that make the page READY: the Designer locks 0.1.0; then one pass reads the rows marked "at the lock"
below and finds no BLOCKS.

## What one fix sends back

**For MachineLooks itself: UNMEASURED.** It has no checks. The real `rerun_relation.py --mod MachineLooks` exits 3:
`UNREADABLE: test_table.json: no file`. Measure it again at the lock, from the Designer's `scenes.json`.

**Measured for the code that it will share.** The proposal makes MachineLooks the third consumer of
`src/RimMandrake/_Shared/StylePicker/StylePickerCore.cs` (Gimme Some Slack and FlowWorks link it today). The real
relation, run on the last real fix of that picker (`c7021894fe`, 2026-11-26, `--old c7021894fe^ --new c7021894fe`),
sends back **4 of 228 in-game checks and 8 of 292 checks in all of Gimme Some Slack**. In FlowWorks, the same commit
also changed FlowWorks' own test table, so its figure (32 of 62 in-game: 8 touched and 24 with no readable relation) is
not a picker cost alone. Prediction: a picker fix that MachineLooks needs reruns checks in two other mods. The Designer
should keep the MachineLooks look logic out of the shared core where it can.

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Holds and switch | `./pipe why MachineLooks` (SteveDesktop, 6:05 PM; Archmagi, 6:13 PM PST): OFF by pipe, act ct_000259 of 2026-11-26, end condition `ready:MachineLooks` (`pipe_off_end.py show` on Archmagi). `mod_owner_hold.py show`: no owner hold. `mod_pipeline.advancing` (Archmagi's snapshot, rev 658) names MachineLooks; `max_live` is 4. The reason "waits for its readiness list and a free slot" still holds only in part: the list now exists, and the Designer does not take a build slot. | Looked. Smallest act: act 1 of the Verdict. |
| Two readers of the switch on SteveDesktop | `./pipe show` on SteveDesktop printed MachineLooks **ON** at 6:06 PM while `./pipe why` printed OFF. `show` read SteveDesktop's own local store (rev 39), not Archmagi's copy. | NOT ON PATH: the tick and every launch run on Archmagi and read the store there. Repaired in this pass all the same, because every helper on SteveDesktop reads `pipe show` (below). |
| What the tick does after the switch | Code read: an Intake or Designer-stage mod goes to `_designer_lane`; with `stage.json` at stage 0 and no `open` row, it reads `designer_first_run` and launches nothing. | Looked. No second writer. |
| Designer launcher and chain (stages 0 to 5) | Dry run of `run-now` on Archmagi: no refusal. UtilityCreatures' Designer ran stages 0 and 1 through the same launcher on 2026-12-05 (two runs voided by a `git fetch` timeout and relaunched by themselves, `UtilityCreatures/version/readiness.md`). DirectSun's Designer ran stages 1 to 5 under `--design-ok` (its `stage.json`, 2026-11-29). | Looked. The fetch timeout: RARE. |
| Designer's inputs | The first-touch item and `admission_proposal.md` said "the battery leads" and "the Modern north is owed". Both were false: the battery's four looks, the Modern north included, ship in Gimme Some Slack 0.2.0 (`8c13ce0390`, 2026-11-24), and his 2026-12-04 finding places the charge-indicator re-think here. | Repaired in this pass (below). Prediction if not repaired: stage 1 plans work that another mod has done. |
| Cross-mod home of the battery | GSS owns the ThingStyleDefs `Battery_<Look>`; GSS's VERSION.json lists "the battery art pass" (the gauge window against the vanilla charge bar) as later GSS work; he put the indicator re-think with this mod. Two mods would style one vanilla def through one picker. | Looked. A design question for stage 1 or 2, with a contract (`CLAUDE.md` §A need that crosses two mods has one contract and one home). Not a pipeline defect. |
| Exam (stage 4) and coverage judge (stage 5) | `refusal_contract.py calibrate --no-run` at 6:15 PM PST: `coverage_judge` CALIBRATED (12 planted cases). | Looked. Read again before stage 5: an edit of the brief resets it. |
| Early look and offline simulation | The Designer's role (`roles/designer.md`, "Mark a version heavy in visuals or UI" and "Each design answers: offline simulation") asks for both in `plan.md`. Machine Looks is pictures and a picker, so the early look applies. | Looked. Designer work; recommended in the packet. |
| Art judge | `refusal_contract.py`: `art_judge_brief` UNTESTED (16 planted cases came out as planted; the brief changed after its calibration). The fridge pictures (13, never judged) and any new appliance look need it. | RARE for the Designer (no art is judged in design text). At the lock: recalibrate before the first art judgment, or a refusal sends nothing back. |
| Mod folder, About, packageId | `mod_built.py check MachineLooks`: NOT BUILT, "the mod has no source folder". Proposal: `mandrake.rm.machinelooks`, namespace `RimMandrake.MachineLooks`, prefix `RM_`. | At the lock. Created by the first build. |
| Small list | `small_list.py check` has no MachineLooks row; `version/small_list.json` is absent. | At the lock. Owed before the first build. The list holds GSS (if the battery stays there), Ideology, all five expansions, the zoom mod and Character Editor. |
| Offline build (`preflight`) | `maturation.read_preflight_exit`: "preflight.json for 0.1.0: no file". `winbuild.py` builds GSS and FlowWorks with the same linked core today. | At the lock. |
| Live plan and live gate | `live_plan.py check MachineLooks` and `report_cards.py live-gate MachineLooks` refuse: no live plan, not built. | At the lock. As expected for a mod with no build. |
| Games | `game_lock.py query all` on Archmagi, 6:22 PM PST: ArchBig FREE, ArchSmall FREE. | Looked. No game is used before the live plan. |

## Open tickets read against this path

Every ledger event that names MachineLooks or Machine Looks, read 2026-12-05 (24 items). Open ones:

| ticket | state | reading |
| --- | --- | --- |
| `RIMMANDRAKE_DESIGN_MACHINE_LOOKS_FIRST_TOUCH_BATTERY_LEADS` | proposed, home `mod:MachineLooks` | On path: the Designer's first touch. Its title is corrected by a ledger note of this pass (the battery is in GSS; the readiness list is written). Kept: `bundle_0_1_0.md`. |
| `COLD_STORAGE_LADDER_ART_JUDGE_SHEET` (filed 2026-10-26) | proposed, home `mod:ColdStorage` | NOT ON PATH. Its defs still borrow vanilla textures (read today: `RSW_CoolingUnits.xml`, `ColdStorage_Units.xml`). Machine Looks takes only the decision whether a fridge picture fits a look; the judging and the texPaths are ColdStorage's and Cuisine's. The ColdStorage prepare-by-hand run is live on it now. |
| `COLD_STORAGE_ART_BUILD_SPRITE_BATCH` | ready, home `mod:ColdStorage` | NOT ON PATH (ColdStorage and Cuisine art). |
| `RIMMANDRAKE_CONDUCTOR_SWITCH_ON_WRECKEDMACHINES_FLOWWORKS_AND` | proposed, direct line, mine | On path: the Conductor's act that admits MachineLooks (Verdict act 1). |
| `OPS_MATURATION_MOD_PAUSED_FYEB_TQUY` | ready (an alarm) | NOT ON PATH: it rang for Graffiti. |

Closed and not reopened: `RIMMANDRAKE_REDO_MODERN_BATTERY_NORTH_VIEW_FAILED_JUDGE_THRICE` and
`RIMMANDRAKE_ADD_FRIDGE_ART_TO_ELECTRICAL_RESKIN_HOME` (superseded by the first-touch item; the first is also done in
fact, in GSS).

## Repairs in this pass

- `admission_proposal.md` (new top section), `kept_art.md`, `version/VERSION.json` caveats: the battery looks and the
  Modern north ship in GSS; the charge indicator is his refused finding, not UNMEASURED.
- `version/stage_record.json`: `since` read UNMEASURED although the journal heading of the Intake stage exists; set by
  hand from that heading.
- `journal.md`: "the mod as it stands" names this page and the acts.
- The ledger: a note on the first-touch item corrects its title.
- `src/RimMandrake/rimflow/control.py` `show`: on SteveDesktop it now prints the switches of Archmagi's copy (as
  `pipe why` does), and UNMEASURED when the copy is stale, never ON. Test `t_show_on_stevedesktop_reads_archmagis_copy`
  in `selftest_control.py`, red on the parent (5 of 5) and green on the fix; promise
  `show-on-stevedesktop-reads-archmagis-copy` on `design/specs/2026-11-18-pipeline-control-surface/boundary.md`.
