# The user's typed words are captured by a program and stay open until their work is done

Item: RIMMANDRAKE_CAPTURE_HIS_TYPED_WORDS_BY_A_PROGRAM_AT_ONCE_2. Brief: `design/specs/2026-12-14-his-words-stay-open/brief.md`
(with the user's decisions of 5:35 PM PST 2026-12-14). Design Version of the pipeline: unversioned (pipeline code).

Code: `src/RimMandrake/rimflow/said.py`, `.claude/hooks/said_capture.py`, `.claude/hooks/said_stop.py`,
`src/RimMandrake/rimflow/cli.py` (the verb `said` and the card split), `src/RimMandrake/rimflow/detached_helper.py`
(`launch --said`), `src/RimMandrake/rimflow/seat_restart.py` (the wake block), `src/RimMandrake/rimflow/list_home.py`
(`offer` leaves a filer's ticket alone)

## Danger guarded

On 2026-12-14 four orders of the user lived for hours only in worker briefs in a scratch folder. His typed words
reached the ledger only when the Conductor wrote `--owner-said` by hand, and nothing tied a recorded order to its
outcome. The user, 2026-12-14: "So we need some kind of system that Conductor uses to FAST-write any rulings from me to
a file that doesn't get cleared until the actions are done & finished or ticketed up."

## The record

- **The spool.** The capture hook appends each typed message, whole and word for word, to the host's spool
  `<agent storage>/said/spool.jsonl` (`RM_SAID_SPOOL` overrides) under an exclusive lock, before the hook returns. The
  hook returns before the model starts its turn, so the message is on disk before the model's first tool call. The
  spool is the buffer that never loses a message: a line leaves the spool only when `origin/main` holds it.
- **The landed record.** `infrastructure/state/said/said.jsonl` on `origin/main`: append-only JSON lines, union-merged
  (`.gitattributes`). The lander (`said.py land`, started by each hook in its own session, and run by every write verb)
  builds one commit from `origin/main`'s copy plus the spool's missing lines, by plumbing in a private index, and pushes
  it under the machine's push lock (`publish.PushLock`). The lander never writes the clone's working tree, so it never
  meets the Conductor's own edits or publishes. A failed landing leaves the spool as it was; the next hook starts the
  lander again.
- **Events.** `said` (key, time, session, host, source, words), `bind` (key, target), `answered` and `noted` (key,
  reason). Every event carries its own `eid`; a reader merges the working tree's copy, `origin/main`'s copy and the
  spool, each `eid` once. The file is a record of his words and of what each is bound to. The work itself stays in the
  ledger: items, direct lines and the end notes of runs. No second store of work is made.
- **Key.** `S<UTC time>-<4 hex>`, for example `S20261214T201512Z-3f2a`. A command takes a unique prefix of a key.

## The states of an entry

An entry is read from its events and from the ledger, at the time of the read. No command sets a state.

| state | when |
|---|---|
| UNBOUND | nothing is bound to it and it was not released |
| OPEN | something bound is not done: a direct line still open, a run with no end note or an end that is not DONE, a dropped item, an item that is not on the ledger |
| WAITING | each bound thing is done or is a filed ticket still open; shown with the ticket and its age; listed with the open entries |
| TICKETED BY HIS ORDER | bound with `--his-order` (he asked for a ticket in that message) to a ticket that is still open; leaves the open list |
| DONE | each bound thing is done: an item or direct line closed with a sha or a line of evidence (shown), a run whose end note reads `STATUS: DONE` |
| RELEASED | `said answered` or `said noted`, with the Conductor's one-line reason; `said list --released` shows it |

## Commands

```
rimflow said list [--all | --released] [--for-him] [--session S]
rimflow said bind <key> [--to <item | direct line | run unit>]... [--line "<the job>"] [--his-order]
rimflow said answered <key>... [--why "<one line>"]
rimflow said noted <key>... --why "<one line>"
rimflow said land                       (what the hooks start; safe to run by hand)
rimflow said backfill <audit page> [--apply]
detached_helper.py launch ... --said <key>   (binds the run and its item, and puts his words in the brief)
```

`said bind` with no `--to` opens a direct line marked mine (`rimflow direct open mine`, title from `--line` or his
words) and binds it. A direct line marked mine is the Conductor's: no pipeline lane offers it.

## PROMISES

- **a-typed-message-is-on-disk-before-the-model-starts.** The UserPromptSubmit hook of the Conductor window (AGENT_SEAT
  BENCH, no RM_ROLE_UNIT) appends the message whole to the spool and prints its key, before it returns.
- **hook-text-and-restart-prompts-are-not-captured.** A ring or other machine text (`seat_restart.MACHINE_MARKERS`,
  `RING_MARK`), a relaunch prompt (`seat_restart.RESTART_PROMPT_RE`), a cross-session message from a peer seat, a
  message in a `claude -p` session (`CLAUDE_CODE_ENTRYPOINT` sdk-*: a fresh reader's resumed repair carries no unit) and a
  message from any other window record nothing.
- **pasted-text-is-kept-apart-from-his-words.** A `<pasted_content>` block is replaced in the record by a marker that
  gives its size; a message that is only pasted text records nothing.
- **the-hook-never-blocks-a-turn.** A spool that cannot be written, a crash or a bad payload exits 0 with one stderr line.
- **the-hook-adds-under-300-ms.** The median of five real hook runs is under 300 ms (danger: a slow hook delays every
  message of his).
- **a-failed-landing-loses-nothing-and-retries.** A push that fails leaves every spool line; the next lander lands them,
  each once on `origin/main`, and empties the spool of what landed.
- **a-queued-message-is-captured-at-the-reply-end.** A human message in the transcript that no entry holds (a
  `queued_command` record, or a typed record whose hook failed) is captured by the Stop hook, and a message already
  captured is not captured twice. MEASURED 2026-12-14 on Claude Code 2.1.347 in an interactive scratch session: a
  message typed while a `sleep 25` ran fired UserPromptSubmit when it was queued, and was on disk at once; the sweep is
  the backstop for a hook that failed.
- **an-entry-bound-to-a-run-clears-only-when-its-result-reads-done.** A run with no end note reads OPEN; an end note
  with `STATUS: LEFT OPEN` reads OPEN; an end note with `STATUS: DONE` reads DONE.
- **a-closed-direct-line-clears-its-entry-with-its-outcome.** A bound direct line closed with a sha or a line of
  evidence makes the entry DONE, and the list shows that outcome.
- **a-filed-ticket-never-clears-an-entry.** A bound open ticket makes the entry WAITING, listed with the ticket's id and
  age; with `--his-order` it reads TICKETED BY HIS ORDER and leaves the open list.
- **only-answered-and-noted-release-by-hand.** `answered` and `noted` take several keys and keep the reason;
  `list --released` shows them; no other verb clears an entry.
- **bind-with-no-target-opens-a-direct-line-marked-mine.** The line is filed, marked mine and bound.
- **a-direct-line-of-said-bind-is-never-offered-to-a-lane.** `list_home.offer` leaves a direct line marked mine (any
  ticket that `list_shape.filer_owns` names) out of its offer.
- **the-reply-end-prints-an-unbound-entry-then-holds-it.** At the first Stop that finds an entry of this session
  unbound, the hook records it and the next prompt prints it with the command that binds it; at a later Stop with the
  same entry still unbound, `said_stop.py` holds the reply (exit 2) with that command, while the switch is ON.
- **a-message-the-said-record-holds-is-not-printed-twice.** The wake's HIS TYPED MESSAGES WITH NO HOME section (`wake_words.py`
  `_homeless`) leaves out a typed message that an entry of `said.jsonl` holds (same first 12 words, within 10 minutes), because
  HIS WORDS STILL OPEN prints it until its work is done. A said record that cannot be read is named in the section and the
  --owner-said test alone decides. Danger: the same message printed in both sections at every wake (MEASURED 2026-12-20:
  186 of 194 carried messages, about 102,000 characters of the wake). Test: `selftest_said.py`, and the section itself in `selftest_wake_sentences_stay_open.py`.
- **a-wake-prints-every-open-entry-of-any-window.** The short wake prints the count of UNBOUND, OPEN and WAITING entries,
  the command of the whole list, and one line for each UNBOUND entry (nothing holds that order yet).
  `seat_restart.py wake --full` prints each UNBOUND, OPEN and WAITING
  entry, oldest first, with its bound work read now, also an entry that the old window never bound.
- **the-list-for-him-is-plain-words.** `said list --for-him` gives each open entry as his words, their time in Pacific
  time and one plain sentence of where its work stands.
- **launch-said-binds-the-run-and-carries-his-words.** `detached_helper.py launch --said <key>` puts his words, with
  their key and time, at the top of the brief and binds the new run's unit and its item; an unknown key refuses before
  anything starts.
- **a-split-card-records-each-answer-once.** A card split over several ledger events (`cli._split_card`) puts on each
  event only the `--by-card` part of its own question, so each answer is written once.
- **the-audit-page-backfills-open-entries.** `said backfill <page> --apply` makes one entry per order the page lists as
  not done, waiting or recorded nowhere, bound to the items the row names, and a second run adds nothing.

## The switch

One switch decides the binding of his words: the key `said_binding` of the control store's `meta` table, on this
machine's store (`control.said_binding`, `control.set_said_binding`). No row means ON (shipped state).

```
python3 src/RimMandrake/rimflow/cli.py said switch                       prints one line: ON or OFF, who set it, when, why
python3 src/RimMandrake/rimflow/cli.py said switch on|off --why "<reason>"   sets it (one audit act in the store)
./pipe show                                                              prints the line while the switch is OFF
```

Both hooks are registered always, with no argument; each reads the switch at each call. OFF: the capture into
`said.jsonl` goes on silently (it costs nothing and loses nothing; `said list` works); no SAID line, no reminder, no hold,
no OPEN list in the wake. ON: all of it, hold included.

- **the-switch-off-holds-nothing-and-prints-nothing.** With the switch OFF, the capture hook, the Stop hook and the wake
  print nothing and hold nothing.
- **the-switch-on-holds-as-before.** With the switch ON, a second reply that leaves an entry unbound is held, the SAID
  line prints, and the wake lists the open entries.
- **an-unreadable-switch-acts-as-off-with-its-line.** A control store that cannot be read acts as OFF, prints one line
  that says so, and never blocks a reply or a message; the capture goes on.
- **capture-still-writes-when-the-switch-is-off.** A message typed while the switch is OFF is on the spool, and `said
  list` shows it.
- **the-switch-command-sets-and-prints-one-line.** `said switch` prints one line; `said switch off|on --why` sets it;
  `./pipe show` prints the line while OFF.

## Proof

Offline simulation: yes. Every promise runs on a throwaway spool, a throwaway git origin and a throwaway ledger
(`selftest_said.py`); no game is needed. The live proof is a scratch interactive session of the project (a `claude -p` session records nothing) with the
spool and the record file pointed at scratch paths (`RM_SAID_SPOOL`, `RM_SAID_REPO`): type a message, see the entry,
bind, close, see it clear.
