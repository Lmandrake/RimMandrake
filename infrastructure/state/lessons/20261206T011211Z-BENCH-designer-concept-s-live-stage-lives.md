A Designer concept's live stage lives in the Designer's own clone (/home/mandrake/rm/roles/Designer/design/concepts/<Mod>/stage.json) until a harvest lands it on origin. Run designer_stage.py status with that clone as cwd. Run from a helper clone, it reads the clone's frozen copy and shows stage 0 ready long after the Designer has moved on, so a watcher there never sees the change.
item: RIMMANDRAKE_DESIGN_UTILITY_CREATURES_FIRST_TOUCH_TWO_ANIMALS
home: skills/using-rimflow/SKILL.md
