# Dead Ticket Drop Boundary

Code: `src/RimMandrake/rimflow/dead_ticket_drop.py` and `src/RimMandrake/rimflow/selftest_dead_ticket_drop.py`.

Offline simulation **yes**. Synthetic ledger event lists, in-memory `main` path sets, in-memory file contents, synthetic
`mod_owner_hold.json` fixtures, and fake command evaluators exercise every proof rule, held-mod guard, formatting mode,
unreadable-input path, and planted-fault mutation without touching live ledger files, host settings, models, or games.

## ACCEPTS

- **Pure API (`analyze`, `find_dead_tickets`, `format_plan`, `format_apply`):**
  - `events`: iterable of raw rimflow ledger event dicts (replayed via `model.replay`).
  - `tree_paths`: iterable of repo-relative file paths present on `main` (e.g. from `git ls-tree -r --name-only`).
  - `held_mods`: iterable of held mod names (from `mod_owner_hold.json`).
  - Optional `mod_folders` (set of known mod folder names; derived from `tree_paths` and `held_mods` when omitted),
    `prose_by_id` (mapping or callable `id -> (text, error)`), `tree_contents` (mapping or callable `path -> text | None`
    for `path-has:` / `path-lacks:` checks), and `run_cmd` (callable `effect -> (verdict, detail)` for `cmd:` checks).
- **CLI (`python3 src/RimMandrake/rimflow/dead_ticket_drop.py plan|apply [--repo DIR] [--ref REF] [--no-cmd]`):**
  - `plan`: prints `<ID>\t<proof>` for each provably dead open list ticket, sorted by ID.
  - `apply`: prints `rimflow drop <ID> --reason <quoted_proof>` for each provably dead open list ticket. Runs none.
  - Exits `0` when all inputs were read cleanly (printing an explicit `# checked N open list tickets; 0 provably dead`
    line when zero tickets are proven dead) and exits `2` with `UNMEASURED: <cause>` on stderr when any required input
    cannot be read.

## DOES NOT SURVIVE

- **Ambiguity or judgment calls:** A ticket whose prose mentions a glob, wildcard, placeholder (`*`, `?`, `<...>`, `..`),
  a `new:` ref, or a `test -f` deliverable check for its own path cannot be proved dead by missing paths and is left
  alone. A ticket that names no concrete repo path is never proved dead by missing paths.
- **Unreadable host or repo sources:** If the ledger, the `main` git tree, `mod_owner_hold.json`, or a ticket's prose or
  `home` record cannot be read, the tool refuses to guess: top-level unreadable inputs exit `2` (`UNMEASURED`), and a
  ticket whose individual prose or `home` is unreadable is skipped and recorded under `unreadable`.
- **Execution side effects:** `dead_ticket_drop.py` never runs `rimflow drop`, never edits a ticket, never writes under
  `infrastructure/state/ledger/`, and invokes no model.

## LIMITS

- Git subprocess reads (`git ls-tree`, `git show`) use `time_budget.CALL_S` as their hang guard, and `cmd:` outcome
  checks delegate to `list_effect.run` (which carries its own hang guard). No speed bar or artificial ticket cap exists.

## PROMISES

- **every-named-path-gone-proves-dead-live-path-kept.** An open list ticket that names at least one concrete repo path
  (in its title, target, prose, or `## refs` `file:` lines), has no `new:` declaration, no `test -f` deliverable check on
  its named paths, and no ambiguous glob/placeholder/range path token, is proved dead (`paths_gone`) iff every named
  repo path is absent from `main` (neither a file nor a directory prefix in the tree). Any live file or live directory
  keeps the ticket out of the dead list.
- **holding-outcome-check-proves-dead-failing-or-unmeasured-kept.** An open list ticket whose outcome check (`path-has:`,
  `path-lacks:`, or `cmd:` via the supplied evaluator) evaluates to `holds` is proved dead (`outcome_holds`). Failing,
  unmeasured, unreadable, or vacuous outcome checks leave the ticket alone.
- **blocked-on-dropped-item-proves-dead-released-kept.** An open list ticket actively blocked on an item (`blocked_on` or
  `blocked_also`, following `superseded_by` chains) whose resolved blocker is `dropped` without `release_dependents` is
  proved dead (`blocked_on_dropped`). A dropped blocker with `release_dependents=True`, an unblocked item, an open, done,
  or unfiled blocker, a supersession cycle, or a non-item block leaves the ticket alone.
- **held-mod-and-mod-work-tickets-are-never-named.** Any closed ticket, any ticket whose `home` or prose is unreadable,
  any mod-work ticket (`mod_work.of` returns a mod), and any ticket tied to a held mod in `mod_owner_hold.json` (by
  `mod:`/`fix:` home, by repo path under a held mod folder, or by held mod word in ticket id or title) is never named.
- **plan-and-apply-modes-print-and-change-nothing.** `plan` prints `<ID>\t<proof>` (or an explicit zero-count comment
  line); `apply` prints `rimflow drop <ID> --reason <quoted_proof>` and runs no command. Neither mode writes any ledger
  file, item file, or repo file.
- **unreadable-inputs-report-unmeasured-never-empty.** When the ledger, git tree, `mod_owner_hold.json`, or mod folders
  cannot be read, the CLI prints `UNMEASURED: <cause>` to stderr, writes nothing to stdout, and exits `2`.
- **planted-faults-turn-checks-red.** Planting faults in `dead_ticket_drop` (counting a live path as gone, naming a held
  mod ticket, or counting a `release_dependents` drop as dead) turns the corresponding checks red while the real code
  passes green.
