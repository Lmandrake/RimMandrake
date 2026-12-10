# Polish: mod_next (a record; nobody takes lines from it)

- The steward still writes `**Waiting on:**` and `**Next:**` lines in each journal. Since this page, no program reads
  them; they are history only.
- `maturation.gate_step` costs about a minute at the owner's walk (FlowWorks 64 s, measured 2026-11-22; most of it in
  `build_match.check_visit` -> `rerun_relation.relate`). `next_for(gate=False)` avoids it for the page and `pipe why`.
- `maturation.next_step` of FlowWorks (in_game) took 116 s on 2026-11-23 at load 7.5 (4379 subprocess runs, 9114 stats); the boundary page says 64 s on 2026-11-22.
