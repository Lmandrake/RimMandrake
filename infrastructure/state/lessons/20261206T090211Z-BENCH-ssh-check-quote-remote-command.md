A cmd: outcome check that runs a command on another machine over ssh must single-quote the remote command: unquoted, $(stat ...) and $(date ...) expand on the calling machine (SteveDesktop has no Archmagi D: files) and the check reads a false 'fails'. Seen in rimflow shape LIVE_RESTORE_RM_MATURATION_DISPATCH, 2026-12-06.
item: LIVE_RESTORE_RM_MATURATION_DISPATCH
