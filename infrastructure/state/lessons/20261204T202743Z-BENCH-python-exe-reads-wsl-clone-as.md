python.exe reads a WSL clone as \\wsl.localhost\..., so a long clone name can push a deep repo file past Windows MAX_PATH (260): a tree walk under python.exe must use an extended-length path (\\?\UNC\), as game_defs.long_path does.
item: RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_ONE
home: skills/rimbridge
