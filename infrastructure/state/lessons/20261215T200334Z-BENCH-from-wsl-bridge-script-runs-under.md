From WSL a bridge script runs under python.exe "$(wslpath -w script)" with only RM_GAME_INSTANCE exported; setting WSLENV yourself drops RM_DATA_ROOT and the rest it already carries.
