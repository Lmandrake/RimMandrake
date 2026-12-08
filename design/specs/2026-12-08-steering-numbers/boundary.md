# BOUNDARY: steering numbers have one home, Design Version 0.1.0

The inventory is `inventory.md` in this folder. A number that the user or the Conductor changes more often than a software version lives in `control.db`. Other numbers stay with the software version. The declaration in `src/RimMandrake/rimflow/control_settings.py` names the danger and evidence for each store setting.

## ACCEPTS

- A typed setting written through the control-store settings door, with the reason for the write.
- A launch, decision, or role instruction that reads a setting named in the inventory.
- A role page or generated brief that points at the command which reads its current settings.

## DOES NOT SURVIVE

- A settings store that cannot be read. Readers report the store error; they do not invent a second default.
- An arbitrary numerical statement whose subject the publish check does not recognize. The check names the settings and instruction subjects that it checks.
- A historical reading used as a current instruction. An inventory, measured evidence, fixture or test input is a record, not an instruction.
- Guiding-document enforcement while its rollout switch is off. The protected-document duplicate list in `inventory.md` is the hand-over for that rollout.

## PROMISES

- **store_change_reaches_next_call.** A store change reaches the next call of the decision that consumes the setting, with no publish. Tests in `src/RimMandrake/rimflow/selftest_steering_judges.py`, `selftest_steering_context.py`, `selftest_steering_retries.py`, `selftest_steering_presence.py`, `selftest_steering_testq.py` and `selftest_steering_rest.py` set each moved setting and read the changed decision. The test for each client names the setting it changes. Resume eligibility, checkpoint resume eligibility and holder rotation remain distinct policies, with one setting for each policy.
- **brief_numbers_have_one_home.** The publish check reports a literal live number for a declared steering subject in a scoped role page or generated brief. The check accepts the command which reads the setting. Guiding-document checks have a separate switch that ships off. `src/RimMandrake/rimflow/selftest_steering_numbers.py::brief_numbers_have_one_home` shows the check red on a planted numeric instruction and green on a store pointer and on the tree. The same acceptance check is red on the former numeric instructions.
- **technical_numbers_stay_versioned.** Technical protocol, representation and hang-guard numbers stay in code or prose with their version. The publish check does not reject a number only because that number equals a store value. `src/RimMandrake/rimflow/selftest_steering_numbers.py::technical_numbers_stay_versioned` accepts a technical number and a historical measurement alongside a live store pointer.

## Evidence and scope

Offline simulation: yes. Temporary control stores and fake histories exercise the real decision functions without launching a game, spending a provider allowance or changing live steering. The temporary-store test is the cheapest test of the one-home and next-call promises. A real launch is not needed to decide whether a reader uses the store value.

The review stops when each promise has its named test, each moved value reaches its real client, and the scoped publish check passes. A significant finding is a broken promise or a concrete ordinary-use wrong decision. Other findings follow the repository polish rule and file no ticket.

Code: `src/RimMandrake/rimflow/maturation_autonomy.py`, `src/RimMandrake/rimflow/work_router.py`, `src/RimMandrake/rimflow/machine_line.py`, `src/RimMandrake/rimflow/control_settings.py`, `src/RimMandrake/rimflow/control_snapshot.py`, `src/RimMandrake/rimflow/steering_numbers.py`, `src/RimMandrake/rimflow/judge_beside.py`, `src/RimMandrake/rimflow/coverage_judge.py`, `src/RimMandrake/rimflow/refusal_contract.py`, `src/RimMandrake/rimflow/pipeline_control.py`, `src/RimMandrake/rimflow/left_open_continue.py`, `src/RimMandrake/rimflow/modledger.py`, `src/RimMandrake/rimflow/codex_lane.py`, `src/RimMandrake/rimflow/maturation_dispatch.py`, `src/RimMandrake/rimflow/maturation.py`, `src/RimMandrake/rimflow/testing_policy.py`, `src/RimMandrake/rimflow/dispatcher.py`, `src/RimMandrake/rimflow/list_dispatch.py`, `src/RimMandrake/rimflow/owner_interaction.py`, `src/RimMandrake/rimflow/model.py`, `src/RimMandrake/rimflow/cli.py`, `src/RimMandrake/rimflow/designer_stage.py`, `src/RimMandrake/rimflow/report_cards.py`, `src/RimMandrake/rimflow/detached_helper.py`, `src/RimMandrake/rimflow/whole_jobs.py`, `src/RimMandrake/rimflow/role_launch.py`, `src/RimMandrake/Utils/slot_allocator.py`, `src/RimMandrake/Utils/testq/testq.py`, `src/RimMandrake/Utils/testq/steward.py`, `src/RimMandrake/Utils/testq/brake_release.py`, `src/RimMandrake/Utils/testq/steve_lane_sweep.py`.
