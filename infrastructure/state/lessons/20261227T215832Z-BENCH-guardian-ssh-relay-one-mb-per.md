A bulk copy between Archmagi and Guardian over the ssh name stevedesktop-wsl goes through the Tailscale relay in Los Angeles at about 1 MB/s (12 MB in 12.0 s; 'tailscale ping stevedesktop-wsl' says 'direct connection not established', Dec 27 2026). The same machine's Windows ssh server under the name stevedesktop-lan sent 16.5 MB in 4.6 s. Before you copy more than about 50 MB, look for a copy that the receiving machine already holds, and move only the files that differ.
item: RIMMANDRAKE_FETCH_ONLY_CHANGED_FILES_WHEN_A_WALK_MOVES_HERE
home: infrastructure/stevedesktop/RUNBOOK.md
