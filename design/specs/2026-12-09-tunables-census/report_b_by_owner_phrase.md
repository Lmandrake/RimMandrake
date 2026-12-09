# Tunables Outside the Control Store — Census B (By Owner Phrase)

- **Ticket:** `RIMMANDRAKE_CENSUS_TUNABLES_OUT_OF_STORE_BY_OWNER_PHRASE`
- **Date:** 2026-12-09 (Pacific)
- **Live control store snapshot:** `control.db` at revision `854` (`286` declared settings/aliases across `17` roots, read via `./pipe settings`)
- **Method:** Independent phrase-driven trace (**Job B**). This report did **not** read its twin (`report_a_by_file_and_code.md`). Instead, it starts from **48 concrete owner orders** across 8 operational domains and traces every single place in the repository that would have to change—or that currently overrides, duplicates, ignores, or conflicts with `control.db`.
- **Scope scanned:** Live `control.db` (`./pipe settings` and `./acct plan`), all non-test JSON config files in `src/RimMandrake/rimflow/`, `src/RimMandrake/Utils/`, `infrastructure/agents/`, `infrastructure/artpipe/`, `.claude/`, and `.codex/`; non-test Python modules in `src/RimMandrake/rimflow/`, `src/RimMandrake/Utils/`, and `.claude/hooks/`; systemd timers/services in `src/RimMandrake/Utils/systemd/` and `infrastructure/stevedesktop/`; `.claude/agents/*.md`; root and guiding prose (`CLAUDE.md`, `GUIDING_PRINCIPLES.md`, `PURPOSE.md`, `infrastructure/agents/CHARTER.md`, `infrastructure/agents/Agent_Policy.md`, `infrastructure/agents/CONDUCTOR.md`, `design/RimMandrake/standing_rulings.md`, `design/RimMandrake/delegation_policy.md`, `design/RimMandrake/biome_rulings.md`, `design/specs/2026-11-13-maturation-pipeline.md`); all 34 role files in `src/RimMandrake/rimflow/roles/`; and all 36 `skills/*/SKILL.md` files.
- **Burden of proof:** A tunable stays outside `control.db` **only** when a named real disadvantage and its concrete cost are identified. "Rarely changed" is never accepted. Any value that is duplicated or conflicting across two or more homes is flagged as an immediate consolidation target.
- **Report-only:** Zero files outside this report were changed; zero tickets were filed.

---

## Executive Summary

**Can we confirm that all operational pipeline tunables live in `control.db` with one deterministic Python home?** **No.** While `control.db` holds `286` settings at revision `854` and `control_settings.py census` passes for the files already on its migration list, tracing **48 owner orders** end-to-end exposes **five structural failure modes**:

1. **Direct live conflicts (13 confirmed conflicts):** Two or more active homes disagree right now on the same operational rule. Highlighted examples:
   - **Codex weekly leave line (3-way live conflict):** `control.db` (`account_plan.steps`) sets standing `25%` and active temporary step `codex.T29 = 0%`; `src/RimMandrake/rimflow/dispatcher_schedule.json:300` (`DesignerCodex.codex_stop_week_left_pct = 25`, read live by `role_launch.py:454`) ignores `codex.T29`; and `src/RimMandrake/Utils/agent_runner.py:84` (`quota_gate`) hardcodes `> 90%` used (`10%` left), also stated in `src/RimMandrake/rimflow/roles/runner_options.md:8`.
   - **Test Pilot escalation streak (`2` vs `3`):** `src/RimMandrake/rimflow/run_rules.json:8` (`pilot_after_live_fails = 2`, read live by `maturation_autonomy.py:1294`) triggers after **2** live failures, while `src/RimMandrake/rimflow/testpilot_route.py:44` (`STREAK = 3`), `CLAUDE.md:185,272`, `CHARTER.md:126`, `roles/builder.md:22,352`, and `.claude/agents/rm-testpilot.md:3` all say **3**.
   - **Conductor context/restart defaults (`seat_restart.py:91-112` vs `control.db`):** `seat_restart.py` `DEFAULTS` duplicates the `110_000` canary (`backstop_ctx_tokens`) and **contradicts** `control.db` on `grace_s` (`120` vs `20`), `quiet_s` (`30` vs `20`), `hold_ceiling_tokens` (`400_000` vs `600000`), `backstop_hard_tokens` (`0` vs `400000`), `backstop_quiet_tokens` (`0` vs `250000`), `backstop_busy` (`False` vs `true`), and `backstop_human_idle_s` (`0` vs `1200`), while `reset_mode.py:4` states `200k` instead of `400k` and `conductor_measure.py:30` hardcodes `HARD_LINE = 400000`.
   - **Deadman timer period (`10 min` vs `15 min`):** `src/RimMandrake/rimflow/testing_policy.json` (`params.ops.deadman_period_min.value = 10`) contradicts `src/RimMandrake/Utils/systemd/rm-deadman.timer` (`OnCalendar=*:03/15` = `15 min`), `roles/operations.md:36`, and `skills/using-rimflow/SKILL.md:183`.
   - **Provider preference order mismatch:** `control.db` (`ticket_lane.codex_lane.gemini_first = true`) puts Gemini before Codex on initial dispatch, whereas `src/RimMandrake/rimflow/effort.py:164` (`STEP_ORDER = ("codex", "gemini", "claude")`) climbs to Codex before Gemini.
   - **Effort-skill self-contradiction:** `skills/effort-high/SKILL.md:3` and `skills/effort-medium/SKILL.md:3` state the Conductor window starts at `low`, whereas `skills/effort-high/SKILL.md:12`, `skills/effort-medium/SKILL.md:13`, and `effort.py:47` (`WINDOWS = {"bench": "medium", "conductor": "medium"}`) set it to `medium`.
2. **Unwired "ghost" control-store settings (6 confirmed in `testing.*`):** Six keys already migrated to `control.db` (`testing.art_eval.regen_rounds_before_escalate`, `testing.mutation.workers`, `testing.mutation.max_full_runs_per_target_per_week`, `testing.code_review.full_review_quiet_hours`, `testing.gpt_review.max_rounds_before_conditional_pass`, `testing.selftest.slow_test_flag_s`) have **zero non-test runtime readers**. Changing `testing.art_eval.regen_rounds_before_escalate` or `testing.mutation.workers` via `./pipe set` has **no runtime effect** because `art_eval/policy.py:52` (`max_regen_rounds: 3`), `art_eval/auto_judge.py:70` (`ROUND_CAP = 3`), `run_mutation.py:878` (`--workers`, default `6`), and `infrastructure/stevedesktop/mutation/mutation-nightly.service` (`--workers 6`) hardcode their own values.
3. **Half-migrated operational JSONs:** Critical live switches and quotas still sit in JSON files next to migrated siblings:
   - `list_dispatch.json` still owns `claude_pause` (`on: true`), `codex_lane.{whole_first, gemini, climb}`, `sonnet_if_check_regex`, and `archmagi_only_homes`.
   - `dispatcher_schedule.json` still owns **every role's model, schedule, USD budget, and token cap** (`Conductor`, `Operations`, `Designer`, `DesignerCodex`: `model`, `model_by_mode`, `runner`, `sweeps_runner`, `codex_stop_week_left_pct`, `run_budget_usd`, `run_token_cap`, `quick_token_cap`, `economy_token_cap`, `incident_token_cap`, `daily_token_cap`, `chain_max_per_day`, `alarm_runs_per_day`, `run_max_s`, `runs_local`, `quick_checks_local`).
   - `maturation_dispatch.json` still owns `model`, `ingame_model`, `steward_model`, `game_instances`, `stage_hosts_not_for`.
   - `red_dispatch.json` still owns `opus_if.{min_tests, said_regex, test_path_regex}`.
   - `run_rules.json` (remnant of the retired Relentless tick) still owns live `pilot_after_live_fails`, `warm_clones`, `run_max_s`, `model`, and `live.*_max_s`.
   - `ops_watch_rules.json` duplicates at least **6** live store/code thresholds (`maturation.idle_owed_max_min=60`, `disk.root_free_gb=210/420`, `disk.tmp_free_gb=4`, `disk.tmp_used_pct=80`, `steve.invalid_streak=3`, `steve.*_stall_min=30`).
4. **Live hooks and Python code bypassing `control.db`:** `.claude/hooks/block_card_when_he_is_away.py:37` hardcodes `AWAY_S = 1200` (ignores `slot_allocator.presence.afk_min`); `maturation.py:4146,5474` hardcodes Claude-only `JUDGE_MODELS = ("opus", "fable")` and `LIVE_MODELS = ("opus",)` (blocks non-Claude judges/drivers); `fresh_read_beside.py:32` hardcodes `READER_MODEL = "gpt-6.2-sol"`; `coverage_judge.py:91-94` hardcodes `MODEL = "opus"`, `BUDGET_USD = 8`, `READER_BUDGET_USD = 2`.
5. **Unreconciled guiding docs, agent frontmatter, roles, and skills:** `CLAUDE.md`, `standing_rulings.md`, `delegation_policy.md`, `Agent_Policy.md`, `.claude/agents/rm-*.md`, `roles/*.md`, and `skills/*/SKILL.md` still hardcode `one blind round`, `20 minutes`, `three rounds`, `fresh Opus judge`, `3 non-pass runs`, `150k` auto-compact, `1%–3%` account lines, `15%` system-account warning, `45 min` ops staleness, and `14 days` Transient retention.

---

## Phrase-by-Phrase Census (48 Owner Orders)

Legend for **Disposition**:
- **CONSOLIDATE INTO STORE** — Value already has a store key (or partial store keys) AND duplicates/conflicts outside; delete external copies and wire all readers to `control.db`.
- **WIRE TO EXISTING STORE KEY** — Store key already exists in `control.db`, but live code ignores it.
- **MOVE TO STORE** — No store key exists yet; no real disadvantage blocks moving it into `control.db`.
- **EXTRACT TO JSON** — Named disadvantage makes `control.db` poor fit (e.g., structured routing grammar or regex tables), so consolidate out of scattered Python/prose into one JSON config.
- **KEEP OUT** — Named real disadvantage and concrete cost justify keeping the value outside `control.db`.

---

### Domain 1: Provider Routing, Model Ladder & Effort (Phrases 1–9)

#### Phrase 1: *"I want you to predominantly use Gemini now"* (Owner's own example)
- **Already in `control.db`:**
  - `ticket_lane.codex_lane.gemini_first = true`
  - `ticket_lane.claude_for_mod_builds_only = true`
  - `ticket_lane.gemini_max_live = 4`; `ticket_lane.gemini_desktop_max_live = 4`
  - `mod_pipeline.build_provider = null`; `mod_pipeline.steward_provider = null`
  - `router.binds = true`; `router.route_marks = true`; `router.reservations = [{"job": "graphics", "provider": "codex", ...}, {"job": "audio", "provider": "gemini", ...}]`
- **Outside `control.db` (every place that would also have to change):**
  - `src/RimMandrake/rimflow/list_dispatch.json:12` — `claude_pause.on = true` (live ticket-lane Claude pause switch sits in JSON, not `control.db`).
  - `src/RimMandrake/rimflow/list_dispatch.json:368` — `codex_lane = {"whole_first": true, "gemini": true, "climb": true}` (live Gemini enablement & whole-first switch in JSON, split from `ticket_lane.codex_lane.gemini_first` in `control.db`).
  - `src/RimMandrake/rimflow/effort.py:164` — `STEP_ORDER = ("codex", "gemini", "claude")` (**CONFLICT of intent**: climb prefers Codex before Gemini even while `gemini_first = true`).
  - `src/RimMandrake/rimflow/maturation_dispatch.py:241` — `DEFAULT_BUILD_PROVIDER = "claude"` (hardcoded fallback when `mod_pipeline.build_provider` is null/unset).
  - `src/RimMandrake/rimflow/maturation_dispatch.json:2-7` — `model = "opus"`, `ingame_model = "opus"`, `steward_model = "opus"`.
  - `src/RimMandrake/rimflow/maturation.py:4146,5474` — `JUDGE_MODELS = ("opus", "fable")`, `LIVE_MODELS = ("opus",)` (hardcoded Claude-only allowlists; cannot route Stage 4+5 or Stage 6 to Gemini).
  - `src/RimMandrake/rimflow/codex_lane.py:50,93-94` — `LANDER_MODEL = "sonnet"`, `GEMINI_JOB_GIB = 2.0`, `GEMINI_LOW_AVAILABLE_GIB = 16.3`.
  - `src/RimMandrake/rimflow/fresh_read_beside.py:32` — `READER_MODEL = "gpt-6.2-sol"` (hardcoded Codex model).
  - `src/RimMandrake/rimflow/tweak.py:514-515` — `READERS = ("codex", "gemini", "claude")`, `CLAUDE_READER_MODEL = "opus"`.
  - `src/RimMandrake/rimflow/dispatcher_schedule.json:161,206,276,299-312` — `Conductor`, `Operations`, `Designer`, `DesignerCodex` role models (`opus`, `sonnet`, `codex`); none allow Gemini.
  - `src/RimMandrake/rimflow/role_launch.py:202,299,302` — `MODELS_OK = ("opus", "sonnet")`, `TIERS = ("fable", "opus", "sonnet")`.
  - `infrastructure/agents/Agent_Policy.md:11-53,83-87,117-123` — entire model ladder is Claude-only (`fable`, `opus`, `sonnet`), with zero Gemini/Codex rungs.
  - `.claude/agents/rm-{bridge,builder,consult,fixer,judge,testpilot}.md:4` — all 6 hardcode Claude `model:`.
  - `CLAUDE.md:123` and `design/RimMandrake/standing_rulings.md:234` — require a `"fresh Opus judge"`.
- **Status:** **CONFLICT + MASSIVE FRAGMENTATION** (14+ outside homes across JSON, code, and guiding docs).
- **Disposition:** **CONSOLIDATE INTO STORE** (`ticket_lane.claude_pause.*`, `ticket_lane.codex_lane.{gemini,whole_first,climb}`, `router.provider_preference_order`, `mod_pipeline.default_build_provider`, per-role provider/model defaults, and replace fixed provider names in prose with store pointers).

#### Phrase 2: *"Pause Claude on the ticket lane until the accounts reset"*
- **Already in `control.db`:** `ticket_lane.code_review_pause.{on,reason,since,until}`, `ticket_lane.game_work_pause.{on,reason,since}`, `ticket_lane.narrowed` (contains an older Dec 1 `claude_pause.on` record!), `ticket_lane.claude_for_mod_builds_only = true`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/list_dispatch.json:11-15` — `claude_pause = {"on": true, "reason": "...", "until": "...", "since": "2026-12-08T12:06:57-08:00"}`. Read live by `list_dispatch.py:3018-3025`, `work_router.py:410-415`, and `codex_lane.py:489`.
- **Status:** **HALF-MIGRATED / DUPLICATE METADATA** (`code_review_pause` and `game_work_pause` moved to `control.db`, while `claude_pause` stayed in `list_dispatch.json` even though `ticket_lane.narrowed` in `control.db` tracks it historically).
- **Disposition:** **CONSOLIDATE INTO STORE** (`ticket_lane.claude_pause.{on,reason,since,until}`).

#### Phrase 3: *"Use Gemini instead of Codex for fresh code-fix reads and blind machinery reviews"*
- **Already in `control.db`:** `ticket_lane.codex_lane.gemini_first = true`, `router.binds = true`, `router.reservations`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/fresh_read_beside.py:32` — `READER_MODEL = "gpt-6.2-sol"` (hardcoded Codex model; no provider setting).
  - `src/RimMandrake/rimflow/codex_lane.py:50` — `LANDER_MODEL = "sonnet"` (hardcoded Claude lander/judge for Codex/Gemini review results).
  - `src/RimMandrake/rimflow/tweak.py:514-515` — `READERS = ("codex", "gemini", "claude")`, `CLAUDE_READER_MODEL = "opus"`.
  - `src/RimMandrake/rimflow/roles/outside_reviewer.md:13-23,65` — describes Work Desktop Gemini fresh-read path separately from `fresh_read_beside.py`.
  - `CLAUDE.md:430-433` and `design/RimMandrake/standing_rulings.md:152,820-821` — split fresh-read routing in prose.
- **Status:** **OUTSIDE ONLY**.
- **Disposition:** **MOVE TO STORE** (`review.fresh_reader_provider`, `review.fresh_reader_model`, `review.lander_model`).

#### Phrase 4: *"Turn off stuck-job escalation climb (or change climb order so Gemini comes before Codex)"*
- **Already in `control.db`:** `ticket_lane.codex_lane.gemini_first = true` (initial routing only).
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/list_dispatch.json:368` — `codex_lane.climb = true` (read by `list_dispatch.py:811-813` and `codex_lane.py:61-64,1594,1796`).
  - `src/RimMandrake/rimflow/effort.py:51,153-164` — `MODEL_UP = {"sonnet": "opus", "opus": "claude-fable-5-2"}`, `RUNGS` (rungs 1–3 provider/family/effort map), and `STEP_ORDER = ("codex", "gemini", "claude")`.
- **Status:** **CONFLICT** (`gemini_first = true` in store vs `STEP_ORDER = ("codex", "gemini", "claude")` in `effort.py`; live `climb` toggle outside store).
- **Disposition:** **MOVE TO STORE** for `ticket_lane.codex_lane.climb` and `router.climb_step_order`; **EXTRACT TO JSON** (or store JSON) for `effort.py:RUNGS` model table (keeps schema validation while decoupling model releases from Python edits).

#### Phrase 5: *"Switch mod builds, in-game drivers, and stewards from Opus to Sonnet (or Gemini)"*
- **Already in `control.db`:** `mod_pipeline.build_provider = null`, `mod_pipeline.steward_provider = null`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/maturation_dispatch.json:2-7` — `model = "opus"`, `ingame_model = "opus"`, `steward_model = "opus"`.
  - `src/RimMandrake/rimflow/maturation_dispatch.py:241` — `DEFAULT_BUILD_PROVIDER = "claude"`.
  - `src/RimMandrake/rimflow/maturation.py:4146,5474` — `JUDGE_MODELS = ("opus", "fable")`, `LIVE_MODELS = ("opus",)`.
  - `src/RimMandrake/rimflow/run_rules.json:9` — `"model": "opus"`.
  - `design/specs/2026-11-13-maturation-pipeline.md:519` — `"one capped steward run (Opus)"`.
  - `src/RimMandrake/rimflow/roles/builder.md:13,104` — table pins `Opus` / `Fable 5.2`; line 104 pins `Agent tool, model opus`.
- **Status:** **HALF-MIGRATED** (providers in `control.db`, models in `maturation_dispatch.json` + hardcoded allowlists in `maturation.py` + prose).
- **Disposition:** **CONSOLIDATE INTO STORE** (`mod_pipeline.build_model`, `mod_pipeline.ingame_model`, `mod_pipeline.steward_model`, `mod_pipeline.allowed_judge_models`, `mod_pipeline.allowed_live_models`).

#### Phrase 6: *"Run Operations alarm runs and nightly red fixes on Opus instead of Sonnet"*
- **Already in `control.db`:** `red_dispatch.opus_cap_usd = 120.0`, `red_dispatch.sonnet_cap_usd = 50.0` (caps only, not routing).
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/dispatcher_schedule.json:206-208` — `Operations.model = "opus"`, `Operations.model_by_mode = {"alarm": "sonnet", "revisit": "sonnet"}`.
  - `src/RimMandrake/rimflow/roles/operations.md:56,109-110` — `"An alarm run is on sonnet"`, `"On Sonnet, hand on what is fishy"`.
  - `src/RimMandrake/rimflow/red_dispatch.json:3-6` — `opus_if.min_tests = 2`, `opus_if.said_regex`, `opus_if.test_path_regex`.
  - `src/RimMandrake/rimflow/list_dispatch.json:363` — `sonnet_if_check_regex = "^cmd:.*(selftest_|_accept\\.py)"` (ALSO duplicated in `src/RimMandrake/rimflow/codex_lane.py:53` `DEFAULT_RX`).
- **Status:** **DUPLICATE + OUTSIDE ONLY** (`sonnet_if_check_regex` duplicated in `codex_lane.py:53`; `alarm: sonnet` duplicated in `dispatcher_schedule.json` and `roles/operations.md`).
- **Disposition:** **CONSOLIDATE INTO STORE** (`role_schedule.roles.operations.model_by_mode`, `red_dispatch.opus_if_min_tests`, `ticket_lane.sonnet_if_check_regex`; delete `codex_lane.py:DEFAULT_RX` fallback).

#### Phrase 7: *"Change the default Gemini model from Neon high to Carbon high, or allow xhigh"*
- **Already in `control.db`:** None.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/gemini_lane.py:17,25-34` — `DEFAULT_MODEL = "gemini-4-neon-high"`, `KNOWN_GEMINI_MODELS`, `KNOWN_CLAUDE_MODELS`.
  - `src/RimMandrake/rimflow/effort.py:156,159` — rung 1 `gemini-4-neon` (`high`..`xhigh`), rung 2 `gemini-4-carbon` (`high`..`high`).
  - `src/RimMandrake/Utils/artpipe/artpiped.py:215-216` — `DEFAULT_GEMINI_MODEL = "gemini-3-pro-image"`, `GEMINI_MODEL_COST_USD = {"gemini-3-pro-image": 0.134}`.
- **Status:** **DUPLICATE + OUTSIDE ONLY** (default Gemini model declared separately in `gemini_lane.py:17` and `effort.py:156`).
- **Disposition:** **MOVE TO STORE** (`router.gemini_default_model`, `artpipe.gemini_image_model`); **KEEP OUT** `KNOWN_*_MODELS` catalog (move to shared model catalog JSON with `MODEL_PRICES` — real disadvantage: model availability is tied to CLI/gateway release compatibility, not ad-hoc runtime toggling; cost of putting an unsupported string in `control.db` is immediate launch failure across all Gemini slots).

#### Phrase 8: *"Change Fable's default effort to medium, or change Conductor window effort back to low"*
- **Already in `control.db`:** None.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/effort.py:28-47` — `FLOOR = "high"`, `TOP = "xhigh"`, `HARD = "high"`, `EFFORT = {"default": "high", "sonnet": "high", "opus": "high", "fable": "low"}`, `FLOORS = {"default": FLOOR, "sonnet": FLOOR, "opus": FLOOR, "fable": "low"}`, `WINDOWS = {"messenger": "low", "bench": "medium", "conductor": "medium"}`.
  - `infrastructure/agents/Agent_Policy.md:56-63` — prose duplicates `low`/`high` effort rules.
  - `skills/effort-high/SKILL.md:3,12` — **INTERNAL CONFLICT**: line 3 says `(the Conductor window and Fable helpers, which start at low effort)` while line 12 says `low for a Fable 5.2 helper, medium for the Conductor`.
  - `skills/effort-medium/SKILL.md:3,13` — **SAME INTERNAL CONFLICT** (`low` at line 3 vs `medium` at line 13).
  - `skills/effort-low/SKILL.md:9` — repeats `Fable 5.2 works at low effort`.
  - `src/RimMandrake/Utils/claude_bounded.sh:153-165` — shells out to `effort.py` (would automatically follow `control.db` if `effort.py` read the store).
- **Status:** **CONFLICT** (internal conflict in `skills/effort-high/SKILL.md` and `skills/effort-medium/SKILL.md` caused directly by editing `effort.py:WINDOWS` without updating skill prose!).
- **Disposition:** **MOVE TO STORE** (`effort.tier_defaults`, `effort.tier_floors`, `effort.windows`, `effort.ladder_top`) and strip hardcoded default effort levels from `skills/effort-*/SKILL.md` and `Agent_Policy.md`.

#### Phrase 9: *"Change which jobs are reserved to Codex (graphics) or Gemini (audio), or which helper types run on Opus/Sonnet/Fable"*
- **Already in `control.db`:** `router.reservations = [{"job": "graphics", "provider": "codex", ...}, {"job": "audio", "provider": "gemini", ...}]`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/control_settings.py:304-317` — `DEFAULT_ROUTER_RESERVATIONS` (seed/fallback tuple).
  - `.claude/agents/rm-bridge.md:4` (`opus`), `rm-builder.md:4` (`opus`), `rm-consult.md:4` (`opus`), `rm-fixer.md:4` (`sonnet`), `rm-judge.md:4` (`opus`), `rm-testpilot.md:4` (`fable`).
  - `infrastructure/agents/Agent_Policy.md:12-22,34-40,48-52,69-87,115-123` — full prose tables pinning helper types and job classes to `sonnet`/`opus`/`fable`.
  - `src/RimMandrake/rimflow/roles/designer.md:247` (`default runner is Claude`) and `roles/designer_cleanse.md:5` (`runner is Codex or Fable`).
  - `src/RimMandrake/rimflow/dispatcher_schedule.json:268,299-301` — `Designer.sweeps_runner = "claude"`, `DesignerCodex.runner = "codex"`, `DesignerCodex.sweeps_runner = "codex"`.
- **Status:** **DUPLICATE** (helper models duplicated between `.claude/agents/rm-*.md` and `Agent_Policy.md`; designer runners outside store).
- **Disposition:** **MOVE TO STORE** for `role_schedule.roles.designer*.{runner,sweeps_runner}`; **KEEP OUT** `.claude/agents/rm-*.md` YAML frontmatter `model:` (real disadvantage: Claude Code reads agent YAML frontmatter statically from disk at session start and cannot query `control.db`; cost of trying to drive it from `control.db` is broken/unrecognized agent definitions or requiring a code-gen sync daemon—instead, add a drift selftest against `control.db` or remove duplicate prose tables from `Agent_Policy.md`).

---

### Domain 2: Judges, Reviews & Blind Rounds (Phrases 10–17)

#### Phrase 10: *"Make sure the judges only look at something twice"* (Owner's own example)
- **Already in `control.db`:**
  - `coverage.not_covered = 2`; `coverage.runs = 4`; `coverage.faults = 8`; `coverage.row_reasks = 2`
  - `judge.bar_refusals = 3`; `judge.dead_forks = 8`; `judge.fault_retakes = 1`; `judge.malformed_limit = 2`; `judge.room_repairs = 1`
  - `mod_pipeline.blind_auto_cycles_per_visit = 1`; `mod_pipeline.blind_cycles_per_version = 1`; `mod_pipeline.look_cal_tries = 2`
  - `ticket_lane.blind_repair_passes = 3`
  - `testing.art_eval.regen_rounds_before_escalate = 3`; `testing.gpt_review.max_rounds_before_conditional_pass = 3`
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/judge_beside.py` & `CLAUDE.md:348,389,424` & `standing_rulings.md:152-154,160` — **no max-looks cap exists for the mod line-item judge loop** ("repeat the judge loop via forks until a judge passes; stopping only on a circle, the card's spend line, or a real stop"); and **fresh-reader / code-review count** ("1 inspection + 1 check of repair, never a third read") is hardcoded in `CLAUDE.md:430-431`, `standing_rulings.md:152-154,820`, `roles/code_review.md:1,8,27`, `roles/builder.md:79`, `roles/outside_reviewer.md:40,65`.
  - `src/RimMandrake/rimflow/refusal_contract.py:204-205,327` — `CLAUSE_REPAIR_AT = 3`, `ITEM_ALARM_AT = 4`, `OBSERVED_SHARED = 2` (hardcoded Python escalation counts for repeated judge refusals!).
  - `src/RimMandrake/Utils/art_eval/policy.py:52` (`"max_regen_rounds": 3`) and `auto_judge.py:70` (`ROUND_CAP = 3`) — bypass `testing.art_eval.regen_rounds_before_escalate`!
  - `src/RimMandrake/Utils/maturation_now.py:690` — `CYCLE_ALARM = 3` (hardcoded judge/cycle alarm threshold on the dashboard!).
  - `src/RimMandrake/rimflow/roles/designer_dialogue.md:68` — `"at most two rounds of argument per run"`.
- **Status:** **CONFLICT + UNWIRED STORE KEY + OUTSIDE ONLY** (changing "judges only look twice" requires touching at least 11 store keys, 4 Python modules, and 6 prose files).
- **Disposition:** **CONSOLIDATE INTO STORE** (`judge.max_looks_per_item` optional cap, `refusal_contract.clause_repair_at`, `refusal_contract.item_alarm_at`, `maturation_now.cycle_alarm`, and wire `art_eval` to `testing.art_eval.regen_rounds_before_escalate`). **KEEP OUT** the blind-independence rule itself ("a fixer never validates its own fix") — that is a correctness invariant, not a count (cost of making independence toggleable is silent self-certification of bugs).

#### Phrase 11: *"Allow two blind-challenge rounds per mod version instead of one"*
- **Already in `control.db`:** `mod_pipeline.blind_cycles_per_version = 1` (wired in `maturation.py:1203,2703` and `maturation_autonomy.py:1996`), `mod_pipeline.blind_auto_cycles_per_visit = 1`.
- **Outside `control.db`:**
  - `CLAUDE.md:329-337` — heading & body still hardcode `"Each mod version gets one blind round, on new tests only"` and `"The full pipeline runs one blind round (Stages 4 and 5)"` (flagged in `2026-12-08-steering-numbers/inventory.md` as deferred protected-doc handover, still unreconciled!).
  - `design/RimMandrake/standing_rulings.md:939-946,981` — still hardcodes `"One blind round per mod version, new tests only"` in two sections!
  - `design/specs/2026-11-13-maturation-pipeline.md:718` — `"one blind challenge of the diff"`.
- **Status:** **DUPLICATE (WILL CONFLICT THE MOMENT STORE CHANGES)**.
- **Disposition:** **CONSOLIDATE INTO STORE** (reconcile `CLAUDE.md`, `standing_rulings.md`, and `2026-11-13-maturation-pipeline.md` to point at `./pipe settings mod_pipeline.blind_cycles_per_version`).

#### Phrase 12: *"Cap art regeneration at 2 rounds instead of 3, and escalate after 1 UNSURE"*
- **Already in `control.db`:** `testing.art_eval.regen_rounds_before_escalate = 3`.
- **Outside `control.db`:**
  - `src/RimMandrake/Utils/art_eval/policy.py:52-54` — `DEFAULT_SETTINGS = {"max_regen_rounds": 3, "min_refute_evidence_chars": 15, "shadow": {t: {"on": True, "off_after_consecutive_clean": 30}}}` (**IGNORES `control.db`!**).
  - `src/RimMandrake/Utils/art_eval/auto_judge.py:67-70` — `ROUND_CAP = 3` (**IGNORES `control.db`!**), `BACKOFF_S = 3600`, `RUN_TIMEOUT = 900`, `CHUNK = 2`.
  - `src/RimMandrake/Utils/artpipe/artpiped.py:175,186,1640` — `MAX_CODEX_ATTEMPTS = 2`, `MAX_NO_IMAGE_ATTEMPTS = 3`, `BAN_REROLLS = 2`.
  - `design/RimMandrake/delegation_policy.md:112`, `skills/rimworld-art-evaluation/SKILL.md:119`, `skills/rimworld-review-sheets/SKILL.md:36` — all three hardcode `"Two UNSUREs, or a subject still REDO after three rounds"`.
- **Status:** **UNWIRED STORE KEY + MULTI-HOME DUPLICATE** (`./pipe set testing.art_eval.regen_rounds_before_escalate 2` is a silent no-op today!).
- **Disposition:** **WIRE TO EXISTING STORE KEY** (`policy.py` & `auto_judge.py` -> `testing.art_eval.regen_rounds_before_escalate`), **MOVE TO STORE** (`art_eval.unsure_escalate_count`, `art_eval.shadow_clean_cutoff`, `art_eval.chunk_size`, `artpipe.max_codex_attempts`, `artpipe.max_no_image_attempts`, `artpipe.ban_rerolls`), and replace hardcoded `"three rounds"`/`"two UNSUREs"` in prose.

#### Phrase 13: *"Stop forcing Opus as the only judge for review sheets, art eval, set-down judging, and look calibration"*
- **Already in `control.db`:** None.
- **Outside `control.db`:**
  - `CLAUDE.md:123` and `design/RimMandrake/standing_rulings.md:234` — `"fresh Opus judge"`.
  - `src/RimMandrake/rimflow/coverage_judge.py:91` — `MODEL = "opus"`.
  - `src/RimMandrake/rimflow/set_down_judge.py:35-36` — `DEFAULT_MODEL = "opus"` (env `RM_SET_DOWN_JUDGE_MODEL`, `RM_SET_DOWN_JUDGE`).
  - `src/RimMandrake/rimflow/look_judge_calibration.py:63` — `MODEL = "opus"`.
  - `src/RimMandrake/rimflow/maturation.py:4146` — `JUDGE_MODELS = ("opus", "fable")`.
  - `src/RimMandrake/Utils/art_eval/runner.py:92` — `rung: str = "opus"` (env `ART_EVAL_OPUS_MODEL`), plus GPT second look via `gpt_consult.py`.
  - `skills/rimworld-art-evaluation/SKILL.md:10,34,41,191`, `skills/generating-rimworld-sprites/SKILL.md:317`, `skills/rimworld-review-sheets/SKILL.md:86`, `skills/rimworld-content-moderation/SKILL.md:19` — hardcode `Opus` (and `1 Opus helper at a time, 3 helpers total` in `rimworld-art-evaluation/SKILL.md:191`).
  - `.claude/agents/rm-judge.md:4` — `model: opus`.
- **Status:** **OUTSIDE ONLY + DUPLICATE ACROSS 10+ FILES**.
- **Disposition:** **MOVE TO STORE** (`judge.default_model`, `coverage.model`, `set_down_judge.model`, `set_down_judge.enabled`, `art_eval.first_pass_model`, `art_eval.second_pass_model`).

#### Phrase 14: *"Change the coverage judge's refusal cap, run cap, spend stop, or malformed-verdict alarm"*
- **Already in `control.db`:** `coverage.not_covered = 2`, `coverage.runs = 4`, `coverage.faults = 8`, `coverage.row_reasks = 2`, `coverage.spend_tokens = 2739624`, `judge.malformed_limit = 2`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/coverage_judge.py:90-95,102` — `MODEL = "opus"`, `BUDGET_USD = 8`, `READER_BUDGET_USD = 2`, `TIMEOUT_S = 1500`, `READER_TIMEOUT_S = 600`, `REASK_MIN_S = 120`, `JUDGE_P90_TOKENS = 684906`.
  - `src/RimMandrake/rimflow/designer_stage.py:2509` — `LOOP_CEILING_FACTOR = 2` (multiplier on coverage loop ceiling!).
- **Status:** **HALF-MIGRATED** (counts & token spend stop moved to store; USD budgets, model, timeouts, and `LOOP_CEILING_FACTOR` stayed in Python).
- **Disposition:** **MOVE TO STORE** (`coverage.budget_usd`, `coverage.reader_budget_usd`, `coverage.model`, `designer.coverage_loop_ceiling_factor`); **KEEP OUT** `JUDGE_P90_TOKENS` (empirical calibration reading, cost of storing as a knob is mutating a measured baseline without re-measurement).

#### Phrase 15: *"Raise or lower the quiet-file review window (7 days / 12 hours) and how many files quiet scan reads per run"*
- **Already in `control.db`:** `quiet_scan.enabled = true`, `quiet_scan.files_per_run = 4`, `quiet_scan.quiet_days = 7`, `quiet_scan.reading_max_age_s = 600`, `quiet_scan.sonnet_cap_usd = 50.0`, `quiet_scan.system_wait_s = 3600`, `testing.code_review.full_review_quiet_hours = 12`.
- **Outside `control.db`:**
  - `testing.code_review.full_review_quiet_hours = 12` has **ZERO non-test Python consumers** (unwired store key!).
  - `src/RimMandrake/rimflow/roles/outside_reviewer.md:152` — hardcodes `"files unchanged 7 days or more"` (duplicates `quiet_scan.quiet_days = 7`).
  - `src/RimMandrake/rimflow/quiet_scan.py:53,61-62` — `EXTS = (".cs", ".xml", ".py")`, `GIT_TIMEOUT_S = 300`, `LAUNCH_TIMEOUT_S = 10800`.
  - `src/RimMandrake/Utils/systemd/rm-quiet-scan.timer` — `OnUnitActiveSec=10min`.
- **Status:** **UNWIRED STORE KEY + DUPLICATE PROSE**.
- **Disposition:** **WIRE TO EXISTING STORE KEY** (wire or remove dead `testing.code_review.full_review_quiet_hours`) and replace `7 days` in `outside_reviewer.md:152` with `./pipe settings quiet_scan.quiet_days`.

#### Phrase 16: *"Change the close-gate audit thresholds (5% unverified / 25% no-code) or showcase overlap rules (25% / 3 new capabilities)"*
- **Already in `control.db`:** None.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/close_gate_rules.json:2-5` — `since = "2026-11-01T18:35:00Z"`, `code_unverified_max_share = 0.05`, `no_code_max_share = 0.25`, `min_sample = 5` (read by `close_audit.py:19`).
  - `src/RimMandrake/rimflow/showcase_rules.json:2-4` — `max_overlap = 0.25`, `min_new_after_first = 3` (read by `designer_stage.py`).
  - `src/RimMandrake/rimflow/jam_classes.json:3` — `window_days = 14`.
  - `src/RimMandrake/rimflow/work_bundle_monitor.py:46-47,763,778,1561` — `STAY_DAYS = 3`, `BASELINE_DAYS = 14`, `REGRESS_DAYS = 3`, `CHEAPER_MARGIN = 0.10`, `LINES["bundle_born_per_closed"]["line"] = 1.0` (`days: 2`).
- **Status:** **OUTSIDE ONLY**.
- **Disposition:** **MOVE TO STORE** (`close_gate.{code_unverified_max_share,no_code_max_share,min_sample}`, `designer.showcase.{max_overlap,min_new_after_first}`, `jam.window_days`, `bundle_monitor.lines.*`).

#### Phrase 17: *"Change the GPT design-review conditional-pass round count (3 rounds) or Designer argument rounds (2 per run)"*
- **Already in `control.db`:** `testing.gpt_review.max_rounds_before_conditional_pass = 3`.
- **Outside `control.db`:**
  - `testing.gpt_review.max_rounds_before_conditional_pass` has **ZERO non-test Python consumers** (`src/RimMandrake/Utils/gpt_consult_rounds.py` only logs/reads yields and never enforces a round cap).
  - `src/RimMandrake/rimflow/roles/designer_dialogue.md:68` — `"Hold at most two rounds of argument per run. Then write what you have."` (prose-only cap).
- **Status:** **UNWIRED STORE KEY + PROSE-ONLY CAP**.
- **Disposition:** **WIRE TO EXISTING STORE KEY** (`gpt_consult_rounds.py` / review driver) and **MOVE TO STORE** (`designer.dialogue_max_rounds_per_run = 2`) with prose pointer.

---

### Domain 3: Quotas, Spend Caps & Account Limits (Phrases 18–24)

#### Phrase 18: *"Change the allowed quota for each step of the pipeline"* (Owner's own example)
- **Already in `control.db`:**
  - Mod pipeline caps: `mod_pipeline.cap_tokens = 37500000`, `blind_cap_tokens = 50000000`, `ingame_cap_tokens = 75000000`, `steward_cap_tokens = 20000000`, `fix_cap_tokens = 25000000`, `stage_ceiling_tokens = 250000000`, `steward_max_per_version = 120`.
  - Ticket / Red / Quiet caps: `ticket_lane.opus_cap_usd = 120.0`, `sonnet_cap_usd = 50.0`, `red_dispatch.opus_cap_usd = 120.0`, `sonnet_cap_usd = 50.0`, `quiet_scan.sonnet_cap_usd = 50.0`.
  - Coverage: `coverage.spend_tokens = 2739624`.
- **Outside `control.db` (every place that would also have to change):**
  - `src/RimMandrake/rimflow/dispatcher_schedule.json:158-320` — **ALL FOUR ROLES' QUOTAS STILL LIVE IN JSON**:
    - `Conductor`: `run_budget_usd = 120`, `quick_token_cap = 3600000`, `daily_token_cap = 10800000`, `run_max_s = 9000`.
    - `Operations`: `run_budget_usd = 60`, `run_token_cap = 4800000`, `economy_token_cap = 5600000`, `daily_token_cap = 39200000`, `incident_token_cap = 3200000`, `caps_advisory = true`, `alarm_runs_per_alarm_per_day = 1`, `alarm_runs_per_day = 2`, `run_max_s = 22000`.
    - `Designer`: `run_budget_usd = 80`, `run_token_cap = 4000000`, `daily_token_cap = 8000000`, `chain_max_per_day = 8`, `run_max_s = 9000`.
    - `DesignerCodex`: `run_budget_usd = 80`, `run_token_cap = 4000000`, `daily_token_cap = 8000000`, `chain_max_per_day = 8`, `run_max_s = 37000`.
  - `src/RimMandrake/rimflow/designer_stage.py:70-71,2509` — `DEFAULT_CAP = 4000000` (duplicates `dispatcher_schedule.json` `run_token_cap`!), `DEFAULT_RESERVE = 60000`, `LOOP_CEILING_FACTOR = 2`.
  - `src/RimMandrake/rimflow/role_launch.py:102-107,3036` — `CHAIN_MAX_PER_DAY = 8` (duplicates `dispatcher_schedule.json`!), `AUTH_BACKS_PER_DAY = 2`, `OVER_REPEAT = 3`, `OVER_WINDOW_S = 7*86400`, `OVER_RATE = 0.2`.
  - `src/RimMandrake/rimflow/coverage_judge.py:92,94` — `READER_BUDGET_USD = 2`, `BUDGET_USD = 8`.
  - `src/RimMandrake/rimflow/spend_lines.py:39,43` — `MARGIN = 2`, `FLOOR_RUNS = 2`.
  - `src/RimMandrake/rimflow/modledger.json:245-247` — `backfill_reader.budget_usd = 8`, `backfill_reader.workers = 4`.
  - `src/RimMandrake/Utils/testq/steward.py:82-86` — `TESTQ_WAKE_BUDGET_USD = 5`, `TESTQ_WAKE_MAX_S = 2700`, `TESTQ_WAKE_RETRIES = 2`.
  - `src/RimMandrake/rimflow/dispatcher_schedule.json.pre-store:80-119` — stale backup copy of all role caps still on disk.
- **Status:** **DUPLICATE + HALF-MIGRATED** (pipeline caps split evenly between `control.db`, `dispatcher_schedule.json`, and 6 Python files).
- **Disposition:** **CONSOLIDATE INTO STORE** (migrate all role token caps, USD budgets, daily launch/chain caps, `designer_stage.DEFAULT_CAP/DEFAULT_RESERVE`, `coverage.{budget_usd,reader_budget_usd}`, `spend_lines.{margin,floor_runs}`, and `testq.steward_wake.*` into `control.db`; delete `dispatcher_schedule.json.pre-store`).

#### Phrase 19: *"Change Codex's weekly leave line from 25% to 10% (or 0% on reset day)"*
- **Already in `control.db`:** `account_plan.steps` (`codex` standing leave `25%`; active `codex.T29` leave `0%`), `account_plan.numbers.reset_day.accounts = ["codex", "system", "lukas"]`, `account_plan.numbers.reset_day.line = {"claude": "floor", "meter": 0}`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/dispatcher_schedule.json:300` — `DesignerCodex.codex_stop_week_left_pct = 25`, read LIVE by `src/RimMandrake/rimflow/role_launch.py:451-459` (**CONFLICT**: blocks `DesignerCodex` at 25% left even when `account_plan.steps` has `codex.T29 = 0%`!).
  - `src/RimMandrake/Utils/agent_runner.py:84-85` — `quota_gate()` hardcodes `if points["codex.week_used_pct"]["v"] > 90: raise Refused("Codex weekly quota exceeds 90%")` (**CONFLICT**: enforces **10% left** while standing rule is `25%` and `codex.T29` is `0%`!).
  - `src/RimMandrake/rimflow/roles/runner_options.md:8` — documents `reports >90% used` (duplicates `agent_runner.py:84`!).
  - `src/RimMandrake/Utils/account_plan.seed.json:46` — seed `leave: 25` (migration/init fixture, not live).
- **Status:** **LIVE 3-WAY CONFLICT (`0%`/`25%` in store vs `25%` static JSON vs `10%` hardcoded Python)**.
- **Disposition:** **CONSOLIDATE INTO STORE** (route `role_launch.py:451` and `agent_runner.py:84` through `./acct can-use codex` / `codex_advice.gate`; delete `codex_stop_week_left_pct` from `dispatcher_schedule.json` and `>90%` from `roles/runner_options.md`).

#### Phrase 20: *"Change Steven's lent-account protection floor and schedule"*
- **Already in `control.db`:**
  - `account_plan.steps` (`steven.T30` leave `5%`; standing `steven` schedule `"Mon 00:00=52 hold; Tue 06:00=30 hold; Wed 06:00=20 hold; Wed 13:00=10 hold"` when `hours_since_reset <= 48 or hours_to_reset <= 62`).
  - `slot_allocator.lent_accounts = {"steven": {"floor_pct_left": 10, "max_used_by_us_pct": 48, "off_limits_through": "2026-10-28T15:00:00-07:00", "prefer_start_of_week_h": 48}}` (**INTERNAL STORE CONFLICT** with `account_plan.steps`!).
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/dispatcher_schedule.json:account_pick.lent_rules` — still points to `"src/RimMandrake/Utils/slot_rules.json"` (which no longer holds `lent_accounts`!) and its `_doc` repeats `<= 50%`, `10% floor`, `48 h`.
  - `src/RimMandrake/Utils/account_plan.seed.json:24-28` — older seed `leave: 52`, `hours_since_reset <= 48`.
- **Status:** **CONFLICT (TWO COMPETING STEVEN POLICIES INSIDE `control.db` + STALE POINTER IN `dispatcher_schedule.json`)**.
- **Disposition:** **CONSOLIDATE INTO STORE** (make `account_plan.steps` the single source of truth for `steven`, retire `slot_allocator.lent_accounts` or derive it from `account_plan.py`, and remove the stale `lent_rules` pointer in `dispatcher_schedule.json`).

#### Phrase 21: *"Change the 1%–3% account-end warning/emergency lines and the 15% system-account warning"*
- **Already in `control.db`:** `account_plan.numbers.floor_pct = 1.0`, `last_account_floor_pct = 2.0`, `entry_margin_pct = 2.0`, `account_end.warn_pct = 2.0`, `warn_fast_pct = 3.0`, `emergency_pct = 1.0`, `emergency_max_line = 10.0`, `clear_pct = 5.0`, `save_need_min = 10.0`, `stale_min = 20.0`, `fresh.near_pct = 3.0`, `fresh.max_age_min = 6.0`.
- **Outside `control.db`:**
  - `src/RimMandrake/Utils/account_plan.py:52-65` — `SAFETY_LEAVE_FLOOR_PCT = 1.0`, `SAFETY_LAST_ACCOUNT_FLOOR_PCT = 2.0`, `SAFETY_EMERGENCY_FLOOR_PCT = 1.0`, `SAFETY_BRAKE_END_CFG = {"warn_pct": 2, "warn_fast_pct": 3, "emergency_pct": 1, ...}`, `SAFETY_BRAKE_FRESH_CFG = {"near_pct": 3, "max_age_min": 6}` (hardcoded fallback copies of the store keys!).
  - `src/RimMandrake/Utils/account_plan.py:1471-1472,2015-2016,2204` — `RESCUE_COOLDOWN_S = 3600`, `RESCUE_URGENT_H = 2.0` (duplicates `account_plan.numbers.rescue.drain_h = 2.0`!), `NOTICE_FRESH_S = 1200` (duplicates `account_end.stale_min = 20`!), `NOTICE_FUTURE_S = 300`, `SWITCH_RETRY_S = 1800`.
  - `src/RimMandrake/rimflow/roles/conductor_cards/account_switch.md:16` AND `roles/conductor_cards/scheduled_check.md:34` — both hardcode **`15%`** left warning on `system` account (not in `control.db`!).
  - `CLAUDE.md:95` & `design/RimMandrake/standing_rulings.md:292-294,783` — hardcode `1%–3%`, `line + 2%`, `1%`.
  - `skills/rimflow-operations/SKILL.md:91,154,158,165` — hardcodes `20 min`, `1%`, `15 min` vault freshness, `3 days` login deadline warning.
  - `src/RimMandrake/Utils/slot_allocator.py:444,493,496,789,803` — `GRANT_DROP_PCT = 2.0`, `SITTING_IDLE_H = 2.0`, `RESET_TOL_S = 600`, `PLAN_NOTICE_FRESH_S = 1200`, `BURN_MODE_FRESH_S = 1200`.
- **Status:** **DUPLICATE ACROSS STORE, PYTHON, ROLES, GUIDING DOCS, AND SKILLS**.
- **Disposition:** **CONSOLIDATE INTO STORE** (`account_plan.numbers.system_warn_pct = 15`, `account_plan.numbers.rescue_cooldown_s`, `account_plan.numbers.switch_retry_s`, wire `NOTICE_FRESH_S` / `PLAN_NOTICE_FRESH_S` to `stale_min`, and point prose at `./acct plan`). **KEEP OUT** `account_plan.py` hardcoded safety-brake floors ONLY as last-resort crash-safety fallback if `control.db` is unreadable (named disadvantage: a corrupted DB could otherwise burn a Claude account to 0% and strand the Conductor; cost: stale fallback if edited without syncing—mitigate with a selftest asserting parity or loud alarm on fallback use).

#### Phrase 22: *"Raise or lower per-role daily and per-run token caps and USD budgets (Conductor, Operations, Designer, DesignerCodex)"*
- **Already in `control.db`:** Only `role_schedule.roles_enabled`, `role_schedule.caps.wakes_*`, and `role_schedule.*` timings. **Zero** role token caps or USD budgets are in `control.db`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/dispatcher_schedule.json:158-320` — all 4 roles' `run_budget_usd`, `run_token_cap`, `quick_token_cap`, `economy_token_cap`, `incident_token_cap`, `daily_token_cap`, `caps_advisory`, `alarm_runs_per_day`, `alarm_runs_per_alarm_per_day`, `alarm_run_gap_s`, `slot_late_s`, `run_max_s`, `pre_launch_max_s`, `runs_local`, `quick_checks_local`, `economy_pass_local`.
  - `src/RimMandrake/rimflow/role_launch.py:141,204` — `ROLE_DEFAULTS = {"slot_late_s": 3600, "run_max_s": 1800, "caps_advisory": True, "degraded_reading_ok": True}`, `ALARM_RUN_GAP_S = 3600` (duplicates `dispatcher_schedule.json`!).
  - `src/RimMandrake/rimflow/roles/operations.md:62-64,100` — hardcodes `07:30` and `19:30` run schedule.
- **Status:** **DUPLICATE + OUTSIDE ONLY**.
- **Disposition:** **MOVE TO STORE** (`role_schedule.roles.<name>.*` for all caps, schedules, and limits).

#### Phrase 23: *"Change the overbudget repeat alarm threshold (3 runs / 20% rate in 7 days) or the mod-pipeline spend margin (2x / floor 2 runs)"*
- **Already in `control.db`:** None.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/role_launch.py:103,107` — `OVER_REPEAT = 3`, `OVER_WINDOW_S = 7 * 86400`, `OVER_RATE = 0.2`.
  - `src/RimMandrake/rimflow/roles/operations.md:65` — duplicates `3 or more runs` and `7 days` in prose (points at `role_launch.OVER_RATE`).
  - `src/RimMandrake/rimflow/spend_lines.py:39,43` — `MARGIN = 2`, `FLOOR_RUNS = 2` (determines dynamic stage ceilings from measured runs!).
  - `src/RimMandrake/rimflow/spend_watchdog.py:46,49` — `POLL_S = 30`, `GRACE_S = 30`.
- **Status:** **DUPLICATE + OUTSIDE ONLY**.
- **Disposition:** **MOVE TO STORE** (`role_schedule.overbudget.{repeat_count,window_days,min_rate}`, `mod_pipeline.spend_lines.{margin,floor_runs}`). **KEEP OUT** `spend_watchdog.py:POLL_S/GRACE_S` only if treated as process-signal mechanics, OR move if watchdog sensitivity needs tuning (minor disadvantage: polling `control.db` inside a lightweight watchdog loop every 30s adds SQLite reads; cost: negligible if read once at watchdog startup).

#### Phrase 24: *"Change the art-generation Gemini per-image budget ($0.00 default) or backfill reader USD budget ($8)"*
- **Already in `control.db`:** None.
- **Outside `control.db`:**
  - `src/RimMandrake/Utils/artpipe/artpiped.py:215,221-222,235-237` — `DEFAULT_GEMINI_BUDGET_USD = 0.0`, `GEMINI_MODEL_COST_USD = {"gemini-3-pro-image": 0.134}`, `DEFAULT_GEMINI_TIMEOUT_S = 200`, `GEMINI_BACKOFF_BASE_S = 10.0`, `GEMINI_BACKOFF_CAP_S = 300.0`, `GEMINI_BACKOFF_MAX_STREAK = 6`.
  - `src/RimMandrake/rimflow/modledger.json:245-247` — `backfill_reader = {"model": "sonnet", "budget_usd": 8, "workers": 4}`.
- **Status:** **OUTSIDE ONLY**.
- **Disposition:** **MOVE TO STORE** (`artpipe.gemini_budget_usd`, `modledger.backfill.{model,budget_usd,workers}`). **KEEP OUT** `GEMINI_MODEL_COST_USD` (move to canonical model-price catalog alongside `MODEL_PRICES`; vendor list price is external fact, not an operator knob; cost of moving into `control.db` is drift from the shared pricing catalog).

---

### Domain 4: Context Windows, Restarts & Session Continuation (Phrases 25–30)

#### Phrase 25: *"Change the Conductor's 110k soft context backstop, 250k quiet restart, 400k hard restart, or 600k hold ceiling"* (**CANARY CASE**)
- **Already in `control.db`:**
  - `role_schedule.seat_restart.bench.backstop_ctx_tokens = 110000`
  - `role_schedule.seat_restart.bench.backstop_quiet_tokens = 250000`
  - `role_schedule.seat_restart.bench.backstop_hard_tokens = 400000`
  - `role_schedule.seat_restart.bench.hold_ceiling_tokens = 600000`
  - `role_schedule.seat_restart.bench.backstop_busy = true`
  - `role_schedule.seat_restart.bench.backstop_idle_s = 1800`
  - `role_schedule.seat_restart.bench.backstop_quiet_idle_s = 600`
  - `role_schedule.seat_restart.bench.backstop_hard_alarm_s = 3600`
  - `role_schedule.seat_restart.bench.hold_max_s = 14400`
- **Outside `control.db` (CANARY & SIBLING CONFLICTS FOUND):**
  - `src/RimMandrake/rimflow/seat_restart.py:91-112` — `DEFAULTS` dictionary still hardcodes:
    - `"backstop_ctx_tokens": 110_000` (**EXACT CANARY DUPLICATE!**)
    - `"hold_ceiling_tokens": 400_000` (**DIRECT CONFLICT** vs store `600000`!)
    - `"backstop_hard_tokens": 0` (**DIRECT CONFLICT** vs store `400000`!)
    - `"backstop_quiet_tokens": 0` (**DIRECT CONFLICT** vs store `250000`!)
    - `"backstop_busy": False` (**DIRECT CONFLICT** vs store `true`!)
    - `"grace_s": 120` (**DIRECT CONFLICT** vs store `20`!)
    - `"quiet_s": 30` (**DIRECT CONFLICT** vs store `20`!)
    - `"backstop_human_idle_s": 0` (**DIRECT CONFLICT** vs store alias `1200`!)
    - `"backstop_idle_s": 1800`, `"backstop_quiet_idle_s": 600`, `"helper_stale_s": 1800`, `"backstop_hard_alarm_s": 3600`, `"hold_max_s": 14400` (duplicates!).
  - `src/RimMandrake/rimflow/conductor_measure.py:30` — `HARD_LINE = 400000` (**HARDCODED COPY IGNORING STORE!**).
  - `src/RimMandrake/rimflow/reset_mode.py:4` — docstring states `"110k idle and quiet, 200k at the next ended turn plus 20 s of quiet"` (**CONFLICT**: `200k` vs store `400k`!).
  - `src/RimMandrake/rimflow/dispatcher_schedule.json.pre-store:53-56` — uncleaned pre-migration JSON backup still on disk holding `110000`, `400000`, `600000`.
- **Status:** **LIVE MULTI-WAY CONFLICT + CANARY CONFIRMED**.
- **Disposition:** **CONSOLIDATE INTO STORE** (strip all store-owned keys from `seat_restart.py:DEFAULTS` so missing store reads fail loudly instead of silently reverting to conflicting numbers like `grace_s=120` or `hold_ceiling_tokens=400_000`; wire `conductor_measure.py:30` to `control.db`; fix `reset_mode.py:4`; delete `dispatcher_schedule.json.pre-store`).

#### Phrase 26: *"Change the Conductor restart grace, quiet, retry, and shard-publish timers"*
- **Already in `control.db`:** `role_schedule.seat_restart.bench.{grace_s=20, quiet_s=20, goodbye_quiet_s=0, helper_stale_s=1800}`, `role_schedule.restart_reconcile_*` (6 keys).
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/seat_restart.py:91-124,1060,3095-3096,4333` — **17 unmigrated restart timers/counts** still hardcoded in `DEFAULTS` and module constants: `busy_ticks=3`, `verify_s=90`, `arm_s=900`, `intile_wait_s=30`, `intile_window_s=90`, `game_hold_s=3600`, `cooldown_s=1800`, `hold_alarm_s=3600`, `request_max_age_s=3600`, `claimed_max_s=300`, `fence_s=1020`, `ring_hold_s=600`, `orphan_wait_s=180`, `backstop_hard_stuck_s=14400`, `now_quiet_s=3`, `now_hold_s=240`, `held_tell_s=600`, `HELPER_STALE_FLOOR_S=1200`, `FALLBACK_GRACE_S=200`, `TELL_RETRY_S=300`, `TELL_RING_HOLD_S=60`, `MAX_CLAIMS=3`, `REFUSED_ALARM_S=120`, `SHARD_ROUNDS=3`, `SHARD_RETRY_S=300`, `LEFTOVER_S=60`.
  - `src/RimMandrake/rimflow/roles/conductor_restart.md:41,45,55,58,60` — duplicates `10-min` checkpoint deadline, `20 min` detached-helper threshold, `three rounds` (`SHARD_ROUNDS`), `5 min` (`SHARD_RETRY_S`), and `10 min` (`held_tell_s 600`).
  - `.claude/hooks/handoff_restart.py:35` — `MAX_BLOCKS = 3`; `.claude/hooks/role_result_before_stop.py:27,30` — `MAX_BLOCKS = 2`, `TIMEOUT_S = 45`.
- **Status:** **DUPLICATE + OUTSIDE ONLY**.
- **Disposition:** **MOVE TO STORE** for operator-facing restart timers (`held_tell_s`, `hold_alarm_s`, `backstop_hard_stuck_s`, `cooldown_s`, `game_hold_s`, `shard_rounds`, `shard_retry_s`, `max_claims`), and strip prose duplicates from `conductor_restart.md`. **KEEP OUT** sub-minute IPC protocol waits (`now_quiet_s=3`, `intile_wait_s=30`, `TELL_RING_HOLD_S=60`, `FALLBACK_GRACE_S=200` — named disadvantage: tightly coupled to tmux/doorbell 3 s poll loop and `run_fallback` 180 s subprocess timeout; cost of mis-tuning via store is race-condition double-launches or reclaim during active launch).

#### Phrase 27: *"Raise or lower subagent auto-compaction window from 150k tokens, or change subagent maxTurns hang guards"*
- **Already in `control.db`:** None.
- **Outside `control.db`:**
  - `.claude/agents/rm-bridge.md:5-6,47` (`maxTurns: 300`, `autoCompactWindow: 150000`, prose `150k`)
  - `.claude/agents/rm-builder.md:5-6,42` (`maxTurns: 2500`, `autoCompactWindow: 150000`, prose `150k`)
  - `.claude/agents/rm-consult.md:5-6,27` (`maxTurns: 60`, `autoCompactWindow: 150000`, prose `150k`)
  - `.claude/agents/rm-fixer.md:5-6,33` (`maxTurns: 200`, `autoCompactWindow: 150000`, prose `150k`)
  - `.claude/agents/rm-judge.md:5-6,35` (`maxTurns: 150`, `autoCompactWindow: 150000`, prose `150k`)
  - `.claude/agents/rm-testpilot.md:5-6,21` (`maxTurns: 300`, `autoCompactWindow: 150000`, prose `150k`)
  - `.claude/rm_agent_shared_block.md:2` (`auto-compacts at 150k tokens`)
  - `.claude/hooks/block_unbounded_agent.py:7,27` (`auto-compact at 150k`)
  - `infrastructure/agents/Agent_Policy.md:89,130` (`rm-builder reads 2500`; `600 s of silence`)
- **Status:** **9-WAY DUPLICATE** (`150000`/`150k` copied into 8 files; `maxTurns: 2500` duplicated in `Agent_Policy.md:89`).
- **Disposition:** **KEEP OUT** of `control.db` for the YAML frontmatter fields (`autoCompactWindow`, `maxTurns`) — **named disadvantage & cost:** Claude Code reads `.claude/agents/*.md` frontmatter statically from disk without invoking Python/SQLite; putting the source of truth in `control.db` requires either a generator/sync step or risks silent divergence on every session launch. **CONSOLIDATE** the prose copies by generating or checking `.claude/agents/*.md` from a single manifest (or removing the `150k` / `2500` literals from `Agent_Policy.md`, `block_unbounded_agent.py`, and shared prose blocks).

#### Phrase 28: *"Change whole-session resume (150k), checkpoint resume (350k), holder rotation (400k), or fixer context escape (500k)"*
- **Already in `control.db`:** `context.resume_max_tokens = 150000`, `context.checkpoint_resume_max_tokens = 350000`, `context.holder_max_tokens = 400000`, `judge.fixer_context_tokens = 500000`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/work_bundle.py:1348,1352` — `SAVE_FRACTION = 0.5` (triggers bundle save-and-rotate at 50% of holder max tokens!), `WINDOW_FILES_MOST = 40`.
  - `src/RimMandrake/rimflow/judge_beside.py:112-113` — `FOLD_FILES_LIMIT = 80`, `PACKET_MAX_CHARS = 120_000`.
  - `src/RimMandrake/rimflow/fresh_read_beside.py:36` — `PACKET_MAX_CHARS = 1_000_000`.
  - `src/RimMandrake/rimflow/set_down_judge.py:44-45` — `DIGEST_MAX_CHARS = 80000`, `HEAD_SHARE = 0.3`.
  - `src/RimMandrake/rimflow/work_bundle_monitor.py:57` — `EXCERPT_CHARS = 60000`.
  - `src/RimMandrake/rimflow/detached_helper.py:4572` & `maturation_autonomy.py:2990` — comments citing `150k` and `400k` (non-binding, low risk).
- **Status:** **OUTSIDE ONLY** (`SAVE_FRACTION = 0.5` directly scales `context.holder_max_tokens`!).
- **Disposition:** **MOVE TO STORE** (`context.bundle_save_fraction = 0.5`); **KEEP OUT** packet/excerpt char ceilings (`PACKET_MAX_CHARS`, `DIGEST_MAX_CHARS`, `EXCERPT_CHARS`) — named disadvantage: tightly coupled to prompt-builder truncation logic and selftest fixtures; cost of exposing as store knobs is brittle partial-packet truncation bugs when changed without updating prompt-folding invariants.

#### Phrase 29: *"Change how long a holder lease or modledger packet budget lasts (45 min / 25k tokens)"*
- **Already in `control.db`:** `modledger.lease_idle_minutes = 45`, `modledger.packet_budget_tokens = 25000`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/modledger.json:143-146,170-186,242-244` — `pilot_mods`, `chars_per_token = 1.8`, `packet_line_chars = 500`, `proposed_fix_min_chars = 12`, `standard.caps.*`, `standard.line_bytes = 1536`, `standard.evidence_max = 6`, `standard.mint_duplicate_overlap = 0.7`, `standard.mint_duplicate_min_tokens = 4`, `standard.find_limit = 10`.
  - `skills/using-rimflow/SKILL.md:354` — mentions `45 min` lease renewal in prose.
- **Status:** **DUPLICATE PROSE + OUTSIDE JSON**.
- **Disposition:** **MOVE TO STORE** (`modledger.pilot_mods`, `modledger.mint_duplicate_overlap`); **KEEP OUT** `chars_per_token = 1.8` (empirical estimator calibration) and `standard.*` schema field caps (versioned JSONL wire format; disadvantage of storing wire schema in `control.db`: changing field byte limits at runtime invalidates existing JSONL parsers and replay validators).

#### Phrase 30: *"Change stop-resume lookback, retry count, or warm-cache resume wait (55 min / 50 min)"*
- **Already in `control.db`:** `ticket_lane.max_chain_depth = 2`, `ticket_lane.max_runs_per_item = 2`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/stop_resume.py:45-60` — `BEFORE_S = 900`, `AFTER_S = 120`, `STOP_LOOKBACK_S = 8*86400`, `LAUNCH_LOOKBACK_S = 10*86400`, `FRESH_S = 1200`, `CLAIM_S = 900`, `MAX_TRIES = 3`, `REFUSED_WAIT_S = 3600`, `SESSION_START_S = 300`.
  - `src/RimMandrake/rimflow/role_launch.py:122-132` — `RESUME_WAIT_S = 3600`, `RESUME_MAX = 3`, `CLOUDFLARE_RETRY_S = 120`, `RESUME_TTL_S = 2*86400`.
  - `src/RimMandrake/rimflow/maturation_dispatch.py:3961` — `RESUME_WARM_S = 55 * 60` (`3300 s`).
  - `src/RimMandrake/rimflow/roles/builder.md:306` — `"returns within 50 minutes with still waiting, so your prompt cache stays warm"`.
- **Status:** **OUTSIDE ONLY**.
- **Disposition:** **MOVE TO STORE** (`stop_resume.{max_tries,stop_lookback_days,refused_wait_s}`, `role_schedule.resume.{max_tries,wait_s,ttl_s}`); **KEEP OUT** `RESUME_WARM_S = 3300` (derived directly from Anthropic's 1-hour prompt-cache TTL; disadvantage of tuning above 3600 s is silent 10x cache-miss billing spikes).

---

### Domain 5: Presence, AFK, Bridge & Owner Holds (Phrases 31–34)

#### Phrase 31: *"Change my AFK / owner-presence timeout from 20 minutes to 30 minutes everywhere"*
- **Already in `control.db`:** `slot_allocator.presence.afk_min = 20` (with unit aliases `slot_allocator.presence.bench_min`, `slot_allocator.conductor_window.open_min`, `role_schedule.seat_restart.bench.backstop_human_idle_s`).
- **Outside `control.db` (CRITICAL BYPASS + 5 DUPLICATES):**
  - `.claude/hooks/block_card_when_he_is_away.py:37` — **`AWAY_S = 1200` HARDCODED IN PYTHON!** Does **NOT** read `control.db` (`slot_allocator.presence.afk_min`)! Changing `afk_min` in `control.db` will NOT change when cards are blocked!
  - `.claude/hooks/block_agent_over_slots.py:69` — fallback default `float(cw.get("open_min", 20))` (and `cap_n`, default `2`).
  - `src/RimMandrake/rimflow/seat_restart.py:98` — `DEFAULTS["backstop_human_idle_s"] = 0` (**CONFLICT** with store alias `1200`).
  - `design/RimMandrake/delegation_policy.md:64` — `"cutting the user's OWNER bridge hold inside 20 minutes"` (unreconciled protected doc).
  - `skills/rimbridge/SKILL.md:85` — `"The 20-minute rule covers only the user's OWNER hold"`.
  - `skills/using-rimflow/SKILL.md:355-356` — `"20 minutes after the user's last interaction"` / `"until 20 min after..."`.
- **Status:** **LIVE SILENT BYPASS + CONFLICT + 5 DUPLICATES**.
- **Disposition:** **CONSOLIDATE INTO STORE** (wire `block_card_when_he_is_away.py` to `control_settings.setting("slot_allocator.presence.afk_min") * 60`, remove silent `20` fallback in `block_agent_over_slots.py`, strip `backstop_human_idle_s` from `seat_restart.py:DEFAULTS`, and reconcile all 3 prose/skill homes).

#### Phrase 32: *"Pause all game content work (or pipeline-only mode) and lift/add mod holds or raid pauses"*
- **Already in `control.db`:** `ticket_lane.game_work_pause.{on,reason,since}`, `owner_holds.mods`, `raid_pause.{paused,allow,allow_why,since,why}`, `mod_pipeline.advancing`, `mod_pipeline.enabled`, `host_work_switch.switches`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/owner_pause.json:2-8` — `pipeline_only = false`, `pipeline_prefixes = ["LIGHTSPEED_"]`, read by `src/RimMandrake/rimflow/run_store.py:769-785` (legacy switch from the retired Relentless tick, still tracked in `settings_source.py:16`!).
  - `src/RimMandrake/rimflow/run_rules.json:3` — `"enabled": true` (remnant from the retired Relentless tick).
  - `src/RimMandrake/rimflow/list_dispatch.json:12` — `claude_pause.on = true` (outside store!).
  - `src/RimMandrake/rimflow/dispatcher_schedule.json:158-315` — `off_file` paths (`CONDUCTOR_OFF`, `OPERATIONS_OFF`, `DESIGNER_OFF`) as parallel filesystem kill switches beside `role_schedule.roles_enabled`.
  - `src/RimMandrake/rimflow/gemini_worker.py:209-212,217` — `STOP`, `STOP_TICKET`, `STOP_WORKER`, `hands_off.txt`, and `HELD_MODS_REL = "src/RimMandrake/rimflow/mod_owner_hold.json"` (**BUG/STALE PATH**: `mod_owner_hold.json` is empty since holds moved to `control.db`, yet `gemini_worker.py:217` still references `mod_owner_hold.json`!).
  - `src/RimMandrake/rimflow/tweak.py:914` — `DEPLOY_HOLDS = "src/DEPLOY_HOLD.txt"` (separate deploy-hold text file).
- **Status:** **CONFLICT / STALE LEGACY SWITCHES** (`gemini_worker.py:217` pointing at emptied `mod_owner_hold.json`; `owner_pause.json` sitting beside `ticket_lane.game_work_pause.on`).
- **Disposition:** **CONSOLIDATE INTO STORE** (retire `owner_pause.json`, fix `gemini_worker.py:217` to read `control.db` export/snapshot, move `list_dispatch.json:claude_pause` into `control.db`). **KEEP OUT** filesystem emergency `STOP` files on Work Desktop (named disadvantage: Work Desktop cannot reach Archmagi's SQLite `control.db` directly during a network partition; cost of removing local `STOP` files is inability to halt a runaway remote worker offline).

#### Phrase 33: *"Change which live game instances exist (`a`, `b`), full-list vs minimal-list mod thresholds (30 / 200 mods), or bridge load deadlines"*
- **Already in `control.db`:** `mod_pipeline.ingame_enabled = true`, `mod_pipeline.ingame_share = true`, `mod_pipeline.stage_hosts = true`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/maturation_dispatch.json:5,7` — `game_instances = ["a", "b"]`, `stage_hosts_not_for = {}`.
  - `src/RimMandrake/rimflow/maturation_dispatch.py:4944` — `SHARE_MIN_CHECKS = 2`.
  - `src/RimMandrake/Utils/load_policy.json:8-22` — `kill_on_deadline = false`, `minimal_max_active_mods = 30`, `playtest_run_wall_s = 1500`, `profiles.full.{launch_to_process_s=180, process_to_bridge_warn_s=1500, process_to_bridge_deadline_s=2700, bridge_to_dispatcher_s=120, kill_existing_grace_s=90, late_arrival_watch_s=120}`, `profiles.minimal.{180, 180, 600, 60, 90, 120}`.
  - `src/RimMandrake/Utils/game_health_thresholds.json:2-7` — `full_list_min_mods = 200`, `ended_after_min = 720`, `bucket_min = 10`, `growth_min_span_min = 30`, `ratio_window_min = 15`, plus 13 memory/TPS limits.
  - `src/RimMandrake/rimflow/companion_grant.json:2-4` — `test_profiles = ["test", "gm"]`, `hold_needs = ["bridge", "game-up"]`.
  - `src/RimMandrake/rimflow/run_rules.json:15-17` — `live.{proof_max_s=600, plan_max_s=500, gate_plan_max_s=180}`.
  - `src/RimMandrake/rimflow/testpilot_reload_rule.json:2-5` — `cheap_max_launch_to_ready_s = 120`, `cheap_extra_tests = 3`, `max_acceptance_delay_s = {"cheap": 900, "expensive": 3600}`, `unmeasured_cost_class = "expensive"`.
- **Status:** **OUTSIDE ONLY**.
- **Disposition:** **MOVE TO STORE** (`mod_pipeline.game_instances`, `mod_pipeline.stage_hosts_not_for`, `live_load.profiles.*`, `testpilot.reload_rule.*`, `live_proof.*_max_s`). **KEEP OUT** `load_policy.json:kill_on_deadline = false` (standing safety invariant, never tuned; cost of toggling true is killing healthy slow 599-mod loads) and `SHARE_MIN_CHECKS = 2` (arithmetic definition of sharing across 2 games).

#### Phrase 34: *"Change how long a helper or ticket lease lasts (4 hours) or how long bridge contest windows run (30 min)"*
- **Already in `control.db`:** `modledger.lease_idle_minutes = 45`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/model.py:1214,1745` — `LEASE_MAX_S = 4 * 3600` (`14400 s`), `CONTEST_WINDOW_S = 1800` (`30 min`).
  - `src/RimMandrake/rimflow/list_dispatch.py:134,139,141,5730` — `SYSTEM_WAIT_S = 3600`, `LAUNCH_TIMEOUT_S = 10800`, `EFFECT_TIMEOUT_S = 6000`, `IDLE_ALARM_S = 1800`.
  - `src/RimMandrake/rimflow/work_bundle.py:48,51,443` — `WRITTEN_WITH_SLACK_S = 6*3600`, `CLOSE_TIMEOUT_S = 21600`, `REMOTE_QUIET_S = 5*3600`.
  - `src/RimMandrake/rimflow/codex_lane.py:85,151,872` — `DESKTOP_TAKE_LIVE_S = 86400`, `WORK_END_STOP_S = 6000`, `DESKTOP_NO_FOLDER_S = 1800`.
- **Status:** **OUTSIDE ONLY**.
- **Disposition:** **MOVE TO STORE** (`rimflow.lease_max_s`, `rimflow.contest_window_s`, `ticket_lane.idle_alarm_s`, `ticket_lane.system_wait_s`, `codex_lane.desktop_take_live_s`).

---

### Domain 6: Concurrency, Slots, Machine Load & Batching (Phrases 35–40)

#### Phrase 35: *"Change how many live Gemini or Codex jobs can run on Archmagi, SteveDesktop, and Work Desktop"*
- **Already in `control.db`:** `ticket_lane.max_live = 2`, `ticket_lane.steve_slots = 6`, `ticket_lane.codex_lane.max_live = 6`, `ticket_lane.codex_lane.max_live_reviews = 6`, `ticket_lane.gemini_max_live = 4`, `ticket_lane.gemini_desktop_max_live = 4`, `mod_pipeline.max_live = 2`, `red_dispatch.max_live = 2`, `slot_allocator.total_max = 10`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/gemini_worker.py:226-233,247,251` — **`DEFAULT_SLOTS = 4`** (duplicates `ticket_lane.gemini_desktop_max_live = 4`!), `IDLE_POLL_S = 300`, `STALL_STREAK_COUNT = 2`, `SLOT_SYNC_TRIES = 3`, `SLOT_SYNC_RETRY_PAUSE = 60`, `WHOLE_SESSION_HANG_S = 86400`.
  - `src/RimMandrake/rimflow/codex_lane.py:93-94` — `GEMINI_JOB_GIB = 2.0`, `GEMINI_LOW_AVAILABLE_GIB = 16.3` (memory admission gate for Gemini slots on Archmagi!).
  - `src/RimMandrake/rimflow/list_dispatch.json:365-366` — `archmagi_only_homes` (`game:art-canon`, `machine:Archmagi`).
  - `src/RimMandrake/rimflow/gemini_lane.py:373` — `RUN_HANG_S = 24 * 60 * 60`.
- **Status:** **DUPLICATE + OUTSIDE ONLY** (`DEFAULT_SLOTS = 4` on Work Desktop can diverge from `ticket_lane.gemini_desktop_max_live` on Archmagi).
- **Disposition:** **CONSOLIDATE INTO STORE** (publish `ticket_lane.gemini_desktop_max_live` in the door snapshot read by `gemini_worker.py`, move `codex_lane.gemini_job_gib` and `codex_lane.gemini_low_available_gib` into `control.db`).

#### Phrase 36: *"Change the machine load line (per core) for launching work, publish door checks, and load alarms"*
- **Already in `control.db`:** `ticket_lane.load_line = 14.0`, `ticket_lane.machine_load_per_core = 1.25`, `ticket_lane.alarm_load_per_core = 2.0`, `ticket_lane.load_lag_s = 300`, `ticket_lane.load_per_run = 2.0`, `account_plan.numbers.burn_mode.max_load_per_core = 1.5`.
- **Outside `control.db`:**
  - `src/RimMandrake/Utils/treecheck_slots.py:75,82-83` — `IDLE_FLOOR = 0.45` (CPU idle share floor gating `./publish` door checks!), `MEM_PER_CHECK_GIB = 1.0`, `MEM_RESERVE_GIB = 4.0`, env `RM_PUBLISH_LOAD_GATE`.
  - `src/RimMandrake/Utils/ops_watch.py:2215` — `LOAD_SSH_MAX_S = 30.0`.
  - `src/RimMandrake/Utils/ops_watch_rules.json` (`targets`) — `disk.load_over_line > 0` (reads store `alarm_load_per_core`, good; check `burn_mode.max_load_per_core` vs `machine_load_per_core`).
- **Status:** **OUTSIDE ONLY** (`treecheck_slots.py` CPU/RAM thresholds).
- **Disposition:** **MOVE TO STORE** (`publish.idle_floor`, `publish.mem_per_check_gib`, `publish.mem_reserve_gib`).

#### Phrase 37: *"Change the Conductor window's open subagent cap (2) or unattended seat slot enforcement (`slot_rules.json`)"*
- **Already in `control.db`:** `slot_allocator.conductor_window.cap_n = 2`, `slot_allocator.conductor_window.open_min -> afk_min (20)`, `slot_allocator.advisory.{enabled=true, n_total=10}`, `slot_allocator.split.conductor_session_n = 3`, `slot_allocator.fallback_n = {"BENCH": 3, "MATURATION": 1}`, `slot_allocator.role_runs = {...}`, `slot_allocator.token.*` (all band thresholds).
- **Outside `control.db`:**
  - `src/RimMandrake/Utils/slot_rules.json:1-9` — `seats` (`["BENCH", "MATURATION"]`) and `enforce_seats` (`["BENCH"]`) remain in JSON outside `control.db`!
  - `.claude/hooks/block_agent_over_slots.py:51-54,69` — `FRESH_S = 2400`, `RESERVE_S = 90`, `START_SLACK_S = 2`, `LOCK_WAIT_S = 5`, and fallback defaults `open_min=20`, `cap_n=2`.
  - `infrastructure/agents/Agent_Policy.md:90` — still says `"The numbers are in src/RimMandrake/Utils/slot_rules.json"` (**STALE/CONFLICTING PROSE**: all numeric slot rules moved to `control.db`, only seat-list stays in `slot_rules.json`!).
  - `skills/rimworld-art-evaluation/SKILL.md:191` — `"Run one Opus helper at a time, and three helpers in total"` (prose cap competing with `slot_allocator`!).
  - `skills/live-debugging-proof-harness/SKILL.md:512` — `"Run one Opus helper at a time"`.
- **Status:** **STALE PROSE + OUTSIDE JSON + FALLBACK DUPLICATES**.
- **Disposition:** **CONSOLIDATE INTO STORE** (`slot_allocator.seats`, `slot_allocator.enforce_seats`; update `Agent_Policy.md:90` to point at `./pipe settings slot_allocator.*`; remove duplicate prose helper caps from skills).

#### Phrase 38: *"Change bundle sizes and hold times for INSTALL/MECH/T2/T3/heavy tickets or build batch bar counts"*
- **Already in `control.db`:** `ticket_lane.bundle_full_n = 5`, `ticket_lane.bundle_hold_h = 4.0`, `ticket_lane.kind_bundles.{N_INSTALL=5, N_MECH=3, N_T2=5, N_T3=3, heavy=1, hold_hours=0}`, `mod_pipeline.build_batch_bars = 6`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/list_dispatch.json:kind_bundles.*` — keeps only metadata (`store_setting`, `danger`, `correcting_reading`), no numeric conflict (cleanly migrated).
  - `src/RimMandrake/rimflow/work_bundle.py:1352` — `WINDOW_FILES_MOST = 40`.
- **Status:** **MOSTLY CLEAN** (good example of completed migration; only `WINDOW_FILES_MOST` outside).
- **Disposition:** **MOVE TO STORE** (`ticket_lane.bundle_window_files_most = 40`).

#### Phrase 39: *"Change how many warm scratch clones (3) or total pool clones (16) we keep on disk"*
- **Already in `control.db`:** None.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/run_rules.json:6` — `"warm_clones": 3` (read live by `run_store.py` -> `clone_park.py`!).
  - `src/RimMandrake/Utils/scratch_clone.py:457,465,800,838-839,948,999,1339-1340` — `POOL_MAX_CLONES = 16`, `POOL_IDLE_S = 3600`, `POOL_READ_THREADS = 8`, `SIZE_MAX_AGE_S = 3600`, `SIZE_WALKS_PER_PASS = 4`, `MAX_TWINS = 20`, `DEDUPE_TIMEOUT_S = 900`.
  - `src/RimMandrake/rimflow/run_store.py:41,44` — `POOL_IGNORED_MAX = 2e9` (2 GB), `BUNDLE_PATCH_MAX = 500e6` (500 MB).
- **Status:** **OUTSIDE ONLY (SPLIT BETWEEN `run_rules.json` AND `scratch_clone.py`)**.
- **Disposition:** **MOVE TO STORE** (`clone_pool.warm_clones`, `clone_pool.max_clones`, `clone_pool.idle_s`, `clone_pool.read_threads`).

#### Phrase 40: *"Change publish tree-check slot counts (2) and parallel text-lane trees (4) or selftest worker concurrency (6)"*
- **Already in `control.db`:** None.
- **Outside `control.db`:**
  - `src/RimMandrake/Utils/treecheck_slots.py:52-55` — `SLOTS = 2` (overridden by env `RM_TREECHECK_SLOTS` or SteveDesktop `testcentre_env.sh`!).
  - `src/RimMandrake/Utils/publish.py:66,70,74,78-82,164,2096,2100,2113,2618` — `TEXT_TREES = 4`, `SMALL_LANE_MAX = 20`, `MAX_TRIES = 80`, `PUSH_FAIL_TRIES = 8`, `RACE_PAUSE_MAX_S = 4.0`, `GIT_TIMEOUT_S = 300`, `CHECKTREE_GIT_TIMEOUT_S = 1800`, `CHECKTREE_STALE_S = 21600`, `CHECK_CAP_S = 6000`.
  - `src/RimMandrake/Utils/run_selftests.py:191,195-200` — `DEFAULT_WORKERS = 6`, `CAP_UNKNOWN = 6 GiB`, `CAP_ISOLATED = 10 GiB`, `EST_UNKNOWN = 1 GiB`, `EST_HEAVY_UNKNOWN = 6 GiB`, `HEADROOM = 2 GiB`.
  - `src/RimMandrake/Utils/systemd/claude-seats.slice` (`MemoryMax=24G`, per-seat `10G`), `rm-harness.slice` (`MemoryMax=12G`), `src/RimMandrake/Utils/claude_bounded.sh:87-88` (`MEM_MAX=10G`, `SWAP_MAX=2G`).
- **Status:** **OUTSIDE ONLY (SPLIT ACROSS PYTHON, ENV VARS, SHELL SCRIPTS, AND SYSTEMD SLICES)**.
- **Disposition:** **MOVE TO STORE** (`publish.treecheck_slots.<host>`, `publish.text_trees`, `publish.small_lane_max`, `testing.selftest.workers`); **KEEP OUT** systemd cgroup `MemoryMax` (`claude-seats.slice`, `rm-harness.slice`) — named disadvantage: enforced by Linux kernel/systemd unit files at boot/reload, cannot dynamically query SQLite without an installer sync step; cost of putting in store without unit-regen hooks is false belief that `./pipe set` changed kernel OOM limits.

---

### Domain 7: Testing, Test Pilot, Mutation, Nightly & TestQ (Phrases 41–44)

#### Phrase 41: *"Send an item to a Test Pilot after 2 failed runs instead of 3 (or change surprise retirement rules)"*
- **Already in `control.db`:** None.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/run_rules.json:8` — **`"pilot_after_live_fails": 2`**, read LIVE by `src/RimMandrake/rimflow/maturation_autonomy.py:1288-1294` (`pilot_after()`).
  - `src/RimMandrake/rimflow/testpilot_route.py:44` — **`STREAK = 3`** (read by `rimflow pilot` / `rimflow next`).
  - `CLAUDE.md:185,272`, `infrastructure/agents/CHARTER.md:126`, `src/RimMandrake/rimflow/roles/builder.md:22,352`, `.claude/agents/rm-testpilot.md:3` — all **6** prose homes say **`3 non-pass runs in a row`**.
  - `src/RimMandrake/rimflow/surprise_rules.json:2-5` — `retire_after = 3`, `retire_min_sittings = 2`, `retire_again_after_revive = 5`, `sample_per_sitting = 1`.
  - `src/RimMandrake/rimflow/roles/builder.md:240` — `"After two refuted theories, or 20 minutes without new evidence, ask GPT"`.
- **Status:** **LIVE 2-WAY CONFLICT (`2` in `run_rules.json` / `maturation_autonomy.py` vs `3` in `testpilot_route.py` and 6 docs)**.
- **Disposition:** **CONSOLIDATE INTO STORE** (`testpilot.streak_non_pass`, `testpilot.live_fail_streak` — explicitly unify or declare both as distinct named keys in `control.db`; move `surprise_rules.{retire_after,retire_min_sittings,retire_again_after_revive,sample_per_sitting}` to store; remove `run_rules.json` dependency and prose literals).

#### Phrase 42: *"Change mutation testing workers (6), stability wait (3 days), weekly cap (1), or score bar (85%)"*
- **Already in `control.db`:** `testing.mutation.full_min_stable_days = 3` (wired via `testing_policy.py` -> `run_mutation.py:290`), `testing.mutation.max_full_runs_per_target_per_week = 1` (**UNWIRED**), `testing.mutation.workers = 6` (**UNWIRED**).
- **Outside `control.db`:**
  - `src/RimMandrake/Utils/mutation/run_mutation.py:878` — `--workers` default hardcoded to `6` (**IGNORES `testing.mutation.workers`!**).
  - `infrastructure/stevedesktop/mutation/mutation-nightly.service` — `ExecStart=... --workers 6 --slice-quota 600%%` (**IGNORES `testing.mutation.workers`!**).
  - `src/RimMandrake/rimflow/testing_policy.json` — `params.mutation.score_bar.value = 0.85`, `full_requires_review_clean.value = true`, `evolving_scope.value = "changed_functions"`, `shard_timeout_h.value = 10.0`, `scope.value = [...]`.
  - `infrastructure/stevedesktop/mutation/mutation-nightly.timer` — systemd schedule.
- **Status:** **2 UNWIRED STORE KEYS + OUTSIDE JSON/SERVICE**.
- **Disposition:** **WIRE TO EXISTING STORE KEY** (`run_mutation.py` and `mutation-nightly.service` -> `testing.mutation.workers`; enforce or retire `testing.mutation.max_full_runs_per_target_per_week`), **MOVE TO STORE** (`testing.mutation.score_bar`, `testing.mutation.full_requires_review_clean`, `testing.mutation.evolving_scope`).

#### Phrase 43: *"Change nightly selftest schedule (03:00), slow-test flag (120s), catch-up attempts (3), and red-fix deadlines (72h / 3 nights / 14d)"*
- **Already in `control.db`:** `testing.selftest.nightly_catchup_attempts = 3`, `known_red_after_nights = 3`, `known_red_max_age_days = 14`, `red_fix_deadline_h = 72`, `red_new_items_per_pass = 8`, `red_rerun_budget_s = 120` (all wired via `testing_policy.py`), PLUS `testing.selftest.slow_test_flag_s = 120` (**UNWIRED!**).
- **Outside `control.db`:**
  - `testing.selftest.slow_test_flag_s = 120` — **0 runtime readers** (only comment in `run_selftests.py:79`).
  - `src/RimMandrake/rimflow/testing_policy.json` — `params.selftest.per_test_timeout_s.value = 6000` (DUPLICATES `src/RimMandrake/Utils/run_selftests.py:83` `PER_TEST_TIMEOUT_S = 6000`, unwired!), `nightly_full_hour_local.value = 3` (DUPLICATES `rm-selftests-nightly.timer` `OnCalendar=*-*-* 03:00:00` AND `src/RimMandrake/rimflow/red_dispatch.py:77` `NIGHT_START_H = 3` — **3 HOMES!**), `per_commit.value = "only_changed"`, `red_first_for_bug_fixes.value = true`.
  - `src/RimMandrake/Utils/known_reds.py:36-37` — `MAX_NIGHT_AGE_H = 30`, `MAX_WEEKLY_AGE_H = 192`.
  - `src/RimMandrake/Utils/nightly_catchup.py:42-43` — `QUIET_S = 3600`, `SETTLE_TRIES = 15`, `SETTLE_S = 1`.
  - `src/RimMandrake/rimflow/red_dispatch.py:75,77,223,376,378` — `SYSTEM_WAIT_S = 3600`, `NIGHT_START_H = 3`, `ROLE_STALE_GRACE_S = 1800`, `RERUN_S = 1500`, `RERUNS_PER_TICK = 1`.
- **Status:** **1 UNWIRED STORE KEY + 3-HOME DUPLICATE (`03:00` / `3`) + 2-HOME DUPLICATE (`6000`)**.
- **Disposition:** **WIRE TO EXISTING STORE KEY** (`slow_test_flag_s`), **CONSOLIDATE** `NIGHT_START_H = 3` in `red_dispatch.py:77` to read `testing_policy.param("selftest.nightly_full_hour_local")` (and tie to `rm-selftests-nightly.timer` via selftest), wire `run_selftests.py:83` to `per_test_timeout_s`, and **MOVE TO STORE** `red_dispatch.{reruns_per_tick,rerun_s,role_stale_grace_s}`. **KEEP OUT** `rm-selftests-nightly.timer` `OnCalendar` itself (systemd timer file; named disadvantage: systemd fires timers without querying SQLite; cost of duplicating into `control.db` without timer-sync automation is drift between `nightly_catchup.py` and the actual timer).

#### Phrase 44: *"Change TestQ filler daily cap (200), tier stay bonus (35), dry-run drop thresholds, and SteveDesktop steward wake caps ($5 / 30 min)"*
- **Already in `control.db`:** `testing.testq.fill_cap = 200`, `testq.tier_stay_bonus = 35`, `testq.estimate_default_s = 900`, `testq.fill_dry_runs = 2`, `testq.fill_dry_retry_s = 259200`, `testq.fill_drop_rounds = 2`.
- **Outside `control.db`:**
  - `src/RimMandrake/Utils/testq/testq.py:125,229,233,885,957-958,1269,1611,1631` — `PROBE_S = 300`, `STALE_S = 300`, `HUNG_S = 9000`, `SITE_RETRY_S = 1800`, `ARCH_SILENT_S = 600`, `ARCH_BACKOFF_S = 1800`, `YIELD_GRACE_S = 180`, `DRIVER_SLACK_S = 120`, `HANG_GUARD_X = 10`.
  - `src/RimMandrake/Utils/testq/steward.py:50,71,78-86` — `STALE_HEARTBEAT` (`5 min`), `T+120 min` escalation rung, `30 min` wake threshold, `TESTQ_WAKE_BUDGET_USD = 5`, `TESTQ_WAKE_MAX_S = 2700`, `TESTQ_WAKE_RETRIES = 2`, off switch `QHOME/wake.stop` / `TESTQ_STEWARD_WAKE=0`.
- **Status:** **HALF-MIGRATED** (filler/tier policy in store; steward wake policy and `testq` backoff/hang constants in Python/env).
- **Disposition:** **MOVE TO STORE** (`testq.steward_wake.{enabled,after_min,budget_usd,max_s,retries}`, `testq.steward_escalate_min = 120`, `testq.arch_backoff_s`, `testq.site_retry_s`); **KEEP OUT** `HUNG_S`, `HANG_GUARD_X = 10`, `YIELD_GRACE_S` (technical hang guards tied to `time_budget.py:FACTOR = 10`; named disadvantage: lowering hang guards below 10x measured runtime causes false kills of valid slow RimWorld loads; cost is voided 15-minute live loads).

---

### Domain 8: Alarms, Ops-Watch, Deadman, Cadences & Disk Hygiene (Phrases 45–48)

#### Phrase 45: *"Change how stale ops_watch readings can get before alarming (45 min) or deadman sweep cadence (10 vs 15 min)"*
- **Already in `control.db`:** `role_schedule.ops_stale_s = 2700` (`45 min`), `slot_allocator.ops.stale_min = 45`.
- **Outside `control.db` (5-HOME DUPLICATE + LIVE CONFLICT):**
  - **5 homes for `45 min` ops_watch staleness:**
    1. `control.db`: `role_schedule.ops_stale_s = 2700`
    2. `control.db`: `slot_allocator.ops.stale_min = 45` (independent key in the same store — NOT aliased!)
    3. `src/RimMandrake/rimflow/role_launch.py:206` — `OPS_STALE_S = 45 * 60` (hardcoded fallback!)
    4. `src/RimMandrake/rimflow/alarm_routes.json` (`policy.status_max_age_min = 45`)
    5. `src/RimMandrake/rimflow/roles/operations.md:116` — `"older than 45 min"`
  - **Deadman cadence CONFLICT (`10 min` vs `15 min`):**
    - `src/RimMandrake/rimflow/testing_policy.json` — `params.ops.deadman_period_min.value = 10` (**CONFLICT!**)
    - `src/RimMandrake/Utils/systemd/rm-deadman.timer` — `OnCalendar=*:03/15` (`15 min`)
    - `src/RimMandrake/rimflow/roles/operations.md:36` & `skills/using-rimflow/SKILL.md:183` — both say `15 min`.
  - **Other deadman & ops_watch staleness limits outside store:**
    - `src/RimMandrake/Utils/deadman_check.py:59,64-65` — `LIMITS = {"ops_watch": 50 * 60, "dispatcher": 15 * 60}`, `MAX_PER_PASS = 10`, `FOLD_AT = 2`.
    - `src/RimMandrake/Utils/ops_watch.py:382-384,2631-2632,2772,3536,3925,4099,5764,5871` — `FRESH_WEEK_H = 6.0`, `FLAT_H = 3.0`, `BLIP_GRACE_MIN = 45`, `BLIP_DAY_FAILS = 3`, `UNTRIAGED_GRACE_S = 26*3600`, `QUEUE_STALL_MIN = 20.0`, `MATURATION_READING_MAX_AGE_S = 1800`, `LIST_READING_MAX_AGE_S = 3600`, `COMPOSE_MAX_AGE_S = 1000.0`.
    - `src/RimMandrake/Utils/codebase_now.py:58,61` — `STALE_S = 36 * 3600`, `TESTS_CACHE_S = 24 * 3600`.
    - `src/RimMandrake/rimflow/testing_policy.json` — `params.ops.ops_watch_period_min.value = 15` (unwired; `rm-metronome-sense.timer` runs every `60s`!).
- **Status:** **5-HOME DUPLICATE + 2 DIRECT CONFLICTS (`deadman 10 vs 15 min`; `ops_watch_period_min 15 min` vs `60s` metronome)**.
- **Disposition:** **CONSOLIDATE INTO STORE** (alias `slot_allocator.ops.stale_min` and `role_schedule.ops_stale_s` to one canonical `ops.status_max_age_min` key; wire `alarm_routes.json` and `role_launch.py` to it; delete stale `deadman_period_min` and `ops_watch_period_min` from `testing_policy.json`; move `deadman_check.py:LIMITS/MAX_PER_PASS/FOLD_AT` to store).

#### Phrase 46: *"Change incident escalation timings, relapse damping, and alarm chain (`alarm_routes.json`)"*
- **Already in `control.db`:** `role_schedule.no_handoff.{rering_s=[300,900,1800], escalate_after=3}`, `role_schedule.alarm_every_s = 21600`, `role_schedule.long_helper.alarm_after_s = 3600`, `mod_pipeline.idle_alarm_min = 60`, `mod_pipeline.stalled_min = 10`.
- **Outside `control.db`:**
  - `src/RimMandrake/rimflow/alarm_routes.json` (`policy`, 18 operational numbers!) — `ack_within_min=30`, `recover_min=60`, `sustain_min=60`, `event_quiet_min=420`, `relapse_h=6`, `tame_relapses=2`, `tame_window_h=24`, `min_step_min=15`, `status_max_age_min=45` (duplicate!), `runs_per_hour=2`, `owner_revisit_min=240`, `revisit_batch_min=30`, `revisit_quiet_max_min=1440`, `revisit_clock_slack_min=2`, `deep_read_local="07:00"`, `chain=["Operations:fresh","Operations:fresh","owner"]`, `ladder={"emergency":[45,60],"distressed":[60,240]}`.
  - `src/RimMandrake/rimflow/dispatcher.py:465,1312` — `NH_DEFAULTS = {"rering_s": [300, 900, 1800], "escalate_after": 3}` (**DUPLICATES** `role_schedule.no_handoff.*` in `control.db`!), `HOLD_ALARM_EVERY_S = 6 * 3600` (duplicates `role_schedule.alarm_every_s = 21600`!).
  - `src/RimMandrake/rimflow/dispatcher_schedule.json` — `alarm_worse` (`factor: 2` on 4 matches).
  - `src/RimMandrake/rimflow/handoff_routes.json` — `inbox_limit_h.default`, `conductor_reads_journal = false`.
  - `src/RimMandrake/Utils/ops_watch_rules.json` — **67 `targets`** + `band` (`baseline_days=7, k_sigma=3.0, min_points=20`), `run.n=8`, `silent.default_h=2`, `alarm.clear_passes`, `codex.stale_h=6`, `fleet_fit` (`short_window_h=3, slope_min_points=4, slope_min_span_h=1.5` — **DUPLICATES `slot_allocator.fit.*` in `control.db`!**), `accounts_fit` (`window_h=6`), `testing.close_after_h=24`, AND **6 direct duplicates of store/code values**:
    - `maturation.idle_owed_max_min > 60` (duplicates `mod_pipeline.idle_alarm_min = 60`)
    - `steve.invalid_streak >= 3` (duplicates `slot_allocator.ops.steve_invalid_streak = 3`)
    - `steve.unowned_stall_min > 30`, `steve.incident_unclaimed_min > 30`, `steve.idle_with_takeable_min > 30` (duplicate `slot_allocator.ops.steve_stall_min = 30` & `roles/operations.md:35`)
    - `testing.nothing_h_7d > 18` (duplicates `roles/operations.md:201`)
- **Status:** **MASSIVE DUPLICATION ACROSS `control.db`, `ops_watch_rules.json`, `alarm_routes.json`, AND `dispatcher.py`**.
- **Disposition:** **CONSOLIDATE INTO STORE** (all `alarm_routes.json:policy.*` scalar knobs; deduplicate `ops_watch_rules.json` targets that already have store keys by referencing the store key; delete `dispatcher.py:NH_DEFAULTS` & `HOLD_ALARM_EVERY_S`; unify `fleet_fit` with `slot_allocator.fit.*`). **KEEP OUT** the 88-row `alarm_routes.json:routes` regex routing table and 67-target `ops_watch_rules.json` structural metric definitions as JSON config (named disadvantage: complex pattern-matching route tables with regexes and prose `_why` explanations become unreadable and error-prone as flat SQLite rows; cost: broken regex escaping and loss of git-diffable review for routing rules — keep route structure in JSON while pulling shared scalar thresholds from `control.db`).

#### Phrase 47: *"Change disk-space alarm thresholds (210 GB brake / 420 GB pressure / 4 GB tmp / 80% tmp) and Transient/family retention (14 days / 7 days screenshots)"*
- **Already in `control.db`:** `slot_allocator.ops.disk_brake_free_gb = 210`, `slot_allocator.ops.disk_brake_total = 1`.
- **Outside `control.db` (MULTI-HOME DUPLICATES):**
  - `src/RimMandrake/Utils/ops_watch_rules.json` (`targets`):
    - `disk.root_free_gb < 210` (**DUPLICATES `slot_allocator.ops.disk_brake_free_gb = 210`!**)
    - `disk.root_free_gb < 420` (**DUPLICATES `scratch_reap.py:154` `PRESSURE_GB = 420.0`!**)
    - `disk.tmp_free_gb < 4` & `disk.tmp_used_pct > 80` (**DUPLICATES `scratch_reap.py:156-157` `TMP_PRESSURE_GB = 4.0`, `TMP_PRESSURE_PCT = 80.0`!**)
    - `disk.c_free_gb < 200`, `disk.d_free_gb < 200`, `disk.scratch_ok_age_h > 3`, `disk.whea_corrected_24h > 30`.
  - `src/RimMandrake/Utils/scratch_reap.py:145-168` — `FIXTURE_TTL_S = 86400`, `WALK_CAP = 3_000_000`, `DIRTY_CAP = 2 GiB`, `RESIDUE_CAP = 512 MiB`, `BUNDLE_CAP = 5 GiB`, `MENTION_DAYS = 7`, `PRESSURE_GB = 420.0`, `TMP_IDLE_H = 6.0`, `TMP_PRESSURE_GB = 4.0`, `TMP_PRESSURE_PCT = 80.0`, `TMP_PRESSURE_MARGIN_PCT = 10.0`, `TMP_PRESSURE_MARGIN_GB = 2.0`, `TMP_PRESSURE_IDLE_H = 1.0`, `COOLDOWN_MIN = 30`.
  - `src/RimMandrake/Utils/scratch_reap_sanity.json:1-3` — `start = {"refused_gb": 40, "root_disk_pct": 85}`, `end = {"rm_scratch_left": 8, "refused_gb": 25, "root_disk_pct": 80}`.
  - `src/RimMandrake/Utils/family_clean.py:61-78` — `AGE_D = 14.0`, `CLAUDE_AGE_D = 30.0`, `CLAUDE_RESIDUE_GB = 1.0`, `CHECK_MAX_AGE_H = 30.0`, `SHOT_YOUNG_H = 27.0`, `SHOT_BUDGET_B = 3 GiB`, `SHOT_AGE_D = 7.0`.
  - `CLAUDE.md:151` — `"A Transient file lives about 14 days"` (duplicates `family_clean.py:61` `AGE_D = 14.0`!).
  - `src/RimMandrake/Utils/artpipe/artpiped.py:308` — `DEFAULT_ARTSRC_PRUNE_DAYS = 14.0`.
  - `src/RimMandrake/Utils/family_clean.py:19` / `saves_prune.py` — debug saves `72 h`, backups `24 h`.
  - `skills/using-stevedesktop/SKILL.md:54` — `"fails under 20 GB free on C:"`.
- **Status:** **4-WAY DUPLICATE CLUSTER (`210 GB`, `420 GB`, `4 GB / 80% tmp`, `14 days`)**.
- **Disposition:** **CONSOLIDATE INTO STORE** (`disk.root_brake_free_gb`, `disk.root_pressure_free_gb`, `disk.tmp_pressure_free_gb`, `disk.tmp_pressure_pct`, `disk.c_free_gb`, `disk.d_free_gb`, `hygiene.transient_age_days`, `hygiene.screenshot_budget_gb`, `hygiene.screenshot_age_days`, `hygiene.artsrc_prune_days`, `hygiene.scratch_reap_sanity.*`).

#### Phrase 48: *"Change phone-alert (Pushover) dedupe windows (6h / 24h / 168h) and retry/expiry timers, or seat-dirt staleness (60 min)"*
- **Already in `control.db`:** None.
- **Outside `control.db`:**
  - `src/RimMandrake/Utils/pager_classes.json:2-35` — `HARDWARE_FAILURE.window_h = 24`, `ACCOUNT_SWITCH_FAILURE.window_h = 6`, `GOAL_SHOCK.window_h = 168`, `TEST.window_h = 0`, plus allowed `senders` per class.
  - `src/RimMandrake/Utils/pager.py:51-73` — `PRIORITY = 2`, `REAL_SOUND = "echo"`, `RETRY_S = 120`, `EXPIRE_S = 3600`, `HTTP_TIMEOUT_S = 20`, `WHY_MIN_WORDS = 4`.
  - `src/RimMandrake/Utils/seat_dirt.py:50-61` — `STALE_MIN = 60`, `SETTLE_MIN = 10`, `TIDY_LATE_MIN = 90`, `CONCEPT_SETTLE_MIN = 30`.
- **Status:** **OUTSIDE ONLY**.
- **Disposition:** **MOVE TO STORE** (`pager.classes.<CLASS>.window_h`, `pager.{priority,retry_s,expire_s}`, `seat_dirt.{stale_min,settle_min,concept_settle_min}`).

---

## Cross-Check Summary by File Class

To make sure the 48 phrases did not miss whole classes of files, here is the surface-level status across every file class scanned:

| File class | Count scanned | Clean / migrated? | Main outside-of-store tunables found |
|---|---|---|---|
| `control.db` (`./pipe settings`) | 286 keys / 17 roots | Partial | 6 unwired `testing.*` ghost keys; 2 internal duplicates (`slot_allocator.ops.stale_min` vs `role_schedule.ops_stale_s`; `slot_allocator.lent_accounts` vs `account_plan.steps`). |
| `src/RimMandrake/rimflow/*.json` | 35 files (non-fixture) | **No** | `dispatcher_schedule.json` (all 4 role caps/models/schedules + `codex_stop_week_left_pct`), `list_dispatch.json` (`claude_pause`, `codex_lane.{climb,gemini,whole_first}`, `sonnet_if_check_regex`), `maturation_dispatch.json` (3 models, `game_instances`), `red_dispatch.json` (`opus_if.*`), `run_rules.json` (`pilot_after_live_fails=2`, `warm_clones=3`, `run_max_s`), `alarm_routes.json` (`policy.*` 18 numbers), `close_gate_rules.json`, `showcase_rules.json`, `surprise_rules.json`, `testpilot_reload_rule.json`, `modledger.json` (`backfill_reader`), `owner_pause.json`, `testing_policy.json` (unmigrated `.value` rows + deadman conflict), `dispatcher_schedule.json.pre-store` (stale backup). |
| `src/RimMandrake/Utils/*.json` | 12 config JSONs | **No** | `ops_watch_rules.json` (67 targets incl. 6 store/code duplicates + `fleet_fit`/`band`/`silent`), `slot_rules.json` (`seats`, `enforce_seats`), `load_policy.json` (full/minimal load deadlines), `game_health_thresholds.json`, `pager_classes.json`, `scratch_reap_sanity.json`. |
| Pipeline Python (`rimflow/`, `Utils/`, `.claude/hooks/`) | 1,519 non-test `.py` files (core 100+ inspected in depth) | **No** | `seat_restart.py:DEFAULTS` (7 conflicts + 17 unmigrated keys), `effort.py` (effort/rung/step-order tables), `agent_runner.py:84` (`>90%` Codex gate), `art_eval/policy.py:52` & `auto_judge.py:70` (`3` rounds bypassing store), `run_mutation.py:878` (`workers=6` bypassing store), `block_card_when_he_is_away.py:37` (`AWAY_S=1200` bypassing store), `maturation.py` (`JUDGE_MODELS`/`LIVE_MODELS`), `coverage_judge.py` (`BUDGET_USD=8`, `MODEL="opus"`), `fresh_read_beside.py` (`READER_MODEL`), `testpilot_route.py` (`STREAK=3`), `conductor_measure.py` (`HARD_LINE=400000`), `scratch_reap.py`, `scratch_clone.py`, `family_clean.py`, `deadman_check.py`, `treecheck_slots.py`, `publish.py`, `run_selftests.py`, `artpiped.py`, `stop_resume.py`, `role_launch.py`, `dispatcher.py`. |
| Systemd units (`Utils/systemd/`, `infrastructure/stevedesktop/`) | 40+ unit pairs | **Partial** | `mutation-nightly.service` hardcodes `--workers 6` (bypasses `testing.mutation.workers`); `rm-deadman.timer` (`15m`) conflicts with `testing_policy.json` (`10m`); timer cadences & `MemoryMax` slices stay outside store with named disadvantage. |
| Guiding docs (`CLAUDE.md`, `standing_rulings.md`, `delegation_policy.md`, `CHARTER.md`, `Agent_Policy.md`, `CONDUCTOR.md`, `2026-11-13-maturation-pipeline.md`) | 7 active docs | **No** | `CLAUDE.md` (`one blind round`, `3 non-pass runs`, `fresh Opus judge`, `1%–3%`, `14 days`), `standing_rulings.md` (`one blind round`, `1%–3%`, `line + 2%`, `fresh Opus judge`), `delegation_policy.md` (`20 minutes`, `three rounds`, `two UNSUREs`), `CHARTER.md` (`3 non-pass runs`), `Agent_Policy.md` (entire Claude-only model ladder + stale `slot_rules.json` pointer + `maxTurns 2500`). |
| Agent defs & Role pages (`.claude/agents/*.md`, `rimflow/roles/**/*.md`) | 40 files | **No** | `.claude/agents/rm-*.md` (6x `model:`, `maxTurns:`, `autoCompactWindow: 150000` + `3 non-pass runs`), `roles/runner_options.md` (`>90%`), `roles/operations.md` (`sonnet`, `07:30/19:30`, `45 min`, `30 min`, `18 h/wk`, `3 runs / 7 days`), `roles/conductor_cards/{account_switch,scheduled_check}.md` (`15%` system warning), `roles/builder.md` (`Opus`, `3 non-pass runs`, `50 min`), `roles/conductor_restart.md` (`10 min`, `3 rounds`, `5 min`, `held_tell_s 600`), `roles/outside_reviewer.md` (`7 days`), `roles/designer*.md` (`Claude`, `Codex or Fable`, `2 rounds`). |
| Skills (`skills/*/SKILL.md`) | 36 files | **No** | `effort-high/SKILL.md` & `effort-medium/SKILL.md` (self-contradictory `low` vs `medium`), `rimbridge/SKILL.md` & `using-rimflow/SKILL.md` (`20 min` OWNER hold), `rimworld-art-evaluation/SKILL.md` (`Opus`, `three rounds`, `two UNSUREs`, `1 Opus helper / 3 total`), `rimworld-review-sheets/SKILL.md` (`Opus`, `three rounds`), `rimflow-operations/SKILL.md` (`1%`, `20 min`, `15 min`, `3 days`). |

---

## Conflicts & Redundancies Register (Conflicts First)

### A. Direct Live Conflicts (13 Confirmed)

| # | Conflict | Home 1 (Live Value) | Home 2 / Home 3 (Conflicting Value) | Runtime Impact |
|---|---|---|---|---|
| **C1** | **Codex weekly leave line (3-way)** | `control.db` `account_plan.steps`: `codex.T29 = 0%` (standing `25%`) | `src/RimMandrake/rimflow/dispatcher_schedule.json:300` `codex_stop_week_left_pct = 25` (live in `role_launch.py:454`); `src/RimMandrake/Utils/agent_runner.py:84` `> 90% used` (**10% left**); `roles/runner_options.md:8` (`>90%`) | `DesignerCodex` halts at 25% even during a 0% reset-day drain; `agent_runner.py` allows burning past the 25% standing reserve down to 10%! |
| **C2** | **Test Pilot failure streak (`2` vs `3`)** | `src/RimMandrake/rimflow/run_rules.json:8` `pilot_after_live_fails = 2` (live in `maturation_autonomy.py:1294`) | `src/RimMandrake/rimflow/testpilot_route.py:44` `STREAK = 3`; `CLAUDE.md:185,272`; `CHARTER.md:126`; `roles/builder.md:22,352`; `.claude/agents/rm-testpilot.md:3` | Stage 6 live road-back escalates to Fable Test Pilot after 2 fails, while `rimflow pilot` and every doc say 3. |
| **C3** | **Conductor restart `grace_s` & `quiet_s`** | `control.db` `role_schedule.seat_restart.bench.grace_s = 20`, `quiet_s = 20` | `src/RimMandrake/rimflow/seat_restart.py:91` `DEFAULTS`: `grace_s = 120`, `quiet_s = 30` | Any fallback or unconfigured seat silently waits 6x longer (`120 s` vs `20 s`). |
| **C4** | **Conductor `hold_ceiling_tokens` (`600k` vs `400k`)** | `control.db` `role_schedule.seat_restart.bench.hold_ceiling_tokens = 600000` | `src/RimMandrake/rimflow/seat_restart.py:105` `DEFAULTS["hold_ceiling_tokens"] = 400_000` | Fallback kills a held Conductor window 200k tokens early. |
| **C5** | **Conductor hard/quiet/busy restart defaults** | `control.db`: `backstop_hard_tokens = 400000`, `backstop_quiet_tokens = 250000`, `backstop_busy = true`, `backstop_human_idle_s -> 1200` | `src/RimMandrake/rimflow/seat_restart.py:98-112` `DEFAULTS`: `0`, `0`, `False`, `0`; `reset_mode.py:4` says `200k` | Fallback disables hard/quiet/busy backstops completely; `reset_mode.py` advertises obsolete `200k`. |
| **C6** | **Deadman timer cadence (`10 min` vs `15 min`)** | `src/RimMandrake/Utils/systemd/rm-deadman.timer`: `OnCalendar=*:03/15` (`15 min`); `roles/operations.md:36`; `skills/using-rimflow/SKILL.md:183` | `src/RimMandrake/rimflow/testing_policy.json`: `params.ops.deadman_period_min.value = 10` | Policy JSON disagrees with actual systemd timer by 50%. |
| **C7** | **Ops-watch cadence (`15 min` vs `60 s` metronome)** | `src/RimMandrake/Utils/systemd/rm-metronome-sense.timer`: `OnUnitInactiveSec=60s` | `src/RimMandrake/rimflow/testing_policy.json`: `params.ops.ops_watch_period_min.value = 15` | Policy JSON reflects pre-metronome 15-min timer. |
| **C8** | **Gemini vs Codex priority order** | `control.db` `ticket_lane.codex_lane.gemini_first = true` (Gemini first) | `src/RimMandrake/rimflow/effort.py:164` `STEP_ORDER = ("codex", "gemini", "claude")` (Codex first) | Initial dispatch prefers Gemini, but stuck-job climb reverses priority to Codex first. |
| **C9** | **Steven lent-account rules (internal store conflict)** | `control.db` `account_plan.steps`: `steven.T30 = 5%` + Mon–Wed stepped ramp (`52->30->20->10%`, `<=48h` since or `<=62h` to reset) | `control.db` `slot_allocator.lent_accounts.steven`: `floor_pct_left=10`, `max_used_by_us_pct=48`, `prefer_start_of_week_h=48`, stale `off_limits_through=2026-10-28` | Two contradictory policies for Steven coexist inside `control.db` itself, plus `dispatcher_schedule.json:account_pick.lent_rules` points to `slot_rules.json` which no longer holds them. |
| **C10** | **Conductor default effort (`low` vs `medium`)** | `src/RimMandrake/rimflow/effort.py:47` `WINDOWS = {"bench": "medium", "conductor": "medium"}`; `skills/effort-high/SKILL.md:12`; `skills/effort-medium/SKILL.md:13` | `skills/effort-high/SKILL.md:3` & `skills/effort-medium/SKILL.md:3`: `"(the Conductor window and Fable helpers, which start at low effort)"` | Skill descriptions contradict their own body and `effort.py`. |
| **C11** | **Slot-rules home in `Agent_Policy.md`** | `control.db` `slot_allocator.*` (51 keys) | `infrastructure/agents/Agent_Policy.md:90`: `"The numbers are in src/RimMandrake/Utils/slot_rules.json"` (`slot_rules.json` has zero numbers left!) | Directs operators/agents to an empty file. |
| **C12** | **Held mods home in `gemini_worker.py`** | `control.db` `owner_holds.mods` | `src/RimMandrake/rimflow/gemini_worker.py:217` `HELD_MODS_REL = "src/RimMandrake/rimflow/mod_owner_hold.json"` (`mod_owner_hold.json` is empty after migration!) | Work Desktop worker's local hold-path reference points at an emptied legacy JSON file. |
| **C13** | **AFK 20-min card hook vs `control.db`** | `control.db` `slot_allocator.presence.afk_min = 20` (mutable via `./pipe set`) | `.claude/hooks/block_card_when_he_is_away.py:37` `AWAY_S = 1200` (static constant, never reads store) | Latent conflict: any `./pipe set slot_allocator.presence.afk_min <N>` immediately diverges from the card-blocking hook. |

### B. Unwired ("Ghost") Control-Store Keys (6 Confirmed)

Changing any of these 6 keys via `./pipe set` writes `control.db` cleanly while **zero non-test Python consumers read them**:

| Store Key (Live Value) | Hardcoded Consumer(s) Actually Controlling Runtime |
|---|---|
| `testing.art_eval.regen_rounds_before_escalate = 3` | `src/RimMandrake/Utils/art_eval/policy.py:52` (`"max_regen_rounds": 3`); `src/RimMandrake/Utils/art_eval/auto_judge.py:70` (`ROUND_CAP = 3`) |
| `testing.mutation.workers = 6` | `src/RimMandrake/Utils/mutation/run_mutation.py:878` (`--workers`, default `6`); `infrastructure/stevedesktop/mutation/mutation-nightly.service` (`--workers 6`) |
| `testing.selftest.slow_test_flag_s = 120` | Unenforced (comment only at `src/RimMandrake/Utils/run_selftests.py:79`) |
| `testing.mutation.max_full_runs_per_target_per_week = 1` | Zero runtime readers in `run_mutation.py` or `ops_watch.py` |
| `testing.code_review.full_review_quiet_hours = 12` | Zero runtime readers in `code_review_status.py` or `quiet_scan.py` |
| `testing.gpt_review.max_rounds_before_conditional_pass = 3` | Zero runtime readers in `gpt_consult.py` or `gpt_consult_rounds.py` |

### C. High-Risk Exact Duplicates Across Multiple Homes

| Tunable (Current Value) | All Active Homes Found |
|---|---|
| **Canary: Conductor soft context backstop (`110000`)** | `control.db` (`role_schedule.seat_restart.bench.backstop_ctx_tokens`), `seat_restart.py:92` (`DEFAULTS`), `reset_mode.py:4` (`110k`), `dispatcher_schedule.json.pre-store:53` |
| **Conductor hard context line (`400000`)** | `control.db` (`backstop_hard_tokens`), `conductor_measure.py:30` (`HARD_LINE = 400000`), `dispatcher_schedule.json.pre-store:53` |
| **Ops-watch staleness (`45 min` / `2700 s`) — 5 homes** | `control.db` `role_schedule.ops_stale_s = 2700`, `control.db` `slot_allocator.ops.stale_min = 45` (unaliased!), `role_launch.py:206` (`OPS_STALE_S = 2700`), `alarm_routes.json` (`status_max_age_min = 45`), `roles/operations.md:116` (`45 min`) |
| **AFK / Owner-presence (`20 min` / `1200 s`) — 6 homes** | `control.db` (`slot_allocator.presence.afk_min = 20` + 3 aliases), `.claude/hooks/block_card_when_he_is_away.py:37` (`AWAY_S = 1200`), `.claude/hooks/block_agent_over_slots.py:69` (`20`), `delegation_policy.md:64`, `skills/rimbridge/SKILL.md:85`, `skills/using-rimflow/SKILL.md:355-356` |
| **Blind rounds per mod version (`1`) — 4 homes** | `control.db` (`mod_pipeline.blind_cycles_per_version = 1`), `CLAUDE.md:329-337`, `standing_rulings.md:939-946,981`, `design/specs/2026-11-13-maturation-pipeline.md:718` |
| **Disk brake & tmp pressure (`210 GB`, `420 GB`, `4 GB`, `80%`)** | `control.db` (`slot_allocator.ops.disk_brake_free_gb = 210`), `ops_watch_rules.json` (`targets`: `210`, `420`, `4`, `80`), `scratch_reap.py:154-157` (`420.0`, `4.0`, `80.0`) |
| **SteveDesktop stall & invalid streak (`30 min`, `3`)** | `control.db` (`slot_allocator.ops.steve_stall_min = 30`, `steve_invalid_streak = 3`), `ops_watch_rules.json` (`targets`: `30`, `30`, `30`, `3`), `roles/operations.md:35` (`30 min`) |
| **Mod idle owed alarm (`60 min`)** | `control.db` (`mod_pipeline.idle_alarm_min = 60`), `ops_watch_rules.json` (`maturation.idle_owed_max_min > 60`) |
| **Dispatcher no-handoff & hold alarm (`[300,900,1800]`, `3`, `21600`)** | `control.db` (`role_schedule.no_handoff.*`, `role_schedule.alarm_every_s`), `dispatcher.py:465` (`NH_DEFAULTS`), `dispatcher.py:1312` (`HOLD_ALARM_EVERY_S`) |
| **Designer run cap (`4000000`) & daily chain (`8`)** | `dispatcher_schedule.json:275,279,311,315`, `designer_stage.py:70` (`DEFAULT_CAP = 4000000`), `role_launch.py:3036` (`CHAIN_MAX_PER_DAY = 8`) |
| **Work Desktop Gemini slots (`4`)** | `control.db` (`ticket_lane.gemini_desktop_max_live = 4`), `gemini_worker.py:247` (`DEFAULT_SLOTS = 4`) |
| **Sonnet check regex (`^cmd:.*(selftest_\|_accept\.py)`)** | `list_dispatch.json:363`, `codex_lane.py:53` (`DEFAULT_RX`) |
| **Nightly sweep hour (`03:00` / `3`) — 3 homes** | `rm-selftests-nightly.timer` (`03:00:00`), `testing_policy.json` (`nightly_full_hour_local = 3`), `red_dispatch.py:77` (`NIGHT_START_H = 3`) |
| **Per-test timeout (`6000 s`)** | `run_selftests.py:83` (`PER_TEST_TIMEOUT_S = 6000`), `testing_policy.json` (`per_test_timeout_s = 6000`) |
| **Fleet burn fit window (`3h`, `4 pts`, `1.5h`)** | `control.db` (`slot_allocator.fit.*`), `ops_watch_rules.json` (`fleet_fit.*`) |
| **Transient retention (`14 days`)** | `family_clean.py:61` (`AGE_D = 14.0`), `CLAUDE.md:151` (`about 14 days`), `artpiped.py:308` (`DEFAULT_ARTSRC_PRUNE_DAYS = 14.0`) |
| **Subagent auto-compact (`150000` / `150k`) — 8 homes** | All 6 `.claude/agents/rm-*.md` (frontmatter + body), `.claude/rm_agent_shared_block.md:2`, `.claude/hooks/block_unbounded_agent.py:7,27` |
| **Account-end lines (`1%–3%`, `line + 2%`) & `15%` system warn** | `control.db` (`account_plan.numbers.*`), `account_plan.py:52-65`, `CLAUDE.md:95`, `standing_rulings.md:292-294,783`, `roles/conductor_cards/{account_switch,scheduled_check}.md` (`15%`) |

---

## Top 10 Ranked Consolidations

Ranked by **(1) active live conflict / silent bypass severity**, **(2) frequency of owner steering phrases hit**, and **(3) blast radius of leaving the split unfixed**:

### Rank 1 — Unify All Provider & Model Routing Switches into `control.db`
- **Why #1:** Answering the user's #1 example (*"I want you to predominantly use Gemini now"*) currently fails across **14+ outside homes**. Active switches (`claude_pause`, `codex_lane.{gemini,whole_first,climb}`), model selections (`maturation_dispatch.json`, `red_dispatch.json`, `dispatcher_schedule.json`), hardcoded Claude-only allowlists (`maturation.py:JUDGE_MODELS/LIVE_MODELS`), and climb order (`effort.py:STEP_ORDER`) all bypass or contradict `control.db`.
- **Files to consolidate:** `list_dispatch.json` (`claude_pause`, `codex_lane.*`, `sonnet_if_check_regex`), `maturation_dispatch.json` (`model`, `ingame_model`, `steward_model`), `maturation_dispatch.py:241` (`DEFAULT_BUILD_PROVIDER`), `maturation.py:4146,5474`, `red_dispatch.json` (`opus_if.*`), `effort.py:164` (`STEP_ORDER`), `codex_lane.py:50,53`, `fresh_read_beside.py:32`, `gemini_lane.py:17`, `coverage_judge.py:91`, `set_down_judge.py:36`, `look_judge_calibration.py:63`, `tweak.py:514-515`.
- **Target store keys:** `ticket_lane.claude_pause.*`, `ticket_lane.codex_lane.{gemini,whole_first,climb}`, `router.climb_step_order`, `router.gemini_default_model`, `mod_pipeline.{build_model,ingame_model,steward_model,allowed_judge_models,allowed_live_models}`, `review.{fresh_reader_provider,fresh_reader_model,lander_model}`, `judge.default_model`.

### Rank 2 — Eliminate the 3-Way Codex Leave-Line Conflict & Dual Steven Protection
- **Why #2:** Directly protects real account quota and prevents silent violation of owner account orders. Three live systems enforce three different Codex leave lines (`0%`/`25%` in `control.db`, static `25%` in `dispatcher_schedule.json:300` -> `role_launch.py:454`, and hardcoded `10%` in `agent_runner.py:84`), while `slot_allocator.lent_accounts` contradicts `account_plan.steps` for `steven`.
- **Files to consolidate:** `src/RimMandrake/Utils/agent_runner.py:84-89`, `src/RimMandrake/rimflow/role_launch.py:451-459`, `src/RimMandrake/rimflow/dispatcher_schedule.json:300` + `account_pick.lent_rules`, `src/RimMandrake/rimflow/roles/runner_options.md:8`, `src/RimMandrake/rimflow/roles/conductor_cards/{account_switch,scheduled_check}.md` (`15%`), and retire `slot_allocator.lent_accounts` in `control_settings.py`.
- **Target store keys:** Single source of truth in `account_plan.steps` (queried via `./acct can-use codex` / `account_plan.py`) + `account_plan.numbers.system_warn_pct = 15`.

### Rank 3 — Move All Role Quotas, Schedules, and Token/USD Caps Out of `dispatcher_schedule.json`
- **Why #3:** Directly answers *"change the allowed quota for each step of the pipeline"*. `dispatcher_schedule.json` still holds every role's `run_token_cap`, `daily_token_cap`, `quick_token_cap`, `economy_token_cap`, `incident_token_cap`, `run_budget_usd`, `chain_max_per_day`, `alarm_runs_per_day`, `run_max_s`, `runs_local`, and `model_by_mode`, with duplicates in `designer_stage.py:70`, `role_launch.py:103,141,3036`, `coverage_judge.py:92,94`, `spend_lines.py:39,43`, `modledger.json:246`, and `dispatcher_schedule.json.pre-store`.
- **Files to consolidate:** `dispatcher_schedule.json`, `dispatcher_schedule.json.pre-store` (delete), `designer_stage.py:70-71,2509`, `role_launch.py:102-107,141,204,3036`, `coverage_judge.py:92,94`, `spend_lines.py:39,43`, `modledger.json:245-247`, `roles/operations.md:56,63,65`.
- **Target store keys:** `role_schedule.roles.<name>.{model,model_by_mode,run_token_cap,daily_token_cap,run_budget_usd,chain_max_per_day,run_max_s,runs_local}`, `coverage.{budget_usd,reader_budget_usd}`, `mod_pipeline.spend_lines.{margin,floor_runs}`.

### Rank 4 — Strip Conflicting Fallbacks in `seat_restart.py:DEFAULTS` & Unify Conductor Context Lines (Canary `110000`)
- **Why #4:** Resolves **4 direct live conflicts** (`grace_s 120 vs 20`, `quiet_s 30 vs 20`, `hold_ceiling_tokens 400k vs 600k`, `backstop_hard/quiet/busy/human_idle 0/False vs live values`), kills the `110_000` canary duplicate, wires `conductor_measure.py:30` (`HARD_LINE = 400000`), fixes `reset_mode.py:4` (`200k` -> store pointer), deletes `dispatcher_schedule.json.pre-store`, and migrates the 8 operator-facing unmigrated `seat_restart.py` timers (`held_tell_s`, `hold_alarm_s`, `backstop_hard_stuck_s`, `SHARD_ROUNDS`, `SHARD_RETRY_S`, etc.).
- **Files to consolidate:** `seat_restart.py:91-124,3095-3096`, `conductor_measure.py:30`, `reset_mode.py:4`, `dispatcher_schedule.json.pre-store`, `roles/conductor_restart.md:41-60`.
- **Target store keys:** Existing `role_schedule.seat_restart.bench.*` + new `role_schedule.seat_restart.bench.{held_tell_s,hold_alarm_s,backstop_hard_stuck_s,shard_rounds,shard_retry_s,max_claims}`.

### Rank 5 — Wire the 6 Unwired ("Ghost") `testing.*` Store Settings & Fix Deadman Conflict
- **Why #5:** A control-store key that accepts `./pipe set` and silently does nothing is worse than no key at all. Wiring `art_eval` (`policy.py:52`, `auto_judge.py:70`) to `testing.art_eval.regen_rounds_before_escalate` and `run_mutation.py:878` / `mutation-nightly.service` to `testing.mutation.workers`, plus resolving the 4 remaining unwired `testing.*` keys and fixing `testing_policy.json` (`deadman_period_min 10 vs 15`, `ops_watch_period_min 15 vs 60s`, `nightly_full_hour_local` vs `red_dispatch.py:77`), restores truthfulness of the entire `testing.*` root.
- **Files to consolidate:** `Utils/art_eval/policy.py:52`, `Utils/art_eval/auto_judge.py:70`, `Utils/mutation/run_mutation.py:878`, `infrastructure/stevedesktop/mutation/mutation-nightly.service`, `Utils/run_selftests.py:79,83`, `rimflow/red_dispatch.py:77`, `rimflow/testing_policy.json`.
- **Target store keys:** Existing `testing.*` keys + `testing.mutation.score_bar`, `testing.art_eval.unsure_escalate_count`.

### Rank 6 — Wire the AFK Card Hook & Reconcile All Protected Guiding Docs / Skills to `control.db`
- **Why #6:** `.claude/hooks/block_card_when_he_is_away.py:37` (`AWAY_S = 1200`) silently ignores `slot_allocator.presence.afk_min`, and protected guiding docs (`CLAUDE.md`, `standing_rulings.md`, `delegation_policy.md`, `Agent_Policy.md`) plus skills (`rimbridge`, `using-rimflow`, `rimworld-art-evaluation`, `effort-high`, `effort-medium`) still carry hardcoded `20 minutes`, `one blind round`, `three rounds`, `1%–3%`, `slot_rules.json`, and self-contradictory `low`/`medium` effort statements.
- **Files to consolidate:** `.claude/hooks/block_card_when_he_is_away.py:37`, `.claude/hooks/block_agent_over_slots.py:69`, `CLAUDE.md:95,123,151,185,272,329-337`, `standing_rulings.md:234,292-294,783,939-946,981`, `delegation_policy.md:64,112`, `Agent_Policy.md:90`, `skills/{effort-high,effort-medium,rimbridge,using-rimflow,rimworld-art-evaluation,rimworld-review-sheets}/SKILL.md`.
- **Target store keys:** Existing `slot_allocator.presence.afk_min`, `mod_pipeline.blind_cycles_per_version`, `testing.art_eval.regen_rounds_before_escalate`, `account_plan.numbers.*`.

### Rank 7 — Resolve the Test Pilot `2 vs 3` Conflict & Retire `run_rules.json` + `owner_pause.json`
- **Why #7:** `run_rules.json` and `owner_pause.json` are the last two live config remnants of the retired Relentless tick. `run_rules.json:8` (`pilot_after_live_fails = 2`) directly conflicts with `testpilot_route.py:44` (`STREAK = 3`) and 6 docs; `run_rules.json` also hides `warm_clones = 3`, `run_max_s = 3600`, `model = "opus"`, and `live.*_max_s`. Moving these into `control.db` lets both legacy files be deleted cleanly.
- **Files to consolidate:** `run_rules.json`, `owner_pause.json`, `testpilot_route.py:44`, `maturation_autonomy.py:1288-1294`, `run_store.py:33,769`, `proof_lint.py:21`, `surprise_rules.json`, `testpilot_reload_rule.json`, `CLAUDE.md:185,272`, `CHARTER.md:126`, `roles/builder.md:22,352`, `.claude/agents/rm-testpilot.md:3`.
- **Target store keys:** `testpilot.streak_non_pass`, `testpilot.live_fail_streak`, `clone_pool.warm_clones`, `live_proof.{proof_max_s,plan_max_s,gate_plan_max_s}`, `testpilot.surprise.*`, `testpilot.reload.*`.

### Rank 8 — Deduplicate `ops_watch_rules.json`, `alarm_routes.json:policy`, `dispatcher.py`, and Disk-Hygiene Thresholds
- **Why #8:** Eliminates the **5-home** `45 min` ops-staleness duplicate (`role_schedule.ops_stale_s`, `slot_allocator.ops.stale_min`, `role_launch.py:206`, `alarm_routes.json`, `roles/operations.md:116`), the **6** `ops_watch_rules.json` targets that duplicate `control.db` (`60 min` idle, `210 GB` disk, `3` invalid streak, `30 min` Steve stall) or `scratch_reap.py` (`420 GB`, `4 GB / 80% tmp`), `dispatcher.py:NH_DEFAULTS`/`HOLD_ALARM_EVERY_S`, and the 18 scalar policy knobs in `alarm_routes.json:policy`.
- **Files to consolidate:** `Utils/ops_watch_rules.json`, `rimflow/alarm_routes.json` (`policy` block), `rimflow/dispatcher.py:465,1312`, `rimflow/role_launch.py:206`, `Utils/scratch_reap.py:154-160`, `Utils/scratch_reap_sanity.json`, `Utils/family_clean.py:61-78`, `Utils/deadman_check.py:59,64-65`, `roles/operations.md:35,116,201`.
- **Target store keys:** Single canonical `ops.status_max_age_min` (alias old keys), `disk.{root_brake_free_gb,root_pressure_free_gb,tmp_pressure_free_gb,tmp_pressure_pct,c_free_gb,d_free_gb}`, `hygiene.{transient_age_days,screenshot_age_days,screenshot_budget_gb}`, `alarm_policy.*`.

### Rank 9 — Move Effort Tables (`effort.py`) & Judge/Review Escalation Caps into `control.db`
- **Why #9:** The user has changed Fable/Conductor/Messenger effort levels multiple times by chat/card (`effort.py:6-13,42-47`), causing immediate prose drift in `skills/effort-*/SKILL.md`. Likewise, `refusal_contract.py` (`CLAUSE_REPAIR_AT = 3`, `ITEM_ALARM_AT = 4`), `maturation_now.py` (`CYCLE_ALARM = 3`), `close_gate_rules.json`, `showcase_rules.json`, and `work_bundle.py:SAVE_FRACTION = 0.5` are operational tuning knobs currently requiring Python or JSON edits.
- **Files to consolidate:** `effort.py:28-51,153-164`, `refusal_contract.py:204-205`, `maturation_now.py:690`, `close_gate_rules.json`, `showcase_rules.json`, `work_bundle.py:1348,1352`, `skills/effort-*/SKILL.md`.
- **Target store keys:** `effort.{tier_defaults,tier_floors,windows,ladder_top}`, `refusal_contract.{clause_repair_at,item_alarm_at}`, `close_gate.*`, `designer.showcase.*`, `context.bundle_save_fraction`.

### Rank 10 — Consolidate Machine Concurrency, Clone Pool, Publish Slots, TestQ Steward & Pager Windows
- **Why #10:** Closes the remaining operational scatter across machine-level controls: Work Desktop `gemini_worker.py:247` (`DEFAULT_SLOTS = 4` vs `ticket_lane.gemini_desktop_max_live`), `gemini_worker.py:217` (stale `mod_owner_hold.json`), `slot_rules.json` (`seats`, `enforce_seats`), `scratch_clone.py` (`POOL_MAX_CLONES = 16`, `POOL_IDLE_S = 3600`), `treecheck_slots.py` (`SLOTS = 2`, `IDLE_FLOOR = 0.45`, `MEM_*`), `publish.py` (`TEXT_TREES = 4`, `SMALL_LANE_MAX = 20`), `testq/steward.py` (`TESTQ_WAKE_BUDGET_USD = 5`, `30 min`), `load_policy.json`, `pager_classes.json`, and `seat_dirt.py`.
- **Files to consolidate:** `gemini_worker.py:217,226-247`, `codex_lane.py:93-94`, `Utils/slot_rules.json`, `Utils/scratch_clone.py:457-465`, `Utils/treecheck_slots.py:52,75-83`, `Utils/publish.py:2096,2100`, `Utils/testq/steward.py:50,71-86`, `Utils/load_policy.json`, `Utils/pager_classes.json`, `Utils/seat_dirt.py:50-61`.
- **Target store keys:** `slot_allocator.{seats,enforce_seats}`, `clone_pool.{max_clones,idle_s}`, `publish.{treecheck_slots,text_trees,small_lane_max,idle_floor}`, `testq.steward_wake.*`, `pager.classes.*.window_h`, `seat_dirt.*`.

---

## Dispositions Kept Out of the Control Store (Named Disadvantage + Cost)

Per the user's burden-of-proof rule, **only** the items below stay outside `control.db`, each with a concrete disadvantage and cost:

| Item / File | Named Real Disadvantage of Moving to `control.db` | Concrete Cost if Moved | Recommended Home |
|---|---|---|---|
| **`.claude/agents/rm-*.md` YAML frontmatter (`model`, `maxTurns`, `autoCompactWindow`)** | Claude Code reads `.claude/agents/*.md` statically from disk at session startup without calling Python/SQLite. | Broken agent definitions or hidden drift unless a code-gen daemon rewrites tracked repo files on every `./pipe set`. | Keep in `.claude/agents/*.md`; remove duplicate prose literals (`150k`, `2500`) from `Agent_Policy.md` and `block_unbounded_agent.py`. |
| **Systemd timer cadences & cgroup `MemoryMax` (`Utils/systemd/*.timer`, `*.slice`)** | Linux `systemd --user` schedules timers and enforces kernel cgroup memory limits natively from unit files; it cannot query SQLite. | `./pipe set` would succeed while systemd keeps running the old schedule/OOM limit until units are regenerated and `daemon-reload` runs. | Keep in `Utils/systemd/` (and remove conflicting prose/JSON copies like `testing_policy.json:deadman_period_min`). |
| **Work Desktop local `STOP` / `STOP_WORKER` / `hands_off.txt` files (`gemini_worker.py:209-212`)** | Work Desktop has no direct read access to Archmagi's SQLite `control.db` during SSH/Tailscale outages. | Loss of an offline local kill switch for a runaway remote worker during a network partition. | Keep as local emergency brake on Work Desktop; mirror store holds via the door snapshot. |
| **`alarm_routes.json:routes` (88 regex rows) & `ops_watch_rules.json` metric schema** | Complex multi-field regex routing tables and metric-collector schemas with prose `_why` explanations lose git-diff reviewability and type safety as flat KV rows. | Broken regex escaping, untestable routing regressions, and loss of PR-level auditability. | Keep structural route tables in JSON; reference `control.db` keys for all scalar numeric thresholds inside them. |
| **External model-price & availability catalogs (`MODEL_PRICES` in `~/dev/Lodestar/sync/models.json`, `GEMINI_MODEL_COST_USD`, `KNOWN_*_MODELS`)** | Vendor pricing and CLI-supported model IDs are external facts shared across repos, not operator knobs. | Editing a price or fake model ID in `control.db` corrupts weighted-token accounting across the fleet or causes 100% launch failures. | Keep in canonical shared catalog JSON (`models.json`). |
| **Measured empirical calibrations (`coverage_judge.py:JUDGE_P90_TOKENS=684906`, `modledger.json:chars_per_token=1.8`, `legibility_thresholds.json`, `run_mutation.py:BASELINE_S`)** | These are measured statistical baselines from corpora/runs, not steering policies. | Exposing a measurement as a knob invites ad-hoc hand-tuning that invalidates downstream anomaly/sizing math without re-measurement. | Keep versioned with their measurement date and evidence in code/JSON. |
| **Protocol/IPC micro-timings & safety invariants (`RESUME_WARM_S=3300`, `load_policy.json:kill_on_deadline=false`, `time_budget.py:FACTOR=10`, `seat_restart.py:now_quiet_s=3 / TELL_RING_HOLD_S=60 / FALLBACK_GRACE_S=200`, `account_plan.py` crash-only floor fallback, `modledger.json:standard` wire schema)** | Hard-coupled to external API cache TTLs (1 h), tmux/doorbell 3 s poll loops, crash safety when `control.db` is unreadable, or JSONL wire compatibility. | Raising `RESUME_WARM_S > 3600` silently triggers 10x prompt-cache misses; shrinking IPC waits causes double-relaunch races; toggling `kill_on_deadline` kills healthy 599-mod loads; altering JSONL byte caps breaks replay parsers. | Keep versioned in code/JSON with explicit danger comments (and assert parity for crash fallbacks via selftest). |

---

## What Could Not Be Read / Unsearched Scope

An unsearched place is **not** counted as clean. The following locations were **not** read in this census and remain unverified:

1. **External peer repositories outside this clone:**
   - `~/dev/Dispatch/` (including `providers/chatgpt/bin/gpt_door.py`, `codex_worker.py`, `bin/delegate`, `agy` runner defaults/timeouts/model tables)
   - `~/dev/Lodestar/` (including `claude/rules/subagents.md` fleet model ladder and `sync/models.json` canonical model prices)
   - `~/dev/MandrakeWorkflows/` (including `skills/generating-images/references/codex-contract.md` and `measuring-large-artifacts`)
2. **Live machine-local & remote-host runtime files (not committed in this repo):**
   - Archmagi `~/.config/systemd/user/*.timer` / `*.service` (verified repo copies in `src/RimMandrake/Utils/systemd/` only; live installed unit drift was not checked)
   - `~/.claude/settings.json` (user-level Claude Code settings such as `effortLevel`, `cleanupPeriodDays`, and per-machine env vars)
   - `~/.claude-accounts/machine.json` and `D:\ClaudeWork\rimmandrake\` runtime files (`CONDUCTOR_OFF`, `OPERATIONS_OFF`, `DESIGNER_OFF`, `facing_backlog_20261026/batch/drv.py`, live `QHOME/wake.stop`)
   - SteveDesktop live `~/rm/runner/infrastructure/stevedesktop/testcentre_env.sh` (`RM_TREECHECK_SLOTS` and host overrides)
   - Work Desktop live macOS `launchd` plist (`com.mandrake.rimmandrake-gemini-worker`) and local `STOP`/`hands_off.txt` state
3. **Sub-reference & historical docs inside this repo not exhaustively line-read:**
   - `skills/*/references/*.md` (over 100 reference files; only `skills/*/SKILL.md` top-level files were scanned)
   - `design/specs/**` other than `2026-11-13-maturation-pipeline.md`, `2026-12-07-one-decider/result_template.md`, and `2026-12-08-steering-numbers/inventory.md`
   - `design/RimMandrake/*.md` historical design records outside `standing_rulings.md`, `delegation_policy.md`, and `biome_rulings.md`
   - Non-core Python utilities outside the 100+ pipeline/hook/Utils modules inspected in depth (e.g., mod-specific `Utils/` art/world/biome generators and `src/RimMandrake/bridgetools/` C# companion source constants)
   - `design/specs/2026-12-09-tunables-census/report_a_by_file_and_code.md` (deliberately unread to preserve independent redundancy for the morning synthesis).
