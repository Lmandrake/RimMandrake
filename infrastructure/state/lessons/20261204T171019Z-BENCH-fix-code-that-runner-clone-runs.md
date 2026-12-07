A fix to code that a runner clone runs (ops_watch, the ticks in ~/rm/dispatch on Archmagi) is not live when ./publish lands it: the runner runs the code of the last-verified pointer (verified_pointer.py show), which moves only when the tip check passes the range. Read the pointer before you call an ops fix running, and shape the item with a check on the pointer, not on origin/main.

The exception: the overlay (verified_pointer.lay) never overlays a path that the pointer lacks, so a NEW file runs at HEAD's bytes until the tip check passes it. A tool that a runner clone needs while the pointer is held on a red must be a new file; an edit to an existing file stays at the pointer's old bytes. Seen: pointer_pull.py ran on SteveDesktop while Archmagi's pointer was held at 71ef9bfad96d on four reds (2026-12-04).

While an ops fix is not live on a runner clone, read ~/rm/tip-check/state.json new_reds and repair that red: one red holds every pipeline fix, not only its own.

Dirty files in a runner clone that equal an older commit of themselves can be the overlay: read .git/rm-verified-overlay.json before you call them stale or flipped (RIMMANDRAKE_STOP_DISPATCH_CLONE_FLIPPING_FILES_TO_OLD_BYTES was filed on the overlay).

The overlay also makes 'git diff HEAD' in ~/rm/dispatch show dozens of files as reversed recent landings (exact blobs of the pointer commit). That is the overlay, not a stale or broken tree; .git/rm-verified-overlay.json lists each path (2026-12-05: one run lost about an hour on the false theory).

A runner clone file that verified_pointer lists under hand is never replaced by later syncs. On 2026-12-05 the pre-1cf518bfbd seat_sync merged an incoming commit's delta into a held runner file (codebase_now.py), which gave bytes of no commit, and the overlay then kept them as a hand edit. Read verified_pointer.py show (runners: hand) after a runner runs stale code; repair by writing the pointer's bytes (git show <pointer>:<path>) after a backup.

The tick's own form-repair loop fell into this: a repair run's end let the mod act on the pointer's older code, so the refused act was resent and cost a second repair (Graffiti, 2026-12-05). The tick now reads its running commit (maturation_dispatch.running_code) and waits for it to hold the repair's tip; its code stamp cfg["_code"] is that commit's tree, not HEAD's.

A hand 'git checkout HEAD -- <file>' in /home/mandrake/rm/dispatch to 'cure' an overlaid older blob is put back by the next sync within a minute and parked as a hand (rm-dirty-parked-hand-*): never restore there by hand. Measured 2026-12-07 02:06Z.
item: OPS_TESTQ_UNSTICK_ECPK_LZZW
home: skills/using-rimflow/references/traps.md
