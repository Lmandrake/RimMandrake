# The owner's message door, and a small messenger window

## The need

The owner often has urgent words for the Conductor and must wait: the Conductor window is in a long turn, or it is
over its context line and slow. His words of 2026-12-03 are on this item's ledger event. On that morning the window
stood at 483k tokens and closed in the middle of his questions.

## spec

Two parts. Build part 1 first, complete and running. Write the boundary page before the code
(`design/specs/<date>-owner-message-door/boundary.md`), with its answer to "offline simulation: yes or no, and why".

**Part 1: the message door. No model stands in front of it.**

- One short command writes one line: the time (from `date`), who wrote it, and the words, whole. The line goes to one
  inbox file. The file lives under the agent storage root or the control store, not in the repo.
- Three readers show each unread line word for word, never as a summary:
  - the Conductor window at its next ended turn (the hooks that already print the OWED line), so a busy window sees
    the words without a restart;
  - `seat_restart.py wake`, before everything else in the wake;
  - the headless quick run of the Conductor, which writes the line into the Conductor log.
- A line is marked read only after a Conductor turn printed it. A restart loses no line.
- A line that he wrote goes on the ledger as his words (`--owner-said`), once.

**Part 2: the messenger. A small Sonnet window that he can type to at any time.**

- It has its own window and its own Remote Control session, so he reaches it from the phone. Read
  `~/dev/MandrakeWorkflows/skills/claude-remote-control/SKILL.md` before you touch Remote Control. Never turn Remote
  Control on in a running window.
- It does three things, and nothing else:
  - It answers a simple status question from the output of a program that it runs in that turn (`./pipe show`,
    `./pipe why`, `./acct status`, `game_lock.py query all`, `rimflow show`, `rimflow queue`,
    `detached_helper.py status`). Each answer carries the time of its reading.
  - It writes his words, whole, through the message door.
  - It runs an urgent stop of his from one short fixed list (`./pipe off`, `./pipe stop`, `./game`, `./bridge`), with
    his words in `--owner-said`.
- It decides nothing, launches nothing, and never rewrites his words. For any other request it says that the words
  go to the Conductor, and it writes them through the door.
- It restarts itself at a small context, so that it is never slow. Name the danger and the evidence beside that
  number (`CLAUDE.md` §No limit without the danger it guards).
- The Conductor stays the only voice to him for decisions, design and reports. Say so in the messenger's role file.
- Build part 2 to a role file, a launch profile and its selftests. Do not start its first live session: the
  Conductor shows it to the owner first.

## criteria

- A line written while a Conductor turn runs is shown to the Conductor at the end of that turn, word for word.
- A line written while no Conductor window lives is the first thing in the next wake.
- No line is lost at a restart, and no line reads as read before a Conductor turn printed it.
- The messenger's answer to a status question comes from a command run in that turn, and carries its time.
- The messenger refuses an act outside its list, and the words go through the door.

## verify

- A selftest for each criterion, red on a planted fault and green on the real code, named on the boundary page.
- One live reading: a line written from a second shell while the Conductor window works appears at that turn's end.
  Record the reading on this item. The door is an operational item: close it with a `--live` promise.
