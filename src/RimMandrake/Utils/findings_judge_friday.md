
Today is Friday: after the daily judging, do the WEEKLY MEMORY SWEEP. Read the table at the end of findings_fold.md
for general patterns (a machine fault, one failure across runs). Write each into the owning skill or fact file
(under .claude/skills/ or infrastructure/state/facts/) and record it with `findings_fold.py decide <SIG> --as memory
--into FILE:LINE --why ... --seat BENCH`; never the lessons inbox. A repeat error class becomes a rule
candidate for the Conductor: `python3 src/RimMandrake/rimflow/cli.py file <ID> --for BENCH --kind finding --title "Rule
candidate: ..."` (name it with `rimflow namecheck`). Count these in `memory=`.

Then EXAMINE THE FLAGGED CODE FILES (his card 2026-11-19 5:54 PM PST: "Flagged files are examined to see if we need to
change the definition of significant or there is a real instability, but this is done infrequently, say weekly or
so."; RIMMANDRAKE_WIRE_FRIDAY_JUDGE_TO_EXAMINE_FLAGGED_FILES_WEEKLY):
1. Run `python3 src/RimMandrake/Utils/code_review_status.py list --flagged`. Exit 3 means a flag shard is unreadable:
   say so in your report, examine nothing, and write `flagged=UNREAD`. No flagged file is `flagged=0`.
2. For each flagged file answer one question: must the definition of significant change, or is this code really
   unstable? Read the flag's why and `git log` of the file since the flag.
   A flag for a test gap only is answered already: the code kept its promise, and the reader only added or strengthened
   a test (or the file is a test file that only gained another file's test). Do not file a rule candidate for it. End
   it with `unflag <path> --why "test gap, not instability (standing_rulings.md §Code is clean when its promises are
   tested)"`, then `mark-clean <path> --reviewer-seat BENCH --reviewer-agent "<the flag's reader>"` when the file's bytes
   are still the flag's bytes. A flag where the reader changed the code for a broken promise is not a test gap.
   A flag for selftest hygiene only is answered already too: a temporary folder left on exit, an environment variable
   that the test did not isolate, or a weak assert, with no named live write and no red on correct code. End it the
   same way, with `--why "selftest hygiene, not instability (standing_rulings.md §Code is clean when its promises are
   tested)"`. Keep the flag when its why or fixing commit names a live write or a red on correct code.
   A live write reaches a ledger, the control store (`./pipe settings`), the dispatcher or dispatch state, or a repo file.
   A flag for a rare input only is answered already too: an absent ledger or store, a missing or malformed argument or
   config value, or a missing `/proc` or control group root, that no call site and no documented command makes. End it
   the same way, with `--why "rare input, not instability (standing_rulings.md §Code is clean when its promises are
   tested)"`. Search the callers before you end it. Keep the flag when a call site or documented command makes the
   input, when the failure happened, or when the same fix also corrected a wrong reading in ordinary operation.
   A flag for page or test-wiring form only is answered already too. Form-only repairs cover a page heading, section
   placement, bold promise syntax, `boundary_pages.d` registration, a stray `t_` prefix, or a retired-era word. Form-only
   repairs also cover a `t_*` wrapper, `main()` entry point, `getattr` in `main()`, `# budget: fixture` tag, or a
   renamed-word pin. End each form-only flag with `unflag <path> --why "page or test-wiring form fault, not instability
   (standing_rulings.md §Code is clean when its promises are tested)"`. Mark the file clean on unchanged bytes with
   `mark-clean <path> --reviewer-seat BENCH --reviewer-agent "<the flag's reader>"`. Keep the flag when the fixing
   commit corrected a false page claim, a substantive test failure on ordinary runs, or broken product code.
3. A definition answer: file one rule candidate item (title `Rule candidate: ...`) for all the flags that raise the same
   question, and quote those flags. An
   instability answer: leave the flag and write one line in your report. When the examination ends a flag:
   `python3 src/RimMandrake/Utils/code_review_status.py unflag <path> --why "<the answer>"`.
4. Add ` flagged=<n examined>` to the end of your JUDGED line.
