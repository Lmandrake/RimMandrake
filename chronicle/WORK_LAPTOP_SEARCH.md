# Chronicle: find the project's early records on the Work Laptop

Run this from a Claude Code session opened in the RimMandrake clone on the Work Laptop. A Sonnet session is enough.
You start no other work and you change nothing outside the folder named below.

## Why
The user and the Conductor are building a persistent record of this project's whole history, in two-week spans, for
an art project (`chronicle/`). Archmagi holds conversation records only from 2026-10-02. The project is older: the
first commit of the old history is dated 2026-08-05 ("Initial commit: RimMaster campaign design corpus"), and the
user remembers chats with Claude Desktop on this laptop from about 2026-08-05 that defined what became this project,
"in the same or a related repo". Your job is to find what this laptop still holds from before 2026-10-02 and bring a
copy into the repo. You judge nothing and you summarise nothing: the reading is done later, by one reader, on
Archmagi.

## What to look for
Look in each place below and report what is there. A place that does not exist, or holds nothing of this project, is
a finding: write it down with the words "looked: none". Do not guess a path that this list does not name; if you
find a store of conversations somewhere else, add it and say where.

1. **Claude Code transcripts** of sessions in this project or its earlier names: folders under `~/.claude/projects/`
   whose name holds `Rim`, `rim`, `Jawa`, `Utinni` or `RimMaster` (the project was called RimMaster and Rimworld
   before it was RimMandrake). Each `.jsonl` file is one session.
2. **Claude Desktop conversations.** Look for what the Claude Desktop app keeps on this laptop (its application
   support folder) and say what kind of data is there. If the conversations are not stored on the laptop, say so:
   the user can then export them from his Claude account (the account's data export gives a file of conversations)
   and put the export in `chronicle/record/sources/work_laptop/claude_desktop_export/`. Write that request in your
   last message; do not sign in anywhere and do not open a browser.
3. **Older clones and related repos** under `~/dev`, `~/checkout` and the agent storage root: any folder named
   `Rimworld`, `RimMaster`, `RimMandrake`, `Jawa`, `Utinni`, or a `Rimworld_history.bundle`. For each: its path, its
   first and last commit dates (`git log --reverse --format=%ad --date=short | head -1`), and its commit count.
   Archmagi already has `Rimworld_history.bundle` (705 commits, 2026-08-05 to 2026-08-13): say whether a copy here
   is the same (`git bundle list-heads`).
4. **Handoffs, journals and conversation ledgers** that name this project before 2026-10-02: `~/dev/Lodestar`
   (its conversations record and handoffs), and any `conversations/`, `handoffs/` or `PROGRESS_LOG.md` in the folders
   of step 3.
5. **Pictures**: screenshots, art sheets and generated images of this project dated before 2026-10-02, in the folders
   of step 3 and in `~/GDrive` under a folder whose name holds `Rim`. List them; copy at most 40, the ones whose
   names or folders best show what was being made at the time.
6. **Phone or Remote Control**: any record on this laptop that says which sessions the user drove from his phone
   (Remote Control). Read `~/dev/MandrakeWorkflows/skills/claude-remote-control/SKILL.md` first. A list of session
   ids with dates is enough.

## Rules
- Copy only material of THIS project. Before you copy from another project's folder, pass its path through
  `~/dev/Lodestar/bin/lib/untracked.py` (`is_untracked_name`); never copy from, name or describe an untracked project.
- This repo is PUBLIC. Copy here only what may be public. Copies that hold budgets, spend figures, unfunded
  work, other projects' material or infrastructure detail go to the private repo jpl-private, under
  `projects/RimMandrake/chronicle/<machine>/`, never here. Copy no
  secret: no token, key, password or sign-in file.
- No file over 50 MB goes into git. A transcript larger than that: write its session id, size and dates in the
  inventory and leave the file where it is. Keep the whole copy under 300 MB; when the total would pass that, stop
  copying, finish the inventory, and say so.
- Copy files as they are. Do not edit, trim or reformat a transcript.

## What you write
Everything goes under `chronicle/record/sources/work_laptop/`:
- `INVENTORY.md`: one section per place of the list above. Per section: what you looked at (the command), what is
  there (count, date of the oldest and the newest, total size), what you copied and to where, what you left and why.
  State each answer as one of: found and copied; found and left (with the cause); looked: none; could not look (with
  the cause).
- `claude_code/<project-folder-name>/<session>.jsonl`: the transcripts of step 1 dated before 2026-10-02.
- `claude_desktop/`: whatever step 2 found on the laptop.
- `repos.md`: the table of step 3.
- `ledgers/`: the files of step 4, in jpl-private `projects/RimMandrake/chronicle/<machine>/ledgers/` (private), not in this repo.
- `pictures/`: the copies of step 5, with a `pictures.md` that gives each one's original path and date.
- `remote_control.md`: step 6.

Commit by explicit paths and push on `main` (`git commit -m "<message>" -- chronicle/record/sources/work_laptop`).
The commit message says: which machine, the date, what was found per place in one line each, and what the user must
still do by hand (the Claude Desktop export, if it is needed).

## Done
Your last message to the user: per place, one line (found and copied / found and left / looked: none / could not
look); the total size copied; and the one thing, if any, that only he can do.
