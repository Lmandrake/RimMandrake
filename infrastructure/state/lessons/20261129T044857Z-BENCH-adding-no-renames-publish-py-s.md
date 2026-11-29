Adding --no-renames to publish.py's door change set (_changed_since_origin) makes a close's prose move (items/X.md -> items/closed/X.md) name its old path, and text_only() then reads the close as a text change: selftest_treecheck_slots a-close-publish-passes-held-slots goes red. Pass rename halves to the consumer that needs them (narrow_by_reads -> door_reads.relation listed=) instead of widening the shared change set.
item: RIMMANDRAKE_NARROW_DOOR_UNSEEN_READS_SIXTY_EIGHT_RECORDS_TWENTY_KINDS
home: design/specs/2026-11-26-door-reads/boundary.md
