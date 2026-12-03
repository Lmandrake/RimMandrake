# BOUNDARY: designer_stage.py lists his old BARE rulings on a mod's subject in the Designer's packet, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/designer_stage.py`, the functions `census_rows`, `census_readers`, `ruling_matches` and
`old_rulings_section`, and the one line of `packet` that adds the section. **This page covers only that feed.** Data:
`design/specs/2026-11-30-old-rulings-census/rulings.csv` (the census of his older rulings) and `readers.json` beside it
(each mod's subject, as terms). Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_designer_old_rulings.py`. Item:
`RIMMANDRAKE_FEED_DESIGNER_BARE_OLD_RULINGS_OF_ITS_SUBJECT`. Rule: `design/RimMandrake/standing_rulings.md` §Old work is
filtered before any process takes it.

Offline simulation: no. The feed is a pure read of two committed files and the concept's `record.json` and `tree.json`;
the selftest runs the real code on planted files and on the real census.

## ACCEPTS (the only inputs the feed is built for)

- **census-columns.** `rulings.csv` has the columns `file`, `line`, `date`, `words`, `subject`, `amends`, `status` and
  `note`. A row with `status` BARE is a ruling that no current doc carries.
- **readers-object.** `readers.json` is one JSON object. A key is a concept folder name (or a name that the concept's
  `stage.json` gives as `mod`, after its last `/`, or as an alias), and its value is `{"terms": [<word>, ...]}`. A key
  that starts with `_` is a comment.
- **citation-form.** A Designer cites a ruling as `<file>:<line>`, exactly as the section prints it, in `record.json`
  or `tree.json` (a decision's source, a leaf's source, or `old_rulings_reviewed`).

## DOES NOT SURVIVE (not handled)

- **a-term-too-wide-or-narrow.** The terms are a judgement. A wide term lists rows that are not the mod's subject (the
  Designer marks each `not_this_mod`). A missing term hides a row from that mod's packet. `readers.json` is the one
  place to correct it.
- **a-moved-source-line.** When a source file changes after the census, the section still prints the census line.
  The Designer then finds the ruling near that line, and cites the census line.
- **no-gate.** The lock does not refuse on an uncited ruling. The section is an input and a count, not a gate.

## PROMISES (each one is owed a test of the same name)

- **first-readers-listed.** The real packet of FlowWorks lists the Twilight river ruling
  (`the_twilight_deep_river_pass_2026-09-27.md:391`) and R26 ash-churn (`_freeze_rulings_2026-09-07.md:547`) in his
  words; Pyrelands lists R7 (`:177`) and R5 (`:126`); Ignition lists R12 (`:267`) and R13 (`:296`). These are the rows of
  the census page's table "Bare rulings to read first".
- **only-bare-rows.** A CARRIED, SLEEPS or REPLACED row is never listed.
- **whole-word-terms.** A term matches a whole word, or the word plus s, es, ed or ing, in the row's words, amends,
  note or source file name, never inside another word ("tar" does not match "Star Wars").
- **names-fallback.** A mod with no `readers.json` entry is matched by its names longer than four letters, and the
  section says that `readers.json` has no entry for it.
- **cited-rows-counted-not-listed.** A row cited as `<file>:<line>` in `record.json` or `tree.json` is counted ("N of
  M") and not printed in full; every uncited row is printed in full. A citation of line 10 does not cite line 100.
- **unreadable-is-unmeasured.** An absent or unreadable `rulings.csv`, a csv without a needed column, or an absent or
  unparseable `readers.json` prints UNMEASURED with its cause, never "none".
- **no-match-is-none.** A readable census with no BARE row on the subject prints "none" with the terms it looked for.
- **packet-carries-section.** `packet` carries the section at every stage, with the instruction: give each ruling a
  home, or say why it no longer holds (`old_rulings_reviewed`).
- **real-readers-are-wellformed.** Each entry of the real `readers.json` names an existing concept folder and a
  non-empty list of terms, and each term matches at least one row of the real census.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
