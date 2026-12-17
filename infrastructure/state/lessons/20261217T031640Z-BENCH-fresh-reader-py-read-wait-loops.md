fresh_reader.py read --wait loops on 'COULD NOT LOOK' when the read is already sealed and only its repair is blocked: the repair goes back to the sealing provider (repair_sealed), and Codex past its leave line refuses it until reset (88 h on 2026-12-16). Read /mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/<sha>/*.json first: a record there means the read happened; the fixer can make the sealed repair itself, test first.

Seen again 2026-12-17 on 394a34d88128 (Codex 8%, reset 79 h away); the fixer made the sealed repair itself, test first. Also: ./acct status on SteveDesktop showed an 88 h-old frame.json codex row as 'measured, 11 min old' until 5d69756b37; read Codex's real level with ./acct can-use codex.
item: RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_THIN_BODY_SOIL
