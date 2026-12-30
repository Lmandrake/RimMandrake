# BOUNDARY: no program ends a seat window that holds text he did not send, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/seat_draft.py` and `src/RimMandrake/rimflow/seat_screens.ps1` (the readings, the hold, the
saved draft); in `src/RimMandrake/rimflow/seat_restart.py` the hold in `_pending`, the second read in `execute`, `draft_hold`,
`release_draft`, `_wake_draft` and `cmd_draft`; in `src/RimMandrake/rimflow/messenger.py` `draft_hold`, `stop_hook` and
`end_window`; in `src/RimMandrake/Utils/account_actuator.py` `windows_to_keep`, `verb` and `use_waits`; in
`src/RimMandrake/Utils/launch_fleet.ps1` `Get-LiveTitles`; in the repository MandrakeWorkflows,
the script `claude_account.py` of the skill claude-remote-control: `fleet-stop --keep` and `before_stop`.
Tests: `src/RimMandrake/rimflow/selftest_unsent_draft.py`, `src/RimMandrake/rimflow/selftest_messenger.py`,
`src/RimMandrake/Utils/selftest_account_actuator_drain.py`, and `selftest_claude_account.py` in MandrakeWorkflows.
Direct line: `RIMMANDRAKE_RIMMANDRAKE_HOLD_SEAT_RESTART_WHILE_HE_HAS_UNSENT`.

The danger guarded: a program ends the window in which he types, and his text is lost. On 2026-12-29 at 12:35 PM PST the
soft backstop of `seat_restart.py` (the restart of a window past its context line after half an hour of quiet) ended the Conductor window 1840 s after his last sent message. He had typed for about 30 minutes, with four
pasted pictures, and had not pressed Enter. His words: "you just destroyed a bunch of feedback I was leaving for an animated
walk... is there any way to get back what I was typing? I had not yet hit enter."

## THE CALLERS THAT END A SEAT WINDOW (searched 2026-12-29)

| caller | what holds it |
|---|---|
| `seat_restart.py`: the soft backstop, the quiet restart, the hard line, `ready` (his click, and the account plan's move of a seat), HANDOFF READY, a seat's own request (his goodbye is held by nothing here) | the hold in `_pending`, and the second read in `execute` |
| `messenger.py`: the messenger's Stop hook past its context line | `stop_hook`, and the second read in `end_window` |
| `account_actuator.py`: the hard stop of a spent account | `fleet-stop --keep <pid>`: that window stays open |
| `account_actuator.py`: the machine-wide switch, `claude-account use` | `use_waits`: it does not run |
| `launch_fleet.ps1 -Fresh`: closes the windows of stopped seats | a window whose Claude process runs is kept |
| a person: `claude-account use` or `fleet-stop` by hand, Ctrl+C, a closed window | nothing: an order of a person works at once. The two commands save the drafts first (`before_stop`) |

## THE READINGS (measured on Archmagi, 2026-12-29)

- **the-screen.** Windows UI Automation gives the visible text of each Windows Terminal window by its title. That read changes no
  focus and works on a minimized window. One read of three windows took 0.5 s, also from a systemd user unit.
- **the-last-key.** The access time of the window's `/dev/pts/N`. That time followed his typing within 8 s. That time did not move while
  the HESTIA and MESSENGER windows printed output and nobody typed there. Claude Code asks the terminal for focus reports
  (`ESC[?1004h`), so a click into or out of the window moves that time too, and the click is an act of his at the window.
- **the-grey-prompt.** Claude Code draws its suggested prompt faint, and Windows Terminal then reports half the colour
  (0x54 for 0xa8). Typed text read 0xc0 or more in its brightest channel on the dark profiles.

## ACCEPTS

- **a-seat-window-in-windows-terminal.** Its title is the seat's session name.
- **an-order-of-a-person.** `seat_restart.py draft --seat <SEAT> --let-go --why "<his words>"`: the draft of that one
  window no longer holds its restart. A key pressed after the order holds again.

## DOES NOT SURVIVE

- **a-quick-restart-while-he-types-on.** He sends a message to a window past its context line, that window asks for its
  restart, and he types the next message at once. The restart, and with it the answer to the first message, waits until he
  sends the text or clears it.
- **a-pasted-text.** The screen shows `[Pasted text #1 +5 lines]`, and Claude Code writes the text itself to no file before
  he sends it. The hold still guards it. When `HOLD_MAX_S` ends, the save holds the mark only, and the next window's wake says so.
- **the-part-of-a-draft-above-the-visible-box.** The save holds what the screen shows.
- **text-typed-on-the-phone.** Remote Control text that he has not sent is on the phone, and no reading here sees it.
- **a-key-in-the-last-moment.** A key within the milliseconds between the last look at the terminal and the signal.
- **a-crash.** A window that dies by itself saves no text. Its pictures stay in its temporary folder.

## PROMISES (each one has a test of the same name)

- **unsent-text-holds-every-automatic-restart.** While the box holds typed text, no source of a restart ends the window: the
  restart stays pending. The hold's line gives the length of the text and the time of the last key, and no word of it.
- **a-failed-read-holds.** A reader that fails, times out, finds no window of the title or finds no input box says "could
  not look at the input box" with the cause, and the kill waits. A failed read never reads as an empty box, and no age
  lets it go: its text could not be saved.
- **an-empty-box-changes-nothing.** With an empty box, or a grey suggested prompt, each restart goes as before.
- **keys-a-moment-ago-hold.** A key in the last `TYPED_S`, later than his last sent message, holds with an empty box too.
  The keys of the message that he sent hold nothing, so a restart that his goodbye message orders still goes at once.
- **text-after-the-claim-stops-the-kill.** The box is read again right before the kill, and the last key is compared after
  the last check of `execute` before the signal. New text, a failed read or a new key puts the restart back to pending.
- **a-draft-left-for-a-day-is-saved-and-let-go.** `HOLD_MAX_S` after the last key the window goes, its text and pictures
  saved first. Text that cannot be saved is not killed. With no time of a last key the hold has no end.
- **every-kill-saves-what-the-box-showed.** A kill of a seat window saves the text, a suggestion judged grey, and each
  picture pasted since his last message. An unread box is saved as "could not look".
- **pictures-since-his-last-message.** The pictures newer than his last message, and each one that the text names.
- **the-wake-prints-a-draft-until-a-window-told-him.** The next window's wake prints "HIS UNSENT DRAFT", the text, the file
  and the pictures. A window that dies before it ends a turn told him nothing, so the next one prints it again.
- **a-persons-word-lets-the-draft-go.** As in ACCEPTS; the word is for one window.
- **the-box-is-what-stands-between-the-last-two-rules.** The parse of the screen.
- **a-reading-says-which-of-the-answers-it-gives.** Text, empty or unread; two windows of one title are both read.
- **a-stop-of-all-windows-keeps-the-one-with-a-draft.** `seat_draft.to_keep` names each window that a stop of all windows
  must leave open.
- **a-test-never-writes-the-live-restart-state.** A test that writes the live folder of `seat_restart.py` is refused. On
  2026-12-29 a selftest's wake named itself the reader of the live Conductor's restart.

- **his-goodbye-goes-at-once.** His own goodbye (ticket GOODBYE) waits for no draft, no key and no failed read. What the box
  showed is saved first, when it can be read. His words, 2026-12-30: "NO. Make goodbye immediate when I type it. No waiting."

## HELD BY THE TESTS OF THE CALLERS

- an-account-stop-keeps-a-window-with-a-draft (`src/RimMandrake/Utils/selftest_account_actuator_drain.py`): the hard stop of
  a spent account by `account_actuator.py` names the windows to keep. `use` waits for the next pass, or on a spent account
  the stop runs in its place.
- messenger-keeps-an-unsent-draft (`src/RimMandrake/rimflow/selftest_messenger.py`): the messenger window goes on, says no
  word of a restart, and asks for its restart at its next turn.

## LIMITS

- `TYPED_S` 120 s. Danger: he clears the box and types again, and the window ends between two of his words.
- `HOLD_MAX_S` 86400 s from the last key. Danger: a draft that he left for days holds the restart, and each turn of that
  window reads a context past its line again. A day is longer than a night and a morning away. Before it ends the window it
  saves the draft.
- `READ_S` 30 s. Danger: a hung `powershell.exe` holds the Dispatcher's tick. A read that takes longer ends as "could not look". The longest
  measured read took 0.6 s.
- `KEEP_S` 30 days. Danger: saved drafts with pictures fill the disk. `FRESH_S` 8 days. Danger: a wake prints an old draft.
- `draft_typed_s` and `draft_hold_max_s` of a seat in the restart schedule override the first two.
