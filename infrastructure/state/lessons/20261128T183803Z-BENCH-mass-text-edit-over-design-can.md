A mass text edit over design/ can touch an old art review deck (design/Jawa/worldbuilding/review/round2/fauna_review_deck.html): the pre-commit hook refuses any HTML that embeds game art without a scaled-review-gate stamp, even for a one-word edit. Treat such decks as records and leave them out of the edit. After publish refuses, the edits stay staged: restore a file with git checkout HEAD -- <path>, because a plain git checkout -- <path> takes the staged copy.
item: RIMMANDRAKE_DELETE_OLD_BIOME_DESIGN_FILES_HIS_CARD_SAYS_NOW
home: skills/rimworld-review-sheets/references/traps.md
