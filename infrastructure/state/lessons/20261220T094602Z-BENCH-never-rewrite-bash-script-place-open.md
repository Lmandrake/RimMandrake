Never rewrite a bash script in place (open(p,'w'), > redirect) while a loop runs it: bash reads its script as it goes, so a truncated file breaks the running loop. Write a temp file and rename it over the old one (os.replace): the running bash keeps the old inode. Used 2026-12-20 for ~/hansolo/harness/solo_loop.sh and window_loop.sh with live HanSolo loops running.
item: RIMMANDRAKE_BUILD_HANSOLO_LEARNING_LOOP_POINTER_NOT_READ
home: skills/rimworld-modding/references/project-engine-facts.md
