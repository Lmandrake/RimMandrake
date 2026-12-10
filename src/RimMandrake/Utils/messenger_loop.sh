#!/usr/bin/env bash
# messenger_loop.sh CMD... — the MESSENGER tile's launch line, wrapped so the window restarts at a small context.
#
# Before each launch it writes the window's home (messenger.py install-home: CLAUDE.md is the role, and its two hooks).
# When that fails and the home holds no guard hook yet, no window starts (the window must never run without its guard).
# It runs CMD (the tile's claude_bounded.sh LAUNCH line, --remote-control 'MESSENGER'). When CMD exits and the
# messenger's Stop hook left restart.flag in the home (its context passed messenger.RESTART_TOKENS), the loop removes
# the flag and starts a fresh window in this tile. Any other exit ends the loop: 143 (the fleet stop) closes the tab,
# any other status drops to a login shell. Three quick restarts in a row (under 20 s each) stop the loop.
# Page: design/specs/2026-12-03-owner-messenger-window/boundary.md.
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
messenger="$here/../rimflow/messenger.py"
flag="${MESSENGER_HOME:-$PWD}/restart.flag"
quick=0
rc=0
while true; do
  if ! out="$(python3 "$messenger" install-home 2>&1)"; then
    if [ ! -f "${MESSENGER_HOME:-$PWD}/.claude/settings.json" ]; then
      echo "[messenger_loop] install-home failed and the home has no guard hook: no window starts. $out"
      rc=1
      break
    fi
    echo "[messenger_loop] install-home failed: the old home (role and guard) stands. $out"
  fi
  t0=$SECONDS
  if [ "$#" -gt 1 ]; then
    _store_vals="$(python3 "$here/../rimflow/seat_model.py" values --seat messenger)"
    _sm_rc=$?
    if [ "$_sm_rc" -ne 0 ] || [ -z "$_store_vals" ]; then
      echo "[messenger_loop] control store unreadable for seat messenger (exit $_sm_rc); refusing to launch with stale model" >&2
      [ "$_sm_rc" -ne 0 ] && exit "$_sm_rc"
      exit 3
    fi
    IFS=$'\t' read -r _sm_model _sm_effort <<< "$_store_vals"
    _cmd=()
    _skip=""
    for _arg in "$@"; do
      if [ -n "$_skip" ]; then _skip=""; continue; fi
      case "$_arg" in
        --model) _cmd+=(--model "$_sm_model"); _skip=1 ;;
        --model=*) _cmd+=(--model "$_sm_model") ;;
        --effort) _cmd+=(--effort "$_sm_effort"); _skip=1 ;;
        --effort=*) _cmd+=(--effort "$_sm_effort") ;;
        *) _cmd+=("$_arg") ;;
      esac
    done
    "${_cmd[@]}"
  else
    "$@"
  fi
  rc=$?
  [ -f "$flag" ] || break
  rm -f "$flag"
  if [ $((SECONDS - t0)) -lt 20 ]; then quick=$((quick + 1)); else quick=0; fi
  [ "$quick" -ge 3 ] && { echo "[messenger_loop] 3 quick restarts in a row: stopping the loop"; break; }
  echo "[messenger_loop] the window passed its context line: starting a fresh MESSENGER window"
done
[ "$rc" -eq 143 ] && exit 0
"${SHELL:-/bin/bash}" -l
exit "$rc"
