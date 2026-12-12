A live scene in which a colonist finishes a research project at a bench stops the game clock: vanilla ResearchManager.FinishProject opens a research-finished letter (Verse.Dialog_NodeTree) that pauses the game until OK, and on a quiet range every later run then reads 'force-paused'. Close it as the player would (jawa/window_list_close typeName=Dialog_NodeTree) only when the project reads finished; scene_modcheck.close_pausing_windows closes any pausing window a read left open.
item: RIMMANDRAKE_PORT_WRECKEDMACHINES_SCENES_ONTO_QUIET_RANGE
home: skills/rimbridge
