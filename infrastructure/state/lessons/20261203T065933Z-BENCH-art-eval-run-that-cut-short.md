An art_eval run that is cut short can leave ACCEPT decisions in runs/<run>/decisions.jsonl with no delegated verdict file, because write_delegated runs at the end of the run; species_heads_redraw install then skips that set with one line. Look for a missing summary.md in the run folder; write the file from the decision record with runner.write_delegated.
item: SPECIES_HEADS_REDRAW_GREY_FOR_TINT
