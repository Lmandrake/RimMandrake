A rimflow note written without --publish in a role clone (roles/Operations) stays uncommitted, and bare ledger_sync.py reads /home/mandrake/rm/<seat>, not the role clone, so it reports the wrong lines missing. Pass --publish on every role-run note, or rescue with ledger_sync.py --seat <SEAT> --seat-clone <role clone> --apply.
home: skills/using-rimflow/SKILL.md
