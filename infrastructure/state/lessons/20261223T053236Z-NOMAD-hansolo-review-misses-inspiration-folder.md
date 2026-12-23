HanSolo steward: mk_review_next.sh copies only concept/*.md, so a builder's concept/inspiration/ folder (the owner's old design pages, opened to builders 2026-12-22) does not reach the review run. After the script, run cp -R <builder>/concept/inspiration <review>/concept/ before fleet.py start. Also: from the Nomad Mac, stevedesktop-wsl does not resolve; reach Guardian as ssh archmagi 'ssh stevedesktop-wsl ...'.
item: NONE
home: D:\ClaudeWork\hansolo\steward_scripts\mk_review_next.sh
