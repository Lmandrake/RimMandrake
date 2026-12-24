A fix on origin/main is not yet live in /home/mandrake/rm/dispatch: that runner clone's HEAD holds the new commit while its files stay at the last tip-checked code (verified_pointer.py). git merge-base on HEAD says yes too early. Check the file itself, or 'python3 src/RimMandrake/Utils/verified_pointer.py show', before you say that a pipeline fix is live.
home: skills/rimflow-operations/SKILL.md
