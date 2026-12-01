Way 2 is still my pick, but the proposed first pilot is premature. The design explains how contexts continue; it does not yet specify how concurrent work, verdicts and card completion remain about the same artifact. That gap can produce a completed card for an unvalidated build.

1. **The four ways**

   - **Way 1: the warm relay.** The repeated game load is partly a consequence of process ownership, rather than an inherent cost of stage-specific sessions. Suppose a supervisor holds the game lock while builder session A ends and driver session B starts. The game can remain loaded—the same mechanism Way 2 proposes for context reloads. Add that supervisor and Way 1 becomes a useful fallback for unreliable context reloads.

     “The tick starts the next run at the moment the last one ends” also needs an event-driven launch mechanism. A run ending one second after a 60-second tick can otherwise wait 59 seconds even after removing the settle delay. That mechanism belongs in the build cost.

   - **Way 2: one builder with adjacent judges.** It omits a capacity deadlock. Suppose all available agent slots contain builders, each waiting for an owed judge. If judges use those same slots, none can start. Keeping builders warm does not resolve this. Reserve judge capacity or let waiting builders release their execution slots while retaining their sessions and game leases.

     The implementation cost also understates integration: a judge fixes its snapshot while the builder continues elsewhere. Combining those changes and validating the combined result requires a protocol, not just role text.

   - **Way 3: a standing team.** Smaller contexts do not necessarily mean less context spending. Suppose builder and driver each carry the same 100k-token bars, rules and mod background, and exchange a checkpoint after every small repair. The common prefix is paid in both sessions, plus the handoff messages.

     Its useful parallelism also requires revision discipline. The driver can pass bar 1 on build A while the builder’s bar-2 change alters a shared damage calculation in build B. Without build-bound results and invalidation, the coordinator combines incompatible passes. Improve it with immutable deployed builds and explicit integration points; those reduce the available overlap.

   - **Way 4: the obligation graph.** Its cost is overstated as necessarily requiring the largest new machine. For a mod with three checks, adding explicit artifact identities, dependency edges and atomic invalidation to the existing rows need not replace the scheduler.

     Conversely, the graph alone does not preserve the live game. If each scene obligation launches a process that owns and then releases the game lock, three successive obligations can still cause three cold loads. It needs the persistent execution owner that the other designs need. I would take its evidence model incrementally, without committing to a general scheduling engine.

2. **The picked design**

   **a. The loop, its stops and the third-refusal sign**

   A concrete no-progress cycle is two conflicting bars. Bar A requires alphabetical ordering; bar B requires insertion ordering, including the input `["Z", "A"]`. A fixer sorts the list, and A’s validation passes. B then refuses, its fixer restores insertion order, and B’s validation passes. A reopens.

   Every individual repair passes its immediate validation. There need be no “refusal of a repair of a repair.” The work oscillates between already visited states. The third-refusal notification is either eventually raised without stopping, or its treatment across reopened loops is unspecified.

   A correctly charged finite ceiling eventually stops that cycle. Thus this is a failure of the *progress detector*, not proof that an infinite, fully charged loop escapes a hard budget. It becomes unbounded if the accounting gaps in **g** apply. Detect repeated relevant artifact states and repeated combinations of outstanding Problems, including across PASS-and-reopen boundaries.

   The repeat-promise stop also stops useful work. Consider one knockback bar:

   - The first judge finds a null-target crash.
   - After that repair, the next judge finds wall penetration.
   - After that repair, the next judge finds a save/load failure.

   Three concrete faults have been removed or exposed; all concern the same bar. The stated same-bar test can stop this progressing loop and infer a design/check fault without evidence for that inference. Track recurrence of the concrete counterexample, or a demonstrated regression, rather than merely the bar’s identity.

   The third-refusal sign needs precisely defined history. If the history resets on PASS, the ordering cycle evades it. If it persists forever, three unrelated defects discovered over a long version trigger it. Either policy can be defensible, but they mean different things.

   **b. What keeps a fork blind**

   Several closures do not establish the claimed guarantee:

   - **Marker scanning misses semantic contamination.** A preparation tool result says, “The floating label flickers while paused,” but includes no mod path, commit or item ID. The session has learned the builder’s finding and passes the proposed marker check. A fixed reading list must be enforced at access time; marker scanning is only an additional detector.
   - **An allowed pointer can lead elsewhere.** An allowed capture folder contains a symlink to the builder’s progress notes. The judge reads through that link. Lexical path validation and a transcript search for the fenced pathname can both miss the access. Resolve links and enforce the actual readable filesystem boundary.
   - **The transcript need not name every file read.** A shell command runs an allowed script that opens a fenced ledger internally and prints the builder’s diagnosis. The transcript shows the script invocation and output, not necessarily the internal pathname. Checking tool-call text after the verdict is insufficient.
   - **Readable source can carry reasoning.** A source comment says, “We ruled out event ordering; do not investigate it.” The table explicitly leaves comments readable and relies on builder instructions. That may be an accepted limitation, but it is not a mechanical closure.
   - **The first blind round has a preparation problem.** A cold session prepares, then reads code and returns a verdict. Its latest transcript is now contaminated. Forking its session ID cannot recover the earlier preparation merely because its earlier contents were clean. Create and retain a separate preparation checkpoint before any work is supplied.

   There is also a deployment contradiction: the judge room is ticket 7, but tickets 1 and 2 are proposed as the first pilot. A fork launched with ordinary access to the builder’s files can read `PROGRESS:` before ticket 7 exists. The room and access restrictions are prerequisites for that pilot.

   **c. Reloading the builder context**

   The text acknowledges lost negative knowledge. It does not sufficiently address *stale recorded knowledge*.

   Suppose `cause.refuted` records “the callback is registered only once,” established on build A. A later repair in build B registers it twice. After reload, the new segment trusts that refutation, skips registration tracing and adds a debounce that suppresses legitimate rapid clicks. Recording the earlier conclusion did not make it valid for B. Cause records need the artifact and conditions under which they were established, plus invalidation.

   Checkpoints can also lag the actual game. The builder records a staged inventory, then an experiment consumes its last item. The session ends before another checkpoint. The next segment reads the saved staging description and interprets a disabled button as a UI regression. A resumed segment must reconcile the actual workspace and game state with the checkpoint before acting.

   Finally, “first natural boundary after 400k” needs headroom. If the context crosses the ceiling during an experiment and the next tool returns more text than the remaining window permits, the segment can die before saving. The reload protocol needs a safe interruption path, not only a preference for natural boundaries.

   **d. The live judge can judge a different state or build**

   The builder’s promise not to touch the scene does not freeze RimWorld. At capture time a pawn is inside the effect radius; before the judge’s own state read, the pawn walks outside it. The screenshot and state read describe different moments. A verdict about whether the effect reached that pawn can be wrong despite perfect builder compliance.

   Separately, build B can be present on disk while the running process still has build A’s assembly loaded. The packet names B, the judge sees A, and a PASS is recorded against B.

   Bind live evidence to a verified loaded-build identity and a scene epoch. Pause or otherwise control the observation interval, and record which reads belong to it. A repository SHA alone is insufficient.

   **e. “A program completes a card”**

   Consider this race:

   1. The tick reads passing rows and a judge PASS for build A.
   2. The builder publishes build B, changing damage from 10 to 0.
   3. The tick writes the card complete using its earlier reading.

   Without a conditional commit against the evidence revision it read, the completion can apply to B. An invalidation immediately before that write can be overwritten by the stale completion.

   Completion must be a derived, revision-bound result. Publishing B must either invalidate it atomically or make the tick’s stale write fail. The same rule must propagate to dependent cards and the walk brief.

   **f. The delta rule**

   The art row contains an unsafe categorical exclusion. Replace a 16-pixel icon with a 64-pixel icon. No code or bar text changes, but the icon now covers the adjacent button’s hit area. Looking at changed pictures does not necessarily rerun the interaction check that now fails. An art change can touch functional acceptance.

   External inputs matter too. A mod’s files remain unchanged, but another enabled mod changes a Harmony patch’s execution order. An earlier combat check no longer applies even though this mod’s source delta is empty.

   Delta should mean changes to a check’s complete dependency set: assets, configuration, load order, runtime version, scene conditions and relevant shared behavior. Where that dependency is uncertain, conservative invalidation is warranted. Otherwise the overmeasurement monitor can penalize a necessary rerun.

   **g. Spend, trials and voids**

   The specified marks split the builder run’s spending. They do not explicitly allocate preparation, child judges, refusing judges’ fixes, invalidated looks or waiting overhead.

   For example, give a card a hypothetical 1M ceiling. Its builder spends 20k issuing requests. Repeated child judges and fixers spend 2M, but carry no builder card marks. An implementation following only the stated splitting rule can leave the card below 1M while the actual work exceeds it.

   Another gap is spending before the first mark of a new segment. Repeated reloads can incur substantial initialization expense without a defined card owner.

   “A void spends no trial” must also remain separate from charging tokens. A judge that repeatedly reads a fenced file can be voided and retried indefinitely without consuming a trial. Its actual spending must still count toward the card and account limits.

   Give every billable request an accounting owner before launch, including children, preparation and failed attempts. Preserve actual charges across voids and reloads. Allocate shared preparation explicitly. Enforce ceilings during execution; discovering a large overrun only when a child exits does not enforce the stated line.

   **h. Two writers**

   The judge fixes snapshot A while the builder continues on B. Both change the same cooldown field. Copying the judge’s repaired file back can erase the builder’s work; applying its patch to B can produce a tree the validating fork never saw.

   Even textually disjoint edits can interact: the builder changes when an event fires while the fixer changes its handler. Each branch passes its checks, but the merged behavior fires twice.

   The design needs one authoritative integration writer, explicit base revisions and validation of the integrated tree. A refusing judge can author the fix while the builder answers questions, but publication must be serialized. “Other work where safe” needs an enforceable meaning.

3. **The starred claims**

   - **1★ — every automatic stage move ends a run.** The supplied aggregates do not establish this universal claim. FlowWorks has 10 stage-crossing runs. Those may represent manual transitions or some other exception, but the text must identify that distinction. Counting crossing runs is also different from examining every automatic transition.
   - **2★ — boundary costs.** The classifications cannot be independently checked from these summaries. The category counts do add to the reported run totals. However, 4.0M is **15.7% of 25.5M**, whereas the quoted **17%** uses the 23.3M transcript denominator. The numerator and denominator need matching coverage before calling that fraction measured savings.
   - **3★ — fork isolation and cache behavior.** Two forks and ten scripted assertions support the tested transcript behavior. They do not establish ten independent demonstrations of blindness. In particular, the absence of fork A’s look ID from B does not exclude every other contamination channel.
   - **4★ — fork cost and break-even.** The marginal ratio is correct: 65,142–70,377 is **31.3%–33.8%** of 208,003. But include preparation:
     - One preparation plus fork A: **244,810**, versus **208,003** cold.
     - Preparation plus both forks: **309,952**, versus **416,006** for two cold looks.

     Two looks break even on this case; the two-look saving is about **25.5%**, rather than two-thirds. The larger percentage is the marginal saving after preparation. These figures also depend on usable cache hits.

   - **6★ — the reload optimum.** The stated parts do not by themselves yield a flat optimum at 300k–400k.

     Under a simple model with negligible initial context, reload cost \(R\), growth \(g\), carry price \(p\), and segment size \(L\), the variable cost per request is approximately:

     \[
     \frac{pL}{2}+\frac{Rg}{L}.
     \]

     With \(R=300{,}000\), \(g=3{,}500\), and \(p=0.05\), its minimum is at approximately **205k tokens**. The modeled costs are about **10.25k**, **11k**, and **12.63k** per request at 205k, 300k and 400k respectively.

     A substantial initial context can move the total-context optimum upward: the relevant growth interval becomes \(L-B\), where \(B\) is the reloaded baseline. That baseline and its recurring cost are missing. Keeping the owner’s 400k choice is reasonable; calling it a demonstrated near-optimum is premature.

   - **7★ — the 16%–25%.** The arithmetic is correct: \(62/384=16.1\%\), and \(96/384=25\%\). The upper bound assumes each of the 34 unassigned flags represents an additional distinct fix. If all 34 concern one additional fix, the count is 63, not 96.

     “Unflagged” also does not establish “correct.” A validator can miss a defect. These observations measure reported findings on pipeline fixes, not the residual defect rate or the mod-loop convergence rate.

     Under the explicitly hypothetical independent-round model, with refusal probability \(q=0.16\)–\(0.25\), reaching a third successive validation requires \(q^2\): **2.6%–6.3%**. Reaching a fourth requires \(q^3\): **0.4%–1.6%**. The document’s rough figures fall inside those ranges, but are not measured predictions.

     There is a relevant fork interaction: expected validations per repaired item would be \(1/(1-q)\), about **1.19–1.33**. That straddles this measurement’s amortized fork break-even of about **1.24 looks**. Preparation reuse across several fixes can make the economics better; the refusal rate alone does not ensure it.

   - **9★ — program-built blind inputs.** A program can construct a packet without builder-authored explanatory fields. That does not establish that the resulting contents or accessible resources exclude builder reasoning. The symlink, script-output and source-comment cases above defeat the stronger interpretation.

4. **What the before/after table overstates or understates**

   “Runs that end for a stage: 16” appears to reuse the total run count. A run ending after an unsuccessful repair is not necessarily a stage-boundary termination. The source summaries do not establish 16 such endings.

   The **4.8-hour saving** is 2.7 hours of boundary runs plus 2.1 hours of launch/settle time. Those are measured existing costs; their complete disappearance is a counterfactual. Builder routing, child launches, reloads and recovery retain some costs. Similarly, the 13-hour gap bound is correctly described as an upper bound and must not be added wholesale to the 4.8 hours.

   The arithmetic behind “about 30%” is plausible: 15M–17M versus 23.3M means roughly **27%–36% less**. Its realization is unmeasured. It depends on reload reading savings and excludes an explicit model of preparation, coordination and changed context-carry costs.

   The segment estimate also needs its baseline. **2.07M / 400k gives about six segments**, before accounting for repeated initial context. Eight segments is possible, but requires roughly 260k of useful growth per segment. The same missing baseline affects the reload-optimum claim.

   The table understates system-wide occupancy costs. If one mod retains a game and an agent slot during a long judge wait, another mod may load later or remain blocked. A faster individual version does not automatically imply greater factory throughput.

   Finally, the “one cold load per stay” result is conditional on retaining the correct running build. Three driver runs that each follow a C# change may still require three loads, as the text partly acknowledges.

5. **An omitted option and a further direction**

   My earlier blind answer is not present here, so I cannot honestly identify an option I previously reached.

   An independent option is a persistent execution supervisor that owns the game, workspace leases and durable operations. The long-lived builder context uses that service; judges receive isolated review jobs; model sessions can reload without changing execution ownership. This makes game persistence independent of an LLM process’s lifetime and gives interrupted operations an explicit recovery owner.

   A further direction is an adversarial acceptance campaign before optimization: deliberately delay a verdict until after a new commit, change the loaded assembly, interrupt publication, inject a symlink, and combine individually passing patches. For each case, require the system either to reject the result or to identify exactly what remains valid. The current fork experiment tests cost and a narrow form of transcript separation; it does not test these end-to-end correctness properties.

6. **My pick and first change**

   I agree with Way 2’s overall shape: preserve the builder context, make stages readable cards, and summon separate judges. I would adopt a small part of Way 4’s versioned evidence model immediately.

   My first change would be a **versioned attempt transaction**: every look names an immutable artifact and applicable scene identity; publication has one writer; accepting a verdict or completing a card conditionally checks that its dependencies are still current.

   That directly prevents the stale-build PASS, the completion race and the two-writer integration error. I would require it—and the isolated judge room—before the proposed pilot.