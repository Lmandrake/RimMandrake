jawa/read_paths refuses any path that calls a method (PATH_CALLS_METHOD), so glowGrid.GroundGlowAt(...) never reads; use jawa/glow_at cells=x,z. On the fixed-sun planet the sky still follows each tile's local clock, so a scene that needs light must pick a tile at local day (DirectSun visit 1).
item: RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_ACCEPTANCE_VISIT_ONE
