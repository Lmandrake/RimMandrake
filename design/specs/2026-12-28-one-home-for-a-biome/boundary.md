# BOUNDARY: a biome's truth has one home, and no place takes another place's mark (one_home.py), Design Version 0.1.0

What each biome is, stands on its Truestore page (`design/truestore/biome_<name>.md`) and nowhere else. This code stops
a landing in RimMandrake, and a new builder run in HanSolo, that would give a biome a second home or another biome's mark.

The hole that it closes. The user divided the poisoned places three times (2026-08-22 in the world definition, 2026-09-28
in the sitting on the Wastes, 2026-12-28 on cards), and the first two divisions were lost. Each time the dividing fact
stood on one page, every biome had design pages of its own, and each page was written, asked about and checked alone. So
the Warscar took "nuclear decay" (2026-09-06) and then "radiation that seeps in" (2026-11-10), and the Cauldron took
"heavy metal poisoning" (2026-11-10). No program compared a biome with its neighbours, and no program saw that a
builder's concept rested on a line that the Truestore had changed.

Code: `src/RimMandrake/Utils/one_home.py`. Its data: `design/truestore/one_home.json`.
Tests: `src/RimMandrake/Utils/selftest_one_home.py`.
Runs at `./publish` (`src/RimMandrake/Utils/publish_tree_checks.json`), and in `~/hansolo` in `harness/new_run.sh` (refuses
the run) and `harness/start_run.sh` (writes the findings to the run's inbox).

    python3 src/RimMandrake/Utils/one_home.py check                       the live tree; exit 0 green, 1 red, 2 could not look
    python3 src/RimMandrake/Utils/one_home.py concept <Mod> <folder>      a concept folder against the Truestore; the same exits
    python3 src/RimMandrake/Utils/one_home.py read <Mod> <folder>         records that the concept was read against the page as it is now

## ACCEPTS

- **the-data-file.** `one_home.json` holds `places` (a biome page, its names, the words of its paths), `marks` (what
  belongs to one place, the words that say it, the places that may not claim it, and the Truestore sentence that it rests
  on) and `live_beside` (each design file of a biome that stays outside the Truestore, with the reason).
- **a-sentence-that-names-the-owner-or-denies.** A sentence may use the words of a mark when it names the place that owns
  the mark, or says that the thing is not there. A sentence marked OPEN is a question, not a claim.
- **a-record-of-a-test.** What the tests and the live runs of a mod left under `design/concepts/<Mod>/version/` and
  `look_cells/` (saves, tables, logs) is no design. A `.md` file there is judged like every other page.
- **his-words-are-his.** The files of his words (`WORDS*`, `ANSWERS*`, `*_WORDS*`, `his_words/`) are not judged.

## DOES NOT SURVIVE (not promised)

- **a-false-fact-in-other-words.** The check knows the words of the marks. A false fact that uses none of them passes.
- **a-reading-that-was-not-made.** `read` records that the concept was read. It cannot see whether it was.

## PROMISES (each one is owed a test of the same name)

- **a-design-page-of-a-biome-outside-the-truestore-is-red.** A tracked file under `design/` whose path names a biome is
  red unless `live_beside` holds it with a reason. The finding names the page that is its home.
- **a-record-of-a-test-is-no-design.** The data files that ACCEPTS names are green; a `.md` file beside them is red.
- **a-row-of-a-file-that-is-gone-is-red.** A `live_beside` row that matches no tracked file is red.
- **a-pointer-page-stays-a-pointer.** A file whose reason is `pointer` is red when it holds more than the pointer.
- **a-mark-in-another-place-is-red.** A sentence of a biome page, or of a design file of that biome, that claims a mark
  that the place may not claim is red. The finding gives the sentence, the owner of the mark and the true sentence.
- **the-owner-named-or-a-denial-is-green.** The sentences of ACCEPTS are green.
- **a-mark-whose-truth-changed-is-red.** When the Truestore page no longer holds the sentence that a mark rests on, the
  mark is red, so the data file never outlives the truth.
- **a-biome-page-with-no-place-is-red.** A new `biome_*.md` page is red until `places` names it.
- **a-page-that-cites-a-removed-file-is-red.** A Truestore page whose key names a file of this repo that is not in the
  live tree is red, and the finding gives the `retire` command.
- **a-page-that-cites-a-closed-ticket-is-green.** A close moves the text of a ticket from `infrastructure/state/items/` to
  `infrastructure/state/items/closed/`, and a reopen moves it back. A key that names either place is green while the file
  stands in one of them. Red on the base: the close of `RAKATAN_ARCHOTECH_MACHINES_1` made this check red on main (2026-12-28).
- **a-concept-is-judged-like-a-page.** `concept` reads every top-level `.md` of the folder for marks.
- **a-concept-not-read-against-the-page-is-red.** A concept of a biome with no reading record, or whose Truestore page
  has gained, lost or changed a statement that is not PROPOSED since the reading, is red. The finding lists the statements.
- **read-records-only-a-clean-concept.** `read` writes `TRUESTORE_READ.json` and refuses while a mark is red.
- **a-mod-with-no-biome-page-is-green.** `concept` on a mod whose subject is no biome has nothing to compare and says so.
- **could-not-look-is-never-green.** A missing data file, page or folder is exit 2 with its cause.
