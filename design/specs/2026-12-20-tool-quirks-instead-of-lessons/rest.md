# Tool quirks taught as lessons: the ones not fixed on 2026-12-20

Line RIMMANDRAKE_FIX_TOOL_QUIRKS_INSTEAD_OF_LESSONS. The user's order (2026-12-20): fix our own tools instead of filing lessons on
how to work around their quirks, and implement only generalizable ones. Sources scanned: `infrastructure/state/facts/tool_traps.md`,
`infrastructure/state/facts/instrument_traps.md`, the lessons inbox (2,058 files), the 49 handoffs, the trap sections of `skills/`,
and the HanSolo recall store, field guide and run notes.

- The fixes made are in the commit that adds this file: `gpt_consult --out` newline, `mark-clean --gpt-job` path forms,
  `./pipe show` tick-reason cut, winbuild build servers, the Player.log archive, `--help` on three tools, repeated
  `run_selftests --only`, four `time_budget_lint` readings, and `pipe off --idem` with several targets.
- Count is the mentions in lessons, handoffs, recall and run notes that the scans found (co-occurrence, so approximate).
- A row below is still true at its last reading unless it says otherwise.
- Quirks of RimWorld, git, Windows, WSL, Claude Code and codex stay lessons and are not listed.

| tool | quirk | count | cost of a bite | why not fixed here, and the fix |
|---|---|---|---|---|
| `rimflow/game_lock.py`, `driver_lock.py`, `Utils/waitalive.py` | Hold owner found by process tree; a hop (ssh, python.exe, subagent) reads your own hold as foreign or the game as FREE | ~43 | A run took another's game; a walk lost its game mid-chain | Partly fixed (`RM_DRIVER_PID`, 2026-12-15); the remaining variants need a lock token carried by the caller, a design change |
| `bridgetools/JawaBench.BridgeTools/*.cs` | `success:true` on a no-op or vacuous default (`fire_raid` dryRun=true, `review_label` size, `spawn_pawn count>1`) | ~38 | Vacuous raider rows; 8 pawns on one cell | C# companion: needs a build, deploy and live test per tool |
| `Utils/*` selftests, `detached_helper.write_record` | A test reads or writes live state unless handed stand-ins | ~35 | A test spawned a real owner-said note; OOM in the publish tree check | Mostly guarded by `test_process.py`; `write_record` has no under-test guard yet (checker work, the other mining runs) |
| `rimflow/cli.py` close/claim/wait/next | Ticket state-machine surprises (close after list_effect closed it, claim resets built, `next` reserves a lease) | ~33 | Four tries to record one ruling | Each is a separate decision of the ledger's design; needs a ledger page |
| HanSolo builders' `tools/build.sh` | Every run hand-writes the dotnet env prelude (node reuse, shared compilation, roll-forward) | 33 | A build lock held forever | HanSolo ships no shared build tool; one `harness/build_mod.sh` would end it |
| SteveDesktop selftests | A test reads its machine (hostname, systemd, artstore) and goes red for the machine | ~28 | Blocks every SteveDesktop publish touching those tests | Per-test; needs a machine census of the reds |
| Mac Work Desktop | Linux assumptions (`/proc`, `flock`, `/mnt`) fail tools on macOS | ~27 | A review silently never ran | Partly fixed (2026-12-08); per-tool |
| `detached_helper.py launch`, `status` | Launch takes 1-2 min; a hand-stopped unit stays "running"; `status --all` shows local runs only | ~49 | Relaunch risk, wrong records | Partly fixed (budget, resume cap); the rest needs the run-record page |
| `jawa/spawn_pawn` | `faction` default "hostile" puts an animal in the Mechanoid faction | 17 | Animals fail their bars | C# companion |
| `jawa/calm_profile` | Survives no save; a save made while armed carries forced weather; freezes the incident queue | 17 | A fire front killed 2 colonists | C# companion |
| HanSolo `harness/hs_game_lock.py` + `rimflow/companion_guard.py` | The tools snapshot has no .git, so every claim reads UNREAD and needs `--despite-old-companion` | 15 | Every HanSolo claim | Tried 2026-12-20: hashing the snapshot's own tree reads Steve2 and Steve3 OLD (their companion is newer than the snapshot), and the guard's REPAIR line would then downgrade a shared game. The fix needs the snapshot's origin sha checked against the DLL's build commit in a real clone |
| `jawa/damage` | Builds `DamageInfo` with weapon=null, so weapon-keyed mod rules never act | 15 | A rule never fired in a bridge hit | C# companion: add a `weaponDef` parameter |
| `jawa/bill_add` | Makes a plain `Bill_Production` for an unfinished-thing recipe; `DoBill` throws and ingredients vanish | 13 | 150 steel lost; four runs hit it | C# companion: use `recipe.MakeNewBill()` |
| `.claude/hooks/*`, pre-push ledger hook | `block_blind_scan` reads heredoc bodies as commands; `block_ledger_lint` reads a behind-origin clone as NOT_APPEND | ~18 | Refused pushes | Hook work; the heredoc case needs a shell parser |
| `./pipe` other quirks | `off` on a held scope replaces its switch; `stop all` writes an OFF nothing lifts; a stop from Archmagi does not reach SteveDesktop | ~17 | A helper lifted the Conductor's switch | Each a control-store design call; `--idem` with several targets fixed here |
| `Utils/art/art.py`, `artledger` | Install `--reason` must be one pre-push accepts; texture deletion only via `artledger.retire` | ~17 | A whole publish wasted at push | `--why` now checked at install; `--reason` not yet |
| `rimflow/fresh_reader.py` | Works in the caller's clone; uncommitted edits read COULD NOT LOOK or land under the reader's commit | ~20 | Two readers in one clone | Needs its own clone, a design change |
| Windows `python.exe` from WSL | An `RM_*` var not named in `WSLENV` does not cross; `MODCHECK_KEEP_MODLIST`, `RM_BRIDGE_CROSS_WHY` still unlisted | ~26 | A check wrote another run's game | Wrappers pass most; add the two names to `game_instance._WSLENV` and `.claude/settings.json` together |
| `Utils/scratch_clone.py` slim clones | A check that reads PNGs or defs runs blind in a slim clone and reads FAIL, not COULD NOT LOOK | ~21 | 518 files left behind once | Per-check; `./publish` reads a full checkout already |
| `rimflow/test_process`, `maturation.py` red-seen | red-seen never checks the unfaulted command exits 0; a killed run leaves the planted fault applied | ~12 | A full red-seen run lost | Maturation Pipeline is stopped (2026-12-19) |
| `scene.py accept`, `range_live.py` | Refusals unrelated to the scene (lease renew dirt, stale fingerprint, a killed run leaves the session open) | ~10 | A 2-hour rehearsal lost | Partly fixed; per refusal |
| `testq.py` | `pause` refuses while a pause stands; `submit --item` runs MODCHECK, not the live proofs | ~10 | Real steward pass by `--help` (fixed here) | Lane design |
| `rimflow` owner-provenance flags | `--owner-said` / `--per-ruling` write as seat OWNER into `OWNER.jsonl`, unpublished by a seat-shard landing | ~15 | A bridge lock stuck 45 min | By design; `./publish` could add the OWNER shard itself |
| `Utils/modcheck/cli.py run` | Rewrites the live `ModsConfig.xml` though it reads like a query | 8 | The user's list swapped unasked | By design; the help text should say so (`--preview` exists) |
| `jawa/order_pawn` | `unpause` defaults to true | 9 | 18,600 unintended ticks | C# default change; a behaviour change for every caller |
| `Utils/findings_fold.py` | The `generated` stamp is not liveness; an unchanged rerun writes nothing | 6 | 1,319 unchanged runs read as stale | Add a heartbeat line |
| `jawa/static_call` | `args=''` reads as zero params; verdict in text while `success` stays true | 9 | Rows left UNMEASURED | C# companion |
| `jawa/get_defs`, `inspect_string` | `defs`/`thingIds` are strings; a list throws `InvalidCastException` | 4 | Would have failed 22 biomes | C# companion |
| `Utils/artpipe/artpiped.py` | Loads its code once at start | 5 | A day of redos | A self-reload on code change |
| `rimbridge_client.py` | An UNKNOWN mutating call blocks later calls until reconciled | 4 | A sampler killed | Partly fixed (`reconcile_auto`) |
| `infrastructure/stevedesktop/rw_game.sh` | Without `RM_GAME_INSTANCE` it starts game a | 14 | A game killed within a minute | Refuse with no name: a behaviour change for the RUNNER seat |
| `lessons.py add` | With no `--home` it warns but writes | 1 | A homeless lesson | Too rare to touch |
| HanSolo `harness/start_run.sh` | No tool builds a review folder; each is hand-made | 5 | None stated | A `new_review.sh` |
| Mod csproj template | `EnableDefaultCompileItems=false` silently leaves a new `.cs` out | 3 | A missing class | A build target that lists unlisted `.cs` files |
