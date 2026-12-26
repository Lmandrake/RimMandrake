# `scene.open`: take one game, check its build, load the map, arm the recorders

**For:** it gives the script one session on one named game, in a known state, or it says by name why it cannot.

## Accepts

| argument | meaning | example |
|---|---|---|
| `game` | the game's name, in any letter case; a headless game (`NomadH1`, `SteveH1`) works too, and takes no picture. On a Nomad game `s.run` plays its ticks and then faults `COULD_NOT_LOOK`, because its trace is on the other computer | `"ArchSmall"` |
| `needs["mods"]` | the mods that must be loaded (a tier name or mod names) | `["FlowWorks"]` |
| `needs["map"]` | a fixture save by name, or `"fresh:<kind>"` | `"RM_TestSite_river"` |
| `needs["calm"]` | the calm profile | `"standard"` |
| `needs["overlay"]` | named settings entries, or `"none"` to require a clean game | `{"name": "fall", "entries": [{"typeName": "...", "field": "fallDamageMultiplier", "value": "2"}]}` |
| `needs["provision"]` | absent: the colonists get food and water near them and full needs (`provision.py`); `"off: <why>"` for a scene that tests hunger, thirst or scarcity | `"off: tests the thirst need falling"` |
| `contract` | the scene's contract | `moat` |
| `with_owner` | his words that he is present (a scene's `--with-owner`): his sitting passes the game's `pipe off game:<g>` hold, and the lock records the words. Without them a held game is refused `OWNER_HOLD` | `"I am at the desk"` |

Use it as `with scene.open(...) as s:`. The session closes at the end of the block, also after an error.

## Returns

A session `s`, and `s.opened`, the **phase report**. For each phase in order (lock, identify, load, settle, calm, provision, arm) it
says: done or refused, what it changed, and what was put back when a later phase refused.

Receipt: `game` and `build` as read from the game in the identify phase; `did`: the lock that was taken, the save that
was loaded, each calm control that was changed, each recorder that was armed; `hands`: the tools of each phase;
`could_not_look`: for example "the mod list fingerprint of the save differs from the loaded list: 2 mods".

The companion reports the live deviation record and stamps a tuned process on each receipt. An explicit overlay
requires a companion that can return this record.

## State changes

The session takes the driver lock of that game. The session may load a map. The session applies the calm profile. The session provisions the colonists: survival meals, and fresh-water
bottles when a colonist has FlowWorks thirst, for 7 days, on free cells near them, and Food, thirst, Rest and Joy set
full; a map that already holds that stock gets nothing more, and the stock stays at close. The session arms the recorders that the contract needs. Standard cast taps are not yet available. At close: the trace gets its
closing record, live settings are put back, calm is undone, the lock is released, and the game stays paused. The session never restarts a game, never
changes the mod list, and never puts the game in focus or in fullscreen.

## Refuses

| name | when | repair |
|---|---|---|
| `UNKNOWN_GAME` | the name is no game of `game_names.py` | the message lists the names |
| `GAME_HELD` | another process drives that game | the message names the holder; use a free game |
| `OWNER_HOLD` | his hold is on that game | use ArchSmall or Guardian; for his own sitting, pass `with_owner` with his words |
| `OLD_COMPANION` | the game's JawaBench companion is not the current source, or is missing (`companion_guard.py`) | the message gives the `build.py --gm --apply --instance <Game>` line; install it with the game stopped |
| `SESSION_OPEN` | a session is already open on that game | `scene.attach(game)` |
| `MOD_NOT_LOADED` | a needed mod is not in the loaded list | the message gives the mod list command and `./game` line |
| `WRONG_BUILD` | a loaded DLL of ours does not match the source at this commit | the message gives the deploy command |
| `OVERLAY_REFUSED` | the settings cannot be applied or the explicit clean requirement failed | read the deviation record and the refusal |
| `CANONICAL_SAVE` | the map asked for is a canonical world save | name a fixture or a fresh map |
| `FIXTURE_MISSING` | the fixture save is not on that game | the message gives the copy command |

## Example (FlowWorks visit 9: `sc_moat_raid` ran on ArchSmall, on the save `RM_TestSite_river`)

```python
with scene.open("ArchSmall", contract=moat,
                needs={"mods": ["FlowWorks"], "map": "RM_TestSite_river", "calm": "standard"}) as s:
    print(s.opened)          # seven phases, each done or refused
```

On visit 9 that save was not on ArchSmall. The missing fixture reads `FIXTURE_MISSING` with the copy command, before any load.

## The red check

`test_open_refuses_*` (one for each row), `test_open_phase_report_names_refusing_phase_and_what_was_put_back`,
`test_open_receipt_build_comes_from_game`. Planted fault: an `open` that reports a build it read from the repo.

## Limits

With no `map`, nothing is loaded and the receipt says so. `fresh:quicktest` is the one fresh map. A mod that ships no DLL and the cast
taps that are not built are lines of `could_not_look`. `NOT_CALM`, `LOAD_FAILED`, `LOAD_NOT_SETTLED`, `NO_MAP`, `NO_GAME` and
`WRONG_GAME` are faults, and each carries the phase report. `WRONG_BUILD` compares the needed mods' DLLs with the DLLs of this commit;
the companion is compared and reported (`is_source_at_this_commit`), and a difference does not refuse. `scene.attach` takes the session of a dead driver;
`scene.py end-session <game>` ends it without a look. The call does seven things. The phase report is the guard; if agents cannot diagnose a refusal from the report,
`open` is split. A load on the full mod list takes many minutes, and `open` does not hide that time.

## Quiet-range interferers

`needs["interferers"]` is a list of `fire`, `hostile`, `downed`, `error` or
`weather`. The library reads the list after loading and settling and before any
destructive calm or staging. A present interferer raises `SITE` with its name;
an unknown name raises `BAD_ARGS` before the game is taken. A range manifest
records each scene's disturbances and interferer list; `range_live.py rehearse`
checks those lists before staging each bay.
