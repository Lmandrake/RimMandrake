# Polish beside the page `boundary.md` (level an idle role clone)

Lines here are not tickets. The next Work Bundle that changes the named file takes the line, does it, and removes it.

- `src/RimMandrake/rimflow/role_launch.py` `level_idle_clone`: a dry `dispatcher.py tick` (no `--apply`) also runs
  `role_clones.sync` on an idle Designer clone that is behind, because the call sits in `decide_roles` and is not gated
  on apply. The run-now path gates its own levelling on `--apply` (`level_for_concept`). No harm is known: `./sync` moves
  a clone only when that is safe, and the next apply tick does the same sync.
- `src/RimMandrake/rimflow/role_launch.py` `level_idle_clone`: the DesignerCodex row also has `stage_machine:
  designer_stage`, so the tick levels the DesignerCodex clone too. The orphan sweep never reads that clone
  (`designer_stage.designer_clone` takes the first `designer_stage` row, the Designer). The sync does nothing for the
  sweep, and it does no harm.
- not handled: `role_launch.level_idle_clone` compares and syncs a role clone folder that is still being cloned
  (`make_in_background`), and raises one false `clone_level` alarm (fresh read, 2026-11-29).
