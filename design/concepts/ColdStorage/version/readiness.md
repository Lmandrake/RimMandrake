# ColdStorage 0.1.0 pipeline readiness

Read 2026-12-05 between 6:05 PM and 6:40 PM PST, at origin/main `462ff6f0f2`, on SteveDesktop, by the BENCH helper of
item `RIMMANDRAKE_PREPARE_COLDSTORAGE_BY_HAND_SO_THAT_IT_CAN`. No mod build, no deploy, no game. The route runs from
where ColdStorage stands (Intake, Designer stage 0 never opened, no locked design) through the Designer's stages 0 to 5,
the 0.1.0 lock, the first build, the offline tests, the live plan, the live pass and his walk. This page reads the
pipeline that carries the mod. The mod's open work is on `bundle_0_1_0.md`. The past faults read against it:
`design/specs/2026-12-05-in-game-acceptance-grill/adversary.md` and `design/specs/2026-12-05-graffiti-adversary/predictions.md`.

## Verdict

**READY for the Designer stages.** He answered the open point on 2026-12-10: "Cold Storage can be developed by itself at
least initially." That is choice (a) below. `./pipe on ColdStorage` is done (act `ct_000908`) and the first Designer run
is requested. The row "Two packages" no longer blocks: the Designer's stage 0 run of 2026-12-10 kept the ladder in
Cuisine and named it in `design/concepts/ColdStorage/code_home.json`. The block that stood until then:

- On 2026-11-20 (ledger `OWNER` note, 20:05Z) he said: "And the ColdStorage should likely be part of a larger
  RimMandrake mod, it's too small to be a mod alone. Something for later it seems." The ledger recorded it as "it is
  not to be run forward as a standalone mod. When the larger mod is defined, fold ColdStorage into it." The same evening
  the Conductor read his word as "the cold-storage function stays parked for the larger Cuisine mod, as you ruled"
  (`conversations/2026-11-20-2350-97f0c93f.md`, the RimFridge answer; `design/concepts/MachineLooks/admission_proposal.md`).
- No later word of his lifts it: `owner_rulings.py --grep ColdStorage` finds only this ruling. His card of 2026-12-05
  ("End all three", act `ct_000646`) ended the account-era list of advancing mods. That act put ColdStorage on
  `mod_pipeline.advancing`, but it rules nothing on the size or home of ColdStorage. His word of 2026-11-20 was never
  written as a hold (`mod_owner_hold.json` does not name ColdStorage), so no program can see it. That is why the
  pipeline offers ColdStorage as free to advance.
- So the obvious act (`./pipe on ColdStorage` and a Designer run on ColdStorage alone) has concrete evidence against
  it. By the Evidence-for-Ask rule, the call goes to him, with this evidence.

**The smallest act that clears it:** one card to him, from the Conductor: "Your word of 2026-11-20 parks ColdStorage
as too small to be a mod alone. The RimFridge replacement it carries is still unfinished. Where does it go now?"
- (a) ColdStorage advances as its own mod (a Designer run on `design/concepts/ColdStorage`). The Designer decides
  whether the Star Wars cooling ladder moves from Cuisine into it (row "Two packages" below).
- (b) It folds into Cuisine, the larger mod named in November. Cuisine's first-touch Designer (`CUISINE_DESIGN_FIRST_TOUCH`)
  takes ColdStorage's engine and ladder as one mod. This page and `bundle_0_1_0.md` move to that concept.
- (c) It stays parked. The art work still runs on its own schedule.

Recommendation: (b) [guess ~60%]. His word names a larger mod. The powered fridges that a player builds already ship in
Cuisine. The build stage also cannot read a mod that spans two packages today (row "Two packages"). With (b), the
engine, `mandrake.rm.coldstorage`, becomes a dependency of Cuisine, so the naming tiers do not have to merge. With (a),
the Designer must first move the ladder or settle the split.

Under every answer, the next step is a design. **No row reads BLOCKS for the Designer's stages** (design text). On (a),
the Conductor's two acts are: `./pipe on ColdStorage --why "<his answer>; readiness READY for the Designer stages"`, then
the first Designer run by hand. On (b), the same two acts apply to Cuisine, after its own readiness list.

## What one fix sends back

Measured on 2026-12-05 with the real `rerun_relation.Relation` at `462ff6f0f2`:
`design/specs/2026-12-05-coldstorage-readiness/replay/replay_coldstorage.py`, with its output in `replay_out.json` beside it. ColdStorage has no test
table yet. So the replay builds the table that its existing checks make: the offline `selftest_coldstorage.py` and the
six clauses A1 to A6 of `coldstorage_live_proof.py`. Each check declares the files that it reads or exercises, and never a
whole folder. The replay then asks the relation about each of the 24 real commits that changed ColdStorage's shipped
code (Source, Defs, Patches, and Cuisine's `RSW_CoolingUnits.xml`).

**One typical fix sends back 7 of 7 checks: all 6 live clauses, plus the offline selftest (median of 24).** 16 of the
24 commits send back all 6 live clauses. 4 leaf commits send back none: carbon-press internals and the stasis-loot
patch. The hubs are `Source/HarmonyPatches.cs` and `Source/Kernel/ColdStorageKernel.cs`. Each live clause declares
them whole, and a change anywhere in them touches every clause.

The lever is at the live plan. Declare each scene's C# by parts (`F.cs::Type,member`), as Graffiti's `read_keys_plan.md`
does. Land every hub fix before the counted live pass, and batch the fixes that come after a pass. The number above
is the worst case of today's checks. The locked bars will bring new checks.

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| His word on the mod's size | Above. `rimflow show COLDSTORAGE_DESIGN_FIRST_TOUCH`, note of 2026-11-20 20:08Z: "PARKED on his word ... Do not launch the Designer or move the mod out of intake as a standalone mod." | **BLOCKS**: his card, above. |
| Holds and switch | `./pipe why ColdStorage` at 6:05 PM PST: OFF by pipe (act `ct_000258`). It "waits for its readiness list" and ends when this page reads READY. That reason still holds: this page reads NOT READY. `mod_owner_hold.py show`: ColdStorage is not held. `mod_pipeline.advancing` includes ColdStorage (act `ct_000646`, his card of 2026-12-05). `ticket_lane.game_work_pause.on`: false. | Looked. Smallest act after his card: `./pipe on ColdStorage --why "..."` (the Conductor). |
| Reading the switch on SteveDesktop | `./pipe show` and `./pipe settings` on SteveDesktop read the local store `~/.local/state/rimmandrake/control/control.db` at rev 39. They print "ColdStorage ON" and the advancing list of 2026-12-02. Archmagi's store is at rev 658, and its pushed copy `infrastructure/state/control/snapshot.json` says OFF. `./pipe why` reads the pushed copy and is right. | Looked. NOT ON PATH: the tick and the launch gates run on Archmagi. Filed as a lesson. Read the switch with `./pipe why`, or on Archmagi. |
| Stage record and the advance from Intake | `maturation.py next ColdStorage`: exit tests `order`, `version`, `hold` and `intake_closed` pass. The tick sends the `intake` stage to the Designer lane (`maturation_autonomy._designer_lane`), and no `advance --to designer` is needed for the Designer to run: UtilityCreatures ran Designer stages 0 and 1 today with its record still at `intake`. | Looked. The tick does not advance `intake` to `designer` by itself. Write `maturation.py advance ColdStorage --to designer` when the first Designer run opens, so that the record and the concept agree. Without it, nothing is refused [guess ~70%: the lock's auto-exit to `preflight` from a record at `intake` is not read]. |
| First Designer run | `_designer_lane`: a concept at stage 0 that has never been opened reads `designer_first_run`. Only a run-now by hand starts it: `role_launch.py run-now --role Designer --concept design/concepts/ColdStorage --by Conductor --why "..." --apply`. The sweep never starts it. `stage.json`: stage 0, `ready`, item `COLDSTORAGE_DESIGN_FIRST_TOUCH`, budget unspent. | Looked. |
| Designer launcher and its chain | UtilityCreatures, 2026-12-05: stage 0 needed three launches. Two died in `./sync`'s `git fetch` (300 s timeout), were classed `void_system`, and the chain launched again by itself. Then stages 0 and 1 ran. Its `readiness.md` reads this as RARE. | Looked. RARE. |
| Stage 0 packet, "What is already built" | `designer_stage.built_evidence` for ColdStorage returns `src/RimMandrake/ColdStorage` and 9 `COLDSTORAGE_*` fix items. It does not return the 7 `COLD_STORAGE_*` build items, the live proof `COLD_STORAGE_PROOF_VERIFY_ROT_RATES_LIVE.txt`, or Cuisine's ladder. `mod_prefixes` strips the underscore, so no alias can name `COLD_STORAGE_`. The 7 build items still appear in the packet, under "done items naming the mod in their title" (read, not required). Grounding step 3 makes the Designer read the neighbours (Cuisine, TheSump). | Looked. RARE: the Designer is shown every build item, but stage 0 can end without an account of the ladder. Polish line: `design/specs/2026-11-28-refused-start-leaves-no-stage-entry/polish.md`. Before the first run on (a), name the ladder in `stage.json` `aliases` once the fix lands, or have the Conductor's run-now `--why` name `RSW_CoolingUnits.xml`. On (b), the Cuisine concept takes the ladder by its own folder. |
| Two packages | The powered fridges that a player builds are defs in `src/RimStarWars/Cuisine/Defs/RSW_CoolingUnits.xml` (`mandrake.rsw.cuisine`, every def `MayRequire="mandrake.rm.coldstorage"`); the tar vat is in TheSump. On 2026-12-05 `mod_built` read one folder per mod. Since `58fcbefbb1` (2026-12-05 6:52 PM PST, 12 minutes after this page) a mod names its homes in `design/concepts/<Mod>/code_home.json`. The Designer's stage 0 run of 2026-12-10 (decision `d_ladder_home` in `record.json`) keeps the ladder where it ships and names it there: `src/RimMandrake/ColdStorage` whole, plus `src/RimStarWars/Cuisine` with `only` the ladder file. `mod_built.code_homes` reads both. | Looked 2026-12-10. Cleared: no longer blocks the build. The small list must carry Cuisine. |
| Exam and coverage judge (stages 4 and 5) | `refusal_contract.py calibrate --no-run` at 6:16 PM PST: `coverage_judge` CALIBRATED (12 of 12 planted cases). | Looked. Read the row again before stage 5. Recalibrate if it reads UNTESTED. |
| Lock of 0.1.0 | `_designer_lane`: a locked tree with no recorded evidence against 0.1.0 autolocks. `admission_proposal.md` proposes a 0.1.0 split, which is a proposal and not evidence against the version. | Looked. |
| Offline tests today | `selftest_coldstorage.py` at 6:12 PM PST on SteveDesktop: 214 passed, 0 failed. `version/selftest_art_owed_check.py`: OK. Neither reads a retired path. | Looked. `selftest_coldstorage.py` is not in a test table yet: the table is made at the lock. |
| The live proof is a test in C# | `Source/RM_ColdStorageProof.cs` (443 lines, shipped in the mod's DLL) builds the rooms, spawns the meat and reads the verdicts of A1 to A6. `coldstorage_live_proof.py` calls it through `jawa/static_call`. That breaks the rule that tests, scenes and verdicts stay in Python, and that C# is only a generic instrument (`standing_rulings.md` §What Python cannot reach goes into the bridge's C#). The probe also makes every C# change of the DLL a candidate for every clause (measured above). | Looked. Not a block for the design. At stage 0, the Designer's script audit (grounding step 5) names it. The live plan restages A1 to A6 as Python scenes on the scene library (`scene.py`), and the probe leaves the shipped DLL. This is on `bundle_0_1_0.md`. |
| Art | `version/art_owed_check.py`: `carbon` met (9 of 9, judged 2026-12-02). `cooling`, `coldstorage`, `motes` and `reskin` are not met: stand-in textures for the five cooling units, the crock, the stasis lockers and the seals. | Looked. NOT ON PATH as a block: art runs on its own schedule (`COLD_STORAGE_LADDER_ART_JUDGE_SHEET`, `COLD_STORAGE_ART_BUILD_SPRITE_BATCH`). Machine Looks also maps the fridge pictures. |
| Neighbour: WreckedMachines | `Patches/ColdStorage_WreckedMachinesLadder.xml` patches the ladder of WreckedMachines, which advances. | Looked. A contract between two mods, for the Designer (`CLAUDE.md` §A need that crosses two mods). Not a block. |
| Small list | `design/concepts/ColdStorage/version/small_list.json` does not exist (`small_list.py check` names no ColdStorage row). | Owed before the first build: ColdStorage, Cuisine, TheSump, their dependencies, all five DLC, an advanced-zoom mod and Character Editor. Not owed for the design. |
| Game version and games | ColdStorage's About names 1.6. The Steve games are free (`./pipe why`, 6:05 PM PST). | Looked. No live work before the live plan. |

## Open tickets read against this path

Read on 2026-12-05 against the code of `462ff6f0f2`: every open ledger item whose id, title, prose or history names
cold storage, stasis, RimFridge, the drinks chiller, VCE canning, carbon freezing, the cooling units or tar seals (15
items), and every open item that names the Designer path (71 items). The kept items are on `bundle_0_1_0.md`, by the
version that each item serves.

- No item reads BLOCKS for the Designer's stages.
- `RIMMANDRAKE_GUARD_DESIGNER_STAGE_ADVANCE_LOST_TO_A_STALE_OPEN` (a void harvest wrote a stage back): RARE. It needs
  a stale `stage.json` beside an open run, and a first run has none.
- `ANCIENT_WAR_LAB_1`, `WARLAB_BREAKOUT_BUILD_SEALS_HOLD_THE_LINE` and `ICEKEPT_DEAD_BUILD_CUT_OUT_COLD` name stasis,
  seals or cold in other mods: NOT ON PATH.
- Corrected in this pass: `COLD_STORAGE_PROOF_VERIFY_ROT_RATES_LIVE` had the home `mod:TheSump` (the word rule read
  "Sump" in its title). It is ColdStorage's proof, and its home is now `mod:ColdStorage`.
- Dropped: none. Each kept item's work is still true against today's code. The built items wait for live reads that the
  live plan will decide.
</content>
</invoke>
