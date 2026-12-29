# BOUNDARY: the lore database (`./lore`), Design Version 0.1.0

One command answers a question about the world of the game: what is true now, the user's own words, the other names of the
thing, what is only proposed or open, and how much old text there is. Line
`RIMMANDRAKE_BUILD_THE_LORE_DATABASE_ONE_COMMAND_THAT_FINDS`.

Why: on 2026-12-28 a run asked who detonated the Anvil. It searched the text of every past version in git for 40 minutes and
found nothing. The answer stood in the Truestore under the name of the Kiln. A search by word cannot find a thing under
another name.

Code: `src/RimMandrake/Utils/lore.py` (the command and what it prints), `src/RimMandrake/Utils/lore_index.py` (the sources, and the SQLite
file that is made from them), `src/RimMandrake/Utils/lore_find.py` (the three searches and their join),
`src/RimMandrake/Utils/lore_meaning.py` (the two small models and the machine's own Python for them),
`src/RimMandrake/Utils/lore_asked.py` (the questions behind an OPEN line, and the guard of git history),
`src/RimMandrake/Utils/lore_take.py` (the names on the planet and in the game), `src/RimMandrake/Utils/lore_score.py` (the test questions).
`lore` at the root of this repo and of `~/hansolo` starts it. Tests: `src/RimMandrake/Utils/selftest_lore.py`.

    ./lore who blew up the big Hutt town     the answer, with the source of each line
    ./lore --old <question>                  the old text too: design pages that were deleted
    ./lore --more | --json <question>        more lines; the same as data
    ./lore refresh [--full]                  read the changed sources now (a landing and a question start it by themselves)
    ./lore setup                             the models and the Python of this machine
    ./lore asked <page>:<line> "q" "q" "q"   ask three questions for a line marked OPEN, and record that they were asked
    ./lore score [mine|fresh]        the test questions: plain word search beside this search
    ./lore take world <folder> | take game   the names on the planet, and our things in the game, into git
    ./lore status                            what the file holds, from which commit, and what could not be read

## Where things stand

- What is true: the records of the facts, `design/truestore/facts/` (`design/specs/2026-12-28-lore-facts/boundary.md`).
- The truth is written in git, and nowhere else. The SQLite file is made from git by a program, one for each machine, at
  `~/rm/lore/lore.<form>.sqlite` (`RM_LORE_HOME`); nobody edits it.
- `design/truestore/names/names.jsonl`: one row for each named thing: its kind, its names, how a person may ask for it, what it
  is, its links, and the exact words that each rests on. Written by agents, checked by `./lore refresh`.
- `design/truestore/names/planet.jsonl`, `game.jsonl`: written by `./lore take`, never by hand.
- `design/truestore/names/asked.jsonl`: the questions behind each OPEN line. `questions.jsonl`: the kept test questions.
  A question's `requires` groups each name alternative sources for one required answer part; a source can also require its
  printed category with `part`.
- `src/RimMandrake/Utils/lore_sources.json`: which folders are read as design pages, and which are not lore.

## ACCEPTS

- **a-clone-of-this-repo.** The sources are read at `origin/main` as this clone last fetched it, and `~/hansolo` at its
  `origin/main` (`HANSOLO_HOME`). A file that is not landed is not read.
- **a-question-or-a-name-in-english.**

## DOES NOT SURVIVE (not promised)

- **a-judgement.** The command finds lines. It does not reason, and it does not say that a line answers the question. FOUND
  means that a line close to the question stands in the lore; the reader reads it.
- **an-engineering-page.** The folders under `not_lore` in `lore_sources.json` (specs of tools, test walks, audits) are not read.
- **a-machine-with-no-network-at-its-first-use.** The models come from the network once. Until then the search by meaning says
  that it could not look, and the words and the names still answer.

## PROMISES (each one is owed a test of the same name)

- **another-name-finds-the-line.** A question that uses none of the page's own words for the thing finds the line through the
  names table or by meaning. A matched alias is also searched as the formal name and as a shorter name attested in its
  cited facts, so a ruling written under an everyday name is found too. One common noun alone does not name a thing;
  two different attested aliases of that same thing together can identify it.
- **a-newer-ruling-stands-before-an-older-one.** Words of his that were replaced say so and name what replaced them, and they stand
  after those that hold.
- **three-answers-are-kept-apart.** The first line says FOUND, NOTHING THAT SURELY ANSWERS IT, AFTER A FULL LOOK (the nearest
  lines still follow), or COULD NOT LOOK with the cause. When one of the three searches could not look, the answer never says "after a full look". Exit 0, 1 and 2.
- **each-line-names-its-source.** File and line, or the id and date of his words.
- **a-compound-question-keeps-its-nearest-evidence.** A question asking several things prints all its retrieved candidates,
  with their page and section titles, so one strongly matching part does not hide the others. `--more` also removes the
  display score cutoff and prints the complete retrieved texts. The search candidate budgets still bound the work.
- **each-clause-can-retrieve-a-distant-fact.** Coordinated clauses are also searched separately with explicitly named topics
  as context. Each clause keeps its usual candidate allowance per part, so a strong first topic cannot crowd out the other answer.
- **nearest-facts-keep-their-local-context.** The nearest six ruled and six unresolved facts each lend one adjoining fact
  on either side in the same page section. This recovers context lost by atomising a page; every neighbour keeps its own authority mark.
- **old-text-is-only-a-count.** Deleted design text never stands among the answers; `--old` prints it, marked OLD.
- **a-proposal-is-never-under-what-is-true.** PROPOSED and OPEN lines, and design pages, stand in their own part.
  Each printed answer also explains RULED, DELEGATED, PROPOSED and OPEN, with the reading rules as its source.
- **unresolved-cases-are-searched-as-open.** `OPEN_CONFLICTS.md` is searched even though it is not a pinned facts page.
  Every competing quotation and interim pick from that register stands under OPEN, never under what is ruled.
- **score-does-not-credit-only-half-an-answer.** A kept question can require every answer part, including its authority
  category. An owner's message id earns credit only for a retrieved piece containing the specified answer words.
- **a-named-topic-brings-its-open-cases.** When a question explicitly asks what is OPEN or unresolved about a named topic,
  its canonical pages' OPEN facts are included even when a global word or meaning ranking would leave them out.
- **only-the-changed-parts-are-read-again.** A refresh after a landing reads the files whose content changed and embeds the
  texts that are new, on 2 threads at the lowest priority. A refresh with no change writes nothing. Only the first build of a
  machine is a big batch; it goes to the graphics card when that has room.
- **a-question-never-waits-for-a-refresh.** A question is answered while a refresh writes the file. When a landing moved origin/main, the answer comes from the file as it is, says from
  which commit, and starts the refresh beside it. `--fresh` waits.
- **a-landing-starts-the-refresh.** `./publish` starts it after a landing and does not wait. A clone that lies behind the file starts nothing.
- **another-repo-never-makes-the-file.** The file notes the origin of the repo that it was made from, and a clone of another repo, as a
  test makes one, never writes it. A clone that does not hold the commit of the file never writes it either, not by a full reading.
  (On 2026-12-28 at 4:18 PM such a repo emptied it for eight minutes, and at 4:45 PM one with the name of the real repo did.)
- **a-new-form-makes-a-new-file.** When the reader changes, the lore goes to a new file and the vectors go along, so an old clone and a
  new one never undo each other. A file of an older form that nobody wrote for a week is deleted.
- **a-thing-on-a-replaced-line-brings-the-new-line-only.** The text that a fact replaced stands at the same line, marked OLD.
- **a-question-reads-one-state-of-the-file.** A refresh that ends meanwhile changes nothing under it.
- **a-long-first-embedding-keeps-its-work.** On a machine with no graphics card each batch of a long embedding is stored, so a restart
  goes on from there. The few texts of a landing go in with their rows, or not at all.
- **one-fact-on-two-pages-is-printed-once.** (The tie is on the page of the facts.)
- **a-clone-with-no-origin-main-could-not-look.** The file is never made from a commit that did not land.
- **a-brief-names-the-command.** The Truestore section of a brief sends the run to `./lore` for every other question of the world.
- **a-broken-refresh-leaves-the-old-file.** A refresh that fails changes nothing, and the next answer says the cause.
- **a-names-row-that-rests-on-nothing-is-told.** A row whose words no longer stand in their source is named by `./lore status`, and its links are
  not printed.
- **an-open-line-needs-its-questions.** `truestore_page.py` holds a line marked OPEN red until three questions with different
  words were asked for it with `./lore asked`, and gives that command.
- **a-search-through-git-history-is-sent-to-lore.** `git log -S` or `-G` over a folder or the whole of these two repos is refused,
  and the refusal names `./lore`. The same search over named code (`src/`, a `.py` file) goes through: `./lore` holds no code.

## LIMITS

- `REFRESH_S` 3600: ends a refresh that hangs, which would hold the lock for good; the longest full build is on this page under
  MEASURED.

## MEASURED

On Archmagi, 2026-12-28, with `./lore score` (a right line is printed; the questions were written before the search was tuned,
and the 30 of `fresh` were scored once, after the tuning on `mine`):

| kind of question | of | grep | plain word search | `./lore` |
|---|---|---|---|---|
| the thing under another name | 20 | 1 | 8 | 16 |
| plain | 20 | 15 | 20 | 20 |
| a newer ruling over an older one | 10 | 6 | 9 | 9 |
| nobody has said | 10 | 9 | 1 | 8 |
| all | 60 | 31 | 38 | 53 |
| of these the 30 `fresh` | 30 | 13 | 20 | 25 |

Scored again at 5:32 PM of the same day, after the pages had changed: 53 of 60, grep 29, plain word search 38. Two questions got a
new right answer first, because his words and a tie had moved it.

"grep" is the set of lines that hold every word of the question. It passes "nobody has said" because it finds nothing for most
questions.

- One question as a whole command: 1.5 to 1.6 s at 5:32 PM; before that 2.0 to 2.8 s warm and 2.8 s cold, with 11 to 17 other processes at work on the machine; most
  of it is the pair model on 3 threads. The search inside one process: 1.1 s in the middle, 2.6 s at most.
- The first full build: 23 s for the words of all sources, then about 60 s for 51,350 texts on the graphics card. A refresh
  after 26 changed sources and 7,030 new texts: 7 s.
- The level of FOUND (`CLOSE`, 5.0): on `mine`, each plain question scored 6.4 or more and each "nobody has said" 4.5 or less.
  Questions with another name for the thing score from -5 to 13, so NOTHING THAT SURELY ANSWERS still prints the nearest lines.


### Adversarial quiz, 2026-12-28

Codex led three fresh source-only question sets, each with 132 Gemini questions and 24 from a separate Codex run, covering all
48 Truestore pages. Separate Gemini workers read only the questions and printed lore, then comparators checked their answers
against gold. Primary-source verification excluded faulty gold; the raw records remain unchanged.

| round | RIGHT | WRONG | MISSED | COULD NOT LOOK | valid questions | faulty gold excluded |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 58 | 2 | 91 | 0 | 151 | 5 |
| 2 | 146 | 0 | 6 | 0 | 152 | 4 |
| 3 | 151 | 0 | 2 | 0 | 153 | 3 |

Round 3 meets the requested stopping rule: at least 150 valid fresh questions, zero WRONG, and 98.7% RIGHT. Round 1 used longer
compound questions; the later sets used more focused questions and cross-page comparisons, so the samples are not matched.
The last full seen source-hit check was 70/75 (55/60 original, 15/15 added regressions), separate from the blind fresh score.
The fresh-round median search took 13.3 s and printed about 110,000 characters: broader compound evidence has a substantial cost.
The 38 lore tests, facts tests and page checks passed.

The round-3 index snapshot was `42ee1da39ab7591701227c741fccb74853e7183a`; retrieval code remained unchanged during the round.
Later data corrections concerned excluded puffer-food and trophy-timestamp gold answers, plus the seen pantry disambiguation, not the remaining
fresh answer facts. Raw questions, numbered source snapshots, blind packets, printed answers, source checks, overrides, the
report, unresolved cases and every publication SHA are retained at
`/mnt/d/ClaudeWork/rimmandrake/scratch/codex_jobs/lore-quiz-20261228/` (`REPORT.md`, `FOR_HIM.md`, `progress.md`, and manifests).
