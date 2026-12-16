# Provider-scoped control stops

Code: `src/RimMandrake/rimflow/control.py`, `src/RimMandrake/rimflow/list_dispatch.py`,
`src/RimMandrake/rimflow/codex_lane.py`, `src/RimMandrake/rimflow/whole_jobs.py`.
Tests: `src/RimMandrake/rimflow/selftest_provider_scoped_stops.py`.
Item: `RIMMANDRAKE_THE_OFF_SWITCH_FOR_CLAUDE_STARTS_ALSO_REFUSES_A`.

The Claude start stop on `family:list_dispatch` also refused a hand Codex send. A switch may carry
`extra.provider`, set by `pipe off <target> --provider claude|codex|gemini`. Its scope, layer and
deadline keep their meaning; the qualifier restricts the provider held by that switch. `pipe on <target>`
removes the control switch as before. An unqualified switch still holds every provider.

Offline simulation: yes. Isolated control stores, ledger items and fake launchers exercise the real
admission, hand-send and whole-job fact readers without starting an agent or changing live state.

## ACCEPTS

- Existing switch rows and an optional provider qualifier on a control-layer switch.
- The actual provider and model of a hand or queued whole job. A Claude model through Gemini's harness
  still uses Claude. Model names identify Codex and Gemini even when the launch family is `codex_lane`.
  Existing callers without provider information retain the Claude default; a model-free `codex_lane`
  launch retains the Codex default.

## PROMISES

- **a-provider-stop-holds-only-that-provider.** A Claude-qualified stop refuses Claude admission and
  cancels admitted Claude starts, while Codex and Gemini starts remain admitted. A Gemini-specific stop
  also holds a Gemini model launched in the Codex lane. A Claude model through
  the Gemini harness is held. The CLI records and displays the qualifier. Unknown qualifiers refuse
  before any switch changes.
- **a-hand-send-reads-the-actual-provider.** A Claude-qualified list and detached stop admits a hand
  Codex or Gemini send; the real hand facts and queued mod facts use the requested provider and model.
- **ordinary-stops-and-owner-holds-still-bind.** An unqualified family stop, item stop or owner hold
  still refuses a Codex send. An unreadable control store still refuses the send. Owner-layer rows
  never receive a provider exemption.

## DOES NOT SURVIVE

- A provider not yet selected by the automatic ticket planner: existing Claude facts remain Claude
  facts. This change covers explicit sends, queue reconciliation, pickup and the whole-job run.
- Legacy stops do not infer provider scope from their reason text. Narrow a recorded stop explicitly,
  preserving its words, deadline and other metadata.

## LIMITS

No new limit.
