# BOUNDARY: his own words stand in the Truestore, whole (truestore_words.py), Design Version 0.1.0

A Truestore page (`design/truestore/<subject>.md`) says what is true in our words. Beside each page stands one file of the
user's own words on that subject, `design/truestore/his_words/<subject>.md`: each message and each card answer whole, with
its date and the question that it answers, the newest first. This code keeps those files, gives them to the workers, and
tells each new sentence of his that has no place there yet.

Code: `src/RimMandrake/Utils/truestore_words.py`; the calls in `src/RimMandrake/Utils/truestore.py` (`brief_text`, `daily`).
Tests: `src/RimMandrake/Utils/selftest_truestore_words.py`.

    python3 src/RimMandrake/Utils/truestore_words.py owed                 his words that have no place yet (exit 1 when any)
    python3 src/RimMandrake/Utils/truestore_words.py place <id> --subject <subject>... --about "<what it is about>" [--replaces <id>]...
    python3 src/RimMandrake/Utils/truestore_words.py not-game <id>... --why "<what they are about>"
    python3 src/RimMandrake/Utils/truestore_words.py replaced <old id> --by <new id> [--part "<what of it>"]
    python3 src/RimMandrake/Utils/truestore_words.py check                the kept words against their sources (exit 1 when red)
    python3 src/RimMandrake/Utils/truestore_words.py render               write the files of the subjects from the store
    python3 src/RimMandrake/Utils/truestore_words.py count                how many are placed, not about the game, owed

## ACCEPTS

- **the-store.** `design/truestore/his_words/words.jsonl` holds one row for each placed message or answer. Its field `words`
  is his text, letter for letter. `not_game.jsonl` holds the ids of the messages that are not about the game, with no
  text. Every `<subject>.md` in that folder is written from the store and never by hand.
- **a-subject.** The name of a Truestore page without `.md`, or a row of `words_only` in
  `src/RimMandrake/Utils/truestore_subjects.json` (a subject that has words of his and no page of facts).
- **where-new-words-come-from.** His typed messages: `infrastructure/state/said/said.jsonl` (the hook of the Conductor window
  writes it). His card answers: the card store of this machine (`src/RimMandrake/rimflow/card_capture.py`). His words that
  another door recorded: the `ownerSaid` and `byCard` fields of the ledger since 2026-12-27 05:00 UTC, when neither of the
  first two holds them.
- **before-that-moment.** The words from 2026-08-10 to 2026-12-26 were brought in once, by runs that read each message.

## DOES NOT SURVIVE (not promised)

- **a-window-with-no-hook.** A message typed in a window that is not the Conductor's reaches the ledger or nothing.
- **a-wrong-subject.** A worker that places a message under the wrong subject is not found out by the program.
- **a-picture.** The words hold `[Image #1]`; the picture is not kept.

## PROMISES (each one is owed a test of the same name)

- **a-job-gets-his-words-with-the-facts.** The brief of a job names the file of his words right after the pages of its
  subject. A subject with words and no page gives its file alone. A subject with no words gives no line.
- **his-words-are-kept-letter-for-letter.** `check` is red when a placed text differs from the said store or the card store
  by one letter, and when a passage that a file shows is not a piece of the whole text. Beside a card answer stand the
  question and the options; an answer that speaks of the options by number shows what each option said.
- **a-message-with-no-place-is-told.** A new typed message, and each new answer on a card, is owed until a worker places it
  or says that it is not about the game. `owed` ends with 1 and prints it whole; the daily check writes one Conductor log
  line that names each one, each day, until none is owed.
- **words-that-only-the-ledger-holds-are-told.** A ledger event that carries his words is owed when no typed message and no
  card answer holds them. A ledger event that repeats one of them is not owed.
- **the-program-never-places-by-itself.** `owed` prints the subjects that the words name as "perhaps", and the store stays
  as it was. A text that a program wrote into his window (a message of another session, a command) is not his and is left out.
- **the-daily-check-opens-one-line-of-work.** When words are owed and no such line is open, the daily check opens one direct
  line for one worker. When one is open, it opens none. When the line cannot be opened, the log line says so.
- **an-older-word-stays-and-names-what-replaced-it.** A replaced answer stays whole in its file, after the newer one, with
  the date and the name of the answer that replaced it.
- **a-source-that-cannot-be-read-is-never-green.** When the said store, the card store or the ledger cannot be read, `owed`
  and the daily check say "could not look" and end with 2.
- **the-files-say-what-the-store-says.** `check` is red when a file of a subject differs from what the store gives.
- **a-long-file-starts-with-its-list.** A file with 25 texts or more begins with one line for each text: the line where it
  begins, its date and what it is about, and a mark when it is replaced. The brief tells the worker to read the list whole
  and then the texts that concern its job. A shorter file has no list.
- **the-kept-words-are-whole-today.** The store of this repo passes `check` for its own form: each subject exists, each id
  stands once, each passage is a piece of its text, each file is the one that the store gives.
