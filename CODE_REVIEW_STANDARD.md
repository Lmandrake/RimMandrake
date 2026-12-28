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
- **Worked evidence:** `design/specs/2026-12-11-waste-reads/` and `old-pipeline:design/specs/2026-12-11-dispatch-tick-reads/boundary.md`.

Preserve each reading's date, input, mode and scope. Keep observations, attributed causes and estimated savings separate.

Enforcement: none, this section is a list of instruments and stores.
