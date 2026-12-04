I would **free capacity for the repair tonight, then remove unrelated stale work from the publish path under a supervised verifier**. State-changing pipeline code should retain stronger pre-merge protection. Exact result reuse is the next investment.

The measurements identify both excess work and a scheduler failure. Fixing either alone leaves the other.

Number labels below: **[P]** taken from the page, including its explicitly marked estimates; **[C]** computed by me; **[G]** guessed effort, scenario, or proposed operating threshold. I reviewed the supplied page and opened the linked primary sources; I have not inspected the implementation.

The accounting matters:

- Wide publishes consumed `130.0 / 151.0 = 86.1%` **[C]** of summed publish wall time.
- Wide-slot waiting alone consumed `78.8 / 151.0 = 52.2%` **[C]**.
- Stale selections consumed `98.9 / 127.7 = 77.4%` **[C]** of pipeline test time.
- These are overlapping costs. Removing test work can also reduce queues; their savings cannot be added.
- The **90% [P, estimate]** standing-red attribution is not established regression attribution. A red appearing in a refusal does not prove that the refusal was wrong.

**Three different ways to cut the cost**

**1. Change the obligation: make a publish pay for its change; maintain background evidence separately.**

Run tests affected by the candidate’s changes, including conservative handling of unknown dependencies. Stop selecting a test solely because another landing made its record stale. A persistent verifier checks stale obligations against immutable snapshots of `main`.

This resembles the repair already described, but I would attach conditions before enabling it:

- Install and supervise the verifier on both machines, with guaranteed execution capacity.
- Deduplicate by test and input fingerprint. Repeated timer invocations must not enqueue the same obligation repeatedly.
- Record which snapshot was tested. A moving tip must not continually restart work and prevent completion.
- Keep stronger pre-merge coverage for launch, accounting, restore, and settings-migration behavior. An incomplete dynamic read record alone is inadequate protection for irreversible effects.
- Persist every new failure as an incident assigned to a continuing service or newly launched repair run. The departed author cannot be the recovery mechanism.

**Savings.** Removing every stale-only execution would remove at most **98.9 test-hours [P]**, leaving:

`127.7 − 98.9 = 28.8 test-hours [C]`

That is a **77.4% [C] ceiling**, not a forecast. It does not remove blind tests or missing-record tests.

If conservative exclusions allow eliminating **50–80% [G]** of stale time, the gross foreground reduction is:

`98.9 × 0.50 = 49.45 test-hours [C]`

`98.9 × 0.80 = 79.12 test-hours [C]`

Actual machine savings equal that reduction **minus incremental background work**. Simply relocating every duplicate execution saves publisher waiting but saves no computation. Background deduplication is essential.

**Build cost.** Review and operationalize the described repair: **4–8 engineer-hours [G]**. Add durable incidents, meaningful coverage-age reporting, and conservative treatment of sensitive machinery: **1–3 engineer-days [G]**.

**What can break.** An earlier change can alter a test’s execution path, making its old read set incomplete. The candidate can then introduce a failure through an unrecorded dependency. Background detection also cannot undo tokens spent or state already mutated. A healthy process heartbeat does not establish adequate verification coverage.

**First slice within hours.** Enable the narrower selection for an explicitly bounded set of reversible, well-understood tools after proving the verifier runs and reports failures. Retain current protection for uncertain and state-changing areas. Measure excluded test-seconds directly.

**2. Keep the obligation, but execute identical tests once: a persistent content-keyed result cache.**

A read record answers “what did this test read previously?” A result cache must answer “has this exact test execution, with equivalent inputs and environment, already succeeded?”

Key successful results by:

- Test code, runner, imports, and complete input contents.
- Arguments, relevant environment, interpreter and dependency versions.
- Directory membership and missing-file observations where they affect behavior.
- Relevant Git metadata, or a controlled replacement for it.
- Platform identity until cross-machine equivalence is demonstrated.

Use a per-key execution lease so concurrent publishers join an existing execution. Preserve completed results across retries, rebases, and author-run termination.

Start with isolated tests whose dependencies are complete. Shell children, Git children, systemd interactions, mutable ledgers, clocks, and external services require explicit modeling or exclusion. Hashing an incomplete read record does not make it complete.

Cache baseline diagnostics separately. For already-red whole-tree checks, compare structured failures against the exact base: additions, worsening, and changes touching the cause remain actionable. “Both exited unsuccessfully” is insufficient evidence of equivalence.

**Savings.** The page does not provide the required measurement: **duplicate test-seconds with identical complete keys**.

Let `d` be the reusable fraction of stale execution time. Savings from that category are:

`98.9 × d test-hours [C]`

At `d = 50% [G]`, that is **49.45 test-hours [C]**. At `d = 0% [G]`, it saves nothing there. Frequent hot-file changes can legitimately invalidate almost everything; no cache can reuse different inputs safely.

The repeat-publish figures show opportunity, not a cache-hit rate: **16 runs made 88 wide publishes [P]**, or `88 − 16 = 72` subsequent publishes **[C]** after those runs’ first wide publish. We do not know how much of their work was reusable.

**Build cost.** Narrow same-machine reuse for already isolated checks: **4–8 engineer-hours [G]**. Reliable manifests, leases, atomic storage, eviction, and shared access: **2–5 engineer-days [G]**. Hermeticizing arbitrary pipeline selftests could take longer.

**What can break.** Missing inputs create false greens. Platform differences create invalid cross-machine hits. Side-effecting tests cannot necessarily be replaced by a cached exit status. A crashed cache must cause execution or an explicit infrastructure failure, never success.

**First slice within hours.** Reuse successful, isolated whole-tree checks across a publish’s own retries when their declared inputs and runner fingerprint match exactly. Log potential hits for pipeline tests before trusting them.

**3. Execute the existing obligation faster: fix admission and resource scheduling.**

This directly addresses the quoted stall without initially changing test selection.

Add another wide check tree on SteveDesktop, dispatch the gate repair ahead of ordinary work, and replace the global load-average veto with explicit resource scheduling. Every limit needs a named danger: memory exhaustion, disk exhaustion, shared-state collision, or unacceptable interference with other workloads.

A scheduler should grant tests a guaranteed execution floor, then lend additional capacity when available. Check trees isolate files; they do not isolate systemd units, ports, shared ledgers, or game state. Tests using those resources need specific locks.

**Savings.** SteveDesktop’s service time follows from:

`(82.1 − 62.1) hours × 60 / 65 = 18.46 minutes [C]`

Using the page’s rounded **18.5 minutes [P]**:

- Current capacity: `60 / 18.5 = 3.24 wide publishes/hour [C]`.
- Arrival rate: approximately **3.4/hour [P]**.
- With another slot and unchanged service time: `2 × 60 / 18.5 = 6.49/hour [C]`.
- Utilization becomes `3.4 / 6.49 = 52% [C]`.

That assumes the extra worker does not materially slow existing work. The observed idle machine supports trying it; it does not prove the assumption.

Even then, a backlog of **six waiting publishes [P]** drains only approximately:

`6 / (6.49 − 3.4) = 1.94 hours [C]`

with continued arrivals and a simplified steady-service model. Extra capacity does not instantly erase the backlog. The repair needs priority.

The **62.1 hours [P]** of SteveDesktop slot waiting is the historical pool this attacks, not a promised saving. Initially it saves **no test computation [C]**.

On Archmagi, if effective parallelism rose from approximately **one [P]** to **four [G]**, the divisible portion of a **27-minute [P]** service could approach `27 / 4 = 6.75 minutes [C]`. Long tests, serial work, and contention make that an optimistic bound.

Disk arithmetic supports a trial: `25 − 2.7 = 22.3 GB [C]` free after another tree, before temporary files and growth.

**Build cost.** Add capacity, dispatch the repair, and verify isolation: **1–3 engineer-hours [G]**, assuming the slot setting is accessible. Resource reservations, fairness, leases, and watchdog behavior: **1–3 engineer-days [G]**.

**What can break.** Extra workers can expose shared-state races, increase resource pressure, and cause more push races between machines. A rejected non-fast-forward push requires fetching, rebuilding the candidate, and revalidating affected checks. More slots cannot substitute for that.

**First slice within hours.** Provision the additional tree, use it for the repair immediately, and observe actual CPU utilization, memory pressure, disk use, and test collisions before increasing concurrency further.

**How other people avoid this**

These are specific mechanisms documented by their implementers. The sources establish the claims stated here; they do not establish that importing a tool will produce comparable savings.

| Practice and tool | What the opened primary source actually claims | Fit here |
|---|---|---|
| **Input-based invalidation and isolated execution — Pants** | Pants describes fine-grained process caching based on inputs, sandboxing, dependency inference, and reuse of coworkers’ results. [Pants engine documentation](https://www.pantsbuild.org/stable/docs/introduction/how-does-pants-work) | Strong fit for isolated Python checks. Dynamic children and mutable host state need work. Trial selected checks before considering a repository-wide migration. |
| **Shared action/result caches — Bazel and bazel-remote** | Bazel documents action metadata and content-addressed outputs, with reuse conditional on reproducibility. `bazel-remote` supplies a self-hosted HTTP/gRPC cache with disk limits and eviction. [Bazel caching](https://bazel.build/remote/caching), [bazel-remote](https://github.com/buchgr/bazel-remote) | Fits machines without hosted CI. Persistent results survive agent termination. The server solves storage and transport; trustworthy cache keys remain your responsibility. |
| **Speculative merge queues — Zuul** | Zuul tests ordered speculative prefixes concurrently. If an earlier change fails, dependent candidates are tested again without it. Its documented worst case falls back to serial progress. [Zuul project gating](https://zuul-ci.org/docs/zuul/latest/gating.html) | The mechanism fits; operating the full platform may be disproportionate. A shared coordinator could dispatch to both machines. It needs durable ownership and extra speculative capacity. |
| **Merge trains — GitLab** | Each queued candidate is tested together with predecessors. A failing candidate is removed and later pipelines restart. This checks intermediate prefixes rather than only the final combined tip. [GitLab merge trains](https://docs.gitlab.com/ci/pipelines/merge_trains/) | Addresses the earlier broken-prefix objection to batching. GitLab itself introduces substantial platform machinery here. Queue correctness is useful; adopting it tonight is unnecessary. |
| **Fast presubmit, broader post-submit, persistent repair ownership — Google TAP** | Google describes fast presubmit subsets, asynchronous affected tests, a Build Cop responsible for failures, failing-batch isolation, and high-confidence automatic rollback. [Google’s CI chapter](https://abseil.io/resources/swe-book/html/ch23.html) | Fits only with a durable replacement for the human Build Cop. Post-submit verification is appropriate where delayed detection and ordinary reverts actually contain the harm. |
| **Culprit finding — Chromium Findit** | Findit reproduces failures on revisions in the regression range, uses heuristics and bisection, checks reliability before test-failure analysis, and documents automatic reverts for identified compile culprits. [Findit failure analysis](https://sites.google.com/chromium.org/cat/findit/reliable-failure/waterfall-failures) | The technique fits local workers. Preserve snapshots and logs; reproduce in isolated state. Git bisection against live ledgers would be dangerous, and bisection assumes suitable regression behavior. |
| **Last-known-good revisions — ChromiumOS LKGR** | ChromiumOS defines LKGR as the latest build passing its tests. That establishes a tested-revision concept, not compatibility with arbitrary newer mutable state. [ChromiumOS glossary](https://www.chromium.org/chromium-os/developer-library/glossary/) | Useful for reproducible tool artifacts and consumers pinned to compatible state. A code pointer alone does not solve this repository’s settings/ledger concern. |
| **Declared time/resource budgets — Bazel** | Bazel specifies test sizes, timeouts, hermetic dependencies, and resource expectations; it recommends appropriately tight timeouts without introducing flakiness. [Bazel test specification](https://bazel.build/reference/test-encyclopedia) | Directly applicable in the current runner. A timeout produces an explicit failure or infrastructure outcome. Faster tests require removing real waits, repeated setup, or oversized integration scope. |

An additional operational precedent matters: Chromium’s sheriff documentation explicitly preserves a route for fix commits while ordinary submission is closed. Its documented route permits bypass; your reserved repair route can retain checks. The relevant principle is independent recovery access. [Chromium sheriffing](https://chromium.googlesource.com/chromium/src.git/+/28cd42b49b5f93a409d6daf04e8258d569e8ff47/docs/sheriff.md)

**What must prevent this exact stall**

The invariant should be **bounded admission with independent recovery capacity**:

> Runnable gate work must receive available compatible capacity. Ordinary publish saturation must never consume the resources needed to diagnose and repair the gate. Every accepted job must make progress or reach an explicit infrastructure outcome within a bounded interval.

This requires more than an alarm.

| Condition | Alarm | Automatic act |
|---|---|---|
| Runnable checks wait while reserved execution capacity is unused | No dispatch or completion for **2 minutes [G]**, with queued runnable work and available resources | Reconcile worker leases, provision an allowed spare tree, and dispatch. Use CPU utilization and pressure measurements; load average alone cannot establish resource exhaustion. |
| A gate repair waits behind ordinary publishes | Repair has not started within **2 minutes [G]** | Start it in the reserved repair tree with reserved execution capacity. Retain behavior checks and ordinary fast-forward publication. |
| Ordinary demand exceeds service capacity | Oldest unstarted job exceeds **10 minutes [G]**, or the backlog grows persistently | Stop admitting more foreground waits; return a durable job receipt or explicit capacity rejection. Dispatch existing work fairly and preserve the repair reservation. |
| Background verification stops or cannot catch up | Missing heartbeat, missing completion progress, or oldest uncovered obligation exceeds **15 minutes [G]** | Restart or fail over the verifier. Disable relaxed selection for affected risk classes if coverage cannot be restored. Keep recovery capacity available. |
| A worker dies holding a slot | Lease heartbeat expires | Verify process death before reclaiming resources; retry from preserved evidence. Never reuse a tree still being mutated. |

The verifier alarm must track **age of uncovered input versions**, not merely the number of stale records. Repeated hot-file changes can make a running verifier fall permanently behind.

These controls must live in a supervised, versioned service outside disposable author runs. Existing clones must actually use that service or receive its live policy; landing changed scheduler code does not automatically update already-running gates.

Across machines, a durable coordinator should own job state and final publication. Workers can execute independently, but target movement must invalidate affected evidence. Coordinator failure should produce an explicit unavailable state.

No finite hardware can guarantee fast successful publication under unlimited arrivals. Bounded admission, explicit failure, and reserved recovery capacity can prevent hours of silent waiting on an idle machine.

**My order of work**

**Tonight:** apply capacity relief first. Give the queued repair the additional SteveDesktop tree and explicit priority. Verify that it runs with real execution capacity. Install the missing verifier, reserve its resources, and demonstrate failure delivery to a persistent incident owner. Then enable narrower stale selection for the bounded safe subset. Add the oldest-wait and no-progress alarms immediately.

For standing whole-tree reds, establish exact baseline diagnostics and enforce differential rejection. Do not turn the page’s estimated attribution into a blanket exemption.

**Tomorrow:** replay the timing records through the proposed selector and record avoided test-seconds. Instrument complete-key duplicate work, retry reuse, verifier coverage age, and resource waiting. Introduce durable publish jobs so authors can finish their runs while the service owns landing, conflict handling, and repair escalation.

**This week:** extend trustworthy result reuse, improve dependency completeness, and address expensive selftests individually. The longest **16 tests [P]** account for **1,901 of 3,874 seconds [P]** in an Archmagi pass. Halving their duration **[G]** would save:

`1,901 / 2 = 950.5 seconds [C]`

`950.5 / 3,874 = 24.5% of a full pass [C]`

That is worth pursuing after eliminating redundant passes. Inspect polling, sleeps, repeated subprocess setup, and unnecessary live-system integration before rewriting assertions. Consider speculative queueing only if target churn remains material after these changes.

**The measurement that would change my pick is newly introduced, reproducible failures caught exclusively by stale-only executions, classified by harm.** Compare the old selector and proposed selector on identical preserved candidates. If stale-only checks uniquely prevent state-corrupting failures, retain that coverage and favor caching, isolation, and capacity. If their failures are overwhelmingly standing reds and their work duplicates identical inputs, reduce the stale tax aggressively.

Raw non-zero exit counts cannot answer that question.