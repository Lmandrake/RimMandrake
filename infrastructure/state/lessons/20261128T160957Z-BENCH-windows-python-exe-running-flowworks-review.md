Windows python.exe running FlowWorks review_map.py --build from a WSL ext4 clone spends about 19 minutes in derive() before its first print, with 0 CPU on the WSL side, so waitalive's default 10-minute silence reads HUNG on a healthy run. Pass --silence 2400 (and python.exe -u) for a review_map build; a HUNG verdict there is not evidence of a hang.
item: RIMMANDRAKE_FIX_FLOWWORKS_REVIEW_MAP_THREE_TICKETS_ONE_TOOL
home: skills/rimworld-load-round or the review_map.py docstring
