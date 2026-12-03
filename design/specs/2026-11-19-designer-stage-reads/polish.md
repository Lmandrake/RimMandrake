# Polish: designer stage (fresh read of designer_stage.py, 2026-11-28; none reached by ordinary operation)

- designer_stage.py owner_uncited: returns None for an item-less concept even when the shard is readable (the page
  says [] when read). risk: owner_feed hashes None as None and [] as a value, so the change moves the frozen "owner"
  input of every accepted stage of an item-less concept and reopens those stages.
