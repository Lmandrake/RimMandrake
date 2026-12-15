get_camera_state's viewRect counts the partial cells at both edges and can read the previous zoom just after a zoom change. On a 1028x720 window at rootSize 22.5 it read 67-68 x 47-48, but rimworld/screenshot_cell_rect took only 64 x 45; a plan sized from the raw viewRect was refused and voided the look. Clamp the height at 2 x rootSize (play_zoom.Calibration.learn).
item: RIMMANDRAKE_WALK_EVERY_LIVE_SCENE_OF_LEANING_SCRUB_AS_THE
home: skills/rimbridge
