# How much of the Bridge is needed: system-level review (the one Fable run)

Written 2026-12-13, 16:50 PST, on Archmagi. Scope is the narrowed brief: needed against redundant, inefficient,
vestigial and accreted; the size of a well-designed version; the usage census and duplication map; ranked
consolidation candidates; a one-page design. Read-only: nothing in RimMandrake was edited and nothing was committed.

Tags: `[measured]` is a count I took in this run; `[guess ~N%]` is my judgment with my confidence that it is right.

## The answer

**The tool surface is about three to four times larger than today's demands need. The code is about one and a half
to two times larger. A rewrite is not the way to get there: deletion gets most of it.**

- **Tools:** 473 today. A well-designed bridge for today's demands has **100 to 150** `[guess ~65%]`.
- **Lines:** about 172,000 today across the companion, its tests, the proofs, the Python client layers and the two
  skills. A well-designed version is **75,000 to 120,000 lines, 45 to 70 % of today** `[guess ~50% that the true
  figure is inside this range]`. This is an estimate from usage tiers and sizes. It is not a measurement.
- **Why the line saving is smaller than the tool saving:** the tools that carry the work are the large ones. The 100
  most-used tools are 21 % of the tools and about 24 % of the tool code, and the companion's kernel (19,400 lines of
  guards, conditions, scene clock, telemetry) is mostly earning its place.
- **The project's own v2 design already made the main call** (`design\specs\2026-11-23-bridge-v2\05_build_design.md`):
  "Improve, by joining what exists. Do not rebuild." I agree with it. What that design did not do is say what happens
  to the older tools: its text keeps "the 427 tools" for exploring. The count has since grown to 473, so 46 tools were
  added in the three weeks after the design that made single tools the secondary route `[measured]`.

**Three facts carry the estimate, all `[measured]`:**

1. **126 of 473 tools have no Python caller anywhere in the tree**, and 13 more are named only by a proof or a
   selftest. Together they are about 14,600 lines.
2. **Use is very concentrated.** In the client's own log of real calls on this machine (41,145 calls, the last 74
   minutes before it rotated), 97 tools were called and 10 of them carried 85 % of the calls. In the source, 100 tools
   carry 86 % of all literal call sites and 200 carry 96 %.
3. **The unused tools are where the defects are.** 31 of the 199 merged Problems sit in tools nobody calls, including
   7 of the merged report's top 20 (ranks 4, 5, 11, 14, 18, 19 and 20). Deleting those tools closes those Problems
   with no fix written.

**The largest thing I could not measure:** which tools agents call by hand. `cli.py`, the hand-call route, made
1,301,530 of the 4,187,627 calls logged on this machine since 2026-10-04 (31 %), and the long-lived log keeps a call
count per session, not per tool. So "no Python caller" is not "unused". The first consolidation candidate closes
that gap for one file's worth of work, and every deletion after it should wait for its reading.

## What I checked first: is the checkout current?

- The scan's tip `2f6fbda88c` is in the bare mirror `\\wsl.localhost\Ubuntu\home\mandrake\rm\mirror.git`. **Every
  count in this report is read from that exact commit**, through `git archive` and `git grep`, so the census matches
  the 26 unit reviews `[measured]`.
- The Windows checkout `D:\Luke\dev\RimMandrake` is at `3f6ddc6810` (`MIRROR_HEAD`), 166 commits past the scan tip.
  11 Bridge files differ between the two `[measured]`.
- **Quote check against the Windows checkout: 10 Problems drawn at random (fixed seed) from the merged findings; 7
  hold, 0 contradicted, 3 could not be checked** because the merged finding carries a placeholder and no quote text
  (`material-queue-refused-field-always-null`, `tick-timing-cleanup-through-main-thread`,
  `droid-format-tier-set-unchecked`).

## Present size `[measured at 2f6fbda88c]`

| area | files | lines |
|---|---|---|
| Companion C# (`bridgetools\JawaBench.BridgeTools`) | 202 | 92,680 |
| of which files that define tools | 135 | 73,292 |
| of which files that define no tool (kernel, guards, telemetry) | 67 | 19,388 |
| C# selftest projects (30 projects) | 56 | 9,555 |
| `bridgetools\prove_*.py` | 71 | 14,839 |
| `bridgetools\selftest_*.py` | 67 | 10,904 |
| `bridgetools` other Python | 24 | 5,074 |
| Python client layers in `Utils` (`rimbridge*`, `bridge_*`, `scene*`, `scenes`, `northstar_driver`, `rimdrive`, `validation_core`) | 88 | 23,505 |
| Selftests of those layers (`selftest_*bridge*`, `selftest_scene*`) | 36 | 10,379 |
| Skills `rimbridge` and `rimbridge-companion` | 25 | 4,726 |
| **Bridge total** | | **about 172,000** |

Not counted as Bridge: the 1,227 scripts that have opened a session (the mods' validations, scenes and walks), which
are the demand; and the vendored RimBridgeServer, which is the platform (82 of its `rimworld/` and `rimbridge/` tools
are named in Python, 2,688 times).

The companion is young and still growing at a steady rate: about 130 commits a month since August, and 48, 21, 56, 69
and 9 new C# files in August to December `[measured from git log]`.

## Usage census

Full table: `tables\tool_usage.csv` (one row per tool, with counts by caller kind) and `tables\tool_tiers.csv` (tier,
approximate lines, recorded calls). Base: `contract\origin_main.json`, 473 tools (465 `jawa/`, 8 `deepfire/`).

| tier | tools | approx. lines | Problems placed here |
|---|---|---|---|
| Called in the recorded 74 minutes | 97 | 12,983 | 20 |
| Not in that window, called from 3 or more Python files | 120 | 15,582 | 32 |
| Called from 1 or 2 Python files (71 of them from exactly 1) | 117 | 14,105 | 21 |
| Named only by a proof or a selftest | 13 | 1,472 | 5 |
| **No Python caller** (only the generated catalogue `tool_schemas.json` and the skill text) | **126** | **13,109** | **31** |

- **How to read the lines column:** a tool's lines are the distance to the next `[Tool]` in its file, so they include
  helpers that sit between tools. They sum to 57,251; the other 16,041 lines of the tool files stand before each
  file's first tool `[measured; the per-tool split is approximate]`.
- **How Problems were placed:** by the first line the merged finding cites. 64 Problems are in Python files, 17 in C#
  files that define no tool and 9 before a file's first tool.
- **My count against the contract diff's:** the contract's `never_called` check says 140. Of those, 126 have no
  Python mention at all, 12 are named in Python but never at a literal call site (a list such as `READ_ONLY_TOOLS`, or
  a name built at run time), 1 is selftest-only and 1 proof-only.
- **The skill names 129 of the 139 tools that have no live caller.** So an agent is told these tools exist and may
  call them by hand. That is why the hand-call count matters before deleting.
- **Tests and proofs:** 242 tools are named in a selftest (Python or C#), 169 in a proof script, and 207 in neither
  `[measured by name; a name in a test is not proof that the test can fail]`.
- **Recorded sessions since 2026-10-04 (this machine only):** 26,679 sessions, 4,187,627 calls, 1,227 distinct
  scripts. 10 scripts made 76 % of the calls. Of the 71 `bridgetools\prove_*.py`, 6 ever opened a session here; 59 of
  the 71 use the shared client, so the log would have seen them. They may run on SteveDesktop instead: 72 proof names
  appear in runner or infrastructure files. I could not look at SteveDesktop's log.
- **v2 is in live use:** `jawa/run_until` was the most-called tool in the recorded window (11,934 of 35,084 companion
  calls) and `jawa/session` the sixth.

## Table by area

| area | needed | redundant | inefficient | vestigial | accreted | evidence |
|---|---|---|---|---|---|---|
| Companion tools (473) | 217 with strong evidence of use (first two tiers); an unknown share of the 117 one-or-two-file tools | about 60 tools are a second or later way to do a job `[guess ~60%, by name]` | every tool writes its own main-thread hop, `success` and description: 374 of 505 hops omit the token, 37 false-success Problems, 49 description mismatches | 3 tools say so themselves (`canal_dig` "REMOVED BY RULING 24 ... always fails", `bill_add_legacy` "RENAMED", `hot_reload_defs` per the merged report); 19 dead-code Problems; some unknown share of the 126 uncalled | 59 tools serve one mod inside the generic companion (7,242 lines, 21 uncalled); 71 tools have exactly one calling file; 46 tools added since the v2 design | `tables\tool_tiers.csv`, `tables\DUPLICATION_MAP.md`, merged report v3 |
| Companion kernel (67 files, 19,388 lines) | most of it: conditions, hands, scene clock, gates, calm, safety, argument guard, deviation record | two in-game scenario runners beside the v2 scene clock (`JawaBenchFlowWorksPlaytest*` 2,604 lines, `JawaBenchGssPlaytest` 1,293) | not assessed | not assessed | the two scenario runners are per-mod | file sizes in `tables\companion_files.csv`; I read no kernel body |
| C# selftests (30 projects, 9,555 lines) | yes: these are tests that can fail, over the pure cores | none seen | none seen | none seen | none seen | most project names match a kernel core by name; bodies not read |
| Proof scripts (71, 14,839 lines) | unknown share: 6 ran on this machine in 10 weeks | a `connect` in 14 files and a `call` in 76; the exit-code family is 30 causes | each proof carries its own connect, exit and log path | a proof that ran once and stayed cannot be told from a lane proof without SteveDesktop's log | one proof per new tool is the pattern | `tables\py_identical_functions.csv`, merged report v3, session log |
| Python selftests in `bridgetools` (67, 10,904 lines) | yes, in proportion to the tools kept | not assessed | not assessed | those of deleted tools go with them | none seen | not read |
| Python client layers (23,505 lines) | one client, one scene runner, one driver | six importable stacks; `northstar_driver\transport.py` has its own `tools/call` | not assessed | not assessed | not assessed | import counts only; **low confidence, bodies not read** |
| Skill text (4,726 lines) | the routing table, the house rule, the traps that are engine facts | not assessed | 517,542 characters of tool description text is what an agent pays to list the tools | text for retired tools (the merged report's `hot-reload-description-sells-retired-tool`) | a trap catalogue in seven files that grows with each tool's silent failure | merged report v3; trap files not read |

## The estimate and how I reached it

Bottom-up, by area, keeping what the evidence says is used and sizing it at today's code density.

| area | today | well-designed | reasoning |
|---|---|---|---|
| Companion tools | 73,292 | 20,000 to 37,000 | Low: the 100 most-used tools are 13,801 lines; add their share of shared file-head code. High: the 200 most-used are 26,553 lines, plus the same share |
| Companion kernel | 19,388 | 14,000 to 18,000 | Keep it; the two per-mod scenario runners fold into the scene clock |
| C# selftests | 9,555 | 8,000 to 10,000 | Keep |
| Proofs and Python selftests in `bridgetools` | 30,817 | 13,000 to 20,000 | In proportion to tools kept, with one shared proof helper |
| Client layers and their selftests | 33,884 | 19,000 to 30,000 | One client, one scene runner; **the weakest row** |
| Skills | 4,726 | 2,000 to 3,500 | Fewer tools and truthful replies need fewer traps |
| **Total** | **about 172,000** | **about 76,000 to 118,000** | **44 to 69 %** |

**Confidence.** Tool count: moderate. The concentration figures are measured two ways and agree. Lines: low to
moderate. I read no tool body in this run, the per-tool line split is approximate, and the client row is sized from
file names and import counts alone. The estimate would tighten most from one month of per-tool call counts, and next
from a read of the six client stacks.

**What would make it smaller than my range:** if hand calls through `cli.py` turn out to use the same 100 tools as the
scripts do. **What would make it larger:** if agents at the keyboard use a long tail of exploring tools that no script
names. The 74-minute window says the first (every one of the 97 tools called was one that scripts also call), but 74
minutes of one seat is thin.

## Consolidation candidates, ranked

Order: measure, then delete, then merge, then replace a layer. Each names its callers, the proof that nothing is lost,
and the cost. Names are checked with `ticket.py namecheck`; none of these is filed, because this run is read-only.

**1. `RIMMANDRAKE_COUNT_CALLS_PER_TOOL_SESSION_LOG_KEEPS_TOTALS_ONLY`** (measure)
- What: make the session row in `Utils\rimbridge_client.py` carry a count per tool, not one total. `scene.py` writes
  its own session rows and needs the same.
- Why first: every deletion below rests on it. Today's per-tool record is a 20 MB rotating log that held 74 minutes.
- Cost: two files, a few lines each. Risk: none to the game side.

**2. `RIMMANDRAKE_DELETE_TOOLS_THAT_SAY_THEY_ARE_REMOVED`** (delete)
- What: `jawa/canal_dig`, `jawa/bill_add_legacy`, and the skill text that still offers `jawa/hot_reload_defs`; with
  them the 19 dead-code Problems of the merged report.
- Callers: `canal_dig` is named in `FlowWorks\northstar\extensions.py` and the skill's `tool_census.txt`;
  `bill_add_legacy` only in `tool_census.txt`; `hot_reload_defs` in at least four skills and `northstar_driver\lint_calls.py`
  `[measured]`.
- Proof nothing is lost: the tool's own description says it always fails or was renamed; grep for the name returns
  nothing after the edit; the catalogue regenerates; selftests stay green.
- Cost: small. Risk: low. I did not read `extensions.py` to see whether it calls `canal_dig` or lists it.

**3. `RIMMANDRAKE_RETIRE_UNCALLED_TOOLS_AFTER_A_COUNTED_MONTH`** (delete; the largest payoff)
- What: the 126 tools with no Python caller, about 13,100 lines, and the skill text that names them. Start with the
  31 that hold a merged Problem (`tables\problems_by_tool_tier.json`), since each deletion there also closes a Problem.
- Callers: none in the tree. Hand calls unknown until candidate 1 has run a month on every game box.
- Proof nothing is lost: zero recorded calls in the month; then delete in batches by file, build, run the C# and
  Python selftests, regenerate `tool_schemas.json`. A tool that shows calls stays.
- Cost: deletion plus skill edits. Risk: an agent loses a rarely used capability. That risk is bounded because
  `jawa/static_call`, `jawa/read_paths` and the reflective tools reach most single engine calls.
- What it saves: 7 of the merged report's top 20 fixes need not be written.

**4. `RIMMANDRAKE_HOLD_NEW_TOOLS_UNTIL_PRIMITIVES_CANNOT_REACH`** (stop the growth; a text change)
- What: the `rimbridge` skill's routing row says a generic tool needs no permission to add. Change it to: first show
  that `read_paths`, `static_call`, `act_batch` or a mod hook cannot do the job.
- Evidence of cost: 46 tools in three weeks; 71 tools with one calling file; each new tool brings its own hop,
  `success` and description, which is where 37 + 49 of the Problems come from.
- Cost: one paragraph. Risk: none.

**5. `RIMMANDRAKE_MERGE_PROOF_CONNECT_AND_EXIT_INTO_ONE_HELPER`** (merge)
- What: one shared connect-and-exit helper for the proofs, in place of `connect` in 14 files and the string exits.
- Callers: the 71 proofs. The merged report already found that 3 shared helpers cover about 15 proofs.
- Proof nothing is lost: one parametrised selftest that runs each proof with no bridge and asserts exit 2.
- Cost: one helper and mechanical edits. Risk: low. It does not fix the 9 own-logic causes of that family.

**6. `RIMMANDRAKE_WRAP_TOOL_REPLY_TOKEN_AND_SUCCESS_IN_ONE_PLACE`** (replace a layer, in place)
- What: one companion wrapper that takes the main-thread hop (with the token), the refusal shape and the rule that
  `success` is false when the tool's own failure count is above zero. Tools move to it as they are next touched.
- Callers: 505 hop sites in the companion.
- Proof nothing is lost: the existing C# selftests, plus one new selftest of the wrapper.
- Cost: medium. Risk: medium, which is why it is gated on the open SDK measurement (does a queued body with no token
  still run after cancel). I did not settle that measurement; the brief says skip. The vendored server source is at
  `D:\Luke\dev\RimMandrake\vendor\mod_sources\RimBridgeServer-main`, so it can be read on this machine.

**7. `RIMMANDRAKE_FOLD_REFLECTIVE_READS_INTO_READ_PATHS`** (merge)
- What: `comp_read` (24 calling files), `map_comp_read` (15), `thing_read` (12), `thing_ambient_temp` (2) and
  `deepfire/comp_coats` (2) become thin forwards to `read_paths`, then go when their callers have moved.
- Proof nothing is lost: for each old tool, one selftest that the forward returns the same value on a fixture.
- Cost: medium, because of about 50 calling files. Risk: medium. I did not read the bodies, so the overlap is
  `[guess ~75%]`. Do this only if candidate 3 leaves these tools standing and someone is in those files anyway.

**8. `RIMMANDRAKE_MOVE_MOD_TOOLS_BEHIND_MOD_HOOKS_WHEN_TOUCHED`** (replace a layer, gradually)
- What: the 59 one-mod tools. 21 have no caller and fall under candidate 3. The other 38 move to their mod's own
  hooks when that mod is next worked on. No wholesale move.
- Cost: per mod. Risk: low when done with the mod's own work.

**9. `RIMMANDRAKE_MERGE_TWO_PLAYTEST_RUNNERS_SAME_FAULT_IN_BOTH`** (replace a layer; last)
- What: the FlowWorks and Gimme Some Slack scenario runners (3,897 lines) onto the v2 scene clock.
- Callers: 7 tools, 2 to 7 calling files each. Cost: high. Risk: medium. Payoff: low until one of them next needs a
  change. Until then leave it.

### Ugly but fine: leave alone

- **Large files.** `JawaBenchTerrainTools.cs` is 7,237 lines and holds 32 of the most-used tools. Size alone costs
  nothing that I can name.
- **Single and batch twins** (`set_terrain` beside `set_terrain_batch`, `pawn_get` beside `get_pawns_batch`). The
  single forms have 15 to 54 calling files. Merging costs more than it saves.
- **Several ways to send a raid or to remove things.** They are confusing, and the skill already routes them.
- **The 30 C# selftest projects.** One project per core looks heavy and is exactly the tests that can fail.
- **The companion kernel.** Nothing in the usage data argues for touching it.

## The design, in one page

This is a sketch of what the present system reduces to, laid over the project's own v2 design. It is not a spec and
carries no Design Version; adopted, it would be filed as a change against Bridge v2.

**Layers**

1. **Platform** (RimBridgeServer, vendored, not ours): transport, the main thread, load and save, the camera, the UI.
   Use its `rimworld/` tools where they work; do not shadow them.
2. **Kernel** (companion, about 15,000 lines): one tool wrapper (argument guard, safety profile, the hop with its
   token, a reply whose `success` cannot be true over a counted failure), the session, the condition evaluator, the
   scene clock, the trace, gates, the calm profile, the deviation record, telemetry.
3. **Primitives** (about 12 tools): `session`, `read_paths`, `act_batch`, `run_until`, `cond_eval`, a generic call
   (today's `static_call`, widened to instance methods on a named object), a generic field write, `get_defs`,
   `list_things`, `list_pawns`, `map_info`, `drain_log`.
4. **Domain tools** (about 90 to 140): only where the engine needs a sequence that a primitive cannot express safely,
   or where the act is destructive and wants its own guard. The staging set (terrain, roof, fog, plants, spawn,
   build, destroy, zones), pawn authoring (spawn, health, needs, gear, draft, jobs), world authoring (tiles, links,
   objects, commit), events (incident, weather, condition, fire), capture (artboard), and diagnostics.
5. **Mod hooks:** a mod owns its test reads and resets and compiles them in. The companion holds no tool named for a
   mod.
6. **Outside the game:** one Python client (lock, evidence log, read-only list derived from the tool's own
   declaration, not a hand-kept set), one scene compiler and judge, one proof helper. A proof is a scene file plus a
   contract wherever it can be.

**What today's tools reduce to**

| today | becomes |
|---|---|
| about 30 "read one field or comp of X" tools `[guess ~60%, by name]` | `read_paths` |
| about 20 "call one engine method on X" tools with no guard of their own `[guess ~50%, by name]` | the generic call, inside `act_batch` |
| 4 ways to pass time | `run_until` |
| 3 in-game scenario runners | the scene clock |
| 59 one-mod tools | mod hooks |
| 126 uncalled tools | deleted, unless the counted month shows use |
| about 200 used domain tools | 90 to 140 after the twins and second ways are merged |

**The one rule that keeps it small:** a new tool is added only after the primitives are shown not to reach the job.

## What I did not look at

- **Any tool body or kernel body.** The duplication map's `[guess]` groups rest on names and first description lines.
- **The six Python client stacks' code.** Their row in the estimate is the weakest.
- **Hand calls per tool** beyond 74 minutes of one seat: the record does not exist yet (candidate 1).
- **SteveDesktop's logs.** Whether the 65 proofs that never ran here run there is unknown.
- **The trap files and `silent-failures.md`** in the `rimbridge` skill, and whether each companion tool that shadows a
  platform tool does so for a recorded reason.
- **The 174 Python-caller contract leads** (`field_not_returned`, `field_not_described`, `unknown_arg`), the
  lifecycle ordering check, and the 33 open measurements: all skipped under the narrowing.
- **Churn per file beyond monthly totals**, and anything in `design\` other than the head of four v2 files.
- **The unit reports under `out\`.** I used the merged report and merged findings only.

## Files

All under `\\wsl.localhost\Ubuntu\home\mandrake\bridge-scan-out\`.

- `REPORT.md`: this file.
- `tables\tool_usage.csv`: every tool, with call-site counts by caller kind.
- `tables\tool_tiers.csv`: every tool's tier, approximate lines, recorded calls, and whether it serves one mod.
- `tables\DUPLICATION_MAP.md`: the groups, their members and the evidence for each.
- `tables\problems_by_tool_tier.json`: the merged Problems placed on tools.
- `tables\recorded_calls.csv`: real calls per tool in the 74-minute window.
- `tables\recorded_sessions_by_script.json`: sessions and calls per script since 2026-10-04.
- `tables\size_by_area.csv`, `tables\companion_files.csv`, `tables\py_identical_functions.csv`,
  `tables\cs_same_name_statics.json`, `tables\platform_tools_called.json`.
- `tables\census.py`, `tables\recorded_calls.py`: the two scripts that made the tables. To re-run:
  `python3 -I census.py /home/mandrake/rm/mirror.git 2f6fbda88c ~/bridge-scan-in/contract/origin_main.json .`
