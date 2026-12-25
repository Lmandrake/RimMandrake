A patch made in a scratch repo with 'git add -N <folder>' and then 'git diff --binary' leaves out every deleted file: git add -N stages the deletion, and git diff prints only what is not staged. The patch then applies cleanly, land_fix.py lands it, and the old def lives on beside the new one. Make the patch with 'git add <folder>' and 'git diff --cached --binary', and compare its list of files with 'git status --short'.
item: RIMMANDRAKE_SETTLE_THREE_THINGS_THAT_TWO_MODS_EACH_DEFINE
home: infrastructure/state/facts/tool_traps.md
