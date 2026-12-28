# Runner selection
- Claude is the default runner.
- The Designer role is off, on Codex too: `role_schedule.roles_enabled` holds it false, and its pipeline is retired (`CLAUDE.md` §The Maturation Pipeline is retired). For a Codex run through the MandrakeWorkflows runner, set `RIMMANDRAKE_ROOT` to this clone and `WORKFLOWS_ROOT` to MandrakeWorkflows. The setup is in MandrakeWorkflows, `tools/RUNNERS.md`.
- The model comes from `codex_model` or `CODEX_MODEL`, then from the CLI config.
- The effort comes from `codex_effort` or `CODEX_EFFORT`. The default is high.
- `codex_sandbox` / `CODEX_SANDBOX` defaults to workspace-write in code. On Archmagi, every agent gets `CODEX_SANDBOX=danger-full-access` from the environment. This setting widens only the sandbox. It lifts no other check.
- Send each Codex run through the one Codex door: Dispatch `door_agent.py`, loaded by `src/RimMandrake/Utils/agent_runner.py`. Use only the one Codex sign-in.
- The quota gate (`quota_gate` in `agent_runner.py`) requires the weekly `ops_watch.c_codex` meter to report MEASURED usage and a MEASURED reset. If the meter cannot be read, the launch is refused.
- The Codex leave line is a step of the account plan, its one home: `./acct can-use codex` answers, and `./acct line codex <percent> --until-reset --why "..."` changes it. At or under the line, the launch is refused (a role's launch waits). If the plan cannot be read, the launch goes on and says COULD NOT LOOK.
- Each Codex run writes `<out>.events.jsonl` and `<out>.spend.json`. The spend file names the runner. Record missing usage as UNMEASURED. Never count Codex spend against a Claude budget.
- Codex works directly in the clone.
- Never relax the sandbox automatically. Never fall back to Claude.
- Do not rely on a Judge being confined. Its confinement has no live certification here.

## Native WSL Codex as the live-game driver

- Native WSL Codex (`codex exec --sandbox danger-full-access`) may drive the live game through Windows `python.exe` for this chain: launch → attach → disposable-site setup → real jobs/ticks → occupied save/load → assertions → restoration → shutdown/release.
- Do not rely on native WSL Codex for general colony play, a full mod list, Windows sandbox confinement, mouse interaction or flight.

### What runs automatically, and what the operator must supply

- Codex does not run the PreToolUse, Stop or SubagentStop hooks in `.claude/settings.json`. Use the repository's tools and inspect their results explicitly.
- Give the live run the authority of the user or the Conductor, the own-clone boundary and the quota gate.
- Run the task's `ops_watch.c_codex` reading before every unit. Stop at the user's cutoff.
- A native CLI process does not get the quota gate of the MandrakeWorkflows runner only because it is named Codex.
- Supply the duties of `block_blind_scan`, `block_blanket_git_stage`, `block_shared_tree_merge`, `queue_lint`, `block_dll_source_mismatch` and `block_ledger_lint`. The duties are: use the right instrument, not a blind scan. Stage explicit paths. Keep one writer per clone. Write the ledger only through rimflow. Keep each published DLL with its matching `.srchash`. Keep append-only shards: only append to shards.
- Set this clone's noreply Git identity and `core.hooksPath=infrastructure/githooks`. The Git-native guards then run for Codex too.
- These Git-native guards fail open on some crashes. Inspect each failure.
- When you touch art, canon or item prose, carry out the duties of that work's Claude guards yourself.
- Deploy work belongs to the operator and the CLI: deploy planning, hold-file compliance, byte verification and the deploy steps below. A save of the source does none of it. Comply with hold files, and run the deploy steps below.
- Preserve raw receipts. Never relabel an old receipt.
- Never flip a status or touch evidence merely to satisfy an mtime gate.
- Require exact readbacks. Carry out the first-exception investigation.
- Claude's helper `wrapup_hook` does not run for a Codex helper. Keep the main driver responsible for cleanup even if a child exits.
- `rimflow/driver_lock.py` recognizes the nearest Codex **or** Claude ancestor.
- So short-lived tool-shell PIDs do not strand or invalidate a Codex lease.
- Normally let ancestor detection work. `RM_DRIVER_PID` is the explicit override.
- One process drives the bridge at a time. Take only your own seat's bridge lease, never an OWNER hold.
- A read-only judge does not attach while a live run holds the bridge.

### Operating sequence used here

- Run repository commands in this clone.
- Before you start, read `CLAUDE.md`, the charter, the Git and game state workflows, and the deploy, bridge and live-proof skills.
- Run the bridge tools in Windows Python. Run offline checks and orchestration in WSL Python.
- Check quota. Plan deployment with `deploy_custom_mods.py --mod <Mod>`. Wait for its final summary and read every change.
- Before you overwrite an unknown game edit, run `--pull <Mod>`. Preserve its files and hashes outside the source tree. Then reconcile the rescued content deliberately.
- Use `winbuild.py <Mod>` for C#: build C# with it. Publish completed changes through `./publish`.
- Run `python3 src/RimMandrake/rimflow/cli.py bridge who`. Then run `bridge take --idle-ok --for "Codex live: <purpose>"`.
- A fresh clone may not yet have the ignored BRIDGE companion state. Use of the CLI creates that state.
- Verify the lease and a stable driver identity before you touch the game.
- Before you replace assemblies, stop an old game with `northstar_driver.live_session.stop_game()`. Then stamp `./game --why "<reason>" down`.
- Apply only the reviewed deploy plan. Require its VERIFIED byte comparison.
- While the game is down, build the smallest dependency-complete all-DLC tier with `modset_builder.py`.
- A deployed mod is not necessarily active.
- Restoring the user's mod list is not owed. Leave the tier useful for the next task.
- Check the windowed and background preferences. Do not focus the game or make it fullscreen.
- Run `preflight_bridge.py --tier quicktest --modset <tier> --deep --seat BENCH --json <receipt>` and require GREEN.
- The preflight **tier** selects checks. The **modset** selects the intended list. Always give the modset: without it, a quick test can be judged against the full list.
- Missing inputs are UNMEASURED, never green.
- Resolve a dependency change by actual LoadFolders, version and assembly provenance. Then explicitly accept the investigated new baseline. Never bypass fingerprints.
- `./game --why "<reason>" loading` is a **ledger stamp**, not a launcher. Launch with `northstar_driver.live_session.launch_and_wait()`.
- `launch_and_wait()` uses Steam for ArchBig. It starts ArchBig directly when Steam does not take the launch, and it starts any other game directly. It waits within the configured Steam-to-process budget. It then waits within the process-to-bridge deadline against a fresh log cursor.
- A successful Steam command does not prove that its process exists.
- Never launch the bare game executable.
- Run the same preflight with `--live`. Require one fresh process, a listening bridge, the actual ordered running list and the companion/deployed identity.
- Read Player.log's first exception **and Config error lines**. The `L03` missing-type gate can be GREEN while its reason reports nonfatal config errors. Fix those causes too.
- Stamp `./game --why "<reason>" up` after you attach successfully.
- Run the acceptance script through this clone's UNC path, for example:

  ```sh
  python.exe "$(wslpath -w "$PWD/src/RimMandrake/FlowWorks/northstar/concept_scenes.py")" \
    --out "$(wslpath -w "$(python3 ~/dev/Lodestar/bin/lib/agent_storage.py)/scratch/concept_scenes_result.json")"
  ```

- Use an existing disposable registered save. Never use worldgen or a canonical save.
- A guarded scene-begin save must appear under a new name. It must leave every canonical world save unchanged.
- Keep a review save until its look is done.
- Reload the scene-begin save before you take the baseline. Reload it again in `finally`.
- Compare the restored rectangle and settings, not just load success.
- Preserve occupied fixtures on occupied reload.
- Use governed real ticks, exact deltas, declared fixture identities and explicitly restored isolation controls.
- Before you fix the mod, read the failed tool payloads and the **first** Player.log exception. Separate MOD, SITE and HARNESS causes.
- A successful order is not a running job. A successful batch does not prove its requested cardinality.
- Keep positive and disabled controls.
- At three non-passes, obtain an independent pilot diagnosis before you repeat.
- A live pass is one batch. A judge beside the game may fix the mod inside the pass, in the same game.
- For changed C# or XML, build, deploy and restart. Then rerun.
- Obtain a fresh independent judge: a run that did not make the work. The judge works from the frozen statement and the raw evidence, without the builder's conclusions.
- Record the result on the ledger item. `verify --criterion` counts only against the registered build SHA.
- Publish the tested artifact. Update `implemented` with the **unchanged** owed criteria. Then verify at that SHA.
- Never claim that a different SHA was tested in order to close the item.
- Publish the explicit ledger shard.
- Restore every setting and snapshot that the run changed, even on failure. If they are broken, stop the game and stamp DOWN.
- On completion, stop the game with `stop_game()`, stamp DOWN and release the bridge immediately.
- Before offline work, verify that both `rimflow bridge who` and its host driver lock are FREE.
- A fresh clone may lack the ignored JawaBench comparison artifact. Recover it only after you check the installed assembly's embedded source hash against this clone. Otherwise build it by the companion workflow.
- Keep a full log that holds tokens private.

### Stalls, fixes and lessons from this run

- When a live run stalls, read the lessons under `infrastructure/state/lessons/`.
- When you act on a Conductor instruction, record it with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. Put the Conductor's text in `--why`.
- The acts that stay with the user are listed in `CLAUDE.md` §Only the user's acts stay with the user; the Conductor may do the rest.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them
