# Work Laptop (mt-400028) inventory, 2026-12-13
Run by a Sonnet session in /Users/mandrake/dev/RimMandrake. Local main was 9625 commits behind origin/main and the tree was dirty, so `git pull --rebase` refused (unstaged change in infrastructure/state/ledger/events/BENCH.jsonl); this file was read with `git show origin/main:chronicle/WORK_LAPTOP_SEARCH.md`.

## 1. Claude Code transcripts: found and left (none dated before 2026-10-02)
`ls ~/.claude/projects | grep -i -E 'rim|jawa|utinni'` gives one folder, -Users-mandrake-dev-RimMandrake, 2 sessions, 1.5 MB: 19f29fac-40ac-4995-ace5-6d8aa05f25bf (first record 2026-11-03, 443231 bytes) and cfc8dad0-cdd5-4f02-b867-312654229b57 (2026-12-13, 1099143 bytes, the live session). Neither is before 2026-10-02, so nothing copied. Other project folders (96 in all) are not this project and were not read.

## 2. Claude Desktop: found and left (no conversations on the laptop)
`~/Library/Application Support/Claude`: IndexedDB 16K (claude.ai leveldb, files dated Mar 2026), Local Storage 152K (Mar 2026), blob_storage 0B, local-agent-mode-sessions 3.9M (only skills-plugin and remote_cowork_plugins manifests/skill files, no chat), git-worktrees.json empty, claude_desktop_config.json 142 bytes. Strings in the IndexedDB files hold no 'conversation'. Nothing about this project is stored; the conversations live in the Claude account. Nothing copied (claude_desktop/ is empty); Cookies and sign-in files were not touched.
USER ACTION: export the account data from Claude (Settings, Privacy, Export data) and put the export in chronicle/record/sources/work_laptop/claude_desktop_export/.

## 3. Older clones and repos: found and left, see repos.md
## 4. Handoffs, ledgers: found and copied
~/dev/Lodestar (tracked: is_untracked_name false for Lodestar). 12 conversations 2026-09-09 to 2026-09-30 and 3 handoffs (SOLO_HANDOFF_202609240134, 202609240223, 202609301703) whose text names rimworld/rimmaster/rimmandrake/jawa/utinni; 15 files, 551678 bytes, copied unedited; moved 2026-12-13 to the private repo jpl-private, projects/RimMandrake/chronicle/work_laptop/ledgers/, because this repo is PUBLIC and the copies hold spend figures and other projects' material. Secret grep (sk-, ghp_, xox, AKIA, private-key header): 0 hits. Not copied: Lodestar journal/ (105 days of JSON, 2026-08-31 on; a few days mention the project, not copied, left for a reader to ask for), conversations that do not name the project. RimMandrake/conversations (3823 files) starts 2026-10-02 and is already in the repo.
Caveat: the match is a keyword match on the whole file; these Lodestar files are mostly about Lodestar and mention the project in part.
No PROGRESS_LOG.md or handoffs/ folder exists in ~/dev/RimMandrake.

## 5. Pictures: looked: none
No image files before 2026-10-02 in ~/ClaudeWork/RimMandrake, rimmandrake-rewrite or rimflow (find with ! -newermt 2026-10-02: 0). The repo holds 20596 png/jpg tracked files, the earliest added 2026-08-13 in the rewritten history; they are already in git. ~/GDrive has no folder whose name holds Rim. Nothing copied.

## 6. Remote Control: looked: none, see remote_control.md
