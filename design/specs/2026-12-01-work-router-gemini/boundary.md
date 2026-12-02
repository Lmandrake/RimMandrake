# Gemini and Claude work on Archmagi (`agy` lane)

Code: `src/RimMandrake/rimflow/gemini_lane.py`.

## Accepts

The Workshop's Archmagi `agy` lane runs fresh reads and whole jobs. The hand door can give
it an entire explicitly selected item and its check. Every run supplies a `gemini-` or
`claude-` model ID listed by `agy models` to `agy` (never an orchestrator or unknown name).
`gemini-` models book to the `agy` (gemini) pool; `claude-` models book to the
`agy claude+gpt` pool. Both Archmagi and Work Desktop logins draw from the same Antigravity
account. A whole job with an `agy` `claude-` model on Archmagi may take `bridge` work;
non-Claude models and other hosts take `offline` work only. When Augur's Antigravity snapshot
is absent, the owner's budget assumption is one Claude Max account.

## Failures outside the boundary

When Augur's live Antigravity quota snapshot (`fleet.antigravity`) is absent or stale, quota
and reset stay unmeasured. A provider refusal is a receipt (booked to that model's pool so a
`claude+gpt` refusal does not block the `gemini` pool). A missing signature, failed check, or
unavailable Git publication remains unverified. Offline simulation uses a fake model runner
and the same outcome-check interface as the live lane.

## PROMISES

- **a gemini run requires a gemini model.** A missing model, an unknown name (including a bare `claude-opus`), or an orchestrator starts no process.
- **a fresh read returns one verified record.** One Gemini call receives the reader brief. The lane records success only after the item's check reads holds in the published result.
- **one gemini account has unmeasured allowance.** Both known logins describe a single account. A quota refusal yields a failed receipt with the provider's evidence.
- **agy_claude_model_is_admitted_and_booked_to_its_own_pool.** The three doors (`gemini_lane.usable_model`, `run_gemini_job.py` `model.txt`, and `work_router.py send --model`) accept a `claude-` model listed by `agy models` and still refuse orchestrator and unknown names. A `claude-` run books to the `agy claude+gpt` pool rather than the `agy` gemini pool in the lane record and router room readings; a whole job with a `claude-` model on Archmagi may take bridge work; and `work_router.py send --help` states these rules.
