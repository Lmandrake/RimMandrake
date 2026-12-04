I would start with controlled capacity relief and an immediately usable recovery route. I would not enable B3 as written, trust B2’s current soundness argument, or build C1 before resolving its contradictory verification promises.

I reviewed the supplied text and opened the primary sources linked below. I did not inspect implementation code or live machines.

**Number labels:** **[P]** means reported by a supplied page, including estimates; **[C]** means computed here; **[G]** means a proposed threshold, hypothetical scenario, or guess. Claim numbers and option names are identifiers.

**First: attack and improve A, B and C**

**A — Capacity relief addresses the observed stall, but the proposed controls do not yet establish safe capacity or guaranteed recovery.**

**A1: the extra capacity is plausible; the promised saving is unsupported.** SteveDesktop had idle capacity at the observed moments **[P]**. That supports a concurrency trial. It does not establish that service time stays constant when more publishes execute together.

There is also an unresolved accounting choice: are the proposed three slots **[P]** ordinary slots, with recovery capacity additional, or total slots with one reserved **[P]**? With unchanged service time:

- Three ordinary slots give approximately **35.1% utilization [C]**.
- Three total slots with one reserved leave approximately **52.6% ordinary utilization [C]**.

The design uses the first calculation while also promising a reservation. It must budget both trees and actual execution resources consistently.

A queue at low average utilization can still have substantial waits under synchronized arrivals, long-tail service times, resource locks or outages. The promised elimination of at least **80% [P, estimate]** of SteveDesktop’s waiting is not established.

Moving the root also has more costs than disk speed: permissions, filesystem behavior, temporary files, Git operations, tree cleanup, and lock identity. Existing workers may still hold trees and locks under the old root. A new root must not accidentally create a separate semaphore namespace that admits additional work beyond the intended global limit.

**Improve it:** add capacity in a controlled step, keeping the old configuration available. Measure completed checks per unit time and resource pressure, rather than merely counting occupied trees. An additional tree on the existing volume nominally leaves:

`25 − 2.7 = 22.3 GB [C]`

before temporary files and growth. That is a credible immediate option; moving everything to an unmeasured disk need not precede relief.

**A2: a reserved tree is not a recovery guarantee.** Recovery can still wait for per-check slots, a host-state lock, a final publication lock, disk space or the load veto. It can also execute the same broken gate implementation it is supposed to repair.

Reserve an entire executable route: tree, bounded CPU and memory allocation, required shared-resource access, and publication priority. Maintain a known working bootstrap procedure outside disposable author runs. Recovery should retain behavior checks and ordinary fast-forward publication.

An incident string alone is also insufficient admission control: every blocked agent can claim its change repairs the pipeline. Record a durable incident, limit concurrent recovery work, and give ordinary work aging or another starvation protection.

**A3: “take newest HEAD when the turn comes” changes the submitted job.** A run can submit reviewed commit X, continue editing, and have unreviewed commit Y published later. Worse, early checks can pass on X while the eventual replay uses Y.

Pin the requested commit. A later request may explicitly supersede an unstarted request, with a new identity and invalidation of affected evidence. Deduplicate per logical publish request or run; “per clone” is easily defeated by additional clones.

Moving fast checks earlier is useful, but their evidence must remain tied to the candidate and input fingerprint. Main may move during the wait. Early checking must not become permission to publish an obsolete candidate.

Nor are all whole-tree checks necessarily cheap admission checks. The page reports **32 checks [P]**, averaging **6–11 seconds each [P]**. Separate inexpensive form validation from broader tree work; otherwise admission can reproduce the same resource queue outside the wide-slot accounting.

**A4: “four slots cannot make a pile-up” is false.** Four tests **[P]** can each spawn subprocess pools, allocate substantial memory, or block on shared storage while other workloads already saturate the host. Core count alone proves nothing about those resources.

Give the gate a bounded resource allocation, preferably enforced by the operating system, and schedule within it. Distinguish CPU-bound tests, memory-heavy tests and tests requiring exclusive host resources. Reserve execution capacity rather than exempting arbitrary processes from overload control.

**A5: automatic slot addition is an actuator with failure modes.** A periodic observer cannot promise a recovery start within **two minutes [P]** unless its observation and dispatch intervals support that promise. More importantly, adding slots does not fix a dead holder, conflicting lock namespaces, stalled subprocesses or incompatible resource requirements.

Use a single authoritative capacity policy, leases with process-death checks, bounded scale-up and scale-down, and an independent watchdog. A host unreachable from the observer must remain “unknown,” not be interpreted as free capacity.

Concrete acceptance tests for A, all hypothetical **[G]**:

| Counterexample | Required behavior |
|---|---|
| Ordinary work occupies every normal tree and every normal check token; recovery arrives. | Recovery obtains its reserved execution resources. |
| A test spawns enough children to exhaust its resource allocation. | Resource enforcement contains it; recovery remains runnable. |
| The kept root changes while old workers remain active. | Old and new workers respect one capacity accounting scheme. |
| Main advances after early checks finish. | Publication revalidates affected evidence against the eventual candidate. |
| A queued clone’s HEAD changes after submission. | The pinned commit remains the job; replacement is explicit. |
| A worker dies, then restarts while a watchdog considers reclaiming its tree. | Fencing prevents concurrent mutation or duplicate publication. |

**B — Work elimination contains several different risk changes. They should not share one safety argument.**

**B1: the corrected benefit is real but narrower than either the original problem or the earlier answer suggests.**

The reported median changes from **222 to 170 tests [P]**:

`(222 − 170) / 222 = 23.4% [C]`

That is a reduction in the reported median count, not a measured reduction in test-seconds, CPU use or publish wall time. It is also not necessarily the median percentage reduction for individual publishes.

The median **80 direct readers [P]** is a lower bound from surviving records. It is not a justified selector target. Subtracting it from another median would not establish the median avoidable work.

B1’s failure mode deserves a concrete test:

> A test’s old green execution reads a dispatcher and implementation A. An earlier landing changes the dispatcher to implementation B. The test has not rerun. The candidate changes B incorrectly. Its changed paths do not intersect the old read record, so B1 skips the test even though it would fail.

This is an interaction between an earlier landing and the candidate. Calling the missed test “somebody else’s stale work” understates the candidate’s contribution.

The background job is therefore part of the safety case. It must have guaranteed resources, durable ownership, immutable tested snapshots, failure delivery and coverage-age monitoring. The pages explicitly report that this mechanism was absent on SteveDesktop and frequently stopped on Archmagi **[P]**. Landing selection relaxation before fixing that reverses the dependency.

**Improve it:** initially retain stronger foreground protection for state-changing machinery and its dependency closure. Merely listing entrypoint filenames is insufficient: a launcher can become unsafe through a shared helper. Expand relaxed selection only with evidence about uniquely missed regressions and detection delay.

Verification must also avoid endless pursuit of a moving tip. Complete work on an immutable snapshot, carry evidence forward where inputs match, and track the oldest uncovered obligation. Testing only a later tip can miss a temporary regression that already harmed consumers.

**B2: content-keyed reuse can be sound, but “same bytes previously read” is an incomplete condition.**

There is a valid conditional argument:

> If an execution is deterministic, every influential input and observation is represented, and those observations match, the execution can be reused.

Under those conditions, it follows that control flow and subsequent reads repeat. Dynamic reads do not inherently defeat caching.

The design has not established those conditions. File contents alone omit:

- File existence and failed opens.
- Directory membership, glob results and import-search behavior.
- Paths, permissions, executable bits and symlink targets.
- Arguments, environment, interpreter, installed packages and runner behavior.
- Git state and relevant repository metadata.
- Time, randomness, network responses and mutable host state.
- Required outputs or side effects of the test itself.

Concrete counterexample:

```python
if Path("emergency_override").exists():
    assert validate_override()
else:
    assert normal_behavior()
```

The first execution succeeds without that file. Creating it changes no previously read file bytes. Unless the missing-path observation is recorded, the old green result appears reusable.

Another counterexample is an unchanged script whose executable permission is removed. Content bytes match; launching it does not.

Excluding tests with known blind reads helps, but does not prove all remaining inputs are visible. A previously unobserved branch can introduce a child process or host-state dependency.

“B2 does not widen B1’s loss” is therefore too strong. Keeping historical results and sharing them across machines extends the time and environments over which incomplete evidence can be trusted. Conditional equivalence is defensible; unconditional equivalence is not.

**Improve it:**

- Start with isolated checks and explicit input manifests, including the test and runner.
- Validate a stored manifest against an immutable candidate; do not hash files while they can change underneath the test.
- Partition by platform and toolchain until equivalence is demonstrated.
- Use a per-key execution lease so simultaneous misses join one execution.
- Restore required outputs and dependency evidence on a hit; an exit status alone may be insufficient.
- Treat missing, corrupt or incompatible cache entries as misses.
- Include cache format, runner and instrumentation versions in invalidation.
- Bound storage and cleanup costs.

Shadow mode should execute would-be hits and compare both results and newly observed dependencies. It measures opportunity and catches some unsoundness. A day without disagreement does not prove completeness.

The proposed **30–50% saving [P, estimate]** has no demonstrated connection to complete-key duplicate test-seconds. Retry counts are an opportunity indicator, not a hit-rate measurement.

**B3: the whole-file fallback does not make function tracing safe.**

The fallback triggers when an edit is outside a function body. Several effects of a body edit do not require executing that body:

- A census test reads the source of `launch()` and asserts that a guard exists.
- A registry fingerprints callback bytecode without calling callbacks.
- A test inspects whether a function is a generator; changing an unexecuted `yield` changes that property.
- A subprocess executes the function, but tracing covers only the parent.
- A syntax error inside an unused function prevents the entire module from importing.

All are counterexamples to “only tests that executed the edited function can change result.” Most edits above are inside a function, so the stated fallback does not fire.

Dynamic dispatch alone is not a proof of unsoundness: complete tracing under controlled inputs can capture executed callees. The actual questions are observation completeness, reflective uses, structural changes and correspondence between the traced version and candidate.

**Improve it:** keep whole-file dependencies for source readers, reflective checks and uninstrumented children. Always validate parsing and compilation. Treat function additions, deletions, signatures, decorators, defaults, class structure and unresolved mappings conservatively. Version coverage against exact source. Trial finer selection only for allowlisted modules with suitable tests.

For these hubs, extracting cohesive modules and removing unnecessary imports may produce a simpler, more trustworthy dependency reduction. Function tracing is not automatically the cheapest next step.

**B4: repair the reds, but do not equate two repairs with a green pipeline.**

The pages establish two lint failures at a particular revision **[P]**. They also name other repeatedly failing checks. They do not establish that repairing the two lint sites makes every relevant test green.

Baseline reuse needs the exact base snapshot and structured diagnoses. Equal failing exit codes do not establish equal failures. A candidate can fix an old failure and introduce a different one while leaving the exit code unchanged.

A background reading may not yet exist for the current base. In that case the system needs baseline execution or other valid evidence. “Once per tip” is also potentially expensive; valid input-keyed reuse is a better unit than revision identity.

**B5: runtime is a cost signal, not a safety classification.**

A slow settings-migration test may protect against irreversible damage. A fast cosmetic test may protect almost nothing. A universal **60-second cutoff [P]** does not identify which belongs after landing.

Use time budgets to expose expensive tests and enforce explicit outcomes. Investigate sleeps, polling, repeated setup and oversized integration scope. Replace real waiting with controlled clocks where appropriate; retain meaningful integration coverage.

Halving the reported slow-test work would save:

- Archmagi: `1,901 / 2 / 3,874 = 24.5% [C]` of that full pass.
- SteveDesktop: `65% / 2 = 32.5% [C]` of its reported full-pass work.

Those are conditional work reductions, not guaranteed wall-time reductions.

Concrete acceptance tests for B, all hypothetical **[G]**:

| Mechanism | Counterexample to exercise |
|---|---|
| B1 | Earlier dispatcher change plus candidate edit to a newly reached implementation. |
| B1 verifier | Continuous hot-file churn while an older verification remains unfinished. |
| B2 | Create a previously missing input, change directory membership, change environment, or change executable permission. |
| B2 | Concurrent publishers request the same key; the executing worker dies. |
| B2 | A cached test originally created an artifact required by the next check. |
| B3 | Source inspection, generator classification, subprocess execution and syntax failure inside an otherwise unexecuted body. |
| B4 | Base and candidate both fail, but with different causes. |

**C — The train description combines incompatible guarantees, and slow post-submit checking is a separate decision.**

**C1 cannot both test only the combined tip and claim every prefix was verified.**

Suppose change A removes a required guard and change B restores it. The combined tip passes. The prefix containing A fails. A single union test pass at the final tip cannot distinguish this from a sequence whose every prefix passes.

A genuine prefix train tests A, then A+B, then A+B+C, possibly speculatively in parallel. That can reduce latency, but it does not divide computation by the number of cars. Content-keyed reuse can eliminate unchanged actions between prefixes; that saving belongs to B2.

Alternatively, check only the final batch snapshot and update the remote ref atomically. That can be a legitimate policy, but it explicitly gives up verified intermediate prefixes. It must address commit-level attribution, reverts and any consumer that processes commit history.

The claim of **135 passes [P]** also overstates the current unit: these were selected-test executions per wide attempt, not necessarily identical full-suite passes.

The estimated **1.1–2.4 cars per train [P]** is not established by arrival rate multiplied by service time. That product estimates arrivals during a service interval under assumptions. Batch size additionally depends on existing backlog, dispatch policy, competing workers and service-time changes.

Nor does batching create “a queue that cannot grow without bound.” Replay, conflict handling, failing-batch isolation and test work all consume service capacity. If demand exceeds successful landing capacity, backlog still grows.

**Improve it:** choose prefix verification or final-snapshot verification explicitly. Bound batch size and collection delay. Preserve a fast lane. Keep immutable requests, record dependencies between changes, and measure successful throughput including discarded speculative work.

A failed combination is not necessarily a defective individual car. Two changes can pass separately and fail together. Removing one can make a dependent change invalid. Culprit reporting must represent interactions and dependencies rather than inventing a single guilty change.

**C2 should be decided by harm and containment, not duration.**

The supplied settings-migration incident already demonstrates why a revert may not undo exposure **[P]**. Launching a repair run is not sufficient ownership unless a durable service verifies that it starts, progresses and resolves the incident.

Culprit searches also need isolated state. Repeatedly executing historical restore or accounting behavior against live ledgers is unacceptable. Binary search additionally needs care when failures are non-monotonic or interaction-dependent.

**C3 is useful without C1 or C2.** Durable publish jobs solve the vanished-author problem and idle-agent cost regardless of batching. Move that work forward independently.

The receipt must identify the submitted commit. Conflicts after author termination require an explicit outcome and assigned follow-up; the service must not silently invent semantic conflict resolutions. Crash recovery needs idempotent publication and fencing.

Concrete acceptance tests for C, all hypothetical **[G]**:

- Broken A followed by repairing B: distinguish prefix verification from tip-only verification.
- Independently green A and B whose combination fails: retain interaction attribution.
- B depends on A, and A is removed: do not treat B as an independent retry.
- Main changes from the other machine during verification: reject obsolete publication evidence.
- The service crashes after a successful push but before recording completion: recover without duplicate publication.
- A slow test detects irreversible state harm: demonstrate containment before permitting post-submit placement.

**Second: what the design missed, and what the outside sources actually support**

The earlier answer contains several mechanisms that deserve restoration:

- A supervised verifier with guaranteed resources and coverage-age monitoring **before** relaxed selection.
- Complete execution keys, missing-input observations, platform partitioning and per-key execution leases.
- Narrow retry reuse for isolated whole-tree checks as an initial cache implementation.
- A smaller capacity trial on the existing disk.
- Durable incidents and explicit infrastructure outcomes instead of indefinite waiting.
- Independent recovery access and protection against dead slot holders.
- Cross-machine ownership of final publication and target-movement handling.

Its stale-hour arithmetic must be discarded. After the reason-label correction, neither **98.9 hours [P]** nor **77.4% [C, based on those labels]** is a valid ceiling on unrelated stale-only work. Its subsequent savings scenarios inherit that error.

Other missing options are removing accidental hub dependencies, isolating host-state tests, prioritizing cheap high-yield checks, and reducing repeated setup. These can reduce cost without weakening selection.

I do **not** see a fourth possibility proven to beat controlled A for immediate relief. There is, however, a missing architectural option: **separate publishing code from activating state-changing pipeline behavior**.

Keep development history advancing while launching, accounting and migration consumers use a verified release artifact or compatible code-and-state bundle. Require explicit activation of hazardous changes, with schema compatibility and migration controls. A last-known-green code pointer alone does not solve this; the earlier objection about newer settings and ledgers remains valid.

This could make eventual post-submit verification safer than C2 as written. It changes deployment and state ownership, so it is not an immediate capacity fix.

For the design’s outside-practice list:

| Design line | Verdict | What the opened primary sources establish |
|---|---|---|
| Content-keyed shared results mean the same test never runs twice. | **Overstated.** | Shared caching exists in [Bazel](https://bazel.build/remote/caching), [Buck2](https://buck2.build/docs/concepts/buck_settings_reference/), [Pants](https://www.pantsbuild.org/stable/docs/introduction/how-does-pants-work) and [Nx](https://nx.dev/docs/features/ci-features/remote-cache). Reuse depends on correct inputs and reproducibility. Eviction, disabled caching, unavailable caches and concurrent misses defeat “never twice.” |
| Function-level dependency selection is what testmon, Google and Meta do. | **Overstated; the examples are not equivalent.** | [Testmon](https://www.testmon.org/) confirms executed-code dependency selection, while explicitly excluding some non-code dependencies. [Google’s call-graph research](https://research.google/pubs/regression-test-selection-at-scale-3/) describes ranking-based selection. [Meta’s account](https://engineering.fb.com/2018/11/21/developer-tools/predictive-test-selection/) describes probabilistic selection learned from historical outcomes. Neither establishes the design’s blanket function-trace safety claim. |
| Queues check several changes in one pass and land together. | **Overstated.** | [GitLab](https://docs.gitlab.com/ci/pipelines/merge_trains/) and [Zuul](https://zuul-ci.org/docs/zuul/latest/gating.html) document separate speculative prefix verification and restarting successors after failures. [GitHub](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue) explicitly distinguishes merge limits from combining builds. [bors](https://bors.tech/documentation/) supports batching, but these systems are not all one-pass batching mechanisms. |
| Fast presubmit, broader post-submit, culprit finding, rollback and persistent failure ownership. | **Confirmed as a family of practices; overstated as a uniform package.** | [Google’s TAP account](https://abseil.io/resources/swe-book/html/ch23.html) supports presubmit subsets, asynchronous affected tests, batch isolation, Build Cops and high-confidence rollback. The **ten-minute guideline [P]** is documented by [Fowler](https://martinfowler.com/articles/continuousIntegration.html). [Chromium gardening](https://chromium.googlesource.com/chromium/src/+/refs/heads/main/docs/gardener.md) establishes repair ownership; [ChromiumOS’s glossary](https://www.chromium.org/chromium-os/developer-library/glossary/) defines LKGR. None establishes compatibility with arbitrary newer mutable state. |
| Tests have sizes and time limits; slow tests are defects. | **Overstated.** | [Bazel’s test specification](https://bazel.build/reference/test-encyclopedia) defines resource sizes and several timeout classes. It explicitly accommodates legitimate long tests. Excess duration relative to the test’s purpose is the defect. |
| Checks use separate capacity and repairs receive queue priority. | **Confirmed as available practices, not universal behavior.** | [Google](https://abseil.io/resources/swe-book/html/ch23.html) documents datacenter execution. [bors](https://bors.tech/documentation/) exposes queue priority. Priority still needs reserved or available resources to guarantee timely execution. |

A practice the list materially lacks is **enforcing input isolation rather than merely observing dependencies**. [Bazel’s sandboxing documentation](https://bazel.build/versions/7.7.0/docs/sandboxing) explains how undeclared inputs produce incorrect reuse and how isolation constrains access. Here that supports both trustworthy caching and concurrent test execution.

Independent recovery access is another concrete precedent: [Chromium permits repair and revert submissions while ordinary submission is closed](https://chromium.googlesource.com/chromium/src/+/refs/heads/main/docs/gardener.md). The applicable principle is preserving repair access; this repository can retain its checks on that route.

**Third: starred claims, arithmetic and required measurements**

| Starred claim | What the text establishes | What must be checked before the dependent action |
|---|---|---|
| **#1: slot waiting** | `78.8 / 151.0 = 52.2% [C]`. Internally consistent. These are summed publisher-hours, not elapsed machine-hours. | Independently reconstruct timing categories, retries and unfinished jobs. This need not delay a reversible capacity trial. |
| **#2: idle SteveDesktop** | Historical observations are reported **[P]**; they cannot establish present conditions. | Before increasing concurrency, inspect current CPU use, memory and I/O pressure, disk space, runnable jobs and lock holders. Load average alone is insufficient. |
| **#3: kept-root relocation** | An assumption, not demonstrated behavior. “Moves every tree” also implies cleanup that a setting may not perform. | Inspect actual path construction and lock locations; launch a disposable worker and observe all created paths. Check coexistence with old workers before migration. |
| **#4: new disk performance** | Unmeasured. | Run representative check workloads and a concurrency trial. A full pass is useful, but alone does not establish concurrent behavior. |
| **#5: `load_cap` protection** | A docstring assertion, not verified protection. | Inspect call sites and test actual admission under resource pressure. Check mixed old/new slot counts and whether policy is global or independently interpreted by each process. |
| **#6: corrected B1 selection** | **222 → 170 tests [P]** on the reported **35-publish sample [P]**. Arithmetic supports **23.4% [C]**, not a runtime forecast. | Independently replay preserved candidates, records and bases. Include missing records, blind reads, imports, renames and deletions. Measure paired test-seconds and results on both machines, including sensitive-file exclusions. |
| **#8: B2 saving** | **30–50% [P, estimate]** is unsupported. | Measure complete-key duplicate work after B1, weighted by avoided runtime and including hashing, retrieval, waiting and background work. Validate would-be hits while executing them. |
| **#11: service time** | SteveDesktop: `(82.1−62.1)×60/65 = 18.46 minutes [C]`. Archmagi: `(47.9−16.7)×60/70 = 26.74 minutes [C]`. | These are occupied service intervals, including internal waits and overhead. Measure their distributions and dependence on concurrency before forecasting capacity. |
| **#13: existing process settings** | Process-local environment makes external configuration changes unlikely to affect existing processes. It does not prove the entire slot protocol. | Exercise existing holders, existing waiters and new workers together. Verify safe cancellation/relaunch and consistent semaphore namespaces. |

The blockers are specific. Verify **#3–#5 and #13 before root migration or automatic expansion**. Verify **#6’s selector and the verifier’s operation before sensitive B1 relaxation**. Verify B2’s key correctness before trusting any hits; **#8** determines whether expansion is worthwhile, not whether a narrow safe cache can be trialed.

Additional accounting corrections:

- Wide publishes account for `130.0 / 151.0 = 86.1% [C]` of summed publish wall time.
- At the rounded **19-hour window [P]**, arrivals are approximately **3.42/hour [C]** on SteveDesktop and **3.68/hour [C]** on Archmagi.
- Using the computed service intervals gives approximately **105.3% [C]** and **82.1% [C]** nominal utilization. The page’s Archmagi **84% [P]** is close enough to be explained by rounded inputs.
- SteveDesktop’s historical slot waiting is **62.1 hours [P]**. It is an addressable pool, not a forecast saving.
- The subgroup contributes `88−16 = 72 repeat attempts [C]`. Across all reported runs, `135−52 = 83 attempts [C]` follow each run’s first wide attempt. Neither figure measures identical work.
- The **32 non-landings [P]** overlap repeat attempts; do not add them to create another savings pool.
- A non-zero exit, or a standing-red name in a refusal, does not establish that the refusal was incorrect.
- Savings from A and B overlap: less work also reduces queue waiting. They cannot be added directly.

The equation in the design is explanatory shorthand, not a usable performance model. It mixes per-attempt wall time with “repeats,” although repeats may already appear as separate publishes. It also omits serial replay, baseline checking, push retries, resource-specific waits and stragglers.

For forecasting, model attempts and successful landings separately. Record arrival, admission, check-ready, check-start, check-finish and publication timestamps. Check whether the timing sample contains only completed publishes; unfinished long waits can bias a short observation window.

B2 is **conditionally sound with complete equivalent observations**, not proven sound by the supplied read records. B3’s claimed fallback is **insufficient**, demonstrated by the counterexamples above.

**Fourth: recommendation, order and the next two hours**

I disagree with several ordering choices:

- **Recovery access belongs tonight.** The repair waiting behind the broken gate is the incident being prevented.
- **Do not make disk migration prerequisite to initial relief.** Trial extra capacity where it can be provisioned and observed fastest.
- **Do not enable B1 broadly before the verifier works.** Keep stronger protection for hazardous behavior and its dependencies from the outset.
- **Do not wait for multiple harmful escapes before protecting irreversible operations.** The proposed **two-in-a-week trigger [P]** accepts damage as the experiment.
- **Do not turn on B2 because a day has elapsed.** Require trustworthy keys and measured benefit.
- **Move C3 forward independently.** Durable ownership is needed even if trains are never built.
- **Choose B5 versus B3 from measured avoidable work and implementation risk.** The supplied **15% cache-hit threshold [P]** ignores test duration and engineering cost.
- **Do not use median runtime or half-capacity alone to trigger C.** Separate queue delay, execution time, target churn and author idle time; they call for different fixes.

My first act would be to **give the pinned gate-repair job working capacity without weakening its checks**, while preventing new ordinary work from consuming that capacity.

The following timeboxes are proposed **[G]**, not completion promises:

| Time | Action and evidence required |
|---|---|
| **First 15 minutes [G]** | Establish current queue and holder state on both machines. Locate the repair’s pinned commit and current status. Stop duplicate submissions from that run. Check actual resources and the slot/root protocol. |
| **Next 30 minutes [G]** | Provision an additional ordinary-check-capable tree using the least disruptive verified path. Give the repair priority. Confirm that checks actually start; obtaining a tree is not sufficient. Relaunch only safe, unstarted waiters if settings are process-local. |
| **Next 30 minutes [G]** | Observe useful throughput, memory/I/O pressure, shared-state collisions and final push handling. Expand further only if completed work improves. Repair standing lints through the available route. |
| **Remainder of the two hours [G]** | Put a minimal independent queue/progress watchdog into service, establish a persistent incident owner, and exercise recovery with ordinary capacity occupied. Install or repair background verification and demonstrate completion plus failure delivery before relaxing eligible B1 coverage. |

If the recovery implementation cannot be completed in that interval, retain a documented supervised recovery procedure and state the remaining gap. Do not announce that recurrence has been prevented merely because the backlog shrank.

“This stall must never happen again” needs an enforceable operating contract:

- Ordinary saturation cannot consume recovery execution resources.
- Accepted jobs retain durable identity and ownership after authors disappear.
- Runnable work receives compatible capacity, or reaches an explicit infrastructure outcome.
- A proposed **two-minute no-progress threshold [G]** triggers reconciliation or escalation by an independent observer.
- Oldest waiting job and oldest uncovered verification obligation are monitored.
- Capacity exhaustion limits admission instead of accumulating silent foreground waits.

Finite hardware cannot guarantee prompt successful publication under unlimited arrivals. It can prevent silent, indefinite waiting on an otherwise idle machine and preserve the ability to repair the gate.

**Fifth: the owner’s three decisions**

| Decision | Recommendation |
|---|---|
| **Keep SteveDesktop at one wide tree, or expand?** | **Expand now through a controlled trial.** Start with additional usable capacity; move to the larger disk after path, locking and performance checks. Explicitly distinguish ordinary slots from reserved recovery capacity. |
| **Build a train now, or defer?** | **Defer batching.** Build durable job ownership and collect target-churn evidence first. If a train becomes justified, choose prefix verification or final-batch verification explicitly; budget their different costs. |
| **Apply B1 everywhere, or preserve stronger selection for hazardous machinery?** | **Preserve stronger selection for launch, spend, restore and migration behavior, including dependencies.** Relax other areas after supervised verification works. Expand from evidence of missed regressions and harm, not a blanket stale-label argument. |