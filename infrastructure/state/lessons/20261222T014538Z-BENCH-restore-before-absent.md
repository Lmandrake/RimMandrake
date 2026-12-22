A deploy script that backs up a mod folder as <Mod>_before must check for a <Mod>_before_absent marker first: a second deploy otherwise saves the script's own copy as 'before', and restore puts the test mod back instead of removing it (happened on Steve2, Pyrelands ash line).
item: RIMMANDRAKE_PILE_PYRELANDS_ASH_LIKE_MOVINGDUNES_SAND
home: skills/rimworld-deploy
