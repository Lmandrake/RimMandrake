Before you remove a folder or a link that old paths still reach, grep the ledger's live lines for reading= paths under it; a closed item cannot change its live line, so each such path needs a MOVED_READINGS entry in deadman_check.py, or the next deadman pass reads it absent and files an outage (LIVE_RESTORE_TIMER_GUARD, after 21f6576f92 removed ~/rm/relentless).
item: LIVE_RESTORE_TIMER_GUARD
home: src/RimMandrake/Utils/deadman_check.py
