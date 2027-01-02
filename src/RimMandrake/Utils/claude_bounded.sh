#!/usr/bin/env bash
# claude_bounded.sh — launch a Claude Code seat inside its own memory cgroup, so a
# runaway seat dies ALONE instead of taking the WSL VM and every other seat with it.
#
# ── Why this exists ───────────────────────────────────────────────────────────
# On 2026-08-14 WSL died twice (01:37 and 11:26). Both were the same event, and it
# was neither the GPU nor host RAM:
#
#   Aug 14 11:26:41 kernel: Out of memory: Killed process 25380 (2.1.232)
#                           total-vm:38083000kB, anon-rss:27445504kB
#   oom-kill:constraint=CONSTRAINT_NONE, ..., global_oom
#
# `2.1.232` is ~/.local/share/claude/versions/2.1.232 — the Claude Code binary
# itself, named by version. ONE seat reached 27.4 GB of the VM's 31.7 GB while the
# other five sat at ~600 MB each. `constraint=CONSTRAINT_NONE` + `global_oom` is
# the kernel saying the whole VM ran out, so init went down and every seat with it.
#
# The cause is not the ceiling. Raising the VM's memory would only move the same
# kill later — a process that reaches 27 GB will reach 40 GB. What was missing is
# that all five seats shared ONE unbounded cgroup (`/init.scope`, `memory.max=max`),
# because `wsl.exe -- bash -lc` never opens a per-session scope. Nothing separated
# them, so one seat's balloon was indistinguishable from the VM being full.
#
# ── What this changes ─────────────────────────────────────────────────────────
# Running under a scope with MemoryMax turns the global kill into a scoped one.
# Measured on 2026-08-14, same machine, deliberately overrunning a 200M scope:
#
#   oom-kill:constraint=CONSTRAINT_MEMCG, oom_memcg=/user.slice/.../run-p10162.scope
#   Memory cgroup out of memory: Killed process 10482 (python3)
#
# CONSTRAINT_MEMCG instead of CONSTRAINT_NONE. That one word is the whole fix:
# the offending seat is killed, the VM and the other four keep running.
#
# ⚠️ MemorySwapMax matters as much as MemoryMax. With swap unbounded the same test
# was NOT killed at all — it silently spilled into swap (8 GB then, 16 GB now) and kept going,
# which is how you get the machine crawling for seven minutes before it dies. The
# journal shows exactly that: page-allocation failures from 11:19:48, the kill at
# 11:26:41.
#
# ── Usage ─────────────────────────────────────────────────────────────────────
#   ./claude_bounded.sh --dangerously-skip-permissions --name 'AGENT DECIDE'
#   MEM_MAX=16G ./claude_bounded.sh ...        # override for a known-heavy seat
#   CLAUDE_CODE_TOOL_MEMORY_LIMIT=none ...    # opt out of the tool cap for one seat
#
# All arguments are passed through to `claude` untouched.
#
# ── 2026-10-08 additions (SEAT_MEMORY_CLONES_DRIVES_1, design
#    design/RimMandrake/memory_clones_drives_2026-10-08.md §3 A1/A7, §7 phase 0/1) ──
# 1. Tool cgroup. Claude Code (2.1.286+) caps its own tool commands when
#    CLAUDE_CODE_TOOL_MEMORY_LIMIT is set: it writes each tool's pid into a cgroup
#    named `claude-code-bash`, created as a SIBLING of its own cgroup (dirname of
#    /proc/self/cgroup) — read from the binary, not guessed. Run bare in the seat
#    scope, that sibling is `claude-seats.slice/claude-code-bash`: ONE cgroup shared
#    by every seat, outside each seat's 10G, last writer's limit wins. So the scope
#    is DELEGATED and Claude runs in a leaf `<scope>/seat`; its sibling then is
#    `<scope>/claude-code-bash`, inside this seat's cap.
#    🔴 MEASURED: Claude writes memory.max only, never memory.swap.max. With swap
#    unbounded a 1.5G bomb under a 1G tool cap did NOT die — it swapped 524 MB and
#    printed success. So this script pre-creates the cgroup with memory.swap.max=0
#    (Claude reuses an existing dir). Proof it engaged: `tool cgroup: <dir> limit=`
#    in `claude --debug-file`, or `cat <scope>/claude-code-bash/memory.max`.
# 2. Seat temp on ext4. TMPDIR and CLAUDE_CODE_TMPDIR = ~/.seat-tmp/<SEAT> (0700). A run whose launcher gave it a
#    TMPDIR of its own (run_tmp.env: RM_RUN_TMP names it) keeps that TMPDIR, so its temp folders go when the run ends;
#    only Claude's own files (CLAUDE_CODE_TMPDIR) stay in the seat's folder.
#    /tmp is tmpfs: its pages are charged to the seat as shmem and outlive the
#    writer, which is how six seats died between 10-01 and 10-08. ext4 page cache is
#    reclaimable. Loose entries are aged out after 72 h by scratch_reap.py's seat
#    TMPDIR backstop; claude-seat-tmp.conf (systemd-tmpfiles, installed below)
#    ages only the background-task output files, after 2 days.
#    Each launcher holds a shared flock on its seat dir, which tmpfiles honours.
# 3. Terminal reset. No `exec`: when Claude exits for ANY reason (kill -9 and OOM
#    included) this script turns mouse tracking, bracketed paste and the alt screen
#    off and runs `stty sane`, then exits with Claude's status. A killed Claude used
#    to leave the tab printing `0;34;37M` on every mouse move.

set -uo pipefail

# 10G, raised from 6G on 2026-08-14 after measuring what a scope actually has to
# hold. The bound covers the whole PROCESS TREE, not just the tab: a seat spawns
# `claude daemon run`, which spawns `bg-pty-host` processes, which spawn the
# versioned binary per background session - and children inherit the parent's
# cgroup. Measured on one idle seat with three background jobs:
#
#   tab 0.65G + daemon 0.33G + 3x pty-host 0.59G + 3x session 1.24G = 2.81 GB
#
# That was already 47% of a 6 GB bound while doing nothing, which would have made
# spurious kills likely. 10G is ~3.5x that idle tree and still far below the
# ~27 GB a real runaway reached, so it catches the failure with room to spare.
# If a seat legitimately needs more, raise MEM_MAX for THAT seat; never remove it.
MEM_MAX="${MEM_MAX:-10G}"
SWAP_MAX="${SWAP_MAX:-2G}"
SEAT="${AGENT_SEAT:-unknown}"
# 6G of the seat's 10G: tools die first, Claude keeps ~4G. `none`/`0` opts out.
TOOL_MEM="${CLAUDE_CODE_TOOL_MEMORY_LIMIT:-6G}"
# Print mode (-p) kills running background subagents 10 min after the last turn unless this is 0; default 0 while
# keeping any explicit caller value intact (four detached runs lost subagent work including Graffiti 1797460604).
export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS="${CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS:-0}"
SEAT_TMP_ROOT="${SEAT_TMP_ROOT:-$HOME/.seat-tmp}"

red() { printf '\033[1;31m%s\033[0m\n' "$*" >&2; }

# Restore the terminal Claude leaves behind: mouse tracking (1000/1002/1003, SGR
# 1006, urxvt 1015), focus reporting (1004), bracketed paste (2004), alternate
# screen (1049), cursor (25h). (CLAUDE_CODE_DISABLE_MOUSE=1 exists; not set — UX.)
# Written to /dev/tty, never stdout, so `claude -p ... | tool` output stays clean.
reset_terminal() {
  { printf '\033[?1000l\033[?1002l\033[?1003l\033[?1006l\033[?1015l\033[?1004l\033[?2004l\033[?1049l\033[?25h' >/dev/tty
    stty sane </dev/tty; } 2>/dev/null
}

CLAUDE_BIN="$(command -v claude || true)"
if [ -z "$CLAUDE_BIN" ]; then
  echo "claude_bounded: 'claude' not on PATH; launching unbounded is not the fallback." >&2
  exit 127
fi

# Every session skips permissions (owner, 2026-11-20: "ensure all Claude sessions everywhere have dangerously skip
# permissions in their launch specifications from now on"). A caller that names no permission mode and no closed tool
# list (--tools: a blind judge) gets the flag here, so a forgotten flag never asks him for an allow. The check over
# every launch line: launch_permissions.py. `remote-control` takes only the --permission-mode form.
skip_args() {
  local a
  case "${1:-}" in
    remote-control) SKIP=(--permission-mode bypassPermissions) ;;
    auth|update|mcp|doctor|install|plugin|setup-token|daemon|agents|--version|-v|--help|-h) SKIP=(); return ;;
    *) SKIP=(--dangerously-skip-permissions) ;;
  esac
  for a in "$@"; do
    case "$a" in
      --) return ;;
      --dangerously-skip-permissions|--permission-mode|--permission-mode=*|--tools|--tools=*) SKIP=(); return ;;
    esac
  done
}
SKIP=()
skip_args "$@"
if [ "${#SKIP[@]}" -gt 0 ]; then
  if [ "${1:-}" = remote-control ]; then shift; set -- remote-control "${SKIP[@]}" "$@"; else set -- "${SKIP[@]}" "$@"; fi
fi

# Every session states its effort (owner by card 2026-11-25: "No medium anywhere" for Opus and Sonnet; owner 2026-12-03:
# Fable 5.2 low for routine work). A caller that gave none gets the level of the one table, rimflow/effort.py, for its
# --model. Nothing is added to auth, update and the like, to
# `-p /usage` (no model work), or to the remote-control server (it takes no --effort; its sessions read the machine's
# settings file). A table that cannot be read adds nothing and says so: no level is guessed here.
effort_wanted() {
  local a
  case "${1:-}" in
    remote-control|auth|update|mcp|doctor|install|plugin|setup-token|daemon|agents|--version|-v|--help|-h) return 1 ;;
  esac
  for a in "$@"; do
    case "$a" in
      --) break ;;
      --effort|--effort=*|/usage) return 1 ;;
    esac
  done
  return 0
}
if effort_wanted "$@"; then
  EFFORT_MODEL=""
  _prev=""
  for _a in "$@"; do
    [ "$_prev" = --model ] && EFFORT_MODEL="$_a"
    case "$_a" in --model=*) EFFORT_MODEL="${_a#--model=}" ;; esac
    _prev="$_a"
  done
  EFFORT_TABLE="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)/../rimflow/effort.py"
  if EFFORT_LEVEL="$(python3 "$EFFORT_TABLE" level ${EFFORT_MODEL:+--model "$EFFORT_MODEL"} 2>/dev/null)" && [ -n "$EFFORT_LEVEL" ]; then
    set -- --effort "$EFFORT_LEVEL" "$@"
  else
    echo "!!! claude_bounded: the effort table $EFFORT_TABLE could not be read: this session states no --effort." >&2
  fi
fi

HERE="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
# The account is chosen per process (design/specs/2026-12-20-per-process-accounts/boundary.md): a launch that names no
# CLAUDE_CONFIG_DIR starts on the account the plan routes NEW processes to. claude_routed.sh holds that glue for every
# launcher (sourced here, it only exports CLAUDE_CONFIG_DIR from this script's own arguments).
if [ -f "$HERE/claude_routed.sh" ]; then
  . "$HERE/claude_routed.sh"
fi
# A window that starts on an account whose config has no entry for its folder stops at "Do you trust this folder?" and
# waits for a key (the Conductor's restart onto another vault, 2026-12-22). So the folder of one of our own windows is
# marked here, after the account is chosen; folder_trust.py knows the folders, logs a failure and never stops the window.
for _a in "$@"; do
  case "$_a" in
    --) break ;;
    remote-control|--remote-control|--remote-control=*)
      python3 "$HERE/../rimflow/folder_trust.py" window </dev/null ||
        red "!!! claude_bounded: folder_trust.py did not run: this window may wait at the folder trust dialog."
      break ;;
  esac
done
# The Conductor window alone starts with fewer tools, a short skill list and a cap on one command's output (owner 2026-12-22:
# "how can we reduce the starting context size of Conductor?"; design/specs/2026-12-22-conductor-window-small/boundary.md).
# Every door to that window ends here: the tile, the in-tile relaunch and the fleet launcher. After the account is chosen,
# because the skills are read from its folder. No settings file: the window starts as before, and says so.
if [ "$SEAT" = BENCH ] && [ -z "${RM_ROLE_UNIT:-}" ]; then
  _window=""
  _prev=""
  for _a in "$@"; do
    [ "$_prev" = --name ] && [ "$_a" = CONDUCTOR ] && _window=1
    case "$_a" in --settings|--settings=*) _window=""; break ;; esac
    _prev="$_a"
  done
  if [ -n "$_window" ]; then
    if _settings="$(python3 "$HERE/../rimflow/conductor_window.py" settings)" && [ -f "$_settings" ]; then
      set -- --settings "$_settings" "$@"
    else
      red "!!! claude_bounded: conductor_window.py wrote no settings: this window starts with every tool and skill."
    fi
  fi
fi
# Seat temp dir on ext4 (header §2), set up before the scope probe so even an
# unbounded seat keeps its temp off tmpfs. Failure is loud, never fatal. fd 9
# holds the shared flock that keeps tmpfiles away from a live seat's files.
TMPFILES_SRC="$HERE/claude-seat-tmp.conf"
TMPFILES_DST="${XDG_CONFIG_HOME:-$HOME/.config}/user-tmpfiles.d/claude-seat-tmp.conf"
if [ -f "$TMPFILES_SRC" ] && ! cmp -s "$TMPFILES_SRC" "$TMPFILES_DST" 2>/dev/null; then
  mkdir -p "$(dirname "$TMPFILES_DST")" && cp "$TMPFILES_SRC" "$TMPFILES_DST"
fi
# The user clean timer ships disabled on this distro; without it task output files do not age out.
systemctl --user is-enabled -q systemd-tmpfiles-clean.timer 2>/dev/null ||
  systemctl --user enable --now -q systemd-tmpfiles-clean.timer 2>/dev/null ||
  red "!!! claude_bounded: could not enable systemd-tmpfiles-clean.timer — background-task output files will not age out."
SEAT_TMP="$SEAT_TMP_ROOT/$SEAT"
if mkdir -p -m 0700 "$SEAT_TMP_ROOT" "$SEAT_TMP" && chmod 0700 "$SEAT_TMP_ROOT" "$SEAT_TMP" &&
   exec 9<"$SEAT_TMP" && flock -s -n 9; then
  export CLAUDE_CODE_TMPDIR="$SEAT_TMP"
  if ! { [ -n "${RM_RUN_TMP:-}" ] && [ "${TMPDIR:-}" = "$RM_RUN_TMP" ] && [ -d "$RM_RUN_TMP" ]; }; then
    export TMPDIR="$SEAT_TMP"
  fi
else
  red "!!! claude_bounded: cannot prepare $SEAT_TMP — this seat's temp stays on tmpfs (/tmp)."
fi

# 🔴 Probe the CAPABILITY, not a proxy for it. The first version of this guard
# used `systemctl --user is-system-running`, which on this machine reports
# `degraded` and exits 1 — a perfectly normal state — while scope creation works
# fine. That silently downgraded every seat to UNBOUNDED, which is the exact
# failure this script exists to prevent, and it would have done so invisibly.
# Ask the question you actually need answered: can I make a scope?
if ! systemd-run --user --scope --quiet -- true >/dev/null 2>&1; then
  # Unbounded is still better than a seat that will not start, but this must be
  # impossible to miss: it scrolls past in a fresh tab otherwise. Red, and it
  # costs three seconds so the reader has time to see it.
  red "!!! claude_bounded: cannot create a systemd scope — starting UNBOUNDED."
  red "!!! This seat has NO OOM protection. A runaway here kills the whole VM."
  sleep 3
  # No delegated scope means no safe place for the tool cgroup (see header §1):
  # 'none' stops Claude creating a shared sibling wherever it happens to run.
  CLAUDE_CODE_TOOL_MEMORY_LIMIT=none "$CLAUDE_BIN" "$@" 9<&-
  rc=$?; reset_terminal; exit "$rc"
fi

# Install the slice unit if it is missing. It lives in the repo so a fresh clone
# or a rebuilt WSL distro is not silently downgraded to per-seat-only protection —
# systemd would happily create an UNBOUNDED slice on demand for an unknown name,
# which fails open in exactly the way this whole script exists to prevent.
SLICE_SRC="$HERE/systemd/claude-seats.slice"
SLICE_DST="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/claude-seats.slice"
if [ -f "$SLICE_SRC" ] && ! cmp -s "$SLICE_SRC" "$SLICE_DST" 2>/dev/null; then
  mkdir -p "$(dirname "$SLICE_DST")"
  cp "$SLICE_SRC" "$SLICE_DST" && systemctl --user daemon-reload 2>/dev/null
fi

# Runs INSIDE the scope, before Claude (header §1). Moves itself to the leaf
# <scope>/seat (cgroup v2 forbids processes in a cgroup that delegates memory to
# children), enables memory for children, pre-creates claude-code-bash with
# swap 0, then execs Claude. Any failure: red warning, Claude starts uncapped.
# shellcheck disable=SC2016
SEAT_INNER='
red() { printf "\033[1;31m%s\033[0m\n" "$*" >&2; }
lim=$(printf %s "${CLAUDE_CODE_TOOL_MEMORY_LIMIT:-}" | tr "[:upper:]" "[:lower:]")
case "$lim" in ""|none|0|false|off|no) export CLAUDE_CODE_TOOL_MEMORY_LIMIT=none ;; *)
  cg=/sys/fs/cgroup$(sed -n "s/^0:://p" /proc/self/cgroup)
  if { mkdir -p "$cg/seat" && echo 0 >"$cg/seat/cgroup.procs" &&
       echo +memory >"$cg/cgroup.subtree_control" &&
       mkdir -p "$cg/claude-code-bash" && echo 0 >"$cg/claude-code-bash/memory.swap.max"; } 2>/dev/null
  then :; else
    red "!!! claude_bounded: tool memory cgroup could NOT be set up in $cg"
    red "!!! Tool commands are UNCAPPED: a runaway tool can kill Claude itself."
    export CLAUDE_CODE_TOOL_MEMORY_LIMIT=none; sleep 3
  fi ;;
esac
exec "$@"'

# --slice puts every seat under ONE parent with its own ceiling, so there are two
# limits, not one: MemoryMax below stops a single runaway at 10G, and the slice's
# 24G stops all five together. Without the slice the per-seat bound proves only
# that one seat cannot kill the VM - four at once still could.
# Defined in ~/.config/systemd/user/claude-seats.slice.
#
# Foreground, not exec (header §3). The traps are handlers, not ignores, so the
# child still gets default signal dispositions; they only keep this shell alive
# long enough to reset the terminal. The seat lock fd is closed for the child.
# The scope's name: the Dispatcher's role launcher chooses it (CLAUDE_SCOPE_UNIT, persisted
# with the run before systemd-run) so it can stop and verify exactly this scope even after
# the launching unit is gone (DISPATCHER_GOLIVE_FIX_THREE_BLOCKERS_FOUND). Unset before the
# child starts: a claude_bounded launched from inside this seat must not reuse the name.
SCOPE_NAME="claude-seat-${SEAT}-$$"
case "${CLAUDE_SCOPE_UNIT:-}" in
  "") ;;
  *[!A-Za-z0-9_.-]*) red "!!! claude_bounded: CLAUDE_SCOPE_UNIT '$CLAUDE_SCOPE_UNIT' is not a unit name — using $SCOPE_NAME" ;;
  *) SCOPE_NAME="$CLAUDE_SCOPE_UNIT" ;;
esac
unset CLAUDE_SCOPE_UNIT
# The scope's own wall-time bound (seconds), set by the Dispatcher's role launcher so a role run ends even if no
# Dispatcher tick supervises it again (review r2 #2): systemd stops the scope at RuntimeMaxSec (TERM to its whole
# cgroup), then KILL after TimeoutStopSec. MEASURED 2026-10-27, systemd 259 on this WSL: a scratch scope with
# RuntimeMaxSec=5 TimeoutStopSec=3 ended `sleep 40` by TERM at 5.1 s, and a TERM-ignoring child by KILL at 8.1 s.
# Interactive seats never set it (unbounded in time). Unset before the child starts, like the name.
SCOPE_TIME=()
case "${CLAUDE_SCOPE_RUNTIME_MAX:-}" in
  "") ;;
  *[!0-9]*) red "!!! claude_bounded: CLAUDE_SCOPE_RUNTIME_MAX '$CLAUDE_SCOPE_RUNTIME_MAX' is not whole seconds — refusing to start unbounded"
            exit 2 ;;
  *) SCOPE_TIME=(-p RuntimeMaxSec="$CLAUDE_SCOPE_RUNTIME_MAX" -p TimeoutStopSec=30) ;;
esac
unset CLAUDE_SCOPE_RUNTIME_MAX
trap ':' INT TERM HUP QUIT
CLAUDE_CODE_TOOL_MEMORY_LIMIT="$TOOL_MEM" systemd-run --user --scope --quiet \
  --slice=claude-seats.slice \
  --unit="$SCOPE_NAME" \
  -p MemoryMax="$MEM_MAX" \
  -p MemorySwapMax="$SWAP_MAX" \
  -p MemoryAccounting=yes \
  -p OOMPolicy=continue \
  -p Delegate=yes \
  "${SCOPE_TIME[@]}" \
  -- bash -c "$SEAT_INNER" claude-seat "$CLAUDE_BIN" "$@" 9<&-
rc=$?
reset_terminal
exit "$rc"
# OOMPolicy=continue (2026-09-05): without it, systemd's default (stop) killed the
# WHOLE seat when the kernel OOM-killed one runaway python child inside the scope —
# both live seats died mid-stream that day. With continue, the child dies alone and
# the seat keeps running; if claude itself is the balloon the outcome is unchanged.
