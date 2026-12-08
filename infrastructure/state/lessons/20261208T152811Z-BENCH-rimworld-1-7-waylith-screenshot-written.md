On RimWorld 1.7 (Waylith) a screenshot is written only from a rendered frame. A window that does not present (minimized, session locked, console display off with the render guard off, cloaked on another virtual desktop) still runs Root.Update at 60/s but renders nothing, so rimworld/screenshot_cell_rect times out. rimbridge_client now appends jawa/render_state's reading and the reason to that timeout: read the message before you suspect the path or the mod.
item: RIMMANDRAKE_FIX_STEVE_TWO_SCREENSHOT_NEVER_WRITTEN_ON_WAYLITH
home: skills/rimbridge/references/traps/camera.md
