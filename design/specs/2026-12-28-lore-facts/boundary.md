# BOUNDARY: the facts of the Truestore are records, and its pages are printed from them, Design Version 0.1.0

A fact of the game's world is one record, in one place. A page of the Truestore is what a program prints from the records. The
command that writes a fact first shows the facts that stand near it, so that a new word replaces the old one and does not stand
beside it. Line `RIMMANDRAKE_BUILD_THE_LORE_DATABASE_ONE_COMMAND_THAT_FINDS`.

Why: his words of 2026-12-28, 3:09 PM: "it seems more like we need a database that is kept true instead so we can stop doing big
searches."

Code: `src/RimMandrake/Utils/lore_facts.py` (all of it); `truestore_page.py` `_hand_edit`, `retire`; `lore_index.py` `fact_rows`.
Tests: `src/RimMandrake/Utils/selftest_lore_facts.py`. The search is on `design/specs/2026-12-28-lore-database/boundary.md`.

    ./lore fact add <page.md> --under "<heading>" "<statement>" --his <id> | --from <path>:<line>[-<line>]
    ./lore fact replace <page.md>:<line> | <id> "<new statement>" --his <id> | --from <path>:<line>
    ./lore fact drop <page.md>:<line> | <id> --why "<why>"
    ... --asked "<q1>" --asked "<q2>" --asked "<q3>"     with add or replace, for a fact that says OPEN
    ./lore fact also <page.md> --under "<heading>" <page.md>:<line> | <id>     print that fact on this page too
    ./lore fact tie <page.md>:<line> <page.md>:<line>...      these pages tell one fact from now on
    ... --here-only                    with replace or drop: this page alone
    ./lore fact adopt <page.md>        take a page that was edited by hand into the records
    ./lore fact show <page.md>:<line> | <id>
    ./lore fact check [<page.md>...]

## Where things stand

- `design/truestore/facts/<page>.jsonl`: one row for each line of the page, in its order. A fact holds `id`, `says` (with its
  pointers `[KEY:line]`), `about` (names of `names/names.jsonl`), `mark`, `date`, `his` (the ids of his words that it rests on),
  and `replaces` (each older text, and the day until which it stood). `"as": "plain"`: a table row or a sentence of prose. The
  other rows are the headings, the empty lines, a table's head and the keys of the sources. git joins two edits line by line.
- `design/truestore/facts/tied.json`: the facts that stand on more than one page, each as the list of its ids. Each page prints the
  fact with its own keys, because a job gets only the pages of its subject.
- `design/truestore/facts/dropped.jsonl`: each fact that was taken out, with the reason.
- `design/truestore/<page>.md` and `<page>.lock.json`: printed and pinned from the records by the same command.

## ACCEPTS

- **a-statement-of-one-line.** Each fact is one line of the page.
- **a-page-that-was-edited-by-hand.** `adopt` takes it in through the same gate as a new fact.

## DOES NOT SURVIVE (not promised)

- **a-judgement.** The command shows the near facts. The writer decides which of them says the same or the opposite.
- **a-fact-that-says-the-same-in-other-words.** It is shown, and not refused; only the same words are refused.

## PROMISES (each one is owed a test of the same name)

- **a-page-is-the-print-of-its-records.** Byte for byte, with one record for each statement and each table row.
- **a-hand-edit-is-red-until-it-is-taken-in.** The check, the daily check and the pin name the line and the command `adopt`. The
  record of a reworded fact keeps its id.
- **a-new-fact-is-shown-its-neighbours-first.** The first run prints the near facts of every page, by meaning and by word, and
  writes nothing. The second run needs the word that the first gave, which changes with the facts that it showed. Without the
  models it says that it compared words only.
- **a-second-copy-is-refused.** The same fact in the same words, on any page. Another number is another fact, and "here" on another
  page is another place.
- **a-new-ruling-replaces-the-old-record.** The page says the new one alone. The record holds the old text, and `./lore` knows that
  only as OLD. A dropped fact is kept with its reason.
- **one-fact-on-two-pages-changes-on-both.** A new ruling, a hand edit that is taken in, and a drop reach every page that tells the
  fact, with its sources; when one page cannot be written, none changes. `--here-only` leaves the others and cuts the tie. `./lore`
  prints such a fact once.
- **a-name-follows-the-fact-that-it-rests-on.** When a fact is reworded, each row of `names/names.jsonl` that rested on its old words
  rests on the new ones, and the command prints what the row says of the thing, for the writer to read.
- **a-fact-with-no-source-is-refused.** `--his` takes an id that stands in his words; `--from` takes a file and a line.
- **an-open-fact-keeps-its-questions.** A fact that says OPEN needs three questions (`--asked`, or `./lore asked`); a rewording keeps
  them.
- **a-write-that-fails-changes-nothing.** Page, lock and records stand as they were.
- **the-records-of-this-repo-print-its-pages.** Read at each landing that touches the pages.

## LIMITS

- `NEAR` 8 near facts are shown for each statement, from `LIKE` 0.75 likeness (without their headings) or 0.6 of the words in common: of
  the 4.8 million pairs of facts on 2026-12-28, 1,733 stand that near. The danger is a list so long that nobody reads it.

## MEASURED

On 2026-12-28 the 45 pages became 3,109 records in 7 s, each page printed again byte for byte. Of the pairs of facts, 22 hold the same
words; most are one rule told on each page that needs it. GPT read the 377 pairs of 0.80 and more: 4 said the opposite and were mended,
and 43 were tied after a second, stricter reading. The pairs under 0.80 were not read.
