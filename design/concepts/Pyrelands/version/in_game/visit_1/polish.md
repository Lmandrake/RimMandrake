# Pyrelands 0.2.0 in-game visit 1: polish and records

- record: P_gate removed from version/test_table.json (entry, and from inv_settings_gate's supports). It decided no bar. It
  read `get_ShellPresent` and `get_ShellOn` of PyrelandsMechanicsGate, which 0.2.0 removed (474c9d6807, bar
  mechanics_switch_plain_no_biome: the gate is `pyrelandsEnabled` alone), so it read UNMEASURED on Steve2 and on ArchSmall
  ("no bool from present"). The gate's 0.2.0 behaviour is decided offline (T_CONDITIONS_NOT_BIOME_OFFLINE) and in game by
  sc_fire_sense (fire_sense_gate_off_control, fire_sense_roster_toggle_off). gate_live_proof.py stays: record.json cites it.
