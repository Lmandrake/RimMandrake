A bracket expression in grep -E (POSIX ERE) takes no escapes: [^<>\r\n] excludes the letters r and n and the backslash, not CR and LF, so a token grep silently loses every token holding r or n. grep reads line by line: leave the line ends out of the bracket. Measured 2026-11-29 on maturation._named_in_repo: the first one-pass pattern found 0 of a name the old search found.
item: RIMMANDRAKE_DEPLOY_SMALL_LIST_MODS_BEFORE_VISIT_ASH_FIX_NEVER_REACHED_GAME
home: skills/git-efficiency
