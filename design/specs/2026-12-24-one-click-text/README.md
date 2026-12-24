# The one-click texts of 2026-12-24: the census and the list of changed lines

Design Version: this folder is a record, not a design. The rule that the texts follow is HanSolo
`field_guide/one_click_text.md`; the static check is HanSolo `harness/run_tools/one_click_check.py`.

The user ordered at the Stillsand 0.2.0 walk (2026-12-24, 10:00 AM and 10:07 AM PST) that the text of one click on a
thing says what a person standing there senses, and that the breakdown goes to the information card. Direct line
RIMMANDRAKE_EVERY_CREATURE_S_ONE_CLICK_TEXT_SAYS_WHAT_A carried the order out. The big text pass of the whole game
starts from the two lists here.

| file | what it holds |
|---|---|
| `census.jsonl` | One row for each inspect-text site that was read, before any mend: `mod`, `thing`, `site` (file and method), `present` (the text then), `lines`, `numbers`, `verdict` (MEND or KEEP), `wrong` (what a first-time player meets), `states` (the new one-click text for each state), `to_card` (what moves to the card). |
| `changed_lines.jsonl` | One row for each text that was written: `mod`, `thing`, `where` (file and key), `kind` (`pane`, `card_row`, `description`, `label`), `state`, `old`, `new`, `unit` (the helper unit that wrote it). Sorted by mod. |
| `counts.md` | The count of changed texts for each mod and kind. |

What a reader must know:

- A row of `changed_lines.jsonl` says what was written, not that the text is in the game. The texts of the shared
  RimMandrake mods are on `origin/main`. For a HanSolo run, the text was landed in the run folder when no builder was
  at work, and was handed to the builder as a patch in the run's `inbox/` (`*_one_click_texts*.patch`) otherwise.
  Whether a builder applied its patch is read in that run folder, not here.
- An `old` that is empty means a new text (a card row, or a state that had no line).
- The census read the newest builder run of each mod on Archmagi and Guardian on 2026-12-24. A mod made later is not
  in it.
