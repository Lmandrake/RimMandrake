# Boundary: the card held back while he is away, Design Version 0.1.0

Item RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET, part 1. The owner's order of
2026-12-05: "Finish building yourself". On 2026-12-05 a card opened at 2:27 AM PST, 72 minutes after his last act, and
held the Conductor window until 9:58 AM PST.

Code: `.claude/hooks/block_card_when_he_is_away.py` (all of it), registered on `PreToolUse` `AskUserQuestion` in
`.claude/settings.json`. It reads his input with `seat_restart._is_human_input` and `seat_restart._queued_as_user`,
which keep their promises in `selftest_seat_restart.py`. Tests: `.claude/hooks/selftest_block_card_when_he_is_away.py`.

## ACCEPTS

- **a-card-payload.** The `PreToolUse` input of Claude Code: `tool_name`, `transcript_path`, `tool_input`.
- **the-window.** The environment of the window: `AGENT_SEAT` and `RM_ROLE_UNIT`.
- **the-restart-record.** The seat restart's killed record of the Conductor seat (`seat_restart.killed_path`): the
  replaced window's transcript (`tx_path`), the fresh window that ran the wake (`woken_tx`), and any fresh window that
  died before it answered (`prior_tx`). `seat_restart.py wake` writes the last two.

## DOES NOT SURVIVE (not promised)

- **his-presence-without-a-message.** He can sit at the desk and read without typing. The hook sees only a typed
  message or a card answer. Then the question goes into the reply text, which he can still answer by typing.
- **an-act-two-restarts-back.** The record holds one restart. After two restarts with no act of his between them, the
  act is not found, and the card is held back.
- **a-card-before-the-wake.** A fresh window that opens a card before it runs `seat_restart.py wake` is not yet named
  in the record, so the card is held back.
- **a-card-that-opens-just-before-he-leaves.** A card that opens 19 minutes after his message, as he leaves, still
  waits for him. The line is a measured trade, not a proof of presence.

## PROMISES (each one is owed a check of the same name)

- **card-stopped-when-he-is-away.** In the Conductor window, a card that opens more than the away line after his last act is
  held back (exit 2), and the repair text says "No response for 20 mins, assuming AFK" and names the time of his
  last act and its age.
- **refusal-names-both-ways-on.** The repair text names the two ways on: act on the obvious answer and log it
  delegated, or put the question in the reply text and end the turn.
- **card-passes-when-he-is-here.** A card 30 seconds after his typed message passes, silent.
- **card-answer-counts-as-his-act.** A card that he answered is his act. A card that a hook refused is not.
- **refused-card-is-not-his-act.** See above.
- **queued-message-counts-as-his-act.** A message that he typed while a turn ran is his act, at its own time.
- **machine-input-is-not-his.** A task notification, a ring, a seat peer or an sdk prompt is not his act.
- **no-message-of-his-is-away.** A window with no typed message and no card answer of his, that no restart made, holds
  the card back.
- **act-in-the-replaced-window-passes-the-card.** When the current transcript holds no act of his, his act in the window
  that this one replaced counts: within the away line, the card passes (2026-12-23: he typed "reset context then
  question card" at 2:34 PM PST, and the fresh window's card was held back at 2:36 PM).
- **old-act-in-the-replaced-window-holds-the-card.** An act there older than the away line holds the card back, with the
  time of the act and its age.
- **no-act-in-either-window-holds-the-card.** No act in either transcript holds the card back.
- **unreadable-replaced-transcript-says-could-not-look.** A replaced window's transcript that cannot be read holds the
  card back with a line that says `COULD NOT LOOK` and names the file.
- **unreadable-restart-record-says-could-not-look.** A restart record that exists and cannot be read holds the card back
  with `COULD NOT LOOK`, when the current transcript holds no act of his.
- **record-of-another-window-is-not-read.** A record that this window's wake did not stamp is not used: a window that a
  boot or a fleet launch made, beside an older restart's record, holds the card back.
- **dead-fresh-window-act-counts.** A message that he typed to a fresh window that died before it answered counts.
- **unreadable-transcript-says-could-not-look.** A transcript that cannot be read, or no transcript in the input,
  holds the card back with a line that says `COULD NOT LOOK` and why.
- **malformed-line-is-skipped.** A malformed line or a torn last line does not hide his act on another line.
- **only-the-conductor-window.** A launched run (`RM_ROLE_UNIT` set) and a window of another seat are never checked.
- **other-tools-and-bad-input-pass.** Another tool, or input that is not JSON, passes.
- **real-card-of-2026-12-05-is-stopped.** The real records of 2026-12-05 (the fixture) hold back the 2:27 AM card,
  72 minutes after his card answer.
- **real-transcript-passes-30s-after-his-answer.** The same records pass a card 30 seconds after his answer.
- **line-is-twenty-minutes.** A card at 19 minutes passes; a card at 21 minutes is held back (the store's line of
  2026-12-11, in the test's own store).
- **line-is-the-stores-afk-min.** The away line is the control store's `slot_allocator.presence.afk_min`, read at each
  card: a set of it to 5 minutes holds back a card 6 minutes after his act and passes one at 4.
- **unreadable-store-holds-the-card.** A store that cannot be read holds the card back with a line that says
  `COULD NOT LOOK` and names the setting. No default line stands in for the store's.

## LIMITS

- The away line, `slot_allocator.presence.afk_min` in the control store (20 min on 2026-12-11; `./pipe settings
  slot_allocator.presence.afk_min`), the owner's AFK line. The hook held its own `AWAY_S = 1200` until 2026-12-11
  (item RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK), so a set of the store's line did not move it (2026-12-07: "I already answered that 20-minutes should be the new norm everywhere for AFK, everywhere."). It was 300 s until then. Danger: a card that opens while he is away holds the whole window for hours (2026-12-05: 7.5 h, no
  machine event or restart taken). MEASURED 2026-12-05 over 166 answered Conductor cards of 2026-11-14 to 2026-12-05:
  of the 24 cards that opened 5 minutes or more after his last act, 7 waited over 30 minutes for his answer; of the
  142 that opened sooner, 7 did. A held-back card costs one question written as text. It ends no work.
- The registration `timeout` of 30 s is a hang guard. The read of a 20 MB transcript measured 0.15 s.

## LIFE CYCLES

- **a card:** the window calls `AskUserQuestion` → the hook reads the transcript (and, when it holds no act of
  his, the replaced window's) → he acted within 20 min: the card
  opens; else exit 2 → the window acts on the obvious answer, or writes the question as text and ends its turn.
