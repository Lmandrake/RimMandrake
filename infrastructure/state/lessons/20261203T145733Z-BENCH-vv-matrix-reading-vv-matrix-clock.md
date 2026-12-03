The vv matrix reading (vv_matrix_clock.reading_path, agent storage vv_matrix/last.json) exists only on Archmagi, where rm-vv-matrix.timer runs. On SteveDesktop the item check of OPS_VV_MATRIX_REPAIR_VAHX reads UNMEASURED (FileNotFoundError), which is no finding about the matrix: read it on Archmagi with ssh mandrake@archmagi-wsl 'cd ~/rm/bench && python3 -c ...ops_watch.vv_matrix_reading()'.
item: OPS_VV_MATRIX_REPAIR_VAHX
home: infrastructure/state/facts/instrument_traps.md
