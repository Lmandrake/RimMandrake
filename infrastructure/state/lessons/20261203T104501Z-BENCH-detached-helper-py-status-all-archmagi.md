detached_helper.py status --all on Archmagi lists only the runs that Archmagi launched (its own records, launches with --host included). A run that SteveDesktop's own lane started is absent, so an empty status line is no proof that a ticket has no live run. Check SteveDesktop too: ssh mandrake@stevedesktop-wsl 'systemctl --user list-units --all | grep <item slug>'. Seen 2026-12-03 on RIMMANDRAKE_CARRY_CONTROL_COPY_BY_GIT_TO_WORK_DESKTOP.
item: RIMMANDRAKE_CLOSE_RETURNED_WHOLE_ITEMS_STILL_OPEN_THIRTY_SEVEN
home: skills/using-rimflow/references/traps.md
