# BOUNDARY: SteveDesktop worker and SSH shell resolve a live WSL interop socket, Design Version 0.1.0

Code: `infrastructure/stevedesktop/worker.py` (`WSL_INTEROP_PROBE_TIMEOUT_S`, `live_wsl_interop`, `kept_env_keys`, `spawn`, `Attempt.sh`), `infrastructure/stevedesktop/testcentre_env.sh` (`WSL_INTEROP` selection block), `src/RimMandrake/Utils/testq/invalid_class.py` (`wsl_interop_invalid_arg` row in `SIGNATURES`).
Item: `OPS_STEVE_DIAGNOSE_INVALID_MBTX_UFQC`, written 2026-12-13. Each promise has a test of its name in `infrastructure/stevedesktop/selftest_steve_worker_wsl_interop.py`. Classification is also checked in `src/RimMandrake/Utils/testq/selftest_testq_invalid_guard.py`. This page covers only these parts of the files named; the rest of each file has its own pages or none.

The fault: at 2026-12-12 23:40:53 PST (2026-12-13T07:40:53Z), SteveDesktop's WSL restarted onto WSL 3.0.5.0 (kernel 6.18.58.1-1). Under WSL 3.0.5.0, any Windows `.exe` launched with `WSL_INTEROP` unset fails with `Invalid argument` (exit 1). Also `/run/WSL/1_interop -> /run/WSL/2_interop` (Session-0 boot `/init`) hangs instead of answering. Meanwhile, Session-1 `wsl.exe` sockets (`/run/WSL/<pid>_interop` with `pid > 2`, such as `\WSL Keepalive`) answer in ~65 ms in Session 1. `testq.py` starts `worker.py` over Tailscale SSH with no `WSL_INTEROP`. `testcentre_env.sh` added Windows dirs to `PATH` without setting `WSL_INTEROP`. `worker.py` neither preserved `WSL_INTEROP` in `kept_env_keys` nor resolved a live socket before `systemd-run --user` or inside `Attempt.sh`. Four jobs in a row (`J20261213T052009Z-1c6e5b`, `J20261213T074444Z-3b8180`, `J20261213T074736Z-854795`, `J20261213T074843Z-6e492e`) died INVALID on `powershell.exe: Invalid argument` and `python.exe: Invalid argument`. All four classified as `UNKNOWN` in `invalid_class.py`.

## Offline simulation

Offline simulation: no, and why — `live_wsl_interop` and `testcentre_env.sh` are stateless socket selectors over `/run/WSL/*_interop` and `/proc/<pid>`. Unit tests with fake directories and injected probes cover every branch deterministically. One live SSH probe on SteveDesktop checks real WSL 3.0.5.0 interop end to end.

## ACCEPTS (the only inputs this is built for)

- **wsl-interop-directory.** A WSL host with `/proc/sys/fs/binfmt_misc/WSLInterop`, zero or more `/run/WSL/<pid>_interop` sockets, optional `1_interop`, and `/proc/<pid>` directories for live processes.
- **non-wsl-host.** Any host without `/proc/sys/fs/binfmt_misc/WSLInterop`: `live_wsl_interop` returns `None` and `testcentre_env.sh` leaves `WSL_INTEROP` untouched.
- **testq-result-record.** A `testq.result/1` dict passed to `invalid_class.classify`.

## DOES NOT SURVIVE (not promised)

- **zero-live-session-one-sockets.** Suppose Windows has no Session-1 `wsl.exe` running (no `\WSL Keepalive` and no tmux seat) and `1_interop` hangs. Then `live_wsl_interop` returns `None`, and Windows `.exe` calls stay broken until a Session-1 `wsl.exe` starts.
- **mid-command-socket-death.** If the chosen `\WSL Keepalive` process exits while a child `.exe` is already running, that in-flight `.exe` is not retried. The next `Attempt.sh` call resolves a surviving socket once the old socket path vanishes.

## PROMISES (each one is owed a test of the same name)

- **worker-keeps-wsl-interop-in-spawn-env.** `worker.kept_env_keys` keeps `WSL_INTEROP` and drops unrelated keys. `worker.spawn` resolves a live `WSL_INTEROP` socket and passes `--setenv=WSL_INTEROP=<socket>` to `systemd-run --user` even when `WSL_INTEROP` was unset.
- **worker-picks-live-session-socket-over-hanging-one-interop.** `worker.live_wsl_interop` keeps a live inherited `WSL_INTEROP` socket unchanged. When `WSL_INTEROP` is unset or fails the probe, `worker.live_wsl_interop` skips dead PIDs (absent `/proc/<pid>`) and picks the smallest live numeric PID > 2 whose probe succeeds. `worker.live_wsl_interop` falls back to `/run/WSL/1_interop` only when no PID > 2 socket succeeds, and returns `None` off WSL.
- **worker-attempt-heals-missing-wsl-interop.** Suppose `Attempt.sh` runs with `WSL_INTEROP` unset or pointing to a vanished socket file (such as an attempt spawned by an older in-memory `worker.py`). `Attempt.sh` resolves a live socket via `live_wsl_interop` and passes that socket in the child environment.
- **testcentre-env-exports-live-wsl-interop-when-unset.** Sourcing `infrastructure/stevedesktop/testcentre_env.sh` on WSL with `WSL_INTEROP` unset exports the smallest live non-symlink `/run/WSL/<pid>_interop` (`pid > 2`, `/proc/<pid>` alive). `testcentre_env.sh` skips dead PIDs and `1_interop`/`2_interop`, falls back to `1_interop` when no PID > 2 socket exists, and keeps an already-live `WSL_INTEROP` untouched.
- **invalid-class-recognizes-wsl-interop-invalid-arg.** `invalid_class.classify` classifies INVALID notes containing `<name>.exe: Invalid argument` (`powershell.exe` or `python.exe`) as `("DELIVERY", "wsl_interop_invalid_arg")`. `invalid_class.classify` leaves `DONE` results as `(None, None)` and unrelated opaque INVALID notes as `("UNKNOWN", None)`.

## LIMITS

- `WSL_INTEROP_PROBE_TIMEOUT_S = 5` in `infrastructure/stevedesktop/worker.py`: danger = a hanging `/run/WSL/1_interop` socket stalls `worker.py spawn` forever (observed on SteveDesktop WSL 3.0.5.0 on 2026-12-13); longest = 0.066 s (`cmd.exe /c exit 0` measured on SteveDesktop sockets `597_interop` and `1952_interop` on 2026-12-13, > 75x margin).
