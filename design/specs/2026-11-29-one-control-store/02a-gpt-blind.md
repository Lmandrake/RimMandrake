# GPT blind pass (2026-11-29, 6:33 PM to 6:36 PM PST)

The reviewer saw `00-problem.md` and `census.md` as they stood at 6:33 PM PST, and no design. It was asked for its own
three options, its judgment of the three other remedies, plain answers to the three pushback questions, its pick, and
any number that looks wrong. Tool: `python3 src/RimMandrake/Utils/gpt_consult.py` (the one Codex door), effort high.
Consult id: `consult-20261129-183439-25496-abe210`. The answer below is word for word.

Seven corrections at its end were checked against the data. Six were right, and `census.md` was corrected for them
before the next pass (the scope of the 37 steering acts, the restore of the load line, the range of named items, the
11 against 14 days, the limit of six records of one clone, the parts of the nine hours). The seventh ("red on base
must not automatically exempt a candidate") changed the wording of one line under "Found, not fixed".

---

I would extend the existing authority first. A control store can make steering immediate and consistent; it will leave most recorded publish failures untouched.

Costs below are planning estimates, including migration and verification, assuming one implementing agent at a time and prompt owner review.

**Rules shared by all three options**

The store owns mutable steering for both pipelines: settings, holds, limits, queue order, account policy and desired schedules. Code definitions and registries stay in git. Actual game locks, running processes and active accounts remain observations or enforcement mechanisms, not competing policy stores.

Every mutation atomically records authenticated actor, reason, owner’s words, before/after values and revision. Review uses proposed diffs; history includes periodic independent exports and tested backups. Undo creates another act; it cannot reverse completed work.

Agents receive scoped permissions. Clearing owner holds requires owner authority. This needs distinct credentials; the current shared identity cannot provide meaningful authorization merely by recording an actor name.

1. **Extend SQLite into a transactional settings authority — 6–10 build runs, 3–5 calendar days.**

   Add typed settings with validation, explicit scopes and atomic multi-setting updates to the existing database and `./pipe`. Consumers read current values. Local detached runs use the client; remote runs invoke a restricted command over SSH on the main machine. Never copy the SQLite file between machines.

   The owner gets immediate commands, effective-value explanations and history without publishing. Admission reads settings, checks holds and reserves capacity in one transaction.

   The main risks are missed readers, incorrect scope precedence and edits racing with launches. Final admission must recheck authority; long runs recheck at defined safe checkpoints. Main-machine failure stops progress.

   Migration proceeds by setting group: import existing values, compare effective decisions, switch readers, restart persistent consumers, then remove old writable sources and mirror-merging behavior.

   This leaves publication conflicts, registries and distributed execution recovery unresolved. It is best for this small fleet when direct commands and current values are the priority.

2. **Immutable policy revisions with atomic activation — 10–16 runs, 5–8 days.**

   Store complete, validated policy bundles and an active-revision pointer in the database. Changes become drafts with a diff, validation results and optional owner approval. Activation changes the pointer atomically. Each run records its policy revision.

   Detached and remote runs fetch an activated bundle through the main-machine client. Ordinary settings remain pinned for that run; urgent holds and stop orders remain live vetoes in the same store. Restoring an earlier bundle creates a new activation and preserves current holds.

   The owner gets coherent configuration releases, explicit review and reproducibility. Risks include stale pinned behavior, incorrect urgent-veto precedence and bundles incompatible with older worker code. Declare supported schema versions and refuse incompatible workers.

   Migration first builds bundles from existing settings, compares their decisions, then activates them pipeline by pipeline and removes legacy readers.

   This adds release ceremony and does not repair launch recovery or publish contention. Choose it when coordinated changes and reviewed releases matter more than individual immediate adjustments.

3. **A controller that owns execution — 18–30 runs, 10–15 days.**

   Both ticks submit work intentions to one service backed by the store. The service owns admission, resource reservations, launch requests, acknowledgments and reconciliation with systemd and SSH workers.

   Local and remote detached workers use authenticated API calls and renewable grants. Durable launch identifiers, idempotent worker operations and fencing at resource boundaries prevent retries from creating competing work.

   The owner gets one place to see desired policy, actual activity and explanations for discrepancies. Risks include controller defects, uncertain remote launch outcomes, expired grants and operational complexity. Central storage alone cannot guarantee exactly-once execution.

   Migrate by observing existing launches first, then transferring launch ownership one pipeline at a time. Exercise crash-after-launch-before-acknowledgment recovery before completing cutover.

   This still leaves code integration and unreliable tests unresolved. Choose it if duplicate launches, orphaned runs or resource ownership failures prove substantial.

For every option, an unavailable, missing or invalid required setting stops the affected operation and names the setting. No permissive defaults or stale-file fallback. Disconnected running agents can only stop within an explicit checkpoint or lease deadline; instantaneous remote stopping is not achievable.

**Migration checks**

Before cutover, inventory readers—including the 13 launch callers—and freeze legacy steering writes during each transfer. Verify equivalent decisions, concurrent updates, owner-hold precedence, remote disconnection, missing keys, incompatible schemas and backup restoration. Keep rollback procedures, but never restore two active authorities. Tests use fixtures and isolated stores.

**The other remedies**

- **No publish test reads the live machine:** Yes, retain this. Inject load, clocks, accounts and game responses. Keep live integration probes separately. The recorded failures justify fixing known cases immediately; importing a load-capable module does not prove an actual live read.
- **Run only checks that read changed files:** Retain the goal, revise the rule. Previous runtime reads miss unexecuted branches, added files and indirect dependencies. Use conservative dependency selection plus periodic full verification. Existing selection both overchecks settings and misses relevant tests for five settings files.
- **One machinery integration lane:** Trial it. Conflicts and push races support ordered integration, especially for registries and generated outputs. Serialize integration, not agent implementation. Measure queue capacity; batching may be necessary. A control store removes little of this contention.

**Plain answers**

Moving settings out of git need not lose review or history. Those capabilities must be built explicitly; a mutable database alone supplies neither.

The publish door causes much of the measured friction. Multiple control authorities separately cause stale or contradictory steering. Both need attention.

A smaller change would remove the demonstrated delayed-setting failure and known live-test faults. The evidence does **not** establish that it would remove most overall pain.

**My pick and order**

Choose option 1. First fix known nondeterministic tests and reject replay conflicts before running checks. Then migrate urgent holds, advancing order, load thresholds and caps; follow with remaining steering. Improve dependency selection and trial the integration lane independently.

Choose option 2 instead if coherent, reviewed policy releases become essential. Choose option 3 if measured launch-recovery and ownership failures justify its cost.

**Evidence needing correction or completion**

- The claimed **37 steering commits** omit 15 schedule commits and 39 Operations commits listed as steering. Define scope and recount distinct commits.
- “No settings commit was reverted” is unsupported by subject searches and contradicted by the described restoration to 28.
- The daily table includes **13** named machinery items, outside the stated 53–95 range. Named items also do not establish numbers of runs.
- Store acts cover 11 days, settings commits 14; they are not the “same period.”
- Six wide publishes, all from one operator clone, cannot establish fleet-wide typical latency. Transcript refusals and observed landings likewise cannot establish a reliable failure rate.
- The nine-hour delay cannot all be attributed to a 905-second refusal.
- “Red on base” must not automatically exempt a candidate: it could worsen an existing failure.

Before committing the larger budget, measure command-to-enforcement latency, unresolved reader locations, remote outage behavior, actual conflicting writers, integration arrival/service rates, and operator time lost by refusal class.
