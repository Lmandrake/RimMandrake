# BOUNDARY: the owner's messenger window, Design Version 0.1.0

Item: `RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT`, part 2. A small Sonnet window that the owner
can type to at any time, from the desk or the phone (its own tile and Remote Control session). It answers simple status
questions from program output, writes his words through the owner door
(`design/specs/2026-12-03-owner-message-door/boundary.md`), runs his urgent stops from a fixed list, and opens a file
or a named page on his screen (item `RIMMANDRAKE_ADD_MESSENGER_OPEN_VERB_HE_OPENS_FILES_THERE`). It decides nothing; the Conductor stays the only voice to him for decisions, design and reports.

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
- **a-target.** The argument of `open`: a page name of `messenger.PAGES` (any letter case), a Windows path (`D:\...`
  or `D:/...`), a WSL path (`/...`), a path relative to the clone of the running `messenger.py` (the Conductor's clone,
  `/home/mandrake/rm/bench`), or an `http://` or `https://` address. Several arguments are joined with one space, so a
  path with spaces typed without quotes still reads as one path.
- **a-home.** `MESSENGER_HOME`, else `<agent storage root>/rimmandrake/messenger`, outside the repo.

## DOES NOT SURVIVE (not promised)

- **his-words-in-double-quotes-with-a-dollar.** The guard refuses a `$`, a backtick or a backslash inside double
  quotes, and any shell operator outside quotes. The role tells the window to put his words in single quotes; a
  refused call is said to the window, which then writes them that way.
- **a-window-that-ignores-its-role.** The guard holds the tools; it cannot make the window answer well. A wrong
  answer from the window is a role fault for the Conductor to see in the first live session.
- **a-target-that-starts-with-a-dash.** Refused, so no word of his can reach an opener as an option.
- **an-opener-that-is-not-there.** `messenger.TYPORA` missing, or no `chrome.exe` that Windows can find: the opener's
  exit and error are printed under the reading time. open_front.py then reads whether a window of it came to the front
  (`design/specs/2026-12-05-open-in-front/boundary.md`).
- **a-linux-path-with-no-distro-name.** A path outside `/mnt/<drive>` needs `WSL_DISTRO_NAME`, else `wslpath -w`; when
  both fail, the answer is COULD NOT OPEN with the path.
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
- **messenger-open-shows-it.** `messenger.py open <name or path>` opens one thing on his screen and changes nothing
  (no file written, no door line, no ledger event). A markdown file (`.md`, `.markdown`) opens in Typora
  (`messenger.TYPORA`); an `.html` file or a web address opens in a new `chrome.exe` window, never in Edge; any other
  file opens in Explorer with the file selected, and a folder in Explorer. Each opener runs through
  `src/RimMandrake/Utils/open_front.py`, which brings its window to the front (owner, 2026-12-05). Each opener gets the
  path as data only (PowerShell by `-EncodedCommand`, the path inside a single-quoted string). It runs no program but
  `date`, `wslpath` (only for a path outside `/mnt/<drive>` with no `WSL_DISTRO_NAME`) and that one PowerShell. The
  answer starts with `READ AT <time>`, as the status verbs do, names the Windows path that it opened, and says IN FRONT;
  an opening that is NOT IN FRONT or COULD NOT LOOK exits 1 and says which.
- **messenger-open-names-from-their-owners.** Each page name reads its path from the code that owns it: `maturation`,
  `fleet` and the other pages of `pages_index.KEPT` from that list; `digest` the newest
  `delegated_digest_<date>.md` in `delegated_digest.OUT_DIR` (the `Transient/` of the Conductor's clone); `log` from
  `detached_helper.conductor_log_path()`. No path of a name is written in `messenger.py`.
- **messenger-open-never-opens-under-test.** In a test process (`test_process.under_test`), an `open` with no fake
  opener given never starts the real opener: it appends the opener's argv to the file in `MESSENGER_FAKE_OPENER`, or,
  with no file named, answers COULD NOT OPEN. The selftest names that file for every check and every command line it
  starts, and checks first that the opener in a test is not the real one (2026-12-04: a planted fault of the selftest
  opened a Typora window named x.md on his desktop).
- **messenger-open-could-not-find.** A path that does not exist, or a name with no file, answers `READ AT <time>`, the
  path, COULD NOT FIND, and the list of known names, with exit 1. No opener runs.
- **messenger-restarts-small.** When a turn ends past `messenger.RESTART_TOKENS`, the messenger's Stop hook asks for
  one last line to him and sets the restart flag; at the next Stop it ends the window, and the loop starts a fresh
  window in the same tile (three quick restarts in a row stop the loop). When the home cannot be written and holds no
  guard hook yet, no window starts.
- **messenger-tile-is-small.** The tile starts in the messenger's own home outside the repo (so the project's
  `CLAUDE.md` is not loaded), on Sonnet, with `--remote-control 'MESSENGER'`. Its first launch makes that home; Windows
  Terminal starts the tile in BENCH's clone, a folder that exists. `install-home` marks the home trusted in Claude
  Code's config (`hasTrustDialogAccepted`, written only when missing, every other key kept), so the first window of a
  new home does not wait at the trust dialog unseen. With no config to read, it writes nothing.

## LIMITS

- `messenger.RESTART_TOKENS` 100,000 context tokens. Danger: a messenger window that is slow to answer or that closes
  in the middle of his questions, the failure that this item answers (the Conductor window at 483k tokens on
  2026-12-03). A fresh messenger's context is UNMEASURED until its first live session; the Conductor sets the number
  again from that reading.
- `messenger.CMD_S` (`time_budget.CALL_S`, the call class): a hang guard on one status or stop program, so a hung
  program never holds his messenger turn with no end.
