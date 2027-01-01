Where three bridge answers keep their value: jawa/letter_list gives label, defName, tick and targets but no letter text (rimworld/list_letters gives the text); jawa/research_progress and jawa/research_availability keep the project's numbers under `result`, not under `project`; jawa/spawn_pawn keeps the new pawn's id at `pawns[0].id`. A script that guesses these dies on a KeyError after the load.
item: RIMMANDRAKE_BUILD_THE_FAST_CURVE_OF_THE_RESEARCH_THAT_THE
home: skills/rimbridge/SKILL.md
