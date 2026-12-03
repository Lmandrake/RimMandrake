# Polish: scale_panel.py and its neighbours

- `src/RimMandrake/Utils/art/scale_panel.py` hard-wires `VANILLA_TEX` to the Archmagi path `/mnt/d/Luke/dev/RimMandrake/observed/inventory/bundle_textures/ludeon.rimworld.core`; read `$RM_VANILLA_TEX` first, as `FlowWorks/Tools/fw_gate_lift.py` does. risk: on SteveDesktop every `render_panel` (fauna_spec build, a catch spec) dies with FileNotFoundError on Naked_Male_south.png (seen 2026-12-02, run of MURRINCATCH_REDRAW_KEPT_BUT_OUTSHONE; the five files are in /mnt/d/ClaudeWork/scratch/c5a/vanilla_core there).
