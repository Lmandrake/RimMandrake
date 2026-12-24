A test helper DLL with a mistake needs no game restart: build it under another assembly name, copy it beside the mod, and call jawa/static_call System.Reflection.Assembly LoadFrom <path>; its static methods answer at once (Steve3, 2026-12-24). A GameComponent in it must be added to Current.Game.components by hand. The usual mistake: static_call cuts args at every '|', so a one-string helper must part its fields with '/' and ';'.
item: RIMMANDRAKE_ROLLING_DROIDS_AND_MECHANOIDS_LEAVE_WHEEL_AND
home: skills/rimbridge
