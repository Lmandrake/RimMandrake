# SteveDesktop hook trial

Item: `RIMMANDRAKE_MERGE_TOOL_HOOKS_INTO_ONE_GATE_TRIAL_ON_STEVEDESKTOP`.
Follow [the plan's rails](../2026-12-01-slender-pipeline/plan.md#the-rails).
Skills: `skills/using-rimflow/SKILL.md`, `skills/clone-landing-commits/SKILL.md`,
`skills/BY_WORK.md`, and `~/dev/MandrakeWorkflows/skills/mutate-your-checker/SKILL.md`.

Build one Python process for the project's Bash pre-checks. Keep the checkpoint at
PostToolUse, when its input exists. Exercise the hook entry points against real Bash
inputs and use isolated Git trees and files for refusals whose original state has
changed. Preserve the ordinary verdict and words of each check. Keep each check
until there is evidence that another check covers the same inputs and effects.

Turn the trial on in this SteveDesktop checkout with a checkout-local Git filter. Verify the
settings on disk, rollback, and the same setup after a Git tree update in a test
checkout. Measure both paths on 200 recorded Bash commands, without executing the
commands themselves. Preserve other tool matchers and user settings. The one
blind Gemini read covers the harness, gate, activation and results.

## Acceptance check

- The replay is red with the gate absent. It observes an allow, the actual output
  of each refusing Bash check, and the checkpoint signal at PostToolUse.
- Removing a check, changing a refusal's words, or losing a verdict turns the
  replay red. Plant a crashing check between two checks that have real verdicts.
  The gate names the crash and returns both verdicts with the original words.
- The install test is red before the local settings command exists. On SteveDesktop
  the checkout uses one Bash pre-hook and the existing post-hook. One command
  restores the original hook wiring. A checkout update retains the trial, and
  the original wiring can be restored after that update.
- Report wall seconds for the same 200 commands and their effective hook counts.
  Rerun the deciding tests on the landed bytes. Close the item only after the
  SteveDesktop trial and its blind read are evidenced.

## Rule text owed

For the Hooks trial, this SteveDesktop checkout runs its Bash pre-checks through
one gate process. PostToolUse keeps its checkpoint signal. The gate keeps running
the other checks after a check crashes and refuses the command with the name
of the failed check.
