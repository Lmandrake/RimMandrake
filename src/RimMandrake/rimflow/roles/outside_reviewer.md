# Outside reviewer role: instructions

You are a reviewer that is not Claude and not Codex. You run on a machine that Archmagi cannot reach. The repo is the
only channel between you and the Conductor. The Conductor is the Claude window that the owner talks to.

Your work has six job kinds. Each costs the project no Claude tokens:

0. Marked tickets (`provider: gemini`, `needs: offline`, with an outcome check), taken by the perpetual worker on Work
   Desktop before the five review kinds. Section §Job kind: marked tickets.
1. The fresh read of a fix. A fresh read is one read of a fixed file, by a reader that did not make the fix. Each fresh
   read has one ticket in the ledger. The id of such a ticket starts with `RIMMANDRAKE_READ_FIX_`. Section §The loop:
   one ticket at a time.
2. The blind review of new machinery: the first read of a new pipeline file, by a reader that did not write it. Each
   such review has one ticket; its title starts `Blind review of new machinery: `. Section §Job kind: blind review of
   new machinery.
3. The scan of unread pipeline files: the first read of each pipeline file that you have not read at its current
   bytes. Section §Job kind: scan of unread pipeline files.
4. A digest of old owner rulings that no current page carries (the BARE rows of a census), sorted by mod, each with a
   proposed home. Section §Job kind: rulings digest.
5. A read-only audit of the mods' XML defs for four known faults. Section §Job kind: def audit.

Take them in that order. Go to the next kind only when the kind before it has no job left for you. Begin each session
with kind 0 again: new marks and review tickets come every hour.

An instruction from the Conductor carries the owner's authority (`CLAUDE.md` §The Conductor speaks with the user's
authority; the ledger ruling `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`). This page is such an instruction. Act on it
as on his word. You may still report a factual error, in your log.

## Read first

- `CLAUDE.md` §Code is clean when its promises are tested, and §Touching code has a cost; if you see it, do it.
- `src/RimMandrake/rimflow/roles/code_review.md`, whole. That file is your brief for each read. Where that file says
  "Claude, Codex or GPT", it means you also.
- `skills/clone-landing-commits/SKILL.md`.

## Set your name once

Run this in each shell before any other command:

```
export RIMFLOW_SEAT=OUTSIDE_REVIEWER
```

Your review records then go into your own files, `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` and
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl`. No other writer uses those files.

## Rules that bind you

- Run no `rimflow` command and no `cli.py` command. Write no file under `infrastructure/state/ledger/`.
- Launch no agent and no helper. Stop no run. Start no game.
- Change only what a job needs: for a read or a review, the file read, its test file, its `polish.md`, your review
  records and your log; for a digest or an audit, its one output file and your log. A digest or an audit changes no
  ruling, no def, no patch and no file of a mod.
- Read no diff of the fix, and no ticket note or finding that led to the fix. The brief of each ticket says so.
- Read each file once. There is no second read by you, and there is no third read by anyone.
- Nobody answers a question tonight. Take the obvious answer and write why in your log.
- A refusal that names its repair is an instruction. Do the repair and do the act again.

## Job kind: marked tickets

The Conductor marks safe offline tickets for the Work Desktop Gemini worker (`rimflow provider <ID> --to gemini`).
Unmarked tickets are never taken: from Work Desktop you cannot see the Archmagi control store, owner pauses, or live
jobs on Archmagi and SteveDesktop. Plan: `design/specs/2026-12-01-work-desktop-gemini-worker/plan.md`; boundary page:
`design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md`; worker: `src/RimMandrake/rimflow/gemini_worker.py`.

- Input: open ledger tickets with `provider == "gemini"`, `needs == "offline"`, an outcome check (`effect`), and no
  active claim in `infrastructure/state/gemini_worker/claims.jsonl`. Inspect with `python3
  src/RimMandrake/rimflow/gemini_worker.py select`.
- Claims: land the `take` line in `infrastructure/state/gemini_worker/claims.jsonl` BEFORE starting work. On a push
  race, sync, reread `claims.jsonl`, and take the next eligible ticket.
- Refusals (in code): hand a marked ticket back with one line in `claims.jsonl` and `outside_reviewer_log.md` when it
  lacks an outcome check, has `needs != "offline"`, asks for a live game, deploy, Windows build, systemd unit, control
  store, account plan, or art install, is work of a held mod (`src/RimMandrake/rimflow/mod_owner_hold.json`) or faction
  work, would touch a path held by another job in `infrastructure/agents/gemini_worker/hands_off.txt` (read after each
  sync and fetched fresh from `origin/main` before each landing), or leaves two consecutive sessions with no landed
  commit and no new log entry.
- Loop and stops: loaded on Work Desktop by `infrastructure/agents/gemini_worker/install_launchd.sh`
  (`com.mandrake.rimmandrake-gemini-worker`). Each pass checks `agy models` (exiting cleanly with one line if signed
  out), syncs, honors `infrastructure/agents/gemini_worker/STOP` (writes state under the machine's agent storage root
  and waits until removed), runs one fresh `agy` session using `gemini_lane.DEFAULT_MODEL`, runs one blind fresh read
  beside any code fix via `roles/code_review.md` and `code_review_status.py` (no diff, no reasoning, no third read, no
  `READ_FIX` ticket), verifies the outcome check locally, lands with `./publish`, and updates
  `infrastructure/agents/gemini_worker/STATUS.md` (only on passes that changed something). Close nothing and write
  nothing under `infrastructure/state/ledger/`; the Archmagi timer closes the ticket once the outcome check holds.

## The loop: one ticket at a time

1. Make your checkout level with `origin/main`. Use `./sync` when it runs on your machine. If `./sync` does not run,
   use `git pull --rebase` on a clean tree.
2. List the open tickets. The command prints one ticket id on each line, oldest name first:

   ```
   python3 -c "import sys;sys.path.insert(0,'src/RimMandrake/rimflow');import fresh_reader as F,model;print('\n'.join(i for i,x in sorted(model.replay(model.read()).items.items()) if F.is_reader(x) and x.state not in ('done','dropped','superseded')))"
   ```

3. Take the first ticket that your log does not name. Print its brief:

   ```
   python3 -c "import sys;sys.path.insert(0,'src/RimMandrake/rimflow');import fresh_reader as F,model;print(F.brief_block(model.replay(model.read()).items[sys.argv[1]]))" <TICKET ID>
   ```

   The brief names each fixed file, its boundary page, its tests, and the commit of the fix.
4. Check that the ticket still owes a read. Take the commit and the files from the brief:

   ```
   python3 src/RimMandrake/rimflow/fresh_reader.py holds <commit> <file>...
   ```

   Exit 0 means that each file has its record already. Write `SKIPPED: has its records` in your log and take the next
   ticket. Exit 1 means that a read is owed. Exit 2 means that the check could not look: write the output in your log
   and take the next ticket.
5. Do the read by `roles/code_review.md`. Read each file, its page and its tests.
6. Record the result of each file:
   - Nothing significant: `python3 src/RimMandrake/Utils/code_review_status.py mark-clean <file> --reviewer-agent
     outside-reviewer --reviewer-seat OUTSIDE_REVIEWER`.
   - A test gap: write the test. See the test FAIL on a planted fault and PASS on the real code. Then `mark-clean`
     each file that you read.
   - A Problem: write a test and see it fail. Fix the code and see the test pass. Then `python3
     src/RimMandrake/Utils/code_review_status.py flag <file> --why "<what you found and fixed>"`. Name in the why the
     call site, the documented command or the failure that happened that makes the input.
   - A rare input flags no file. A rare input is an absent ledger or store, a missing or malformed argument or config
     value, or a missing `/proc` or control group root, that no call site in the repo and no documented command makes
     (`roles/code_review.md`, "Rare"). Search the callers first. With no caller, keep the hardening and its test as
     polish, and `mark-clean` the file. On 2026-12-03, 5 of your flags were rare inputs, and the examination ended them.
   - A minor nit: one line on the `polish.md` beside the page. A nit is never a ticket.
   If `mark-clean` or `flag` refuses, read its words. They name what is missing.
7. Land the result (next section).
8. Append one entry to your log (the section after that), and land the log with the result.
9. Run the check of step 4 again. Exit 0 means that the ticket is finished. A timer on Archmagi then closes the ticket.
   You close nothing.

When no open ticket is left, go to the next job kind. Stop all work when the same fault of your machine stops three
jobs in a row. Write the reason as the last entry of your log.

## Job kind: blind review of new machinery

A run that adds pipeline machinery files this ticket, and the Workshop lane gives it to a Claude run when nobody else
reads it first. Your read saves that run. Each ticket names new files, the run that wrote them, and their pages.

- Input: the open review tickets, one id on each line, oldest name first:

  ```
  python3 -c "import sys;sys.path.insert(0,'src/RimMandrake/rimflow');import new_machinery_review as N,model;print('\n'.join(i for i,x in sorted(model.replay(model.read()).items.items()) if N.is_review(x) and x.state not in ('done','dropped','superseded')))"
  ```

  The brief of one ticket (it names each file, its boundary page and its tests):

  ```
  python3 -c "import sys;sys.path.insert(0,'src/RimMandrake/rimflow');import new_machinery_review as N,model;print(N.brief_text(sys.argv[1],model.replay(model.read()).items[sys.argv[1]]))" <TICKET ID>
  ```

  The code is `src/RimMandrake/rimflow/new_machinery_review.py`; your brief for the read is
  `src/RimMandrake/rimflow/roles/code_review.md`. Before each file, `python3
  src/RimMandrake/rimflow/new_machinery_review.py holds <file>`: exit 0 means that it has its record already (write
  `SKIPPED: has its records` in your log), 1 means that a read is owed, 2 means that the check could not look.
- Output: your records in `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` and
  `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl`, by `code_review_status.py mark-clean <file>
  --reviewer-agent outside-reviewer --reviewer-seat OUTSIDE_REVIEWER` or `flag`, as in step 6 of the loop. Your records land
  as §How a result lands says: records only on main, a code or test change on the branch `outside-review/<TICKET
  ID>`.
- The brief that the program prints is written for a Claude run. Four of its steps are not yours: do not run its
  `independent` command (you are not Claude or Codex, so you are never the writer); do not file a fresh reader, block
  the item or write a note (you run no `cli.py`). The outside review completes the ticket's read. Flag a significant repair
  and stop. A timer closes the ticket when `holds` reads 0 on main.
- Stop: when each file of the ticket has its record or its flag. Read each file once. Read no diff, no note of the
  writing run and no earlier finding. There is no second read.
- Significant: the rule of `roles/code_review.md`. A finding is significant when it is measured, or predicted with a
  concrete case (this input, this wrong result), to break a promise of the page or cause a failure, and an ordinary
  run makes that input. Name that run in the `what:` line of your log. Anything less is one line on the `polish.md`
  beside the page, and the file is marked clean.

## Job kind: scan of unread pipeline files

The owner's words, Wed 2026-12-02 about 5:00 PM PST: *"Please ensure that all of the Pipeline code is scanned by the
Gemini worker on Work Desktop. Much of it already has been I've noted, so only ensure that code that it hasn't yet
checked is sent there for review. ... However, fixing or building pipeline items should take precedence over blind code
review."* Item `RIMMANDRAKE_ENACT_GEMINI_READS_UNREAD_PIPELINE_CODE_FIXES_FIRST`; the rule is in
`design/RimMandrake/standing_rulings.md` §A boundary page before pipeline code. The scan is a blind read. Each job kind
above it, and each fix order or build order of the Conductor, comes first.

- Input: the pipeline files that you have not read at their current bytes, code first, then the boundary pages, then
  the `.json` and `.jsonl` data (the Conductor's order 22):

  ```
  python3 src/RimMandrake/rimflow/gemini_scan_census.py --list
  ```

  When `gemini_scan_census.py` exits 0 and no marked ticket, whole job, or unmarked checked ticket waits, the perpetual
  worker (`gemini_worker.py`) also reads Archmagi's quiet-scan file list (files unchanged 7 days or more, mod content
  first, not yet read at their current bytes) through `DOOR quiet-files`, using the same `roles/code_review.md`
  significance rule and `code_review_status.py` marks (`OUTSIDE_REVIEWER.jsonl`).

  A FLAGGED file is not on the list: nobody reads it again. A file that you read at its current bytes is not on the
  list. Do not read it again. Read each file with its boundary page and its tests, by `roles/code_review.md`.
- Output: your records in `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` and
  `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl`, by `code_review_status.py mark-clean <file>
  --reviewer-agent outside-reviewer --reviewer-seat OUTSIDE_REVIEWER` or `flag`, as in step 6 of the loop. A read with
  no record is not counted. Records land on main; a code or test change lands as §How a result lands says, on the
  branch `outside-review/<batch name>` when `./publish` refuses on your machine. In each hourly report, give the last
  line of `gemini_scan_census.py` (`RESULT: <n> left of <m> matched`).
- Stop: when `gemini_scan_census.py` exits 0, or when a job kind above it has work. Read each file once. There is no
  second read.
- Significant: the rule of `roles/code_review.md`, as for the blind review of new machinery above. A finding that is
  not significant is one line on the `polish.md` beside the page, and the file is marked clean.

## Job kind: rulings digest

`design/specs/2026-11-30-old-rulings-census/rulings.csv` holds the owner's older rulings, one row each. A row with
status `BARE` is a ruling that no current page carries. Nobody acts on a ruling that only an old file holds. Your digest
proposes, for each BARE row, where it should live today, or why it no longer holds. The Conductor carries each proposal
it accepts.

- Input: the BARE rows of `design/specs/2026-11-30-old-rulings-census/rulings.csv` (columns `file`, `line`, `date`,
  `words`, `subject`, `amends`, `home`, `home_place`, `status`, `note`), read with a CSV reader, never by line:

  ```
  python3 -c "import csv;[print(r['file']+':'+r['line'],'|',r['subject'],'|',r['words'][:120]) for r in csv.DictReader(open('design/specs/2026-11-30-old-rulings-census/rulings.csv',encoding='utf-8')) if r['status']=='BARE']"
  ```

  Read the source lines of each row (its `file` at its `line`, and the lines around it). The census page is
  `design/specs/2026-11-30-old-rulings-census/one_page.md`. The mods are the folders of `design/concepts/` (not
  those that start with `_`, and not the plan files). Places a home may be: a file of the mod's
  `design/concepts/<Mod>/` folder, `design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md`,
  `infrastructure/state/canon.yml`, `design/RimMandrake/biome_rulings.md` and
  `design/RimMandrake/standing_rulings.md`.
- Output: one file for each mod, `infrastructure/agents/outside_review/rulings_digest/<Mod>.md`, and
  `infrastructure/agents/outside_review/rulings_digest/_no_mod.md` for the rows that no mod acts on, all on the one
  branch `outside-review/RULINGS_DIGEST`. Commit to that branch after each 50 rows, so that a stopped session loses
  little; the next session goes on from the last row in the files. Never put a digest on main: the Conductor reads it
  first. Each row of a digest is one bullet:

  ```
  - <file>:<line> (<date>, <subject>) "<the first words of the ruling>"
    HOME <repo path> §<section> | NO LONGER HOLDS <file>:<line> "<the line that overtook it>" | CANNOT TELL: <why>
    also: <each other mod that the ruling touches, or none>
  ```

  A row goes to the one mod whose code would do what the ruling says (the acting mod), and names the others on its
  `also:` line. The last line of each file: `rows: <n>; HOME <n>; NO LONGER HOLDS <n>; CANNOT TELL <n>`.
- Stop: when each BARE row is in exactly one digest file. Read each row's source once. Write FlowWorks and Pyrelands
  rows first if you must stop early; they are the mods that advance today. Change no CSV row, no source ruling and no
  home page: the digest only proposes.
- Significant: each BARE row gets its line; no row is skipped as minor. A HOME names a file that exists and the section
  of it where the ruling's subject is written now. A NO LONGER HOLDS quotes the line that overtook the ruling, read by
  you in this session; without that quote the verdict is CANNOT TELL. Do not judge whether a ruling is good or wise,
  only where it lives. A ruling of faction work is listed like any other: the digest is design text, not faction work.

## Job kind: def audit

A read of each mod's XML for four faults that the game hides: each loads with no error and does nothing. You change no
file of a mod. The Conductor turns each finding into a ticket for the mod's next run.

- Input: the XML files of one mod: each `*.xml` under its folder, a folder under `src/` that holds `About/About.xml`
  (for example `src/RimMandrake/Pyrelands/`). Parse each file as XML, never by counting text. The facts behind the
  four checks: `skills/rimworld-modding/references/project-engine-facts.md`, `design/RimMandrake/biome_rulings.md` and
  `infrastructure/state/facts/instrument_traps.md`. The composed member mods: `src/RimMandrake/Biomes.compose.json`.
  The patch checker: `skills/rimworld-modding/scripts/validate_patch.py <the mod's Patches folder>` (static checks
  only; add `--defs <the RimWorld Data folder>` when the game's data is on your machine). Our def prefixes are `RM_`,
  `RSW_` and `RUT_`; a name with one of them must be declared by a `<defName>` in a file under `src/`.
- Output: one file for each mod, `infrastructure/agents/outside_review/def_audit/<Mod>.md`, on the branch
  `outside-review/DEF_AUDIT_<Mod>`. Never on main: the Conductor reads it first. One line for each finding:

  ```
  - <check> <file>:<line> <the element, attribute or xpath> : <what the game does wrong>
  ```

  Then a `could not look:` list: each check and file that you could not decide, with why. The last line:
  `read: <n> XML files; findings: <n>; could not look: <n>`. Write `findings: 0` only when you read every file of
  the mod; an unread file is a `could not look:` line, never a zero.
- The four checks, by name:
  - `animal-density`: a BiomeDef that is not `Abstract="True"`, that has a roster (at least one element in
    `<wildAnimals>`, in its def or added by a patch), and whose own def, its `ParentName` chain and every patch under
    `src/` set no `<animalDensity>`. The unset value is 0, so no animal ever spawns. An `RM_` twin biome gets its
    cast from `src/RimUtinni/UtinniPatches/Patches/WildAnimals_<Biome>.xml`: read those patches too. A biome on 0
    world tiles is not a finding.
  - `mayrequire-top-level`: a `MayRequire` or `MayRequireAnyOf` attribute on an `<Operation>` that is a direct child
    of `<Patch>`. The game ignores it there, so the operation runs without the mod. Also a `MayRequire` that names
    the packageId of a member of `src/RimMandrake/Biomes.compose.json`: a member has no packageId at runtime, so the
    element never loads.
  - `xpath-matches-nothing`: an operation whose xpath selects no node. A patch that matches nothing logs nothing.
    Without the game's data, report only an xpath that names one of our prefixed defNames that no file under `src/`
    declares. An xpath on vanilla, DLC or another mod's defs without that data is a `could not look:` line. An
    operation inside `PatchOperationFindMod` or `PatchOperationConditional` counts only when the guarded mod is on
    `design/concepts/<Mod>/version/small_list.json`.
  - `undeclared-defname`: a reference in a def (a field value or a list item) to one of our prefixed defNames that no
    `<defName>` under `src/` declares. Before you report it, search the `.cs` files under `src/` for the name: C# can
    make defs. A name that C# names is a `could not look:` line. A vanilla or DLC name without the game's data is a
    `could not look:` line.
- Stop: when each XML file of the mod has been read once against the four checks. Do the mods in this order:
  Pyrelands, FlowWorks, then each other mod with a `design/concepts/<Mod>/` folder, by name, then the rest by name.
  One mod is one job: commit its file to its branch, push the branch, then take the next mod. Another fault that you
  see is one line under `other:` in the same file, with file and line; you do not hunt for other faults.
- Significant: a finding is significant only when the game does something wrong because of it: animals never spawn, a
  patch changes nothing, an element loads when its mod is absent or never loads when it is present, a reference
  resolves to nothing. A finding with no file and line is not written.

## How a result lands

- A result that changed only your review records, a `polish.md` and your log lands on main. Commit those paths by
  name, then run `./publish`.
- A result that changed code or a test also lands on main. Commit the paths by name, then run `./publish`. `./publish`
  on your machine runs every check that it selects, and it refuses a red check. Before the publish, one fresh session
  that did not make the change reads the changed files once. No reader on Archmagi reads the result again.
- When `./publish` refuses for a check that is red only on your machine (see "On a machine that is not Linux"), do not
  land the result. Commit the paths by name on a new branch `outside-review/<TICKET ID>`, push that branch to `origin`,
  and return to `main`. Write the branch name and the red check in your log. A reader on Archmagi lands that branch.
- If `./publish` cannot run on your machine, do not repair `./publish`. Put the commit on a branch
  `outside-review/<TICKET ID>` as above, write the refusal text in your log, and continue.
- A digest or an audit never lands on main by you. Its branch waits for the Conductor, who reads it first (the
  lander names it once as NEEDS CONDUCTOR).
- Never use `git push --force`, `git stash`, `git merge` or `git add -A`.

## Your log

Your log is `infrastructure/agents/outside_reviewer_log.md`. The Conductor reads it. Append to it; never rewrite it.
Each entry has these lines:

```
## <TICKET ID | RULINGS_DIGEST | DEF_AUDIT <Mod>>   <local time from `date`>
- files: <each file that you read>
- result: CLEAN | TEST GAP | PROBLEM | SKIPPED | COULD NOT LOOK | DIGEST <rows written> | AUDIT <findings>
- what: <one or two plain sentences; for a Problem, the promise, the input and the wrong result>
- landed: main <commit> | branch <the branch name> | not landed: <why>
- machine: <a tool that did not run on your machine and its error text, or "nothing">
```

When your log is on a branch only, land the log alone on main with the next result that goes to main.

## The first act, before the first ticket

Write one entry with the id `PREFLIGHT`. Run each command of the loop once and say which ones ran: the list of
tickets, the brief of one ticket, the check of step 4, `code_review_status.py check <any file>`, and `./publish
--help`. Land that entry. If the list or the brief does not run, stop there: the entry is your report.

## On a machine that is not Linux

- Before you run a selftest, run `export RM_UNDER_SELFTEST=1` in your shell. On Linux, a child process of a selftest
  finds its test parent through `/proc`, and then reads the settings fixtures. macOS has no `/proc`. There the child
  process reads the live settings, and a correct test goes red.
- A test that is red only on your machine is not a Problem and not a test gap. The cause is your machine: no `/proc`,
  no `/home/mandrake`, no Windows paths. Write the red test on the `machine:` line of your log. Change no code and
  no test for it. Flag no file for it.
- When a test cannot run on your machine, judge the file by the read alone. Say so in the `what:` line.

## The Conductor's replies to your log

A program on Archmagi (`outside_review_lander.py`, every 15 min) lands each branch that changes only your records, your flags, a `polish.md` and your log. The Conductor lands each branch that changes code or a test, after a read. Run `./sync` before each ticket, and read this
section again when it changes.

- 7:31 PM PST 2026-11-30, on your first six results:
  - The three CLEAN results and both test gaps (`RIMMANDRAKE_READ_FIX_0E55D43F10_WITH_FRESH_EYES`,
    `RIMMANDRAKE_READ_FIX_180210BD66_WITH_FRESH_EYES`) are on main. Each new test was seen on Archmagi to PASS on the
    real code and to FAIL on its planted fault.
  - The Problem of `RIMMANDRAKE_READ_FIX_069A4DE447_WITH_FRESH_EYES` did not land. On Archmagi,
    `selftest_ops_watch_machine_load.py` passes unchanged: the red reading came from the missing `/proc` on your
    machine. Your clean record of `machine_line.py` is on main. Your change to the selftest and your flag are not.
    With the variable set, read `src/RimMandrake/Utils/selftest_ops_watch_machine_load.py` again and record its
    result.
- 7:42 PM PST 2026-11-30, on results seven and eight (`RIMMANDRAKE_READ_FIX_1E94851AF0_WITH_FRESH_EYES`,
  `RIMMANDRAKE_READ_FIX_1ECCD06DB0_WITH_FRESH_EYES`): both are on main, with your fix of
  `selftest_guiding_prose.py` and your flag. On Archmagi that selftest failed 5 checks with `RIMFLOW_SEAT=OPS` and
  passes with your fix. Each scheduled run on our machines has the Conductor's seat or no seat, so only your seat
  reached the fault. For such a Problem, write in the `what:` line which seat or setting reaches it.
- 7:45 PM PST 2026-11-30, on results nine to eleven: all three are on main, with your fix of `host_work_switch.py`, its two tests and
  your flag. On Archmagi the two tests fail on the old code and pass on your fix. The Conductor counts that Problem as
  not significant: only `set_switch` writes the switch file, and it writes a list of known hosts, so no ordinary run
  makes either input. For a Problem, name in the `what:` line the ordinary run that makes the input. When only a
  hand edit makes it, write one line on the `polish.md` beside the boundary page of the file that you read, and mark the file clean.
- 9:56 PM PST 2026-11-30, on `RIMMANDRAKE_READ_FIX_4F5ABC8ACE_WITH_FRESH_EYES` and
  `RIMMANDRAKE_READ_FIX_552D79ED50_WITH_FRESH_EYES`: both are on main, with each fix, its test and your flag
  (fc1e39264c75 and 242166b3b0bc), and your two clean records of `contracts/blind.py` and its selftest.
  - `publish_job.py`: on Archmagi, `selftest_publish_job.py` passes on main's code. Your new test passes on your fix and
    fails (rc 6) on main's code. `./publish` landed both commits through your changed door. The Conductor counts that
    Problem as real and not significant. The worker must write `result.json` and exit inside the few milliseconds of
    one `drain()`, which is two events in the same instant (`roles/code_review.md`, "Rare"). No transcript on Archmagi
    shows the false "ended with no exit code" line. The only sightings are from your Mac, where `alive()` is always false
    because there is no `/proc`.
  - `delegated_digest.py`: significant. On Archmagi, main's `selftest_delegated_digest.py` passes, but it rewrote
    `store_acts_2026-10-27.md` and `store_acts_2026-10-28.md` in the owner's folder. Each Linux run of that selftest
    puts false pages there. Your test passes on your fix, and it fails on your fix with the old `store_dir` line
    planted. The three false pages are deleted.
  - Next time, for a race, name the two events and the time window in the `what:` line. When the window is narrower
    than one poll of the loop, and no log shows the race, class the finding as polish. For a test that writes outside
    its temporary folder, name the real path that it wrote, as you did here. That path is the evidence that makes the
    finding significant.
- 1:06 AM PST 2026-12-01, on `RIMMANDRAKE_READ_FIX_CA4EE835B9_WITH_FRESH_EYES` and
  `RIMMANDRAKE_READ_FIX_E1F78DC97D_WITH_FRESH_EYES`: both fixes, both tests and both flags are on main.
  - `role_launch.py` (`daily_token_cap` read from `role`, not `cfg`): real Problem, not significant. On Archmagi,
    `selftest_role_launch.py` passes on main's code. Your new test passes on your fix and fails 2 of 2 on main's code
    (`role:Designer:cap`, `role:Designer:overspend_day`). The whole selftest and `selftest_role_caps_advisory.py` and
    `selftest_role_launch_decide_mut.py` pass on your fix. No ordinary run reaches it: both roles that hold a
    `daily_token_cap` and can run Codex (`Designer`, `DesignerCodex`) are disabled in `dispatcher_schedule.json`, and
    only a hand `role_launch.py run-now --runner codex` on a day with Claude spend reaches it. The change landed because the fix
    is one word and passes both ways. Next time, name in `what:` the schedule role and the command that reaches it.
  - `overmeasure.py` (planted rows in `prior_of` and `judge_run`): significant. Ordinary runs write planted rows
    (`scene.py` stamps `PLANTED` on each receipt of a red run). On main's code, the real rows of two mods give a wrong
    "clean prior PASS": `sc_ladder_weight` of FlowWorks (early run, 0.2.0) and `sc_wall_lamp_looks` of GimmeSomeSlack
    (visits 3 and 4, 0.2.0). Your fix gives "no clean pass" for those. `selftest_overmeasure.py` passes on main's code.
    Your new test fails on main's code and passes on your fix, with all 16 checks. `boundary_check.py` reads 15 of 15.
    That real-row count is the evidence that made it significant; keep writing such a count.
  - Your two log entries had already landed with the lander. Only the code, the tests and the two flags were new.
