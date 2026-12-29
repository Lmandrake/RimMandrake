<!-- status: live -->
# design/ — designs, rules and the Truestore

`design/truestore/INDEX.md` leads to what is true in the game and world. `./lore "<question>"` finds its facts and his words.
Facts are records in `design/truestore/facts/`; change them through `./lore fact add`, `replace` or `drop`, never by editing a printed page.

`design/INDEX.md` is the generated directory roster (`src/RimMandrake/Utils/doc_roster.py`).
The current build boundaries and open proposals live beside the truth pages. A design is intent; a running observation belongs in `observed/` or `deployed/`.

The shipping tiers are RimMandrake for reusable mechanics, RimStarWars for reusable Star Wars content, and RimUtinni for this campaign.
The grammar is `design/NAMING_SCHEME_PLAN.md`; the shipping allocation is `src/big_mods.json` and `design/MOD_CONSOLIDATION_PLAN.md`.
Legacy `design/Jawa/` paths do not create a shipping tier.

Measurements belong in `observed/`, outside-mod operating knowledge in `vendor/wisdom/`, and external material in `research/`.
New unbound concepts go to `design/pre_design_concepts/`; an existing mod's later capabilities go to its next-version list.
