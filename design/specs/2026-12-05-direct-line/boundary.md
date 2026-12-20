# The direct line in the ledger

The owner's principle of 2026-12-05: known work is done directly; the pipeline is for what must be found out
(`CLAUDE.md` §Known work is done directly). His addition at 1:45 PM: the Workshop list is the record of what is owed,
"Ceremony-free closure of items ... NO constant ticket updating, kill agent, new agent nonsense!!!". His three card
answers of the same afternoon are in `design/RimMandrake/standing_rulings.md` §Card answers, owner, 2026-12-05.

Code: `src/RimMandrake/rimflow/direct_line.py`, the `direct` command of `src/RimMandrake/rimflow/cli.py`, and the fold of
a direct line in `src/RimMandrake/rimflow/model.py` (`DIRECT_KIND`, `_fold_direct_note`).
Tests: `src/RimMandrake/rimflow/selftest_direct_line.py`. The launch of a direct line has its own page,
[direct launch](../2026-12-05-direct-launch/boundary.md); its count, [direct record](../2026-12-05-direct-record/boundary.md).

A direct line is a plain ledger item of kind `direct`. It holds no state outside the ledger. `rimflow direct open
[mine|open] "<job>"` opens it in one line; `rimflow direct close <id> <sha|evidence>` closes it in one line.

## PROMISES

- **the-fold-carries-the-mark.** The ledger fold gives each direct line its mark, `mine`, `open` or `taken`, from the
  filing and from the later mark notes, in ledger order.
- **the-fold-carries-the-window-claim.** A line opened by the Conductor's window is folded as that window's, so no
  dispatcher reads it as free work.
- **each-line-carries-mine-or-open.** Every line is `mine` or `open` (card "I mark each line"); `mine` is the default.
  `rimflow direct mark <id> mine|open` changes it; it writes one note that starts `DIRECT LINE:`, and such a note on any
  item marks it the same way. One run's start of an `open` line makes it `taken`, once; a second run's claim does not
  take it over. The Conductor's own claim of an `open` line holds it as his.
- **filer-owns-reads-the-mark-and-the-window-claim.** The owner test of the lane reads the mark and the window claim: a
  `mine` line and a window's line are never the lane's.
- **the-maturation-tick-starts-nothing-on-a-direct-line.** The Maturation Pipeline's tick starts no run on a direct line.
- **a-direct-line-joins-no-bundle.** No Work Bundle takes a direct line into its batch.
- **the-cli-opens-and-closes-a-direct-line-in-one-line-each.** Open is one command and close is one command. Close asks
  for nothing but a published sha or a line of evidence, plus the one fresh read below.
- **the-read-ask-reads-only-code-and-never-reads-could-not-look-as-clear.** Card "Code yes, the rest no": close asks for
  one fresh read only when the job changed code (`CODE_EXTS`). Text, data, art and records close with no read. A file
  that the fresh reader flagged, or that a sealed read covers, owes nothing. When the read state cannot be looked up,
  close says so; it never reads that as clear. Nothing here refuses a line for form.
- **a-later-read-of-the-current-content-clears-an-earlier-commit-and-the-other-machines-read-counts.** A file whose
  content now at origin/main has a sealed read owes nothing to an earlier commit that changed it. The record store is one
  per machine, so close asks the other machine (ssh, its own `~/rm/bench`) about what this machine's store still leaves
  owed, and only then; a reply that cannot be read leaves the files owed and says `could not look`.

## DOES NOT SURVIVE

- A direct line is not a ticket of the pipeline. Find-out work keeps today's process until the 14-day count
  (`direct_record.py count`) is before the Conductor and the owner (card "Known now, rest measured").
