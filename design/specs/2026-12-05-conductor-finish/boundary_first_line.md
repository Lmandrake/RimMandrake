# Boundary: the first line before the first tool call, Design Version 0.1.1

Item RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET, part 6. His card answer of about
9:17 AM PST 2026-12-04: "Answer first, always". The owner's order of 2026-12-05: "Finish building yourself".

Code: `.claude/hooks/first_line_before_tools.py` (all of it), registered on `PreToolUse` with matcher `*` in
`.claude/settings.json`. The hook reads his input with `seat_restart._is_human_input` and `seat_restart._queued_as_user`.
Tests: `.claude/hooks/selftest_first_line_before_tools.py`.

## The cause it repairs (measured)

On the Conductor transcript a8332525 of 2026-12-05, the window's first output came 4 to 8 s after each message of his,
but every one of his 16 typed messages ran a tool call before any text: the ledger record of his words, a commit,
`./publish` (up to about 250 s). 9 of the 16 first lines came after 1 minute. The first tool call came at a median of
7.5 s; in all 9 late cases it came before 1 minute. Of 12 messages queued during a turn, 10 first lines came after
1 minute; 7 of those had a tool call before 1 minute.

## The wrong refusals of 2026-12-26 (measured)

On the Conductor transcript 34b008a2 the hook held 21 of 21 first calls, and each of the 21 had its answer line in the
same message, directly before the call. Claude Code writes a message to the transcript when the whole message ends, and
starts the hook as soon as the call is complete. In 3 of the 21 a record stamped after the refusal stands before the
answer line in the file. A probe of 5 calls (claude 2.1.358) read the call's own record 0.06 to 0.08 s after the hook's
start for the last call of a message, and after 0.63 and 1.18 s for the earlier calls of a message with three calls.
So the hook now judges a call only when the call's own record is in the transcript.

## ACCEPTS

- **a-tool-payload.** The `PreToolUse` input of Claude Code: `tool_name`, `transcript_path`, `session_id`,
  `tool_use_id` (the id that the call has in the transcript).
- **the-window.** `AGENT_SEAT` and `RM_ROLE_UNIT` of the window.

## DOES NOT SURVIVE (not promised)

- **a-line-that-does-not-answer.** Any assistant text after his message counts as the first line. The hook reads that
  a line exists, not whether it answers him.
- **a-helper-tool-call.** The call of a helper (subagent) is not in the window's transcript. While his message waits for
  its first line, such a call waits `WAIT_S` and passes.
- **a-call-early-in-a-long-message.** A call with no line before it passes when its message does not end within
  `WAIT_S`: the hook cannot know. The next call whose message is written is held.
- **a-turn-longer-than-the-tail.** A message of his more than `TAIL` bytes back is read as not this turn's.

## PROMISES (each one is owed a check of the same name)

- **tool-before-first-line-is-held-once.** In the Conductor window, a tool call when his newest message has no assistant
  text after it is held back (exit 2) with the repair: write the first line now, then repeat the call.
- **second-call-for-the-same-message-passes.** The repeated call for the same message passes; his next message is held
  for again. The hook costs at most one round trip per message.
- **text-after-his-message-passes.** A tool call after a line of text passes, silent.
- **answer-line-not-yet-in-the-file-passes.** A call whose own message is not in the transcript is never held: the hook
  waits up to `WAIT_S` for the message, reads the line there, and lets the call through when the message does not come.
  Such a call does not use up the one hold of his message.
- **late-call-with-no-line-is-held.** When the call's message arrives during the wait with no line in it, the call is
  held.
- **answered-call-never-waits.** When a line after his message is already in the transcript, the call passes at once.
- **payload-with-no-call-id-passes.** A payload with no `tool_use_id` lets the call through.
- **queued-message-is-his-message.** A message that he typed while a turn ran is held for like a typed one.
- **machine-input-is-not-his.** A wake-up message from the Dispatcher program or a task notification after an answered message holds nothing.
- **card-passes.** A card (`AskUserQuestion`) passes: it is itself an answer surface.
- **only-the-conductor-window.** A launched run and another seat are never checked.
- **could-not-look-passes.** A transcript that cannot be read lets the call through. A torn last line hides nothing
  else.
- **old-message-beyond-the-tail-passes.** A message of his beyond the last `TAIL` bytes is not held for.

## LIMITS

- `TAIL` 4 MiB: a cut of what is read, not a limit that ends work. A turn's records since his message fit in it.
- `WAIT_S` 1 s: the danger is a call that stands still while its message goes on with more calls. The longest measured
  wait for the last call of a message was 0.083 s. A wait that runs out lets the call through.
- The once-per-message mark: the danger it guards is a loop of refusals. The second call always passes.
- The registration `timeout` of 30 s is a hang guard. The read measured 0.10 s on a 20 MB transcript.

## LIFE CYCLES

- **his message:** he types → the window's first tool call → a line before the call: the call passes; no line before
  the call: held once, with the repair → the window writes its first line → the window repeats the call → the call passes.
