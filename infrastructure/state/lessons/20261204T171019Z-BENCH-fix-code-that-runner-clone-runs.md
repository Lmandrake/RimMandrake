A fix to code that a runner clone runs (ops_watch, the ticks in ~/rm/dispatch on Archmagi) is not live when ./publish lands it: the runner runs the code of the last-verified pointer (verified_pointer.py show), which moves only when the tip check passes the range. Read the pointer before you call an ops fix running, and shape the item with a check on the pointer, not on origin/main.

The exception: the overlay (verified_pointer.lay) never overlays a path that the pointer lacks, so a NEW file runs at HEAD's bytes until the tip check passes it. A tool that a runner clone needs while the pointer is held on a red must be a new file; an edit to an existing file stays at the pointer's old bytes. Seen: pointer_pull.py ran on SteveDesktop while Archmagi's pointer was held at 71ef9bfad96d on four reds (2026-12-04).

While an ops fix is not live on a runner clone, read ~/rm/tip-check/state.json new_reds and repair that red: one red holds every pipeline fix, not only its own.

Dirty files in a runner clone that equal an older commit of themselves can be the overlay: read .git/rm-verified-overlay.json before you call them stale or flipped (RIMMANDRAKE_STOP_DISPATCH_CLONE_FLIPPING_FILES_TO_OLD_BYTES was filed on the overlay).

The overlay also makes 'git diff HEAD' in ~/rm/dispatch show dozens of files as reversed recent landings (exact blobs of the pointer commit). That is the overlay, not a stale or broken tree; .git/rm-verified-overlay.json lists each path (2026-12-05: one run lost about an hour on the false theory).

A runner clone file that verified_pointer lists under hand is never replaced by later syncs. On 2026-12-05 the pre-1cf518bfbd seat_sync merged an incoming commit's delta into a held runner file (codebase_now.py), which gave bytes of no commit, and the overlay then kept them as a hand edit. Read verified_pointer.py show (runners: hand) after a runner runs stale code; repair by writing the pointer's bytes (git show <pointer>:<path>) after a backup.

The tick's own form-repair loop fell into this: a repair run's end let the mod act on the pointer's older code, so the refused act was resent and cost a second repair (Graffiti, 2026-12-05). The tick now reads its running commit (maturation_dispatch.running_code) and waits for it to hold the repair's tip; its code stamp cfg["_code"] is that commit's tree, not HEAD's.

A hand 'git checkout HEAD -- <file>' in /home/mandrake/rm/dispatch to 'cure' an overlaid older blob is put back by the next sync within a minute and parked as a hand (rm-dirty-parked-hand-*): never restore there by hand. Measured 2026-12-07 02:06Z.

Filed 2026-12-06 (RIMMANDRAKE_ROUTE_LIST_TICKETS_TO_GEMINI_CLAUDE_KEEPS_MOD_BUILDS), the same trap seen from the ticket lane:
A landed change to ticket-lane code reaches the timers only after the tip check moves the verified pointer past it: the tick's clone /home/mandrake/rm/dispatch runs the verified overlay (verified_pointer.py sync), not its HEAD, and its HEAD can sit far behind (134 commits, seat_sync REFUSED on one overlapping dirty file) while the overlay is current. To know when a change runs, read tip_check.py show (pointer) and grep the dispatch clone's working file, not git log there. Measured 2026-12-05: landed 11:33 PM PST, pointer passed it 11:56 PM, first tick on it 12:05 AM.

Measured again 2026-12-06: fix 1bce2a1fdc landed 10:26 AM PST, the pointer took it at 11:26 AM, and in that hour the old code stopped UtilityCreatures and GimmeSomeSlack. Before you judge live tick behaviour after a fix, check that the pointer (verified_pointer.py show) holds your sha.

Seen again 2026-12-07: git status in /home/mandrake/rm/dispatch lists every commit past the pointer as a modified file (HEAD follows origin/main, the files stay at the pointer), and a new subcommand a unit calls fails there (argparse: invalid choice) until the pointer passes the commit. Do not read those files as a broken sync.

Seen again 2026-12-10: a testq submit from SteveDesktop forwards to ~/rm/dispatch and is REFUSED with the old route's reason until the overlay is re-laid past the fix; a tip-check round with UNMEASURED checks leaves the pointer where it was (reading.json moved: False). Grep the dispatch tree for the change before resubmitting.

A list item's cmd: check that names a pipeline tool newer than the verified pointer reads 'can't open file' in the lane's clone rm/dispatch (a runner clone): the tool is absent there by design until the tip check moves the pointer past the tool's commit. Read verified_pointer.py show on that clone before repairing the check.

Same cause reaches list-item outcome checks: a check cmd:python3 <pipeline tool> reads 'could not look' (file not found) in the lane while the runner clone's verified pointer predates the tool. Read verified_pointer.py show and tip-check/reading.json first; if only the pointer lags and its named breaks pass on main, repair nothing and check whether the need already holds on origin/main (2026-12-10: visit_fix_reads.py at 55753b6c06, pointer b8c434fe053d).

The same lag also blinds the lane's outcome checks: a check whose tool landed after the pointer prints 'No such file' in /home/mandrake/rm/dispatch (git status there shows the tool as D) and reads could-not-look for ticks on end, while the same check holds in a fresh clone. Test 'git merge-base --is-ancestor <tool's add commit> <pointer sha>' before repairing the check.

A list-effect check of the form cmd:python3 <tool> reads exit 2 'No such file' in ~/rm/dispatch on Archmagi when <tool> is newer than the verified pointer: 'verified_pointer.py show' lists the tool as '(held absent)'. The check itself is sound; read it in a clone level with origin/main, and the lane sees it once the tip check moves the pointer.

The same pointer holds a newly landed file ABSENT in the runner clone: a check naming it exits 2 'can't open file' there although the check is sound. Since 0316bd6148 list_dispatch reads such a row system_wait (verified_pointer.held_absent); verified_pointer.py show lists the path '(held absent)'.

Cross-machine case: a new whole_jobs.py command that SteveDesktop asks of Archmagi over ssh (whole_jobs.request runs 'cd ~/rm/dispatch && python3 whole_jobs.py <cmd>') answers 'invalid choice' until the pointer passes its commit, while git log there already shows the commit (HEAD moves, the file stays overlaid). Read verified_pointer.py show before calling it a defect; record the ssh leg UNRUN with its command.

To read a pipeline fix's effect on Archmagi's real installs before the verified pointer passes it, run HEAD's file from a scratch copy (git show <sha>:<path>, loaded with importlib and its REPO set to ~/rm/dispatch) against that clone, read-only (FlowWorks visit 3, 2026-12-10: build_match read 62 of 62 count this way).

Such a held-back clone shows many tracked files as ' M' while HEAD holds newer code: that is the verified overlay (.git/rm-verified-overlay.json), not lost edits. Never check those files out. The red that holds it: journalctl --user -u rm-tip-check.service.
item: RIMMANDRAKE_ROUTE_LIST_TICKETS_TO_GEMINI_CLAUDE_KEEPS_MOD_BUILDS
item: OPS_TESTQ_UNSTICK_ECPK_LZZW
home: skills/clone-landing-commits/SKILL.md
home: skills/using-rimflow/references/traps.md
