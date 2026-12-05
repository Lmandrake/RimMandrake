# The record of a direct commit, and the count of direct work

The owner's principle of 2026-12-05: known work is done directly; the pipeline is for what must be found out
(`CLAUDE.md` §Known work is done directly). The commit is the record of a direct job; this tool prints what the commit
still owes and never refuses it. His card of the same afternoon, "Known now, rest measured": the count below is what
the Conductor and the owner read after 14 days. The line itself is on the [direct line](../2026-12-05-direct-line/boundary.md)
page.

Code: `src/RimMandrake/rimflow/direct_record.py`, and `direct_after` in `src/RimMandrake/Utils/publish.py`.
Tests: `src/RimMandrake/rimflow/selftest_direct_record.py`.

    python3 src/RimMandrake/rimflow/direct_record.py check <sha>... [--root DIR]
    python3 src/RimMandrake/rimflow/direct_record.py count [--days 14 | --since YYYY-MM-DD] [--until YYYY-MM-DD]

`check` prints four parts, `changed`, `tickets`, `mods` and `pipeline`, each OWED, NOTHING OWED or COULD NOT LOOK. Exit
0 nothing owed, 1 something owed, 2 a part could not be looked at.

## PROMISES

- **short-shas-commas-head-and-ranges-are-read.** A full or short sha, HEAD, a ref and a range `a..b` are read; commas
  and spaces between them are separators. That is the one repair it makes.
- **a-word-that-is-not-a-commit-is-printed-and-the-rest-are-checked.** A word that is not a commit is printed as COULD
  NOT LOOK and the other commits are still checked (exit 2). No commit at all is COULD NOT LOOK, exit 2.
- **a-doc-change-owes-nothing-and-exits-0.** A change to text only prints NOTHING OWED in all four parts and exits 0.
- **an-open-ticket-naming-a-changed-file-is-owed.** An open ticket whose title, notes or `items/<ID>.md` names a
  changed path is OWED (exit 1). A terminal ticket, or one that names a longer path, is not named.
- **a-shared-bare-name-does-not-match.** A bare file name that many folders share (`model.py`) matches no ticket; a
  ticket that names the folder and the file does.
- **a-built-file-does-not-match-alone.** A ticket that names only the built file (the DLL) of a changed source is not
  named; the ticket that names the source is.
- **unreadable-prose-or-ledger-is-could-not-look.** A ticket page that cannot be read, or a torn ledger shard, makes the
  tickets part COULD NOT LOOK (exit 2), with the name and the reason; never NOTHING OWED.
- **a-fix-on-a-passed-version-owes-its-patch-version.** A fix in a mod on a passed version owes its patch version until
  `version/VERSION.json` changes (CLAUDE.md: "A fix on a passed version is a patch version of that mod."). A version
  that has not passed, a changed `VERSION.json`, or a change to no shipping file owes no patch.
- **a-locked-version-owes-no-patch-and-shows-its-rows.** A locked version owes no patch version and prints its locked
  bars' test rows; a red row is OWED.
- **unreadable-rows-or-rerun-are-could-not-look.** Bar rows that cannot be read, or a rerun relation that cannot be
  read, make the mods part COULD NOT LOOK.
- **pipeline-code-names-its-page-or-no-page.** A changed code file outside a mod prints the boundary pages that name it
  in their `Code:` sentence, or NO PAGE (OWED), with the `code_review_status.py check` command.
- **a-code-change-owes-its-fresh-read.** A code change prints the one `fresh_reader.py read --fix <sha> <path>...` that
  it owes (the card "Code yes, the rest no"; `direct_line.read_owed`). When the read state cannot be looked up, the
  pipeline part is COULD NOT LOOK.
- **landed-direct-takes-only-trailer-commits.** Of a landing's commits, only those with a `Direct:` trailer are direct
  commits, oldest first.
- **publish-prints-the-direct-record-and-never-fails.** `./publish` prints the direct record of the direct commits that
  it landed, after the wording note; a landing with no direct commit prints nothing; a record that could not be made
  prints DIRECT RECORD: COULD NOT LOOK, and the landing stands.
- **a-path-maps-to-its-mod-or-pipeline-component.** Each changed path counts under its mod, or under its pipeline
  component.
- **count-takes-trailer-commits-and-closed-direct-lines-once-each.** `count` takes each commit with a `Direct:` trailer
  and each closed sha of a done direct line once, per mod and per component, each with what it says the pipeline did
  not find. A ticket's close is not a direct commit. A range with no direct commit counts 0. A closed sha that is gone
  is COULD NOT LOOK.
- **the-table-reads-closed-workshop-tickets-in-the-window.** The table reads the Workshop tickets closed in the window
  and the direct lines apart. A ticket whose prose cannot be read is named as not placed, and the table exits 2. A mod's
  ticket is counted as left out.
- **the-table-counts-events-runs-and-restarts-by-cause.** For each ticket: ledger events, runs, and the runs that ended
  with a new run on the same item, by cause. A mod's ticket is not in the Workshop table.
- **the-restart-causes-are-read-from-the-record.** The cause of a restart is read from the ending run's record
  (`restart_cause`).
- **unreadable-run-records-are-could-not-look.** Run records that cannot be read print COULD NOT LOOK and `?`, never 0.
- **the-count-subcommand-is-wired.** `count` is a subcommand of the tool and prints the table.
