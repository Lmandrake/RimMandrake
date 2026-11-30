# GPT critique (2026-11-29, 6:42 PM to 6:45 PM PST)

The reviewer saw `00-problem.md`, `census.md` (as corrected after the blind pass) and `01-design.md`, with no author
named. Tool: `python3 src/RimMandrake/Utils/gpt_consult.py` (the one Codex door), effort high. Consult ids: blind
`consult-20261129-183439-25496-abe210`, critique `consult-20261129-184220-54174-d0bc93`. One critique, no second round.

The reviewer did not have its own blind answer in view (finding 5), because each consult starts fresh. The two answers
were compared by hand in `options.md` §6.

Each finding is a lead, not a fact. Its status after the check is in `02m-remeasure.md`. The answer below is word for
word.

---

1. **(b) Option A:** The strongest starting point, but types and ranges are insufficient. It needs cross-setting invariants, atomic admission/reservation, expected-revision writes, and retry deduplication. Missing costs include backup/restore, schema compatibility across old clones, and a staged migration with rollback. A dashboard over independent stores does not make them one authority.

2. **(b) Option B:** It fails the stated no-publish requirement. Union merging preserves lines; it does not establish ordering, uniqueness, or consistent interpretation of competing acts. A single writer needs enforcement and recovery. Unchecked publication preserves history, not review. Keeping SteveDesktop operational also requires replacing its existing Archmagi admission dependency; pulling settings alone cannot accomplish that. Improve B into an explicitly bounded offline replica, if offline operation becomes a requirement.

3. **(b) Option C:** It bundles a service, store consolidation, and execution leases unnecessarily. These are independent decisions. A small authenticated endpoint over the existing store need not replace working account tools or game locks. Leases need fencing against an isolated worker continuing after expiry. Specify deadlines, retry semantics, supervision, recovery, and the boundary between desired policy and observed execution. A third machine is not the decisive threshold.

4. **(a) Option arithmetic/scope:** A’s cost calculates correctly: \(6×2+5×1.2=18\), through \(9×3.5+6=37.5\) million tokens. B’s stated basis gives **6–17.5**, rather than 8–18; C gives **36–105**, rather than 50–100. Those narrower estimates need explanation. A’s listed group-1 files cover **24** steering acts, not the claimed 26: `red_dispatch` and `quiet_scan` are also omitted.

5. **(a) Earlier blind answer:** It is absent from the supplied conversation and files. I cannot honestly name what it contained that this design lacks, or establish a direction neither answer considered.

6. **(b) Additional direction:** Separate storage choice, access protocol, migration scope, and execution coordination. A can gain a narrow remote endpoint without becoming C’s broader replacement project. That improves these options; it does not justify inventing a fourth.

7. **(b) Missing-row seed rule:** Reject it. A deleted row, incomplete restore, or incompatible declaration could silently reinstate a permissive starting value. Recording that mistake as an act does not make it safe. Readers should never repair operational policy. Seed through an explicit, audited migration; a missing required row must stop admission and name the setting.

8. **(b) SSH:** Fetch one coherent, revisioned decision or snapshot, not individual settings through separate round trips. Require bounded timeouts, structured responses, restricted commands, and atomic authoritative admission. Otherwise mixed revisions and stale pre-launch decisions remain possible. “Reads again” does not specify when permission becomes binding.

9. **(a) Tests and git:** `db_path()` isolates callers using that accessor; it cannot establish that tests *cannot* read production SQLite directly, other live stores, subprocesses, or SSH. Also, periodic current-value exports cannot make `git log -p` the history of **every** value: intermediate changes can disappear between snapshots. The transactional act log must retain them; git is an eventually updated audit replica. Restore authority and export-failure handling are unspecified.

10. **(a) Star—every launch is admitted centrally:** The census reports this, but 13 callers and observed admissions cannot prove absence of bypasses. There is also an unresolved count mismatch: **1,988** runs in the table versus **1,991** in the prose; the listed family counts total 1,991.

11. **(a) Star—tests cannot read the live store:** Overstated for the reason in finding 9. The files support accessor isolation, not comprehensive exclusion.

12. **(a) Star—under three file steering acts daily:** Correct within the census’s selected scope: **37/14 = 2.64**, or **31/11 = 2.82**. These are file changes, not distinct commits. Schedule and Operations value changes are excluded; this is not a count of every operational settings change.

13. **(a) Star—125–216 tests for a settings line:** Incorrect conflation. Computed settings-only selections are **113–127**, or **zero** for the five omitted files. The **173–216** observations concern wide machinery changes, with no settings-only publish observed. “31 tests” means last-green recorded readers, not proof that only 31 can read it.

14. **(a) Star—settings cause at most 2% of refusals:** Unsupported. A floor from incomplete observations cannot establish an upper bound. The two cited events are about **0.59% of 337 observed refusals**, without proving the true share. Section 1’s corresponding **98%** conclusion is therefore also unsupported.

15. **(a) Stars—remote reads and SSH latency:** Literal path references support identifying candidate readers, not their actual decision-time behavior or freshness. The measured SSH direction was **Archmagi → SteveDesktop**; the proposed remote read requires the unmeasured reverse direction. “About two seconds” is established only for those three measured calls.

16. **(b) No-live-state remedy:** Needed independently. An environment flag helps only if every relevant access honors it. Enforce injectable boundaries for load, time, accounts, games, network, and subprocesses, with isolated stores and fixtures. Cover missing-state and failure behavior. The 188 count includes stubbed readers; it is not 188 demonstrated live dependencies. The one-to-two-run estimate lacks a coverage plan.

17. **(b) Selective-check remedy:** Still needed for text and definitions as well as code. Refreshing read records may repeatedly lose the race against machinery churn and consume additional check capacity. Recorded reads also miss unexecuted branches. Selection needs conservative dependency handling, including new/deleted files and conditional reads; adding the five missing files fixes only one demonstrated gap.

18. **(b) Shared-list remedy versus integration lane:** Sound targeted work, **not a demonstrated replacement**. The explicitly named list/generated conflicts total **40 of 101**, below a majority; some historical `boundary_check.py` conflicts may already be addressed by its extraction. Per-row files still need semantic uniqueness checks, deterministic aggregation, and deletion handling. Removing generated output requires reproducible generation and freshness guarantees at consumption. A machinery lane addresses incompatible code integration; it cannot alone eliminate races from other repository writers. Measure after targeted changes, but retain the lane decision.

19. **(b) Fifth remedy:** Preserve the candidate commit and report actionable failures. Auto-repair only deterministic mechanical issues, expose the diff, and rerun validation. Missing deadlines, unjustified budgets, and allowlist entries can encode substantive omissions; automatically waiving them would weaken protection. The supplied files do not independently substantiate the asserted repository rule that form faults never stop work.

20. **(b) Pick:** Choose **A, groups 1 then 2**, alongside deterministic-test and publish-door fixes. I agree with section 6’s direction, but its migration is not yet implementation-ready, and keeping account policy elsewhere means the “single authority” goal remains partial. The **single most important change** is to make explicit, audited, fail-closed migration a prerequisite: remove reader-triggered seeding entirely.
