# Hunt for lore contradictions among the owner's older rulings

Item: `RIMMANDRAKE_HUNT_OLD_RULING_CONTRADICTIONS_IN_CODEX_FOR_HIS_CARD`. The owner's words, 2026-12-01: "Question
card me on all outstanding lore contradictions in the Older Owner Rulings. We want to clear these up. Then resolve
them using CODEX please."

This hunt is a reading only. It changes no design text and no ruling. Its result is what the Conductor puts to
the owner on question cards (item `RIMMANDRAKE_CARD_HIM_ON_EACH_OLD_RULING_CONTRADICTION_THEN_CODEX`). A later Codex
ticket writes his answers into the texts of today.

## Input

- The census: `design/specs/2026-11-30-old-rulings-census/rulings.csv` (521 rows) and its `one_page.md`. A census
  line is the line of `rulings.csv` (header = line 1). A census row whose note starts `Source <rev>. ` is read at that
  git revision.
- The texts of today:
  - `design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md` (the world definition);
  - `infrastructure/state/canon.yml`;
  - `design/RimMandrake/biome_rulings.md`;
  - `GUIDING_PRINCIPLES.md`;
  - `design/Jawa/reconciled_lore/*.md`;
  - `design/concepts/<Mod>/design.md`.
- Subjects: every census subject but process.

## What counts as a contradiction

A contradiction is a place where the owner's rulings about the world disagree, and no later word of his settles it.
There are three kinds:

- **a**: two census rulings say opposite things, and neither row is REPLACED by the other.
- **b**: a CARRIED, BARE or SLEEPS ruling that a text of today contradicts.
- **c**: a text of today that still states a REPLACED ruling as binding.

These are not contradictions:

- a ruling that adds detail to another ruling;
- two rulings about different places, times or scales;
- a later ruling that names the earlier one and replaces it, where every text of today follows the later ruling;
- a design proposal, unless the owner ruled on it.

A doubt is one line on the page, not a row.

Do not judge whether a ruling is good. Faction rulings are in scope as a reading. Start no faction work.

## Known case (the result must hold it)

World definition §4 item 6, RIVERS DO NOT CONNECT THE BASINS (his words of 2026-08-19), against freeze ruling R2 of
2026-09-07 (rivers end where they end; the Miasma's rivers reach the Grey Sea stands as written) and against
§4 item 2 (the five Scald rivers flow out of the Scald). Kind c: the census has the 2026-08-19 words as REPLACED by R2,
and the world definition still states them as binding.

## Method

1. Codex hunts, one subject at a time, by his order (`src/RimMandrake/Utils/gpt_consult.py`, which reads the repo).
   Each hunt compares each census row of its subject with the other rows of that subject, and with the texts of
   today. Each hunt returns candidate rows in the CSV form below.
2. The worker (Opus) reads each candidate against the files. The worker keeps a candidate that is a real
   contradiction of a kind above, and removes a candidate that is not one. Every quote is checked by
   `contradictions_accept.py`.
3. The level that is enough: each of the 521 rows is compared once with the rows of its subject and with the texts of
   today. Stop there.

## Output

`contradictions.csv`, one row for each contradiction. Columns:

| column | meaning |
|---|---|
| `id` | a short id, for example `W1` |
| `kind` | `a`, `b` or `c` |
| `subject` | the census subject |
| `rank` | 1 = most important for the game; each rank once |
| `question` | the question to the owner, in plain words |
| `<s>_file`, `<s>_rev`, `<s>_line` | where side `<s>` (a, b, optional c) is: the file, a git revision if not the working tree, the line |
| `<s>_date` | the date of the words, `YYYY-MM-DD`, or `undated` |
| `<s>_words` | the words at that file and line, word for word (his words for a ruling) |
| `<s>_census` | the census line of the side, or blank for a text of today that is not a census row |
| `later` | the side that is his later word, or `none` |
| `if_<s>_wins` | what is true of the world if this side wins, in one plain sentence |
| `change_if_<s>` | the texts of today that change if this side wins |
| `recommend` | the side that the hunt recommends |
| `why` | one line of why |

`one_page.md`: the count by kind and by subject; each contradiction as one question in plain words with its answers,
for a reader who has not read the files, most important for the game first; then what could not be read, and why.

`contradictions_accept.py` checks both files. `--selfcheck` shows that the check catches a quote that is not at its
file and line, a row with one side only, and the known case missing.
