rimflow note --publish writes the note event before it publishes, so retrying the whole command after a network refusal appends a duplicate note each time (w3 waste read 87, 2026-12-16: three identical notes). After 'WRITTEN, NOT PUBLISHED', retry only the landing (macpublish.sh --ledger or the ./publish line it prints), never the note command.
home: NONE
