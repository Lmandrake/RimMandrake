**A. What is wrong**

References below use section numbers and quoted lines from the supplied draft.

| Line | Failure it leads to | Fix |
|---|---|---|
| §2: “Its test shows the same output” | **Missing criterion: effects and freshness.** Equal returned output does not prove equal writes, launches, state moves or observation times. The supplied dry-tick example shows why this matters. | Require preservation of promised results **and effects**, including work done by children. Check whether repeated reads require different snapshots. |
| §3.2: “a loop inside a loop”; §3.6: “a value computed inside a loop” | **Overlap.** One algorithm defect can become separate growth and processor findings. Nested loops are also sometimes necessary. | Report one cause once. Give its work count and affected resources. Require a cheaper way to meet the same promise. |
| §3.3: “the same store read by several parts”; §3.7: “two or three copies” | **Overlap.** A repeated read may produce findings under redundancy, growth, processor time and memory. | Separate repeated work from conflicting decisions. Treat resource effects as evidence attached to one finding. |
| §1: “each store is read once in a run” | A literal reviewer merges reads across writes, freshness boundaries, different sources or independent processes. This can change results. | Share reads only when their source, version and required observation time agree. |
| §3.2: “cost … grows with what is new, not with the whole store” | Requires incremental state even when a complete answer needs a full scan, or maintaining an index costs more. | Require work appropriate to the requested answer. Assess the maintenance and correctness costs of the alternative. |
| §2: “A finding has a number” | Rejects a concrete wrong result, an absent promise test or a documented retirement because it lacks a resource measurement. | Accept the evidence required by the existing reason: a concrete case, source count, measurement, search or retirement record. |
| §4: “reports every finding that has its number” | **Flood of low-value findings.** Counting two cheap calls proves repetition, not meaningful waste. | Require a concrete unnecessary operation and meaningful impact under the method. A number alone is insufficient. |
| §5: “Polish … no number”; §6: “savings that nobody measured” | **Skips real findings.** A statically proven repeated full read becomes polish because seconds are unavailable. | Accept source counts as the method does. Keep unavailable runtime quantities explicitly unknown. |
| §2: “State the cost of one run and … one day” | Invented daily totals from nominal timer periods, conditional paths or unavailable measurements. Memory peaks are not daily additive costs. | Calculate totals only from compatible evidence and a known invocation count. Label conditional calculations. Do not add peaks. |
| §3.4: “wall time many times the processor time” | **Not measurable from source.** Even supplied timings do not identify the cause of the gap. Scope differences and overlapping work matter. | Treat timings as observations requiring matching scopes. Attribute delay only with step evidence. |
| §3.4: “wall time has reached its timer’s period” | Misclassifies a timer scheduled after completion as an overlapping or late job. The supplied sense timer runs after the preceding pass ends. | Read the timer semantics and promised deadline. An interval is not automatically a deadline. |
| §3.5: “a model … only what a program cannot decide” | Encourages replacing a judgment task with a partial deterministic check that changes its meaning. | Identify the exact model task and prove that the proposed deterministic operation meets it. Do not assume a count or comparison is the entire task. |
| §3.3: “Nothing … serves a caller that is gone” | A reviewer reading one file mistakes missing local references or unused parameters for proof of dead code. | Search commands, registrations, dynamic entry points, documents and supported callers. State the search scope. Incomplete search does not prove absence. |
| §3.8: “each file … has a trim, a rotation or an index” | An index does not bound disk growth. Mandatory trimming can destroy required history and conflicts with §6 and the method’s rules for limits. | Separate scan cost from retained storage. Preserve required history. Require evidence before imposing a limit. |
| §4: fixed resource order; “larger cost of a day goes first” | Places avoidable delay above an imminent memory or disk failure. Also invites comparisons between incompatible units. | Prioritize concrete harm and known constraints. Compare daily costs within the same resource and scope. |
| §5: return a fix that “needs a new index” | **Method conflict:** the method also returns fixes needing a **new cache**, even if implementation would fit in one file. | Retain the method’s complete ownership rule, including read-only reviews. |
| §6: “does not judge a tool … by hand” | **Method conflict:** the method exempts occasional manual use from significant **waste**, not from broken promises or invalid tests. | Restrict that exemption to waste. |
| §5: “After it lands, the count is taken again in the running system” | Adds a mandatory live-verification step to a method that can finish after a blind reread. It also makes a static review appear unable to return a valid finding. | Keep runtime follow-up separate. Never claim that it occurred without evidence. |

The method also controls ordinary operation, rare failures, page ownership, test gaps, flagging and refusal records. The standard should defer to those rules explicitly.

**B. What a static reader can honestly establish**

| Criterion | Honest static evidence | What remains unknown without other evidence |
|---|---|---|
| **3.1 Promises and tests** | Quote the promise; trace a concrete accepted input to a conflicting result or effect; identify a missing test mapping; describe a broken implementation that the assertions would accept. | Whether tests passed, a planted fault actually failed, or a live incident occurred. |
| **3.2 Growth of work** | Identify loops, full reads, parses and process starts; count them on a specified reachable path; express work in terms of input size where the implementation supports that conclusion. | Current store size, actual path frequency, seconds and practical break-even points. A nested loop alone does not establish unnecessary work. |
| **3.3 Redundancy and rot** | Cite both decision sites and a concrete differing case; report a scoped reference search; quote retirement evidence. | Repository-wide absence from a single-file read; whether external consumers still depend on an interface. |
| **3.4 Waiting time** | Identify sequential dependencies, unconditional calls before a disabled-path return, explicit waits and timer configuration. | Actual wall time, critical-path savings, lock contention and deadline misses. Independent-looking calls are not proof that parallel execution is safe. |
| **3.5 Tokens** | Trace material placed in model context; identify duplicated payloads or launches; count known literal payload bytes or source operations. | Actual tokens, tokenizer effects, model usage and savings. Bytes are not tokens. |
| **3.6 Processor time** | Count repeated parses or computations; show an invariant recomputed inside a loop; identify a reachable busy-wait structure. | CPU seconds, processor utilization and daily CPU savings. |
| **3.7 Memory** | Trace whole-file loading, overlapping live objects, copies and child inputs; identify configured limits. | Peak bytes, physical sharing, allocator behavior, cgroup charges, swap and whether the limit was reached. |
| **3.8 Disk** | Trace appends, retained copies, cleanup and full reads; identify exact fixed writes or documented retention rules. | Current usage and daily growth unless supplied evidence measures them; absence of cleanup outside the inspected scope. |

For an unavailable quantity, write:

> `COULD NOT LOOK: <quantity>; <why unavailable>; <measurement that would resolve it>.`

A source count must say which path and assumptions it covers. A symbolic count such as “one subprocess per eligible item” is useful; it is not an observed invocation count.

Supplied measurements may be cited as supplied evidence, with their date, mode and scope. The examples’ estimated savings must remain estimates. Profiled runs, sandbox runs, unit totals and individual process readings must not be silently combined.

**C. Finding classes and return format**

Keep the existing three classes: `problem`, `polish`, `next_version`. Keep all eight reason values. New resource-specific reasons are not worth changing producers, consumers and calibration. Resources describe impact; they do not require separate findings.

Use the existing reasons narrowly:

| Reasons | Use |
|---|---|
| `promise-not-kept`, `promise-untested`, `page-or-test-wrong` | The method’s three promise and test cases. |
| `wasteful` | Proven unnecessary or repeated work, with its count or measurement. |
| `unbounded-growth` | The method’s append/full-read/no-trim-or-index case. An index alone does not bound disk use. |
| `dead`, `duplicate-decider`, `stale-requirement` | The method’s distinct search, divergence and retirement evidence. |

Return one object per independently fixable cause. Choose its primary reason. Put secondary resource effects in `why`.

```json
{
  "id": "<stable short name>",
  "class": "problem",
  "reason": "wasteful",
  "page_entry": "<caller and trigger>",
  "why": "<criterion; source count or measurement and location; concrete unnecessary work; smallest fix; any relevant COULD NOT LOOK quantity>",
  "fix": null
}
```

Keep `why` one sentence, using semicolons if needed. For promise reasons, quote the page entry’s name and words in `page_entry`. For other classes, `reason` and `fix` are null. A static consultant returns `fix: null`; proposed work belongs in `why`. Do not add a reason for missing measurements or return a “clean” finding.

**D. Replacement document**

````markdown
# The RimMandrake code review standard

This document states what code is reviewed against. The method, fix ownership, tests, blind reread, flagging and return rules remain in `src/RimMandrake/rimflow/roles/code_review.md`. That method controls if the two conflict.

Sections 1 to 6 contain no project-only rules. Section 7 lists project evidence sources.

## 1. What good code does

Good code keeps its stated promises. Its tests detect a broken promise. It avoids work and retained data that its job does not need.

Review waiting time, model tokens, processor work, memory, disk use and how work grows with input size. Preserve required results, writes, launches, state moves and freshness when reducing cost.

## 2. Evidence and scope

- Read the page, code, tests and relevant callers. Use the method's definitions of ordinary operation, rare failures and significant findings.
- A finding needs a concrete case or the evidence required by its reason. A number alone does not make a finding significant.
- Distinguish runtime measurements, source counts, predictions and unknowns. Cite locations, paths, inputs and assumptions.
- A source count describes a reachable path. Account for branches, loops, children and known caches. Do not treat two call sites as two executed reads without tracing them.
- Write `COULD NOT LOOK: <quantity>; <reason>; <needed measurement>` for unavailable costs. Unknown is not zero, and does not cancel other proven evidence.
- Name the recurring caller for waste. Occasional manual use is polish for waste; promise and test findings still apply.
- Give daily costs only when per-run cost and invocation count are known and compatible. Label conditional calculations. Do not add memory peaks or compare unlike units.
- Share work only when source, version and required observation time agree. Reads separated by relevant writes may need different answers.
- Prefer deletion or one shared read before adding state. Include invalidation and maintenance costs when proposing a cache or index.
- Report one cause once. Do not emit separate findings for each resource it affects.
- Do not impose new promises, limits or failure handling. Follow the method for proposed page changes.

## 3. The eight criteria

These are questions to check, not eight reasons to emit findings. Use the reasons in section 5.

### 3.1 It keeps its promises, and its tests detect faults

Trace promised results and effects through child calls as well as local code. Check accepted inputs, state moves, refusals and failures that a promise names.

Each promise needs the test mapping required by the method. A test must detect a concrete broken implementation, not merely repeat wording or accept an empty read.

Evidence: quote the promise and give the concrete wrong result, effect or test gap. Reading a test does not prove that it passed or failed. Do not claim execution that was not observed.

### 3.2 Its work grows with the work its answer needs

Look for repeated full scans, unnecessary nested work, per-item processes and rebuilding unchanged results. A full scan or nested loop is not a defect by itself.

Evidence: identify the requested answer, the input size variable, the reachable operations and a cheaper way to meet the same promise. State source counts or measured costs. Current size and daily growth may be unknown.

An incremental answer may need an index, but an index also adds work and state. Do not require one without assessing that cost.

### 3.3 It avoids redundant decisions and retired code

Look for separate decisions about the same fact, unreachable code and code serving a retired requirement. Similar expressions or equal constants alone are insufficient.

Evidence: name both deciders and an input where they differ; for dead code, give the reference search and its scope; for a retired requirement, quote its retirement.

Check commands, registrations, dynamic entry points, documents and supported callers. A missing local caller or unused parameter does not prove an interface is dead. Incomplete search leaves the claim unproved.

### 3.4 It avoids unnecessary waiting

Look for calls made when their answers cannot be used, needless sequential work and repeated checks of unchanged inputs.

Evidence: trace the dependency or unused result. If timings exist, give their scope and the measured step. Otherwise leave seconds unknown.

Read timer semantics before claiming overlap or lateness. A completion-based interval is not a deadline. Wall time above CPU time does not identify the source of delay. Parallel work must preserve required ordering and effects.

### 3.5 It avoids unnecessary model work and context

Look for repeated launches, repeated unchanged judgments and irrelevant material placed in context. Check whether a deterministic operation can fulfil the exact task before proposing it instead of a model.

Evidence: trace the launch and payload, name the required judgment, and show the unnecessary part. Use observed token counts or known payload bytes, clearly labelled. Do not convert bytes to tokens without evidence.

A saved context or verdict must remain valid for the inputs the next run uses.

### 3.6 It avoids unnecessary processor work

Look for repeated parsing, computations repeated on unchanged inputs, excessive process starts and busy waits.

Evidence: count the operations on the stated path, or cite measured CPU time. Do not infer seconds from the shape of the code.

If the same cause is already reported under another criterion, add this effect there.

### 3.7 It avoids unnecessary memory use

Look for whole inputs loaded for a small answer and unnecessary copies alive together. Streaming is useful only when it preserves the required behavior.

Evidence: trace what is held, why it is unnecessary and which lifetimes overlap. Actual peak bytes and limit pressure require measurements.

Keep process, child and unit memory measurements distinct. Do not sum unrelated peaks or assume that each child holds a separate physical copy.

### 3.8 It avoids unnecessary disk use and growing scan costs

Look for repeated appends followed by whole reads, abandoned temporary data, unnecessary repository copies and retained output with no required reader.

Evidence: identify writers, readers, retention needs and cleanup. Give measured size and growth when available; otherwise state what the source proves.

An index can reduce reads without bounding storage. Required history is not waste merely because it grows. Do not trim it or add a limit without the named danger and evidence required by the method.

## 4. Which finding comes first

Prioritize concrete harm, known constraints and evidence. A resource failure can be urgent even when another finding saves more time.

For competing cost fixes, consider recurring waiting time and tokens, processor work, memory pressure and disk pressure. Compare daily totals only within compatible units and scopes.

Prefer the smallest change that removes proven unnecessary work. A large speculative saving does not outrank a demonstrated problem merely because its estimate is larger.

## 5. Findings and action

Use the method's three classes: `problem`, `polish`, `next_version`.

Use its existing reason values:

- `promise-not-kept`, `promise-untested`, `page-or-test-wrong`;
- `wasteful`, `unbounded-growth`, `dead`, `duplicate-decider`, `stale-requirement`.

Use `unbounded-growth` for the method's append/full-read/no-trim-or-index case. Do not extend it to every growing archive.

Return one JSON object per finding, using exactly these fields:

```json
{"id":"<short name>","class":"problem","reason":"wasteful","page_entry":"<caller and trigger>","why":"<criterion; evidence and location; concrete case; smallest fix; relevant unknowns>","fix":null}
```

For promise reasons, `page_entry` quotes the entry's name and words. For waste or rot, it names the caller. Keep `why` one sentence. Set `reason` and `fix` only for a problem.

A static review returns `fix: null`. A missing measurement alone is not a Problem or proof of low impact. If returning an unproved concern as polish, state the missing evidence. Do not claim the component is verified.

Follow the method for fixes within a file, test-first work and the blind reread. Return fixes spanning shared readers or needing a new index or cache. Follow its rules for refusal records, flags and work ownership.

For waste fixes, verify preserved behavior on real or recorded input and a reduced count. Include promised effects as well as returned output. For other waste and rot reasons, follow the method's test and search requirements.

Runtime follow-up can establish actual savings. Report it separately when available; never present proposed savings as measured results.

## 6. What this standard does not ask

It does not ask for stylistic changes, arbitrary limits or new failure handling.

It does not require one read across different snapshots, incremental state for every scan, or parallel execution wherever calls look independent.

It does not turn every counted repetition into a Problem. It does not dismiss a proven source count because elapsed time is unavailable.

It does not authorize page changes, declare unrun tests passing or replace the review method.

## 7. This project's instruments and stores

These instruments are for runs that can execute safely. A static scan may cite supplied results without claiming a new run.

- **Unit costs:** the user journal's CPU, wall and memory readings; commands: `/usr/bin/time -v`. Record which processes and scopes are included. Checks launched in separate units may be excluded.
- **Dispatch reads:** `python3 src/RimMandrake/rimflow/tick_reads.py`.
- **Import and allocation:** `python3 -X importtime`, `tracemalloc`. Traced allocation is not total unit memory.
- **Tokens:** run-record weighted tokens, `weighted_v2`; never dollars.
- **Large artifacts:** `~/dev/MandrakeWorkflows/skills/measuring-large-artifacts/bin/measure`.
- **Growing stores:** ledger events, dispatcher run records, `ops_watch` series, clone pool and tip-check history.
- **Constraints:** account leave lines, machine load lines, `MemoryMax`, disk floor, last-verified lag and timer semantics.
- **Worked evidence:** `design/specs/2026-12-11-waste-reads/` and `design/specs/2026-12-11-dispatch-tick-reads/boundary.md`.

Preserve each reading's date, input, mode and scope. Keep observations, attributed causes and estimated savings separate.
````

**E. Changes and deliberate non-changes**

- Replaced mandatory runtime numbers with reason-specific evidence and explicit unknowns.
- Added effects, freshness and child behavior to optimization checks.
- Removed absolute demands for one read, incremental work and bounded history.
- Required one finding per cause to reduce duplicate reports.
- Separated significant waste from merely countable repetition.
- Corrected timer, memory-scope, indexing and daily-total assumptions.
- Preserved manual-tool correctness review and the method’s fix ownership.
- Kept eight criteria, three classes, eight reasons and the JSON fields.
- Kept promise naming, test-first work, blind reread, flags and refusal rules under the existing method.
- Added no new limits, hardening duties, reason values or mandatory live-verification stage.