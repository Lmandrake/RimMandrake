A line-based edit of ModsConfig.xml can empty the whole mod list. modset_builder.py writes <activeMods> on one line, so sed '/mandrake.rm.hugethings/d' deleted every mod; the game then started on the DLCs alone, with no bridge, and the start step waited 18 minutes for an answer that could not come (Steve1, 2026-12-25). Take one <li> out by its text (s#<li>ID</li>##), never the line, and read activeMods back with an XML parser before the start.
item: NONE
home: rimworld-deploy
