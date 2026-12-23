# BOUNDARY: the restart at a wake past the quiet line, Design Version 0.1.0

Code: `.claude/hooks/conductor_goodbye.py` (`send_restart`) and `src/RimMandrake/rimflow/seat_restart.py`
(`is_his_prompt`, `open_inputs`, `send_restart_reason`, the CONTEXT branch of `cmd_request`, `_wake_conductor`).
Line: `RIMMANDRAKE_LET_THE_CONDUCTOR_WINDOW_RESTART_OVER_ITS_CONTEXT`.
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_conductor_send_restart.py`.

MEASURED 2026-12-22, Conductor window 4cdda52c on Archmagi, 3:43 to 5:16 PM PST: six wakes by a program notice alone, with
the context at 158,090 to 262,594 tokens. The hook ordered a restart for "his message" at each one. The window ran
the request after the wakes, and each request was refused with "no message of his to carry". The window never restarted.

## ACCEPTS

- **a-conductor-window-past-the-line.** The window's reset switch (`seat_restart.py mode`) reads `auto`, context at or above `backstop_quiet_tokens`, no live
  helper, no background command, no queued input (`send_restart_reason`).
- **claude-code-records.** An input is a `user` record, a `queued_command` attachment, or a `queue-operation` enqueue that
  no dequeue or remove followed. The hook gets the text of the prompt only.

## PROMISES

- **one-function-says-whose-message-it-is.** `_is_human_input` decides for both programs. The request and the wake read
  the record with its origin. The hook has the text alone and reads it through `is_his_prompt`, which calls the same function.
- **a-notice-alone-restarts-the-window.** With no word of his in the window, the request is written, and its text and
  its reason never say "his message".
- **the-notice-is-carried-whole.** The fresh window's wake prints each program notice from the request's cursor on, whole,
  with the order to act on it. A notice that came into the running turn, or was still queued at the kill, is printed too.
- **his-unanswered-message-is-first-and-whole.** The cursor is the start of the first input that no ended turn follows, so
  each unanswered message of his is carried and is printed above the notices.
- **an-answered-message-is-not-carried-again.**
- **an-unreadable-transcript-refuses.** A transcript that cannot be read to its end is refused, and the text says so. A
  transcript that was read and holds nothing open restarts.

## DOES NOT SURVIVE (not handled)

- **his-words-that-start-as-a-notice.** The hook has no origin for the prompt. A message of his that starts with
  `<task-notification>` or `[RimFlow ` gets the notice text. The restart still carries his message first, because the
  request reads the record's origin.
- **he-is-typing-when-a-notice-arrives.** The Dispatcher kills the window as soon as the request is written. Text he typed in the window and did not send is lost.
- **a-notice-to-a-window-restarted-another-way.** Only a CONTEXT restart prints the notices. A restart after his goodbye message, a handoff or a
  restart that the Dispatcher starts by size (`source` `backstop`) does not print them, as before.
