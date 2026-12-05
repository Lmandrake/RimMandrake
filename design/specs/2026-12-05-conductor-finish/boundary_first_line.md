# Boundary: the first line before the first tool call, Design Version 0.1.0

Item RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET, part 6. His card answer of about
9:17 AM PST 2026-12-04: "Answer first, always". The owner's order of 2026-12-05: "Finish building yourself".

Code: `.claude/hooks/first_line_before_tools.py` (all of it), registered on `PreToolUse` with matcher `*` in
`.claude/settings.json`. It reads his input with `seat_restart._is_human_input` and `seat_restart._queued_as_user`.
Tests: `.claude/hooks/selftest_first_line_before_tools.py`.

## The cause it repairs (measured)

On the Conductor transcript a8332525 of 2026-12-05, the window's first output came 4 to 8 s after each message of his,
but every one of his 16 typed messages ran a tool call before any text: the ledger record of his words, a commit,
`./publish` (up to about 250 s). 9 of the 16 first lines came after 1 minute. The first tool call came at a median of
7.5 s; in all 9 late cases it came before 1 minute. Of 12 messages queued during a turn, 10 first lines came after
1 minute; 7 of those had a tool call before 1 minute.

## ACCEPTS

- **a-tool-payload.** The `PreToolUse` input of Claude Code: `tool_name`, `transcript_path`, `session_id`.
- **the-window.** `AGENT_SEAT` and `RM_ROLE_UNIT` of the window.

## DOES NOT SURVIVE (not promised)

- **a-line-that-does-not-answer.** Any assistant text after his message counts as the first line. The hook reads that
  a line exists, not whether it answers him.
- **a-helper-tool-call.** A helper (subagent) of the window that calls a tool while his message waits for its first
  line may take the one hold for that message. It costs that helper one repeated call.
- **a-turn-longer-than-the-tail.** A message of his more than `TAIL` bytes back is read as not this turn's.

## PROMISES (each one is owed a check of the same name)

- **tool-before-first-line-is-held-once.** In the Conductor window, a tool call when his newest message has no assistant
  text after it is held back (exit 2) with the repair: write the first line now, then repeat the call.
- **second-call-for-the-same-message-passes.** The repeated call for the same message passes; his next message is held
  for again. The hook costs at most one round trip per message.
- **text-after-his-message-passes.** A tool call after a line of text passes, silent.
- **queued-message-is-his-message.** A message that he typed while a turn ran is held for like a typed one.
- **machine-input-is-not-his.** A ring or a task notification after an answered message holds nothing.
- **card-passes.** A card (`AskUserQuestion`) passes: it is itself an answer surface.
- **only-the-conductor-window.** A launched run and another seat are never checked.
- **could-not-look-passes.** A transcript that cannot be read lets the call through. A torn last line hides nothing
  else.
- **old-message-beyond-the-tail-passes.** A message of his beyond the last `TAIL` bytes is not held for.

## LIMITS

- `TAIL` 4 MiB: a cut of what is read, not a limit that ends work. A turn's records since his message fit in it.
- The once-per-message mark: the danger it guards is a loop of refusals. The second call always passes.
- The registration `timeout` of 30 s is a hang guard. The read measured 0.10 s on a 20 MB transcript.

## LIFE CYCLES

- **his message:** he types → the window's first tool call → held once, with the repair → the window writes its first
  line → it repeats the call → the call passes.
