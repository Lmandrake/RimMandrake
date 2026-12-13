# BOUNDARY: Maturation blind cycle provider (`mod_pipeline.blind_provider`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/control_settings.py` (declaration `mod_pipeline.blind_provider`, step
`mod-blind-provider`), `src/RimMandrake/rimflow/maturation_dispatch.py` (`blind_provider`, `read_blind_provider`,
`prepare_blind_whole_brief`, `send_mod_build` `sealed_steward` forwarding, `overlay_whole_jobs` tracking for
`blind_auto` whole jobs, `decide_blind`, `decide_void_resume`, `execute`, `pilot_launch`, `_launch_kind`, and
`reading`), `src/RimMandrake/rimflow/maturation.py` (`launch_mod` blind-provider gate for non-resuming blind runs),
`src/RimMandrake/rimflow/whole_jobs.py` and `src/RimMandrake/rimflow/codex_lane.py` (`sealed_steward` delivery into
`{job}/steward_decisions.sealed.md` outside `prompt.md`), `src/RimMandrake/rimflow/mod_live_count.py`
(`_mod_wants_claude_slot` exclusion for non-Claude blind cycles), `src/RimMandrake/rimflow/control.py`
(`./pipe why <Mod>` blind provider and stale-runner-code gap check), `src/RimMandrake/Utils/maturation_now.py`
(Maturation page blind provider display).

Tests: each promise below has a test of its name in `src/RimMandrake/rimflow/selftest_mod_blind_provider.py`.

Item: `RIMMANDRAKE_ROUTE_BLIND_CYCLE_TO_ANY_PROVIDER`. Measured 8:23 PM PST 2026-12-12: LeaningScrub read
`slots_full` for 303 min with blind cycle 1 owed, while both Claude slots drove games (DirectSun, Pyrelands) and
Gemini on Archmagi had room. Under `CLAUDE.md` §Any provider can do any pipeline job, the blind cycle (Stages 4 and 5)
takes its own provider setting like `steward_provider`, runs as a Gemini or Codex whole job outside the Claude slots
(`mod_pipeline.max_live`), and preserves blind review independence (`design/RimMandrake/delegation_policy.md` §4).

## ACCEPTS (the only inputs this feature is built for)

- **control-store-setting.** `mod_pipeline.blind_provider` in `control.db`, declared as a nullable enum of
  `("claude", "gemini", "codex")` (migration step `mod-blind-provider`, initial row `null` = unset, meaning `"claude"`).
  `blind_provider(cfg, mod)` also accepts a `{mod/default: provider}` map in `cfg`.
- **blind-cycle-runs.** Automatic and pilot-launched Stages 4 and 5 blind challenge cycles that start fresh (not
  resuming an existing Claude session of a voided Claude judge).
- **permitted-whole-job-hosts.** Archmagi and SteveDesktop (when SteveDesktop is not switched to pipeline-only). Work
  Desktop takes offline pipeline work only and is never a permitted host for mod blind cycles (`build_mod=mod`).

Anything else is outside.

## DOES NOT SURVIVE (not promised; where the tick notices, it says so and stops)

- **unreadable-control-store.** When `control.db` (or SteveDesktop's copy) cannot be read, `read_blind_provider()`
  returns `COULD NOT LOOK` and the tick holds every advancing mod rather than falling back to Claude.
- **unreadable-whole-job-state.** When `list_dispatch/state.json` exists and cannot be read while `blind_provider` is
  non-Claude (or a `blind_auto` entry tracks an active whole job), the tick reads `blind` and launches nothing.
- **provider-disappears-mid-run.** If all permitted hosts lose sign-in while a queued blind whole job waits, the next
  tick sees no permitted host with sign-in and posts a stop for the Conductor without falling back to Claude.
- **missing-sealed-marker.** A blind brief missing `maturation.SEAL_MARK` is refused before whole-job send and starts
  nothing; the sealed Steward's decisions are never sent inline in a blind judge prompt.
- **unknown-provider-value-in-cfg.** A direct caller supplying an unknown provider string in `cfg` gets `ValueError`.

## PROMISES (each one is owed a test of the same name)

- **blind-provider-gemini-launches-whole-job-at-full-claude-slots.** With `mod_pipeline.blind_provider` set to
  `"gemini"`, a mod with a blind cycle owed launches a Gemini whole job at 2 of 2 live Claude runs (`max_live=2`,
  `takes_slot` is False, zero Claude launches), including while Claude's account gate is held or draining. When unset
  (`null`) or `"claude"`, the same 2 of 2 live Claude fixture reads `slots_full` with zero whole-job sends.
- **blind-provider-codex-and-dry-run-forecast.** With `mod_pipeline.blind_provider` set to `"codex"`, a mod with a
  blind cycle owed launches a Codex whole job at full Claude slots with zero Claude launches; an `apply=False` forecast
  for `"gemini"` or `"codex"` plans `would_launch` with `whole_job=True`, `launch["model"]` equal to the configured
  provider, and `launch["kind"]` naming `blind_judge (<provider> whole job)`.
- **blind-review-independence-and-sealed-steward-section.** A Gemini or Codex blind whole job preserves blind review
  independence (`design/RimMandrake/delegation_policy.md` §4): the brief sent to `whole_jobs.send` holds zero lines of
  the sealed Steward's decisions (`maturation.SEAL_MARK`, preamble, and decisions are stripped by `seal_steward`);
  `whole_jobs.run` writes `sealed_steward` to `{job}/steward_decisions.sealed.md` outside `prompt.md`; a blind brief
  missing `SEAL_MARK` is refused before send with zero whole-job sends and zero Claude launches; a pilot mod opens a
  blind `JUDGE.<run>` shard with no holder lease and no holder packet; and a voided Claude judge with a resumable
  Claude session stays on Claude while a fresh blind cycle routes to `blind_provider`.
- **whole-job-blind-cycle-queued-live-end-and-handback-lifecycle.** While a blind whole job is queued for room, the
  tick waits (`whole_job_queued`, named `waits_on`) without spending the visit's cycle or falling back to Claude; when
  picked up it reads `live`, updates its unit on the `blind_auto` entry, and counts zero against Claude occupancy
  (`max_live`); a `never_started` hand-back retries the same item on `blind_provider` without spending a cycle; once
  the blind cycle lands its exit record it reads `exit_met`; and a blind whole job that ends cleanly with no cycle
  record reads `stopped` without falling back to Claude or starting a second automatic cycle.
- **no-signin-and-unreadable-store-never-fall-back-to-claude.** When no permitted host has sign-in for the configured
  blind provider (at launch or while queued), the tick files and starts nothing, posts a Conductor stop line, and
  starts zero Claude runs; an unreadable whole-job state reads `blind` and launches nothing; an unreadable `control.db`
  returns `COULD NOT LOOK` from `read_blind_provider()` and holds advancing mods rather than falling back to Claude.
- **mod-live-count-and-launch-mod-obey-blind-provider.** `mod_live_count._mod_wants_claude_slot` returns False for a
  `blind_challenge` row whose `blind_provider` is `"gemini"` or `"codex"` and True for `"claude"`; `maturation.launch_mod`
  refuses starting a fresh Claude blind judge when `mod_pipeline.blind_provider` is `"gemini"` or `"codex"` while still
  allowing a Claude `--resume` of a voided Claude judge session; and `pilot_launch` at `blind_challenge` sends a sealed
  `JUDGE.<run>` whole job on `blind_provider` with zero Claude launches.
- **per-mod-map-and-visibility-name-blind-provider.** `blind_provider(cfg, mod)` resolves a `{mod/default: provider}`
  map per mod with fallback to `"default"` then `"claude"` and rejects unknown values with `ValueError`;
  `./pipe why <Mod>` (including stale-runner-code gap warning when live dispatch code predates `BLIND_PROVIDER_SETTING`)
  and the Maturation page (`maturation_now.py`) display the configured blind provider.

## LIMITS

- **reuse-existing-blind-cycle-bounds.** Uses the existing `mod_pipeline.blind_auto_cycles_per_visit`,
  `mod_pipeline.blind_cycles_per_version`, and `mod_pipeline.launch_tries` limits; adds no new limit.

## OFFLINE SIMULATION: yes

- **What it covers.** Multi-tick transitions across full-slot Claude contention (`max_live=2` with 2 live Claude runs),
  Gemini and Codex whole-job blind cycle launch and dry-run forecast, blind brief sealing and `whole_jobs.run` sealed
  file isolation, pilot `JUDGE.<run>` shard opening, queued -> live -> ended/hand-back/stopped lifecycle, missing
  sign-in, unreadable store/state, `mod_live_count`, `maturation.launch_mod`, `pilot_launch`, `./pipe why`, and
  Maturation page rendering.
- **Its form.** The real `maturation_dispatch.tick`, `maturation_dispatch.pilot_launch`, `maturation.launch_mod`,
  `whole_jobs.job_prompt`, `mod_live_count._mod_wants_claude_slot`, `control.why`, `control_settings`, and
  `maturation_now` against a fake clock, temp `control.db`, temp concept tree, and injected `whole_send`, `whole_state`,
  `whole_room`, and `launch` fixtures in `src/RimMandrake/rimflow/selftest_mod_blind_provider.py`.
