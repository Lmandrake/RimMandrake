A script that drives a game through G.use_game() must import maptable's cli and edits BEFORE the call to use_game: use_game puts the rimflow folder, which has its own cli.py, in front of sys.path, and 'import cli' after it loads the ledger tool instead of the map table (cost: an AttributeError deep in a live run, one game load lost).
item: RIMMANDRAKE_WORLD_MAP_REGION_NAMES_BY_FABLE_NEW_NAMES_FROM
home: skills/rimbridge
