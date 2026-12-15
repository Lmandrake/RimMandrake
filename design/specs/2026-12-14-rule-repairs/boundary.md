# BOUNDARY: three lints that enforce three rules the census found unenforced, Design Version 0.1.0

Line: `RIMMANDRAKE_CENSUS_EVERY_PROSE_RULE_AGAINST_THE_PROGRAM_THAT`, written 2026-12-14. Census and ranking:
`design/RimMandrake/rule_enforcement_census_2026-12-14.md` (rows sr1-10, sr4-20 with sr4-21, sr2-90 with desA-27).

Code: `src/RimMandrake/Utils/llm_transport_lint.py`, `src/RimMandrake/Utils/alarm_route_lint.py`,
`src/RimMandrake/Utils/offline_sim_lint.py` (all of each). Tests: `src/RimMandrake/Utils/selftest_rule_repairs.py`,
each `t_` function one promise by name. Where they run: rows of `src/RimMandrake/Utils/publish_tree_checks.json`,
each selected only when a file it reads changes.

Offline simulation: no. Each lint is a pure read of files (and, for `offline_sim_lint.py`, of one git diff) with no
state across calls; the tests run the real lints on throwaway trees.

## ACCEPTS (the only inputs this is built for)

- **a-tree-of-this-repo.** `--root DIR` (default: this clone) holding `src/`.
- **a-git-base.** For `offline_sim_lint.py`: `--base REV`, else `git merge-base HEAD origin/main`.

## PROMISES

- **an-llm-endpoint-or-http-client-in-mod-code-is-refused.** A code line of any `.cs` file under `src/` (comments
  skipped) that names an HTTP client, `System.Net`, a hosted or local LLM endpoint, an API-key field or a base URL makes
  `llm_transport_lint.py` exit 1 with `file:line`; a line that carries `llm-transport: ok <why>` passes.
- **an-alarm-route-outside-pager-is-refused.** A `.py`, `.sh`, `.ps1`, `.service` or `.timer` file under `src/` or
  `.claude/hooks/` (selftests excluded) that names the Todoist API host, other than the two legacy hooks, or a legacy
  hook without its off switch, or a file other than `pager.py` that names the Pushover API host, makes
  `alarm_route_lint.py` exit 1 with the file named.
- **a-changed-design-without-its-offline-answer-is-refused.** A `design/concepts/<Mod>/plan.md` added or changed since
  the base with no `## offline simulation` section that answers yes or no, or a changed
  `version/next_version/scope_proposal_*.md` with no such answer, makes `offline_sim_lint.py` exit 1, the file named.
  An unchanged design is not read. No readable base exits 3 (COULD NOT LOOK), never 0.

## DOES NOT SURVIVE (not promised)

- **an-llm-call-through-a-process-other-than-claude.** The lint reads names in code; a `Process.Start("curl", ...)` to
  an endpoint built from parts passes.
- **an-alarm-sent-by-a-file-type-not-read.** A Todoist or Pushover call from a file of another type (a `.cs`, a `.js`)
  passes.
- **a-door-rerun-in-a-clone-with-no-origin.** The door re-runs a red check in throwaway clones; where both have no
  `origin/main`, `offline_sim_lint.py` reads COULD NOT LOOK in both and the door may read the red as pre-existing.
  The door's first run, in the publishing clone, has `origin/main`.

## LIMITS

None. No cap, wait or retry.
