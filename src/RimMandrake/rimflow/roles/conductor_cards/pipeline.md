# Card: commanding the pipeline

Read this card before you use `./pipe`, lift a hold, open a fast add, set goals, decide a cut or act on the pipeline
by hand. The rules: `CLAUDE.md` §No mod runs forward on a broken pipeline, §Six biome mods are held by the owner,
§There are several live games and `design/RimMandrake/standing_rulings.md` §One control store and `pipe`.

## The controls
One store holds the controls (`~/.local/state/rimmandrake/control/control.db`). Each launch reads it when it starts, so
an act binds at once. Each write takes `--why` (and `--owner-said` for his words), and prints its undo.
`./pipe --help` lists the verbs. The ones that need care:
- `./pipe off|on <all|Mod|stage:S|item:ID|family:F|game:G> --why "..."`: new starts stop; live runs go on. `on` never
  lifts his hold.
- `./pipe stop <scope|unit> --at-easy-spot|--write-now|--kill --why "..."`. Always name the stop mode. Without `--end`,
  a fresh run carries the work on from its LEFT OPEN note when the cause is gone. A kill is never carried on.
- `./pipe void <run> --why "..."`: the run spends no trial or look. `./pipe grant <Mod> look +1 --owner-said "..."`.
- `./pipe model <Mod> fable|default --why "..."`: that mod's builders on Fable 5.2.
- `./pipe bundle <ID> <ID>... --why "..."`: two or more hand tickets of one home go as one work bundle.
- The code review pause: `python3 src/RimMandrake/rimflow/list_dispatch.py pause off|on --why "..."` (land it with
  `./publish`).
- A fast add: `python3 src/RimMandrake/rimflow/fast_add.py open <Mod> --owner-said "<his words>" --design-file <F>`.
- Your lift of a hold: `python3 src/RimMandrake/rimflow/mod_owner_hold.py lift <Mod> --per-ruling
  RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE --why "..."`. This window only. A lifted mod still waits for
  its readiness list to read READY.
- What starts next: `python3 src/RimMandrake/rimflow/maturation_dispatch.py next --within 30m`.
- Before you say that work waits for a game: `python3 src/RimMandrake/rimflow/game_lock.py query all`. Name the game.

## Hand acts
A run that you launch by hand is outside the gates. Before the launch, read `report_cards.py show <Mod>` and
`report_cards.py live-gate <Mod>`, and put each refusal in the brief. Each hand act on the pipeline (a ceiling
release, a `clear`, a coverage release, a stage move, a close of an item that the tick launched, a settings edit)
owes an item within a day that builds your judgement into the pipeline: name it in the `--why`, or run
`python3 src/RimMandrake/rimflow/maturation_hands.py fold <act> --item <ID>`.

## Goals and cuts
- Write the goals with him in `infrastructure/state/CONDUCTOR_GOALS.md`: the newest block on top with its date; one
  line per goal that names the mod or outcome and the week; his order of priority, highest first. Delete a goal that
  he drops. Order your own lane from the goals.
- You never trim, defer or shrink true work to save anything. A drop for test 1 is not a trim.
- Operations files an item when a goal's work does not fit before a date. You decide the cut; his goal order binds.
  Close that item with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<the cut and why>"`.
- A move to a mod's Polish list, and current or next Design Version, is your call at filing.

## After a major system event
A change to how builds are judged, charged or gated, an outage, or a finding that items spent on nothing: sweep each
waiting item with workers. Class each one DONE (close), DUPLICATE or STALE (supersede or drop), DEAD (drop), CANNOT
SUCCEED (hold), CHURNING (3 or more returns that the work caused: hold, with what unsticks it), NOT WORTH THE TOUCH
(drop, `not worth the touch: <why>`) or KEEP. End a dead ticket of any seat on sight, with its proof.

The Dispatcher decides when a role runs, and the allocator sets how many helpers a scheduled run gets. A change to the
schedule is a proposal to `src/RimMandrake/rimflow/dispatcher_schedule.json`.
