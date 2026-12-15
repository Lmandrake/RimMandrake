# Brief: the user's words are captured by a program the moment he sends them, and stay open until the work is done

The user, 2026-12-14: "So we need some kind of system that Conductor uses to FAST-write any rulings from me to a file
that doesn't get cleared until the actions are done & finished or ticketed up. I had thought we already had such a
thing."
What exists (MEASURED by the Conductor today): card answers are captured by a program (`card_capture.py`); the
Conductor's own promises are scanned at the end of a reply (`promise_scan.py`) and listed (`owed.py`); his typed
words reach the ledger only when the Conductor writes `--owner-said` by hand. On 2026-12-14 four of his orders lived
for hours only in worker briefs in a scratch folder. Nothing ties a recorded order to its outcome.

Read first: `.claude/settings.json` and the other settings files that hold this window's hooks, `.claude/hooks/`
(`conductor_goodbye.py`, `run_end_wake.py`, the first-line hook `first_line_before_tools.py`),
`src/RimMandrake/Utils/card_capture.py`, `promise_scan.py`, `owed.py`, `src/RimMandrake/rimflow/owner_rulings.py`,
`seat_restart.py` (wake), `detached_helper.py` (launch, direct lines), `skills/using-rimflow/SKILL.md`,
`skills/clone-landing-commits/SKILL.md`, `CODE_REVIEW_STANDARD.md`. Write the boundary page first
(`design/specs/2026-12-14-his-words-stay-open/boundary.md`), then tests, then code. Reuse the ledger and `owed.py`;
build no second store of work.

1. **Capture, by program.** A UserPromptSubmit hook of the Conductor window appends every message that he typed,
   whole and word for word, with its time and the window's session id, to an append-only record in the durable state
   (an OWNER ledger event or a file beside the ledger; your choice, stated on the page), and lands it without the
   model's help. It must add under 300 ms to a turn, never block a turn, and never lose a message when the landing
   fails (it retries at the next hook). It skips hook text, restart prompts and pasted tool output. A card answer
   stays with `card_capture.py`; one record per answer (today each answer is recorded three times: find why, fix).
2. **Bind.** One verb, `rimflow said`: `said list` (open entries), `said bind <entry> --to <item|direct line|run unit>`
   (several allowed), `said answered <entry>` (a question that the reply answered), `said noted <entry> --why "…"`
   (an opinion or a remark with no act). `detached_helper.py launch --said <entry>` binds the new run and puts his
   words into the brief by itself, so no brief carries his words copied by hand.
3. **Clear, by program only.** An entry is OPEN until every thing bound to it is done with a commit or a record that
   a program can read (item closed with a sha, direct line closed, run ended with a RESULT of DONE). A bound thing
   that is a filed ticket still waiting makes the entry WAITING, shown with the ticket and its age; WAITING is not
   cleared. No command clears an entry by hand except `answered` and `noted`.
4. **Nobody can forget.** At the end of each reply (Stop hook): an entry of this turn with no binding and no
   `answered`/`noted` is printed to the Conductor with the one command that binds it; the second reply that leaves it
   unbound is held until it is bound. At each wake, `seat_restart.py wake` prints every OPEN and WAITING entry with
   its bound work and that work's state read now from the ledger and the run records, oldest first.
   `rimflow said list --for-him` prints the same in plain words for the user.
5. **Backfill.** Load the entries from the page `design/RimMandrake/rulings_audit_2026-12-14.md` when it has landed
   (another run writes it now): each order it lists as not done, waiting or recorded nowhere becomes an OPEN or
   WAITING entry with its binding.
Tests, each red first, with planted faults: a typed message is on disk before the model's first tool call; a hook
text is not captured; an entry bound to a running unit clears only when the unit's result reads DONE; a wake prints
an entry that the old window never bound; the hook's failure never blocks a turn. Then prove it live in a scratch
session of the project (not the Conductor's window): type a message, see the entry, bind, close, see it clear.
Do not switch the Stop hold of item 4 on in the Conductor's settings until the live proof passes; say in RESULT
whether it is on. Land with `./publish`; then `fresh_reader.py read --fix <sha> <path>...`. RESULT lines.

## The user's decisions of 5:35 PM PST 2026-12-14 (they change items 2 and 3 above)
- A filed ticket never clears an entry, unless he asked for a ticket in that message. Then the entry reads TICKETED
  BY HIS ORDER with the ticket's id and age, and leaves the open list.
- Work that the Conductor does for an entry is a direct line marked mine (`rimflow direct open`), which no pipeline
  lane takes. `said bind` opens that direct line by itself when no item is named. The line is the record: closing
  it takes a sha or one line of what happened, and that text is shown with the cleared entry. No entry clears with
  no written outcome.
- Most of his messages are no commands. `said noted <entry>` and `said answered <entry>` release such an entry in
  one short command, several entries at once (`said noted <e1> <e2> …`), with the Conductor's one-line reason kept.
  A released entry stays readable (`said list --released`), so he can see what was classed as no command.
- Test: a direct line opened by `said bind` is never offered to a pipeline lane (`list_home.py offer` does not list it).
