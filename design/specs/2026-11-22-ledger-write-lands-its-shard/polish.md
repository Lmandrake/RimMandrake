# Polish: a rimflow write lands the paths it wrote (a record; nobody takes lines from it)

- `skills/using-rimflow/SKILL.md` and `references/traps.md` say that the owner flags write OWNER.jsonl, to commit by hand. Skills are edited only in curation sessions.
- `publish.py` `carried_prose_moves` still re-adds a closed item's prose move when a shard is published by hand or by
  the detached finish step. It stays: those publishers did not make the write, so they have no record of it.
- `selftest_no_bare_cuts.py` is red on origin/main with 154 bare cuts in other files (none in this component).
- `maturation.py`'s steward section says "commit and publish it [OWNER.jsonl] too". True; pointing it at `--publish` changes
  the calibrated `maturation_advance` brief hash, so it waits for that brief's next calibration.
