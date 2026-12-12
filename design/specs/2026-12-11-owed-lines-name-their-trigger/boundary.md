# BOUNDARY: each owed line names what wakes it, and a hold it names is one the store lists, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/owed.py` (`filing_fault`, `wakes_of`, `trigger_text`, `named_holds`, `stale_holds`,
`read_holds`, `known_mods`, and the `NO TRIGGER` and `STALE HOLD` marks of `view`); `src/RimMandrake/rimflow/cli.py`
(`_owed_trigger_gate` in `file`, the `--wakes` flag, the holds that `queue --owed` reads); `src/RimMandrake/rimflow/model.py`
(`Item.wakes`: the `wakes` field of `file`, then the newest `WAKES:` note).
Tests: `src/RimMandrake/rimflow/selftest_owed_lines_named_trigger.py` (each promise below has a test of its name).
Item: `RIMMANDRAKE_CLASS_EACH_OWED_LINE_OR_NAME_ITS_WAKING_PROGRAM`, written 2026-12-11.

Why. An owed line (kind `owed`) is its filer's own act, so no program shapes, bundles or launches anything on it
(`list_shape.filer_owns`). On 2026-12-10, 34 owed lines sat on the Conductor window, 19 of them 7 to 24 days late, and
eleven waited on an owner hold that the store no longer listed (`design/RimMandrake/owed_list_worked_2026-12-10.md`).

Offline simulation: yes. The filing rule and the view are pure functions of a ledger world and the store's hold rows, so
the selftest runs them on plain objects, and the real `cli.py` on a throwaway ledger and control store.

## ACCEPTS

- **an-owed-filing.** `rimflow file <ID> --kind owed` with any of: `--wait-until <date>` (a dated wait), `--effect <check>`
  (an outcome check), `--wakes <unit>.timer` (the timer whose program acts), `--wakes SHOW` (a look the owner owes) or
  `--wakes HIS` (only the owner decides). A later note whose text starts `WAKES:` sets the timer or class of a line
  already filed.
- **the-store's-holds.** `mod_owner_hold.load()`: owner rows, and `pipe off` rows that carry `control`.

## DOES NOT SURVIVE

- **a-hold-named-only-by-its-ticket-id.** `COUNT_CANOPY_ON_HELD_FEVER_WOOD` names no hold: an id is not read.
- **a-pause-or-a-switch-named-in-other-words.** Only "<Mod> hold", "hold on <Mod>", "held <Mod>" and "<Mod> is held"
  are read. A `pipe off` of a mod is not an owner hold: a line that calls it his hold reads STALE HOLD with the act.

## PROMISES

- **an-owed-filing-with-no-trigger-is-refused.** `filing_fault` returns the fault and a `REPAIR:` line that names each
  of the four ways.
- **each-trigger-or-class-passes.** A dated wait, an outcome check, a timer or a class passes; a `--wakes` value that is
  neither a timer nor a class is a fault that names `--wakes`.
- **the-cli-refuses-a-run-and-notes-the-conductor.** A launched run's bare owed filing is refused (`REFUSED (form)`,
  `REPAIR:`) and writes nothing. The owner and the Conductor window go on with a form note on the event (principal.py;
  `design/RimMandrake/standing_rulings.md` §His word and the Conductor's act are not refused). A `WAKES:` note gives the
  line its class, and `queue --owed` reads the store's holds.
- **a-line-with-no-trigger-is-marked.** An owed line in the view with no running wait, outcome check, timer or class ends
  `NO TRIGGER`; a timer reads `wakes <unit>.timer`, a class `[SHOW]` or `[HIS]`. A wait whose date has passed wakes
  nothing more.
- **a-hold-the-store-does-not-list-is-stale.** A wait or block reason that names a hold of a mod that the store lists as
  no owner hold ends `STALE HOLD: <mod> (<what the store says>)`, the `pipe off` act named when there is one.
- **a-negated-or-unnamed-hold-is-not-stale.** "no owner hold remains on FeverWood", a reason with no mod's hold, and an id
  are not stale.
- **an-unreadable-store-is-said-not-read-as-clear.** A store that cannot be read prints one `HOLDS: could not look`
  line and calls no hold stale; a caller that reads no holds gets no mark.

## LIFE CYCLES

- **a filing:** `rimflow file --kind owed` → `_owed_trigger_gate` → `filing_fault` → refused to a launched run, noted for
  a principal, or written with its `wakes` field.
- **a wake or a prompt:** `rimflow queue CONDUCTOR --owed` → `read_holds`, `known_mods` → `view` → `trigger_text`,
  `stale_holds`.

Later lists beside this page: `polish.md` (none yet).
