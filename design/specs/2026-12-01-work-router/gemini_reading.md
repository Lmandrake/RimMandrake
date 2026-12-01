# Gemini reading of the Work Router design

Read on 2026-12-01 on Archmagi (WSL Linux, checkout `/home/mandrake/rm/scratch/BENCH/gemini-router-read-1796149937`).
Sources read: `design/specs/2026-12-01-work-router/{design.md,one_page.md,questions_for_readers.md}`, `src/RimMandrake/Utils/{account_plan.py,account_usage.py,codex_advice.py,agent_runner.py,slot_allocator.py,code_review_status.py,account_plan.seed.json}`, `src/RimMandrake/rimflow/{codex_lane.py,list_dispatch.py,list_dispatch.json,detached_helper.py,run_host.py,stage_host.py,work_bundle.py,fresh_reader.py,new_machinery_review.py,outside_review_lander.py,role_launch.py,work_starters.py}`, `src/RimMandrake/rimflow/roles/{outside_reviewer.md,code_review.md}`, `infrastructure/agents/outside_reviewer_log.md`, `CLAUDE.md`, `design/RimMandrake/standing_rulings.md`, `~/dev/MandrakeWorkflows/augur/{bin/accounts.py,augur/collectors/fleet.py}`, and the boundary pages and conversations cited by the design.

Epistemic note: this reading ran on **Archmagi (WSL)**, not on the Work Desktop (macOS). Facts about the Work Desktop come only from committed repo logs (`outside_reviewer_log.md`, `outside_reviewer.md`, `outside_review_lander.py`); anything on the Work Desktop not recorded in this checkout is marked **UNMEASURED**.

---

## 1. Answers to "Gemini on the Work Desktop" (`questions_for_readers.md`)

### 1.1 Can a local worker run the route?

Walking one fresh-reader ticket (`RIMMANDRAKE_READ_FIX_*_WITH_FRESH_EYES`) from pinned source to landed record on the Work Desktop (macOS, verified from `outside_reviewer_log.md` and `outside_review_lander.py`):

1. **Sync and checkout.** The worker fetches `origin/main` and checks out the pinned source revision in a dedicated clone (never `git worktree`, which `CLAUDE.md` §Git and `block_worktrees.py` forbid). On macOS, `./sync --dry-run` ran cleanly (`RC=0`, `outside_reviewer_log.md:6`).
2. **Ticket brief and check.** `fresh_reader.brief_block` and `fresh_reader.py holds <fix_sha> <files>` both ran on macOS (`RC=0`/`1`). Note a real quirk in `outside_reviewer_log.md:13,41`: `fresh_reader.brief_block` occasionally prints an unrelated unreadable page (`testq/boundary.md`), so the reader must verify the real boundary page via `code_review_status.py`.
3. **Read and verification.** The worker invokes Gemini non-interactively (`agy -p ... --dangerously-skip-permissions` or `--mode accept-edits`) with `RIMFLOW_SEAT=OUTSIDE_REVIEWER` and `RM_UNDER_SELFTEST=1`.
   - **What fails or needs a different host on macOS (verified in `outside_reviewer_log.md`):**
     - Linux `/proc` tests (`publish_job`, `family_clean`, `seat_restart`, `filing_gate`, `check_tree_owner`, `list_dispatch` `cmd:` checks via `own_cgroup`);
     - GNU `du --block-size=1` and `/dev/shm` (`selftest_rm_pool_room.py`);
     - read-only `/mnt` on macOS (`selftest_host_work_switch.py`, `selftest_delegated_digest.py`, `selftest_gss_proof_drivers.py`);
     - Windows-only tools and RimWorld/Unity/Workshop data (`wslpath`, `SunHeat.SelfTest`, `PyrelandsAshCover`, `selftest_wm_onboarding_table.py`);
     - missing local packages/tools (`numpy`, `hypothesis`, phone overview fonts, `~/.claude/skills/clear-findings/tools/clarify.py`);
     - `./publish` itself cannot run on macOS (`RC=6` via missing `/proc`, and `PUBLISH_INLINE=1 ./publish` fails `RC=2` on `/home/mandrake/rm/.check-slots`).
   - Pure-Python selftests and `.NET` pure-C# selftests (`/opt/homebrew/bin/dotnet`, e.g., `HoleEntryChecks.cs`, `GimmeSomeSlack.SelfTest`) ran on macOS.
4. **Recording and pushing.** For a `CLEAN` result, `code_review_status.py mark-clean <file> --reviewer-agent outside-reviewer --reviewer-seat OUTSIDE_REVIEWER` appends to `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`. The worker commits explicit paths (records, optional `polish.md`, `outside_reviewer_log.md`) to a branch and pushes to `origin`.
5. **Landing on Archmagi.**
   - **Records-only (`CLEAN` / `polish.md`):** **No person needed.** `outside_review_lander.py` (every 15 min on Archmagi) verifies only allowed paths changed, validates JSON lines and non-deletion of base lines, 3-way merges `polish.md`, preserves `main`'s log lines, and runs `./publish`. `list_dispatch` / `list_effect` then observes `fresh_reader.py holds` exit 0 and closes the ticket.
   - **Code or test changes (`TEST GAP` / `PROBLEM`):** **Needs a person or an Archmagi judge.** `outside_review_lander.py` refuses to land any branch changing files outside the four allowed record/log/polish paths (`outside_review_lander.py:100-101, 245-255`) and posts one `NEEDS CONDUCTOR` line per tip; an Archmagi reader must run the test red-on-planted-fault and green-on-real-code before landing.
   - **Other acts needing a person:** interactive OAuth sign-in / re-auth (`standing_rulings.md` §Only five acts stay his), and initial worker daemon setup on the Work Desktop. Whether unattended `launchd` and non-interactive SSH `git push` are configured on the Work Desktop is **UNMEASURED** from Archmagi.
6. **First receipt Archmagi can trust:**
   - Not an unverified JSON claim file. For a records-only fresh read, the first receipt Archmagi can trust is **a pushed commit on the worker's per-attempt ref whose diff against the pinned base touches only `outside_review_lander.allowed` paths, whose new `OUTSIDE_REVIEWER.jsonl` (or `flags/OUTSIDE_REVIEWER.jsonl`) lines are valid JSON with `sha256` matching the exact current bytes of each target file on `origin/main`, and which makes `fresh_reader.py holds <fix_sha> <files>` exit 0 after a dry join onto `origin/main`**.
   - For a code/test change, the first trustworthy receipt is the pushed attempt commit + diff + structured verdict, which Archmagi holds as `result_held` (never landed) until Archmagi runs the red/green proof.

### 1.2 What does the local meter measure?

1. **Is the existing `jpl-genai` reader (`~/dev/GenAISwitch/bin/genai-switch`) for the same pool?**
   - **No.** Verified in `src/RimMandrake/Utils/account_usage.py:675-732`, `~/dev/MandrakeWorkflows/augur/bin/accounts.py:33-62`, and `~/dev/MandrakeWorkflows/augur/augur/collectors/fleet.py:18-20, 899-942`:
     - `genai-switch` is the **JPL GenAI enterprise charge-account switcher** (`genai-switch status` / `genai-switch list --json`), reporting a **monthly/annual budget** (`"month budget"`, year-end / 1st-of-month reset guess).
     - `/home/mandrake/dev/GenAISwitch/bin/genai-switch` does not exist on Archmagi.
     - The Gemini CLI signed in on Archmagi is **Google Antigravity CLI (`/home/mandrake/.local/bin/agy`)** using its own OAuth token (`~/.gemini/antigravity-cli/antigravity-oauth-token`).
     - Whether the Work Desktop uses the same `agy` Google Antigravity sign-in or also has `genai-switch` installed is **UNMEASURED** from this checkout, but `jpl-genai` and `agy` are distinct systems and must not be conflated.
2. **What can `agy` read locally today (verified on Archmagi via `agy --help` and `agy models`)?**
   - `agy --help` lists subcommands `acp`, `agent`/`agents`, `changelog`, `conversations`, `help`, `install`, `mcp`, `mic-serve`, `models`, `plugin`/`plugins`, `remote-control`, `update`. **There is no `usage`, `quota`, `meter`, `limits`, or `auth status` subcommand.**
   - **`pool_id`, every binding window (5h / daily / weekly / per-model-family), remaining percent, sample time, and reset time are all UNMEASURED for `agy`.**
   - `agy models` runs without a model generation call and returns 20 available model IDs, including **three Gemini 4 families (`gemini-4-neon-*`, `gemini-4-carbon-*`, `gemini-4-hydrogen-*`), three orchestrator IDs, AND Claude models (`claude-opus-5-5-*`, `claude-sonnet-5-5-*`)**. Whether these families share one quota pool or separate pools is **UNMEASURED**.
   - Whether `agy -p ... --output-format json` (a model call) emits per-turn token counts or rate-limit headers in JSON output or `cli.log` is **UNMEASURED** (no live `agy -p` probe was run here; per-turn token usage is spend, not remaining quota or reset time).
   - Whether any separate Antigravity Desktop UI file on the macOS Work Desktop exposes quota fields is **UNMEASURED**.
3. **Verified fields of the existing `jpl-genai` reader (for reference only, not `agy`):**
   - `account` (charge-account label), `active` (bool), `left_pct` (remaining budget % from `genai-switch list --json` or parsed from `status`), `measured_at` (poll epoch); `reset` is not reliably provided by `genai-switch` (`account_usage.py:731` regex-searches for any ISO timestamp in stdout, and `augur/bin/accounts.py:34-43` hard-codes a monthly/year-end guess).

### 1.3 Can the repo exchange lose a job or run one twice?

Tracing `design.md` §Gemini round trip (lines 166–195) under disconnects and state loss:

1. **Disconnect after grant, before worker fetches it.** Archmagi holds the claim and has written grant `A1` on the exchange ref; the worker never saw it. The job is not lost and does not run twice, **but it stalls indefinitely** until the worker reconnects and answers a cancellation request with a `cancelled_never_started` receipt (or a human reconciles).
2. **Disconnect during pickup (worker fetched grant `A1`, started `agy`, lost network before pushing `running`).** Archmagi sees an unclaimed grant and may write a cancellation request. When network returns, if the worker's local journal survived and was fsynced *before* `exec`, the worker sees `A1` started, rejects cancellation, and pushes `running`/`result`. No duplicate run.
3. **Disconnect after result (split-push hazard in `design.md:169,182`).** The design separates the **worker-owned receipt ref** (`design.md:169`) from the **per-attempt artifact ref** (`design.md:182`). If the worker pushes them in two separate `git push` calls, a disconnect in between can leave a receipt pointing to a `result_sha` that was never pushed to `origin` (Archmagi fails validation or hangs waiting for the commit), or an orphan artifact ref without a receipt. **Fix:** require a single `git push --atomic` of both refs, or store the receipt JSON inside the per-attempt commit/ref itself so artifact and receipt publish atomically.
4. **Restart with missing local worker state (disk wiped, new clone, or crash between spawn and state flush).** **Yes, this can run a job twice under the current design (`design.md:178-180`).** Two concrete failure modes:
   - *Replay on empty state:* Worker starts `A1`, loses its local state file (or restarts in a fresh directory without state), pulls the exchange ref, sees grant `A1` still open, finds no local record of `A1`, and **spawns `A1` a second time**.
   - *False non-start proof:* Archmagi writes `cancel(A1)`; the wiped worker checks its empty local state, mistakenly writes `cancelled_never_started(A1)`, and Archmagi issues `A2` while the orphaned `A1` process is still live or pushes later.
   - *Unseen manual session:* A human running `roles/outside_reviewer.md` interactively on the same host shares no local lock with the daemon unless guarded by an OS `flock` outside the clone and live process inspection.
5. **Proof that permits a second assignment (`A2`):** Archmagi may issue `A2` **only** on one of three proofs:
   - **Instance-bound non-start receipt:** the worker assigns a durable random `worker_instance_id` at install/init (included in every heartbeat and offer-accept), writes `attempt_state=starting` with `fsync` under `flock` *before* spawning `agy`, and signs `cancelled_never_started(A1)` only if its `worker_instance_id` matches the grant's accepted `worker_instance_id` AND its intact local journal shows `A1` never reached `starting`. A fresh/wiped state directory generates a new `worker_instance_id`, can **only** report `state_lost` (never `never_started`), and refuses to execute grants issued to an earlier `worker_instance_id`.
   - **Verified terminal failure/refusal receipt** after the supervisor confirms the `A1` child process exited (exit status or signal recorded, not a timeout alone).
   - **Explicit human/Conductor reconciliation** after confirming no `agy` process for `A1` is alive on that host. A heartbeat gap or timeout alone is never proof.

### 1.4 Which job can follow fresh reads first?

| Job kind | Rank after fresh reads | Most likely bad result | Small trial & check that catches it | Runs on Work Desktop (macOS) vs needs Archmagi |
| --- | --- | --- | --- | --- |
| **Blind review of new machinery** (`new_machinery_review.py`) | **1st** (if coordinated with `codex_lane`, which already takes these tickets) | **Over-flagging polish/rare inputs as Problems** (observed Nov 30 on `host_work_switch.py`, `publish_job.py`, `role_launch.py` in `outside_reviewer.md:291-321`) or treating macOS-only test reds (`/proc`, `/mnt`, BSD `du`) as code bugs. | (1) Run Gemini on the 35-claim `code_review_calibration.py` set (must pass Codex's bar: 2/2 agreed real Problems called Problem, 0/8 agreed polish called Problem). (2) Pilot 3 tickets (2 clean, 1 with a planted promise break) through `new_machinery_review.py holds` and `outside_review_lander.py plan`. | Calibration scoring, `boundary_check.py`, `py_compile`, and pure-Python selftests run on **Work Desktop**. Linux `/proc`/`systemd`/`publish`/`/mnt` selftests and landing code fixes **need Archmagi**. |
| **XML def audit** (`outside_reviewer.md:178-225`) | **2nd** (or **1st** if you want zero overlap with `codex_lane` while Codex drains new-machinery reviews) | **False positives** from missing `ParentName` inheritance of `animalDensity`, missing `UtinniPatches/Patches/WildAnimals_<Biome>.xml` for `RM_` twins, missing C#-created defs in `undeclared-defname`, or reporting vanilla/DLC xpaths as faults instead of `could not look`; or reporting `findings: 0` with unread files. | Audit **Pyrelands** plus a synthetic fixture with 4 planted faults (1 missing `animalDensity` with roster, 1 top-level `<Operation MayRequire>`, 1 composed-member `MayRequire` from `Biomes.compose.json`, 1 undeclared `RM_` defName) and 2 decoys (inherited `animalDensity` on an `RM_` twin, C#-registered `RM_` defName). Check requires 4/4 faults caught, 0/2 decoys flagged, and every XML counted. | All 4 static XML checks, `Biomes.compose.json`, `UtinniPatches` twin lookup, C# `src/` grep, and `validate_patch.py` static mode run on **Work Desktop**. Live `validate_patch.py --defs` against RimWorld/DLC/Workshop defs and `ModsConfig.xml` **need Archmagi**. |
| **Rulings digest** (`rulings.csv`, 341 `BARE` rows) | **3rd** (highest Conductor review burden; no semantic oracle) | **Wrong `NO LONGER HOLDS` or wrong `HOME` section** (quoting a line that does not actually supersede the ruling, routing to the wrong acting mod, or inventing a section header). | Run on 20 `BARE` rows (10 FlowWorks, 10 Pyrelands) with an automated structural check (100% row coverage, existing `HOME` path + real `§section` heading, exact substring match for every `NO LONGER HOLDS` quote at `file:line`) followed by a Conductor spot-audit of all 20 verdicts. | Structural coverage, file/section existence, and quote-at-line checks run on **Work Desktop**. Semantic approval and applying edits to design/canon docs **need Archmagi / Conductor**. |

---

## 2. Impact of the changed fact: `agy` is now signed in on Archmagi (WSL)

Verified directly on Archmagi WSL: `/home/mandrake/.local/bin/agy` is installed and signed in (`~/.gemini/antigravity-cli/antigravity-oauth-token` timestamped `Dec 1 10:27`), `agy models` succeeds, and `outside_reviewer_log.md:1014-1019` records a clean Archmagi WSL preflight at `10:31:41 PST` (`./sync --dry-run` RC=0, `code_review_status.py check` RC=0, `./publish --help` RC=0).

Sentence-by-sentence audit of every place `design.md` and `one_page.md` pins Gemini to the Work Desktop:

1. **`design.md:60-61` ("A Gemini run uses the Work Desktop. Treat Work Desktop and SteveDesktop as distinct hosts.") & `one_page.md:9` ("Gemini runs on the Work Desktop.")**
   - **Must change:** Replace the single-host pin with a two-host Gemini matrix: `(Archmagi, gemini, <pool>)` and `(Work Desktop, gemini, <pool>)`, keeping Archmagi, SteveDesktop, and Work Desktop distinct hosts.
   - **What it gains:** Local Archmagi Gemini runs have Linux `/proc`, GNU `du`, `/mnt/d/`, `numpy`, RimWorld `--defs` data, and working `./publish` — eliminating almost every macOS platform failure recorded in `outside_reviewer_log.md`.
2. **`design.md:68-70` ("Use the approved Codex sign-in and the verified Work Desktop Gemini sign-in. The account ID names a quota pool. Two hosts using one pool share one row and one admission total.")**
   - **Must change:** Name the Archmagi `agy` sign-in as well. **Critical:** whether Archmagi `agy` and Work Desktop `agy` draw from the **same** Google Antigravity quota pool or separate pools is **UNMEASURED**. Until proven distinct, treat both hosts as sharing one pool row and one admission cap so the router does not double-spend one pool across two machines. Also, because `agy models` exposes Claude Opus 5.5 and Sonnet 5.5 alongside Gemini 4 models, every Gemini launch MUST pin `--model gemini-...` explicitly so an `agy` run cannot silently consume Claude capacity or break model independence.
3. **`design.md:99` (`Gemini Work Desktop` table row), `design.md:247,254` (`Gemini desktop` / `Work Desktop / Gemini / desktop` sample view), `one_page.md:43` ("The Work Desktop allowance is UNMEASURED in this clone.")**
   - **Must change:** Separate **account/pool** (`Gemini agy`) from **host** (`Archmagi` vs `Work Desktop`). Delete the `jpl-genai` lead for `agy` (different system; absent on Archmagi). Note that `agy` quota/reset remains **UNMEASURED on Archmagi as well**, because `agy` exposes no quota/usage subcommand.
4. **`design.md:150` ("Start with fresh reads on the Work Desktop...")**
   - **Must change:** Start Gemini fresh reads **locally on Archmagi**, not on the Work Desktop. On Archmagi, a Gemini fresh reader runs in an isolated scratch clone under `control.launch_unit` + `list_dispatch.machine_load` + `detached_helper` item lock, and can run full Linux selftests (and land records-only changes via `./publish` directly, or through the same `outside_review_lander` path for code/test changes).
5. **`design.md:166-195` (`§Gemini round trip`: "Use the private repo as mail. Archmagi cannot reach the Work Desktop directly today...") & `one_page.md:22`**
   - **Must change:** Demote the entire git-mail exchange protocol from "mandatory to run Gemini" to **optional remote transport** (needed only if the Work Desktop is still wanted for off-host CPU or holds a distinct quota pool).
   - **New requirement on Archmagi:** Because local Archmagi `agy` shares Archmagi's CPU, RAM, and 16-clone pool, Archmagi Gemini launches MUST pass `list_dispatch.machine_load`, pool limits, `work_starters.py` census, and sandbox state isolation (`SANDBOX_KEYS` as in `codex_lane.py:46,740`, so a Gemini review run cannot mutate live Dispatcher/Maturation state).
6. **`design.md:216` ("ask the Gemini worker for a fresh local sample"), `design.md:224-227` (Work Desktop heartbeat calibration), `design.md:295-297` (Build Step 7)**
   - **Must change:** Split Build Step 7 into **7a (local Archmagi `agy` fresh-reader pilot using local systemd units, no bare-repo exchange)** and **7b (deferred Work Desktop git-mail worker, built only if Work Desktop adds a separate pool or needed CPU capacity)**.

---

## 3. Significant findings (each with concrete case and acceptance test)

### Finding 1 — `list_dispatch._decide` blocks SteveDesktop whenever Archmagi's local Claude account is at its line (and `codex_lane` landers cannot reach SteveDesktop)

- **Design section:** `§What each program owns` (`list_dispatch.py`, `codex_lane.py`, lines 33–34), `§One decision for each work step` (lines 55–71), `§Claims, apply and failure` (line 217), `§The small page` (lines 253–255).
- **One real case:** Archmagi is live on Claude `system` at 5% (its leave line), so Archmagi's `list_dispatch.account_gate()` returns `(False, "NO: system is draining/stopped")`. SteveDesktop is live on Claude `steven` at 39% (19 pts above its 20% Dec 1 reserve; `run_host.host_gate("SteveDesktop")` returns `(True, "yes")`; 0/6 live runs). An offline Workshop ticket `FIX-B` and a built Codex ticket `LAND-A` are ready.
  - In `src/RimMandrake/rimflow/list_dispatch.py:969-971`, `_decide()` checks `if not account[0]: put("account_hold", ...); continue` **before** calling `host_first()` at line 1012 (and repeats the same local-first gate in `onboard_step`'s `room()` at line 1145).
  - In `src/RimMandrake/rimflow/codex_lane.py:329, 416-420`, `plan()` gates Sonnet landers solely on Archmagi's `account[0]`, `launch_lander()` hard-codes `host=None`, and `patch.diff` / `findings.jsonl` live only on Archmagi's local disk (`codex_lane.py:493`).
- **The wrong result:** Keeping `list_dispatch`'s existing gate ordering holds `FIX-B` at `account_hold` and leaves SteveDesktop's open `steven` pool idle (directly contradicting the design's own sample page at `design.md:253`). Meanwhile `LAND-A` waits on Archmagi even when SteveDesktop has open Claude room, unless the design either transfers `patch.diff`/`findings.jsonl` via `run_host.put_file` or explicitly declares Codex landers Archmagi-pinned.
- **Proposed acceptance test:** `router_places_offline_work_on_open_stevedesktop_when_archmagi_is_at_line`: Fixture with Archmagi `system` at 5% (`account_gate=False`), SteveDesktop `steven` at 39% (`line=20%`, `host_gate=True`, `live=0/6`), one ready offline ticket `FIX-B`, and one `built` Codex ticket `LAND-A`. Assert `FIX-B` routes to `(SteveDesktop, claude, steven)` instead of `account_hold`, and assert `LAND-A` either stages its patch on SteveDesktop and routes there or records an explicit `host_pinned: local_artifact` reason.

### Finding 2 — `host_room` checks hardcoded `min_left_pct: 5` instead of `account_plan.line_of_step`, and no Claude gate enforces 5-hour session limits or per-model weekly caps

- **Design section:** `§What each program owns` (lines 32, 34–35), `§One decision for each work step` (item 3, lines 66–70: *"Each provider gate also applies any shorter window or model pool it enforces"*), `§Allowance by account and by day` (lines 88–103).
- **One real case:**
  1. `list_dispatch.json:11` sets `"SteveDesktop": {"max_live": 6, "min_left_pct": 5}`, which `list_dispatch.host_room` (`list_dispatch.py:387,395`) and `stage_host.place` (`stage_host.py:62`) enforce. On Tuesday Dec 1, Steven's reserve in `account_plan` is **20%**, not 5%. Immediately after a `./acct` revision raises or sets Steven's line (before the 5-min `account-plan.timer` pushes a fresh `notice.json` to SteveDesktop), SteveDesktop at 19% passes both `19 > min_left_pct (5)` and its still-fresh 3-minute-old `notice.json`.
  2. `account_plan.reading()` (`account_plan.py:529-536`) reads only `week_pct_left` (all-models) and **ignores both `session_pct_used` (the 5-hour window, enforced only in `slot_allocator.py` at >90%) and `model_weeks` (per-model weekly limits like Fable's `other_weeks`)**. `list_dispatch.host_facts()` (`list_dispatch.py:486`) calls `AU.week_left_for(row)[0]` without passing `model`. If `system` has `week_pct_left=40%` but `session_pct_used=95%` or `model_weeks["Fable"]["pct_left"]=0%`, `account_plan.can_use()` still returns `OK`.
- **The wrong result:** The router admits a new run below Steven's live reserve line on SteveDesktop, or routes a Fable/Opus run onto an account whose 5-hour session cap or Fable weekly pool is already exhausted, contrary to `design.md:70`.
- **Proposed acceptance test:** `router_account_gate_uses_live_line_of_step_session_window_and_model_week`:
  1. Fixture with `steven` live on SteveDesktop at `19%`, active plan line `20%`, and a 3-min-old `notice.json` still reading `normal`: assert router refuses `(SteveDesktop, claude, steven)` against Archmagi's `line_of_step` (never `min_left_pct: 5`).
  2. Fixture with `system` at `week_pct_left=40%`, `model_weeks={"Fable": {"pct_left": 0.0}}`, `session_pct_used=20%`: assert a Fable offer is refused on `system` while a Sonnet offer passes; then set `session_pct_used=95%` and assert both are refused.

### Finding 3 — Local `detached_helper.launch` never rechecks `picked_account`, and neither local nor remote run records store which Claude account executed the run

- **Design section:** `§What each program owns` (`detached_helper.py` and `run_host.py`, line 36: *"They recheck the picked account before launch"*), `§Allowance by account and by day` (lines 120, 134: *"Charge actual work to its named pool once per usage receipt"*), `§The small page` (line 249: *"Measured spend today: Claude system 2.1M weighted tokens"*).
- **One real case:**
  1. Only `detached_helper.launch_on_host` (`detached_helper.py:3042`) passes `os.environ.get("RM_PICKED_ACCOUNT")` to `run_host.read_facts` / `run_host.plan` (which refuses if `facts["account"] != facts["picked_account"]`). Local `detached_helper.launch()` (`detached_helper.py:1935-2130`) has **no `picked_account` check at all**. If the router plans `(Archmagi, claude, system)` and `account-plan.timer` switches Archmagi from `system` to `steven` before launch executes, local `detached_helper.launch()` starts the run on `steven` anyway.
  2. Neither local `detached_helper.py` nor `run_host.record()` (`run_host.py:137-147`) writes an `account` field onto `<unit>.json`. When two Claude accounts (`system` and `steven`) run on the same day across Archmagi and SteveDesktop (or across an account switch), reading finished run records gives `tokens` (`weighted_v2`) with **no authoritative account attribution**.
- **The wrong result:** A local launch can silently execute on the wrong Claude pool after a switch, and the router's per-account "Measured spend today" totals either misattribute spend across pools or have to guess from timestamps.
- **Proposed acceptance test:** `launcher_rechecks_picked_account_locally_and_stamps_account_on_run_record`:
  1. Invoke local `detached_helper` launch with `RM_PICKED_ACCOUNT=system` while fake `account_live` reports `steven`: assert launch refuses (no process started) naming the mismatch.
  2. Complete one local and one remote run and assert both run records carry `account` (verified at launch) and `account_at_end` (or flag `UNMEASURED` attribution if a switch occurred mid-run).

### Finding 4 — Claim isolation has two concrete duplicate-launch holes: `codex_lane` vs `--only`/manual starts, and lost SSH ACK on SteveDesktop launches

- **Design section:** `§What each program owns` (`codex_lane.py`, `list_dispatch.py`, `detached_helper.py`, lines 33–36), `§Claims, apply and failure` (lines 200–210).
- **One real case:**
  1. **Codex vs `--only` / manual launch:** `codex_lane.launch_work` (`codex_lane.py:403-413`) starts `rm-codex-lane-*` via `control.launch_unit` and writes **no record** in `<state>/detached/*.json` and takes **no `clone_lock`**. Meanwhile `list_dispatch.tick(..., only=[T1])` (`list_dispatch.py:3060`) explicitly skips `CL.step()`. If ticket `T1` is `sent` (live in Codex) or `built` (waiting for its Sonnet lander) and the Conductor runs `list_dispatch.py tick --apply --only T1` or `detached_helper.py launch --item T1`, neither `list_dispatch` nor `detached_helper.item_held(T1)` (`detached_helper.py:496-509`) sees the Codex run, so a concurrent Claude worker launches on `T1`.
  2. **Lost SSH ACK on remote launch:** In `detached_helper._launch_on_host` (`detached_helper.py:3056-3070`), if SSH drops *after* SteveDesktop started the systemd unit and printed `DETACHED <unit>`, Archmagi sees non-zero `returncode`, sets `unit=None`, writes **no local record**, and releases `clone_lock`. Similarly, `work_bundle.launch_remote` (`work_bundle.py:1030-1050`) writes `launch_failed` on an SSH drop, releasing the system claim. Neither `detached_helper.py` nor `work_bundle.py` accepts an idempotency/attempt key today, despite `design.md:201` assuming *"The launch door uses the same attempt key on retry. If its acknowledgement is lost, look up the prepared job or unit by that key."*
- **The wrong result:** Two live agents (Codex + Claude, or two Claude runs across Archmagi/SteveDesktop) simultaneously edit and publish commits for the same ticket `T1`.
- **Proposed acceptance test:** `claims_prevent_codex_run_now_overlap_and_recover_lost_remote_ack`:
  1. With an active Codex route claim on `T1`, invoke `list_dispatch.py tick --apply --only T1` and `detached_helper.py launch --item T1`; assert both refuse citing the active route claim and start nothing.
  2. Inject an SSH drop *after* the fake remote launcher spawns unit `U1` stamped with `RM_ATTEMPT_ID=A1`; assert the router marks the claim `unknown_ack`, does not start `A2`, queries remote records/units by `RM_ATTEMPT_ID=A1`, finds `U1`, and attaches it to the claim.

### Finding 5 — `design.md:49` ("A switched-off item stays with the pipeline") breaks both `codex_lane`'s blind reviews and Gemini's fresh reads under `code_review_pause`

- **Design section:** `§One decision for each work step` (line 49), `§What each program owns` (lines 33–34, 38), `§Work each provider can take` (lines 148–150).
- **One real case:** Right now (`src/RimMandrake/rimflow/list_dispatch.json:5`), `code_review_pause.on` is `true` ("Pause until the reset: fix reviews are held until the system account resets on Wed 2026-12-02 12:00 PM PST, **so that the account lasts**"). `outside_reviewer_log.md:1017` measured 22 open fresh-read tickets and 25 open blind new-machinery tickets under that pause. `list_dispatch` marks all 47 tickets `off`. `codex_lane.py:213,235-243` explicitly carves out `review_pause(it)` so Codex still reads new-machinery tickets (0 Claude) while holding the Sonnet judge; Gemini (`outside_reviewer.md`) likewise worked fresh-read tickets all night under the pause (0 Claude).
- **The wrong result:** If `list_dispatch` withholds every `off` item per `design.md:49`, all 47 review tickets vanish from the router — halting both Codex blind reviews (a regression vs today's `codex_lane.py`) and Gemini fresh reads (the design's #1 Gemini job kind!). Conversely, ignoring `off` altogether would violate explicit `./pipe off` and `game_work_pause`.
- **Proposed acceptance test:** `claude_saving_review_pause_admits_zero_claude_steps_but_honors_pipe_off`: With `code_review_pause.on=true`, assert (a) a fresh-read ticket is offered to Gemini (0 Claude) and blocked for Claude; (b) a new-machinery review ticket routes its read step to Codex or Gemini while holding its Sonnet judge step; (c) an explicit `./pipe off item:<ID>` or `game_work_pause` blocks every provider.

### Finding 6 — "A full Codex queue waits" contradicts "uses allowance that will expire" whenever Codex resets before Claude

- **Design section:** `§Purpose and home` (lines 8–9), `§One decision for each work step` (lines 74–78).
- **One real case:** Codex resets Tuesday 1:36 PM PST (`design.md:246`); Claude `system` resets Wednesday 12:00 PM PST and `steven` Wednesday 1:59 PM PST (`design.md:243-245`). On Wednesday 8:00 AM PST, Codex has 95% left with 6+ days to reset and `6/6` build slots full (`list_dispatch.json:61`), while Claude `system` has 25 pts above its floor with 4 hours left (`Burn Mode: on`) and idle Claude slots on Archmagi/SteveDesktop. Ten test-proven offline tickets are ready.
- **The wrong result:** Under `design.md:75` (*"A full Codex queue waits when the old lane owns the item"*, mirroring `codex_lane.py:362-369`), tickets 7–10 wait in `codex_waits` while **Claude `system` sits idle and 25 points expire unused at noon** — every week after Codex's Tuesday reset.
- **Proposed acceptance test:** `full_codex_slots_spill_to_expiring_claude_pool_under_burn_mode`: Fixture with Codex at 95% left (140 h to reset, `6/6` build slots live), Claude `system` at 25% above floor (4 h to reset, `burn_mode=on`), and 8 ready test-proven tickets. Assert tickets 1–6 stay on Codex and tickets 7–8 route to Claude `system` (with reason naming Burn Mode spillover) instead of waiting behind full Codex slots.

### Finding 7 — Unbounded parked Codex builds with no per-system serialization cause patch conflicts and wasted Claude porting work

- **Design section:** `§One decision for each work step` (lines 64–65), `§Claims, apply and failure` (line 220).
- **One real case:** All Claude accounts are at their leave lines overnight, while Codex runs at `max_live=6` (`list_dispatch.json:61`). `codex_lane.py:366` caps only `live["build"]` (in-flight units), **not** parked `state == "built"` patches, and `codex_lane.plan()` ignores `facts["systems"]` (`work_bundle` grouping). Two test-proven tickets `T1` and `T2` in `pipeline:list_dispatch` both launch concurrently on Codex from the same `origin/main` commit, both modify `list_dispatch.py` and `selftest_list_dispatch.py`, and both sit `built`. When Claude returns, Sonnet lands `T1`; then Sonnet tries `git apply --3way` on `T2`'s patch (`codex_lane.py:435-436`), hits merge conflicts, and burns Claude tokens porting it by hand — while `codex_lane.py:538` already marked `T2` terminally `landing`.
- **The wrong result:** Concurrent Codex builds in the same subsystem collide on the same files, and unbounded `built` patches rot against advancing `origin/main`, shifting expensive manual merge work onto Claude.
- **Proposed acceptance test:** `router_serializes_unlanded_codex_builds_by_system_and_checks_patch_apply_before_lander`:
  1. Offer two test-proven tickets sharing `system=pipeline:list_dispatch`; assert only one enters Codex build while the other waits until the first lands or fails.
  2. Move `origin/main` with a conflicting edit on a file touched by a parked `built` patch; assert the pre-lander gate detects `git apply --check` failure before spending a Sonnet lander and marks the attempt stale/re-routable.

### Finding 8 — `work_router.py` will fail `work_starters.py census` at `./publish` unless designed for static AST reachability, and the hedged store migration duplicates `control.db`

- **Design section:** `§Purpose and home` (lines 11–15), `§Allowance by account and by day` (lines 99, 103–104), `§Build order for Codex` (steps 5–6, lines 289–294).
- **One real case:** `src/RimMandrake/rimflow/work_starters.py` (enforced by `selftest_work_starters_census.py` at `./publish`, boundary `design/specs/2026-11-29-one-control-store/boundary.md:145-160`) statically inspects the AST of every file in `rimflow/` and `Utils/` that calls a launch door (`detached_helper.py`, `control.launch_unit`, `work_bundle`, etc.). Any unlisted file fails the census, and dynamic dispatch (`adapters[kind].launch()` or `getattr`, explicitly called out at `work_starters.py:32-34`) makes the starter read blind to the 8 required decision readers (`mod_owner_hold`, `game_work_pause`, `code_review_pause`, `raid_pause`, `pipe off`, `host_work_switch`, `machine_load`, `account_plan`). Meanwhile, `design.md:13-15` hedges between `control.db` (which already exists with 18/29 `control_settings.py` promises passing) and a temporary standalone store plus a later drained handoff, while `design.md:103-104` invents a separate configuration-audit mechanism for Gemini reserves/pilots that `control_settings.py` + `delegated_digest.py` already provide.
- **The wrong result:** Codex's Build Step 5/6 hits an unplanned `./publish` census refusal, builds duplicate setting-audit machinery outside `control.db`, and creates a gratuitous future live-store migration.
- **Proposed acceptance test:** `work_router_registers_in_work_starters_census_and_uses_control_settings`:
  1. Register `work_router.py` in `work_starters.STARTERS` with static AST-reachable gate calls (no dynamic adapter dispatch hiding gate readers) and assert `work_starters.py census` exits 0.
  2. Declare router steering toggles (enabled, adopted work kinds, Gemini pilot/reserve) in `control_settings.py`, write/undo one via `./pipe`, and assert `control_settings` audit + `delegated_digest` record it with zero bespoke config store.

---

## 4. Where the design is more complex than the need

1. **Git-as-mail distributed protocol (`§Gemini round trip`, Build Step 7).** Four refs (offers, grants, worker receipts, per-attempt staging), two-phase grant/cancel handshakes, supervisor recovery, and heartbeat calibration were justified only when Gemini could not run on Archmagi. With `agy` signed in on Archmagi WSL at 10:27 AM PST, local systemd + scratch-clone execution removes almost all of that protocol from the critical path.
2. **A throwaway standalone store with a planned drained handoff migration (`design.md:12-15`).** `control.db` (`control_settings.py`) already exists on Archmagi. Put steering toggles in `control_settings.py` and pick one durable SQLite table for route claims before writing Step 5 — do not design a migration-from-day-one store.
3. **Token-reservation accounting against quota percentages (`design.md:136-139`).** Deducting pending demand "only for the part not yet in the latest reading" requires a validated mapping from weighted tokens to percentage points. Neither Claude (`account-plan` boundary page: *"a point of a week in weighted tokens is UNMEASURED"*), nor Codex, nor Gemini has that mapping. Existing `max_live` concurrency caps + fresh gate recheck at launch already serve this role.
4. **Hard daily slices (`design.md:123-125`, `one_page.md:32-35`).** The owner already retired daily splits and the evening reserve. Keep this out of code unless explicitly ordered.
5. **Wrapping Maturation placement (`design.md:35, 301-303`, Build Step 9).** `stage_host.py` already offloads offline Maturation runs to SteveDesktop when Archmagi hits its load line while keeping game/session/Test-Pilot pins, and it delegates room checks to `list_dispatch.host_room`. Fixing `host_room` to read `account_plan.line_of_step` fixes Maturation placement with zero new router coupling.
6. **Cross-repo Augur view before validating the local page (Build Step 10).** Render one local Markdown/text page from a simple versioned JSON snapshot first; integrate into `MandrakeWorkflows/augur` only after the owner confirms the layout is useful.

---

## 5. Smallest useful first build

Three small, independently testable, reversible slices (skipping git-mail, store migration, token-reservation math, Maturation wrapping, and cross-repo Augur edits until proven needed):

1. **Slice 1 — Read-only allowance snapshot, local page, and Dec 1 replay (0 live launch changes).**
   - Write `design/specs/2026-12-01-work-router/boundary.md` and a pure reader/planner module (`src/RimMandrake/rimflow/work_router.py`, registered via `shared_lists.py`) reading `account_plan.plan_in_force()`, `line_of_step()`, `burn_mode()`, `account_usage.read_now()` (including 5-hour session and `model_weeks`), `codex_advice`, `list_dispatch/reading.json`, and `codex_lane` state, with `agy` marked `UNMEASURED`.
   - Emit one versioned JSON snapshot and render one compact Pacific-time page (`ZoneInfo("America/Los_Angeles")`) showing today/tomorrow leave lines, room now, meter ages, Burn Mode at-risk points, recent routes, and waits.
   - Run the offline Dec 1 replay fixture (stale Codex probe with empty queue + Steven's dated reserve without forced switch).
2. **Slice 2 — Fix the real routing and claim leaks directly in the existing Workshop/Codex/Launcher doors.**
   - In `list_dispatch.py` / `stage_host.py`: evaluate `host_first` even when Archmagi's local `account[0]` is false; replace hardcoded `min_left_pct: 5` with `account_plan.line_of_step`; check `session_pct_used` and `model_weeks` for the job's model.
   - In `detached_helper.py` / `run_host.py`: enforce `RM_PICKED_ACCOUNT` on local launches as well as remote, stamp `account` on every run record, add `RM_ATTEMPT_ID` lookup for lost remote SSH ACKs, and check active `codex_lane` units inside `item_held` / `--only`.
   - In `codex_lane.py`: serialize active/unlanded Codex builds per `systems` home, and allow spillover to an expiring Claude pool (`burn_mode=on`) when Codex slots (`6/6`) are full.
3. **Slice 3 — Local Archmagi Gemini (`agy`) fresh-reader pilot (no git-mail exchange).**
   - Add one small Archmagi-local runner (`agy -p --model gemini-4-neon-high` in a scratch clone with `SANDBOX_KEYS`, `RIMFLOW_SEAT=OUTSIDE_REVIEWER`, `machine_load`, `start_check`, and `work_starters.py` registration) for `RIMMANDRAKE_READ_FIX_*` tickets, serial (`max_live=1`), enabled as a named pilot via `control_settings.py` while `agy` quota is `UNMEASURED`.
   - Land records-only results directly with `./publish` on Archmagi (keeping the `outside_review_lander` rule that code/test changes wait on a branch for a human/Archmagi proof).
   - Defer the Work Desktop git-mail worker until/unless Work Desktop is shown to hold a separate Gemini quota pool or Archmagi CPU becomes the real bottleneck.

---

## 6. Minor / non-significant notes (polish list)

- **File path in prompt vs repo:** The real file is `src/RimMandrake/Utils/account_plan.py` (which `design.md:32,40` correctly notes), not `src/RimMandrake/rimflow/account_plan.py`.
- **DST-blind Pacific constant:** `list_dispatch.py:132` hard-codes `PAC = dt.timezone(dt.timedelta(hours=-8), "PST")` instead of `ZoneInfo("America/Los_Angeles")` (`account_plan.py:41`). The router day view must use `ZoneInfo("America/Los_Angeles")` so midnight and `06:00` line changes do not shift by an hour during PDT.
- **Ambiguous sample column wording (`design.md:245`):** `Tue allowance: 19 pts above 20% reserve` beside `Wed allowance: 20% to 06:00, then 10%` mixes "room above line" (`19 pts`) with "reserve line" (`20%`, `10%`) under the same word `allowance`. Label future lines explicitly as `reserve 20% to 06:00, then 10%`.
- **Shell-string slicing (`codex_lane.py:248`):** `review_paths()` slices `effect[4:]` assuming `cmd:`; routed offers should pass structured `paths` and `kind` directly from the pipeline adapter.
- **Boundary page missing from build order:** `design.md` §Build order for Codex omits writing `design/specs/2026-12-01-work-router/boundary.md` and registering `work_router.py` in `pipeline_tests.d/` / `boundary_pages.d/` (`shared_lists.py`) before coding Step 1, which `CLAUDE.md` §Code is clean requires.
