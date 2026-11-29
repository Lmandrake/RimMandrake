The era gate (selftest_retired_era_gone.py, via src/RimMandrake/rimflow/era_text.py) reads every design/specs .md line and refuses a bare "foundry" even when the line quotes a biome's lore, such as TheForge's "foundry remains". design/concepts is exempt, but a page that copies bar sentences out of it is not. Put copied bar sentences in double quotes: the gate reads a double-quoted span as a quote, and the page publishes the first time.

A lesson file is in the era gate's scope too: this lesson's own single-quoted retired word turned selftest_retired_era_gone red on origin/main and refused every ./publish until its quotes became double quotes.
item: RIMMANDRAKE_RULE_LONG_PLAY_BARS_TWENTY_ARE_CLEANSED
home: skills/using-rimflow/references/traps.md
