A HanSolo text draft must take each row's old text from the mod file at the moment the draft is built, and diff again before the commit: harness/text_pass.py check --apply (another worker's reader) rewrites the texts of a run's mod while a writer is drafting. In Lantern Deeps the reader changed 29 texts during one drafting pass, and a draft row whose old text no longer stands in the file is dropped silently by apply_drafts.
item: RIMMANDRAKE_PLAYER_TEXT_OF_THE_BIOMES_THAT_WAIT_FOR_A
home: NONE
