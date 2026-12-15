# Card: commanding the pipeline

Read this card before you use `./pipe`, lift a hold, open a fast add, set goals, decide a cut or act on the pipeline
by hand, and when a gate refuses your act. The rules: `CLAUDE.md` §No mod runs forward on a broken pipeline, §Biome mods on holdᴸ; Pyrelandsᴸ is the only biome mod that advances,
§There are several live games and `design/RimMandrake/standing_rulings.md` §One control store and `pipe`.

## The controls
One store holds the controls. Each launch reads it when it starts, so an act binds at once. Each write takes `--why`
(`--owner-said` for the user's words) and prints its undo. `./pipe --help` lists the verbs. These need care:
- `./pipe off|on <all|Mod|stage:S|item:ID|family:F|game:G> --why "..."`: new starts stop; live runs go on. `on` never
  lifts the user's hold.
- `./pipe stop <scope|unit> --at-easy-spot|--write-now|--kill --why "..."`. Always name the stop mode. Without `--end`,
  a fresh run carries the work on from its LEFT OPEN note when the cause is gone. A kill is never carried on.
- `./pipe void <run> --why "..."`: the run spends no trial or look. `./pipe grant <Mod> look +1 --owner-said "..."`.
- `./pipe bundle <ID> <ID>... --why "..."`: two or more hand tickets of one home go as one work bundle.
- The code review pause: `python3 src/RimMandrake/rimflow/list_dispatch.py pause off|on --why "..."` (land it with
  `./publish`).
- A fast add: `python3 src/RimMandrake/rimflow/fast_add.py open <Mod> --owner-said "<his words>" --design-file <F>`.
- A required fix of a real failure in a mod that is off or not advancing is yours to land. Never card the user for it.
  Launch it with `--ordered-fix "<why>"` (by hand: `./tweak --ordered`, `fresh_reader.py read --ordered`). The stop
  stays.
- Your lift of a hold: `python3 src/RimMandrake/rimflow/mod_owner_hold.py lift <Mod> --per-ruling
  RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE --why "..."`. This window only. A lifted mod still waits for
  its readiness list to read READY.
- What starts next: `python3 src/RimMandrake/rimflow/maturation_dispatch.py next --within 30m`.

## A ban he states
When the user states a ban or a limitation, record it as a Temporary Stop in the same turn: `./pipe off <target...>
--why "<his intention>" --what "<what it bans>" --until "<the event or date he expects it to end>" [--ages-out <Nd|Nh|
date> when he says how long] --owner-said "<his words>"`. The template prints with each part you did not give marked
`MISSING: ask him once`; ask him once for those parts, then write `./pipe off` again with them (it replaces the stop).
A hold under a long-standing rule is `--standing "<the rule>"`, never a Temporary Stop. Fewer mods at once is never a
stop: `./pipe set mod_pipeline.mods_at_once N --why "<load, health, difficulty, game needs>"`. Each age-out lift is one
`TEMPORARY STOP AGED OUT` line in your log: read it and ask him whether the ban still stands.
Enforced by: `src/RimMandrake/rimflow/temporary_stop.py`

## Hand acts
A run that you launch by hand is outside the gates. Before the launch, read `report_cards.py show <Mod>` and
`report_cards.py live-gate <Mod>`, and put each refusal in the brief. Each hand act on the pipeline (a ceiling
release, a `clear`, a coverage release, a stage move, a close of an item that the tick launched, a settings edit)
owes an item within a day that builds your judgement into the pipeline: name it in the `--why`, or run
`python3 src/RimMandrake/rimflow/maturation_hands.py fold <act> --item <ID>`.

## Goals and cuts
- Write the goals with the user in `infrastructure/state/CONDUCTOR_GOALS.md`: the newest block on top with its date; one
  line per goal that names the mod or outcome and the week; the user's order of priority, highest first. Delete a goal that
  the user drops. Order your own lane from the goals.
- You never trim, defer or shrink true work to save anything. A drop for test 1 is not a trim.
- Operations files an item when a goal's work does not fit before a date. You decide the cut; the user's goal order binds.
  Close that item with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<the cut and why>"`.
- A move to a mod's Polish list, and current or next Design Version, is your call at filing.

## After a major system event
A change to how builds are judged, charged or gated, an outage, or a finding that items spent on nothing: sweep each
waiting item with workers. Class each one DONE (close), DUPLICATE or STALE (supersede or drop), DEAD (drop), CANNOT
SUCCEED (hold), CHURNING (3 or more returns that the work caused: hold, with what unsticks it), NOT WORTH THE TOUCH
(drop, `not worth the touch: <why>`) or KEEP. End a dead ticket of any seat on sight, with its proof.

The Dispatcher decides when a role runs. Propose a schedule change as a control store setting (`./pipe settings` lists the `role_schedule.*` names; `./pipe set` changes one).
