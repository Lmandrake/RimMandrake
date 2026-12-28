# FlowWorks: the missing pictures, drawn on December 28, 2026

- `out/`: 94 finished files. Lay `out/` over the mod's `Textures` folder. Nothing here is installed, so the art ledger holds no install of it. 91 are new. Three are the pictures that the owner kept on October 23, 2026 (Scrapper bleed well and the two Scrapper pipe adapters), put in the new place unchanged.
- `waiting_for_his_pick/`: the new design of those three. They go in only when he picks them on the pick sheet.
- `was_in_the_mod/`: the pictures of FlowWorks 0.5.1 that stand on the pick sheet.
- `pick_sheet.json` and `scripts/pick_sheet.py`: the pick sheet. To build it, from the top of a clone: `python3 src/RimMandrake/FlowWorks/art_source/MissingPictures_2026-12-28/scripts/pick_sheet.py`, then `python3 src/RimMandrake/Utils/art/art_sheet.py --textures src/RimMandrake/FlowWorks/art_source/MissingPictures_2026-12-28/pick_sheet.json --name flowworks_new_designs --label "FlowWorks: new design or the old one?"`.
- `index.json`: for each picture, the art request that drew it, its file, its size and the squares it covers.
- `judge/`: what the judge was asked and what it answered. A picture with two answers: the later letter counts (I2 after I, I after F and E, D3 after D, B3 after B).
- `scripts/`: how a drawing became a finished file (`all.sh` runs them in order in the art folder `D:\ClaudeWork\rimmandrake\art\flowworks-pictures-2026-12-28`), and the requests (`rows.py` to `rows10.py`).

The list of every picture a player sees is in the HanSolo folder, `concepts/FlowWorks/art/LIST.md`. How to install these files is in the letter to the builder in the FlowWorks inbox.
