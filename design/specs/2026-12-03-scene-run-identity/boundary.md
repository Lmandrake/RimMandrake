# Scene run identity

Code: `src/RimMandrake/Utils/scene.py` (acceptance identity), `src/RimMandrake/Utils/scene_mutants.py` (both-ways launch).

An acceptance run records the starting commit so a reader can find the inputs that ran. The comparison covers the
scene, its repository tools and the tested mod's build inputs. A both-ways comparison uses one set of relevant
inputs for both arms.

The judge can give a provisional outcome while the script runs. Acceptance confirms the inputs before a kept
verdict or ledger line can carry bar credit. A run with changed inputs remains provisional when judged from disk.

## PROMISES

- **unrelated-changes-keep-identity.** A ledger note, conversation or change to another mod can land while
  the scene runs. The scene keeps its identity and its starting commit.
- **input-changes-lose-identity.** An edit or commit that changes the scene's inputs during a run costs it
  its identity.
- **both-ways-keeps-one-identity-after-a-note.** Both arms and the comparison keep the same starting commit
  across a ledger commit.
- **both-ways-stops-when-the-build-changes.** A change to a build input during the first arm stops the comparison.
- **changed-inputs-never-credit-a-kept-run.** When the inputs change, neither the script's judgement nor a later
  judgement of the kept run can award bar credit.
- **unpublished-start-is-refused.** When the clone knows origin/main and the starting commit is not on it, accept
  refuses UNPUBLISHED before the script runs. A landing replays a local commit under a new hash, and a run that names
  the old hash counts for no bar. A clone with no origin/main ref is not checked.
- **unchanged-inputs-credit-a-kept-run-at-completion.** A provisionally judged run with unchanged inputs can
  earn bar credit after the input comparison.
- **large-input-sets-stay-under-the-command-line-limit.** The comparison runs git in pieces, so no single git
  command line passes Windows' 32,767-character limit, and a changed path anywhere in a large input set is still
  reported. FlowWorks visit 1 (2026-12-07): two fixture scenes named 477 inputs (about 35,200 characters), and under
  `python.exe`, which runs git through `wsl.exe`, every accept read COULD NOT LOOK (WinError 206).

The comparison checks the working tree and index against the starting commit. It covers the script, its local
imports and companion files, the scene library and its tools, and the named mod's source and game payload. It reads
linked C# inputs from the mod's committed DLL source stamps. Both-ways also checks the mutant list and locked bars.
Git must be able to read these paths. The comparison checks the inputs at launch and completion. A temporary edit
that is reverted between those checks can escape detection.

The selftest runs both commands in a temporary Git repository. Its script changes the repository while it runs.
The failure depends on the files and Git, so a game visit would add no evidence.
