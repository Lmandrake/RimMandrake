## spec

The offline report-card capture fixture passes a foreign game name to the production
game-name parser on SteveDesktop. Use a local second game name in the fixture and
keep the assertion that the bridge receives instance b. Keep the bridge and model
calls simulated.

## refs

file: src/RimMandrake/rimflow/selftest_report_cards.py

## verify

`env RM_HOST=stevedesktop python3 src/RimMandrake/rimflow/selftest_report_cards.py`

## criteria

The command exits 0 on SteveDesktop and still checks the capture's build, tick,
contents, fence and single bridge connection.
