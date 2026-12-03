# BOUNDARY: the owner's messenger window, Design Version 0.1.0

Item: `RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT`, part 2. A small Sonnet window that the owner
can type to at any time, from the desk or the phone (its own tile and Remote Control session). It answers simple status
questions from program output, writes his words through the owner door
(`design/specs/2026-12-03-owner-message-door/boundary.md`), and runs his urgent stops from a fixed list. It decides
nothing; the Conductor stays the only voice to him for decisions, design and reports.

Code: `src/RimMandrake/rimflow/messenger.py` (its one tool, `install-home`, and its two hooks: `hook-guard`, PreToolUse;
`hook-stop`, Stop), `src/RimMandrake/rimflow/roles/messenger.md` (the role, written into the window's home as its
`CLAUDE.md`), `src/RimMandrake/Utils/messenger_loop.sh` (the tile's loop) and
`src/RimMandrake/Utils/install_wt_seat_profiles.py` (the `MESSENGER` tile, `LOOP_TILES`).

Checks: `src/RimMandrake/rimflow/selftest_messenger.py`. Each promise below has a check of the same name. The selftest
takes `--mutants`: each planted fault must turn its checks red, and the real code must pass.

## Offline simulation: yes, and why

Yes. Every act of the tool is real code run with a fake runner (no status or stop program runs), a temporary door
folder and a temporary home. The loop script runs under bash with a stub window. The guard reads real hook input. What
it cannot cover is the window itself: whether Sonnet keeps to its role, and whether Remote Control registers the
session. That is the first live session, which the Conductor opens after it shows the window to the owner.

## ACCEPTS (the only inputs this is built for)

- **a-tool-call.** `python3 <messenger.py> <verb> <args> [--said '<his words>']`, from the window or a shell.
- **a-hook-input.** Claude Code's PreToolUse and Stop hook JSON on stdin (`tool_name`, `tool_input.command`;
  `transcript_path`, `stop_hook_active`).
- **a-home.** `MESSENGER_HOME`, else `<agent storage root>/rimmandrake/messenger`, outside the repo.

## DOES NOT SURVIVE (not promised)

- **his-words-in-double-quotes-with-a-dollar.** The guard refuses a `$`, a backtick or a backslash inside double
  quotes, and any shell operator outside quotes. The role tells the window to put his words in single quotes; a
  refused call is said to the window, which then writes them that way.
- **a-window-that-ignores-its-role.** The guard holds the tools; it cannot make the window answer well. A wrong
  answer from the window is a role fault for the Conductor to see in the first live session.
- **a-phone-on-the-old-session.** After a restart the phone still shows the old session. The last line of the old
  window tells him to open the new MESSENGER session.

## PROMISES (each one is owed a check of the same name)

- **messenger-status-carries-its-time.** `messenger.py status <name>` runs one command of its fixed list in that call
  and prints its output whole under the Pacific time of that reading.
- **messenger-stop-list-only.** `messenger.py stop <name> --said "<his words>"` runs only `./pipe off`, `./pipe stop`,
  `./game` or `./bridge`, with his words.
- **messenger-refuses-and-doors.** Any other act (an unknown verb, an unknown status or stop name) is refused, and
  his words, when given with `--said`, go through the door.
- **messenger-guard-allows-only-its-tool.** In the messenger window, the guard hook allows only `messenger.py` calls.
  It refuses every other tool and command, and names the door command in its reason.
- **messenger-restarts-small.** When a turn ends past `messenger.RESTART_TOKENS`, the messenger's Stop hook asks for
  one last line to him and sets the restart flag; at the next Stop it ends the window, and the loop starts a fresh
  window in the same tile (three quick restarts in a row stop the loop). When the home cannot be written and holds no
  guard hook yet, no window starts.
- **messenger-tile-is-small.** The tile starts in the messenger's own home outside the repo (so the project's
  `CLAUDE.md` is not loaded), on Sonnet, with `--remote-control 'MESSENGER'`. Its first launch makes that home; Windows
  Terminal starts the tile in BENCH's clone, a folder that exists.

## LIMITS

- `messenger.RESTART_TOKENS` 100,000 context tokens. Danger: a messenger window that is slow to answer or that closes
  in the middle of his questions, the failure that this item answers (the Conductor window at 483k tokens on
  2026-12-03). A fresh messenger's context is UNMEASURED until its first live session; the Conductor sets the number
  again from that reading.
- `messenger.CMD_S` (`time_budget.CALL_S`, the call class): a hang guard on one status or stop program, so a hung
  program never holds his messenger turn with no end.
