#!/bin/bash
# claude_routed.sh - run claude on the account the plan routes NEW processes to, for every launch that names no
# CLAUDE_CONFIG_DIR (design/specs/2026-12-20-per-process-accounts/boundary.md, a-direct-launch-gets-the-route-account).
#
# Why: the plan's switch moves the route (account_route.py), never the machine login ~/.claude. A claude started with
# no CLAUDE_CONFIG_DIR runs on the login. 2026-12-21 on Archmagi the route was lukas (48% left) and the login system
# (1% left): every judge, steward wake and calibration that ran `claude` straight from a timer spent system.
#
# Executed: exports the route's CLAUDE_CONFIG_DIR, then execs claude with every argument untouched.
# Sourced (claude_bounded.sh): only exports it, from the sourcing script's own arguments.
# account_route.py prints "<dir>\t<account>"; an empty dir is the machine login (the old launch). A caller's own
# CLAUDE_CONFIG_DIR (HanSolo, a test) is kept. A route that cannot be read is the old launch, never a failed one.
# RM_RUN_ACCOUNT=<acct> (detached_helper, a Fable run) names the account of this run alone; account_route.py reads it.
# RM_ACCOUNT_ROUTE=off skips it for one launch. RM_REAL_CLAUDE names the claude binary (a test's fake).
_rm_route_here="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
case "${1:-}" in
  auth|update|install|doctor|setup-token|--version|-v|--help|-h) ;;
  *)
    if [ -z "${CLAUDE_CONFIG_DIR:-}" ] && [ "${RM_ACCOUNT_ROUTE:-on}" != off ] && [ -f "$_rm_route_here/account_route.py" ]; then
      ROUTE_OUT="$(python3 "$_rm_route_here/account_route.py" dir 2>/dev/null)" || ROUTE_OUT=""
      ROUTE_DIR="${ROUTE_OUT%%$'\t'*}"
      if [ -n "$ROUTE_DIR" ] && [ -d "$ROUTE_DIR" ]; then
        export CLAUDE_CONFIG_DIR="$ROUTE_DIR" RM_CLAUDE_ACCOUNT_ROUTED="${ROUTE_OUT#*$'\t'}"
      fi
    fi ;;
esac
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  # a caller's env may hold no PATH or HOME (judge_beside passes a short list): bash's own default PATH finds python3
  exec "${RM_REAL_CLAUDE:-$(command -v claude || echo "${HOME:-$(getent passwd "$(id -u)" | cut -d: -f6)}/.local/bin/claude")}" "$@"
fi
