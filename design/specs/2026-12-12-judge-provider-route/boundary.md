# A judge uses its routed provider

Code: `design/specs/2026-12-12-judge-provider-route/accounting_gap.json`, `src/RimMandrake/rimflow/judge_beside.py`, `src/RimMandrake/rimflow/judge_provider.py`, `src/RimMandrake/rimflow/judge_remote.py`, `src/RimMandrake/rimflow/agy_transport.py`, `src/RimMandrake/rimflow/fresh_read_gemini.py`, `src/RimMandrake/rimflow/selftest_judge_provider.py`, `src/RimMandrake/Utils/boundary_pages.d/2026-12-12-judge-provider-route.boundary.md.json`, `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_judge_provider.py.json`, `design/specs/2026-12-12-judge-provider-route/boundary.md`.
Tests: `src/RimMandrake/rimflow/selftest_judge_provider.py`.
Command: `python3 src/RimMandrake/rimflow/selftest_judge_provider.py`.

## PROMISES

- **explicit_provider_never_claude**: An explicit Codex or Gemini route chooses a compatible actual model without changing the judge role pin. Preparation, look, independent lane one, neutral read, repair and remote launch preserve that provider. No failure falls back to another provider.
- **typed_source_evidence**: The judge keeps its raw native transcript and a typed normalized transcript, with complete tool inputs and image paths. Unknown tool evidence, forbidden history tools, missing source or malformed usage cannot silently produce a successful look. The existing room, verdict, seal, maker-exclusion and calibration checks still decide the look.
- **cold_independence_and_metering**: Unverified provider forks start cold with the judge instructions and no maker conversation. A repair starts cold after the decision is sealed. Measured native usage, model and raw-source identity accompany each answer; the existing external watchdog can read streamed normalized usage without showing spend to the judge.
- **remote_keeps_route**: The existing remote room transport carries the exact provider adapter sources and returns its typed and raw transcript. It never converts an explicit non-Claude command to Claude, and refuses missing evidence or unsafe paths.

Range before repair: router bound and unbound; explicit Codex/Gemini versus unchanged legacy Claude; selected model versus role-pin Opus; prepared, look, lane one, neutral and repair starts; local and remote. Native transcript fixtures cover text, image reads, writes/results, nested tool inputs, forbidden history, unknown tools, native token/cache accounting, malformed or missing usage, missing transcripts and maker-session collision. Offline fake process/SSH runners test actual production argv generation; no model, account, network or game is launched. Provider CLI availability and an actual paid look remain live transport evidence, not an offline PASS claim.

## Native source fields and admission

Codex `turn_context.payload.model` must match the routed actual model.
Codex `response_item.payload` keeps function/custom tool names, arguments/input,
call IDs and outputs. `event_msg.payload.info.total_token_usage` gives cumulative
fresh-thread input (including cached input), cached input and output; the input
charge subtracts the separately counted cache. Last-turn context is available
only from `last_token_usage`, never inferred from cumulative spend. Gemini
`PLANNER_RESPONSE` keeps exact `tool_calls[].name/args`, step index, actual model,
input, separate cache-read and output counts; generic output events stay in the
raw source and normalized transcript. Native files and SHA256 accompany the
normalized transcript; unsupported calls or fields refuse the look.

Use `judge_beside.py look <Mod> <kind> --sha <sha> --provider codex|gemini`.
An optional `design/concepts/<Mod>/version/judge_route.json` has exactly
`provider` (codex or gemini) and nonempty `why` (the actual instruction). The tick
and direct look read that same constraint; an incompatible default Claude pin
is omitted, while a conflicting explicit provider refuses. The role pin stays.

A provider without list prices in the canonical model catalog is refused
before model execution: native counts are measured but are not fabricated
into weighted_v2. Current subscription-model catalog rows have `prices:null`;
the offline launcher tests inject fixture-only prices to test complete process
wiring and separately prove the real unpriceable admission refuses. No catalog
or account policy is changed by this transport repair. Existing builder and
fresh-reader native-pool admission does not yet define how a capped judge card
accounts for these unpriceable models.
