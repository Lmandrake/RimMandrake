`claude auth status` and `claude-account status` read a file: they say loggedIn true / ok for a vault whose token refresh fails. A login is proven only by a use after its access token ran out (`claude-account warm <acct>`: renewed or failed-auth). Before a new sign-in, look in the vault for a link that leads nowhere (`find ~/.claude-accounts/<acct> -maxdepth 1 -xtype l`): on 2026-12-31 a dangling .oauth_refresh.lock on Guardian made a good login answer 401 for 2 hours.
distinct: that one is about two copies of one token; this is about a status that reads a file and a dangling refresh lock
item: NONE
home: skills/rimflow-operations/SKILL.md
