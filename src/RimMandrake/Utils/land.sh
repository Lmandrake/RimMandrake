#!/bin/sh
# land.sh - publish ONE explicit commit (or explicit paths) onto origin/main by plumbing.
#   land.sh <sha> <path>...            replay <sha> onto origin/main; every path <sha> changes must be
#                                      one of (or under) the listed paths, else REFUSED
#   land.sh -m "<msg>" <path>...       build the commit itself from the working-tree content of the
#                                      paths, in a TEMP index seeded from origin/main (shared HEAD,
#                                      shared index and peers' unstaged edits are never read/touched)
# Refuses: no sha/paths, merge/root commits, a sha already in origin/main (ancestor or patch-equivalent
# per git cherry), paths outside the list. Push is fast-forward only. Prints PUBLISHED <sha>.
# After the push it records the new origin/main and runs seat_sync.py --no-fetch (beside this file), which
# realigns the clone's main with `git reset --keep` only when every local commit is already upstream, else
# says why not (stderr). LAND_SYNC=0 skips that. stdout stays the one PUBLISHED line.
# In a helper run (RM_ROLE_UNIT set), a landing that changes a path ./publish runs pipeline tests for (land_door.py
# reads the landing tree's pipeline_tests.d) is REFUSED and names ./publish: land.sh runs no door checks, and a
# second door would drift from publish.py's (RIMMANDRAKE_GATE_HELPER_LAND_SH_RED_LINT_SLIPPED_PAST). An unreadable
# list is COULD NOT LOOK, exit 5, and nothing lands. Page: design/specs/2026-11-28-land-sh-helper-door/boundary.md.
# Env: LAND_REPO (default: the clone the cwd is in), LAND_REMOTE (origin), LAND_BRANCH (main), LAND_SYNC (1),
# LAND_RACE_PAUSE_MAX_S (4), LAND_UNCONFIRMED_MAX (5).
# LAND_EXPECT (optional): lines "<blob> <path>", the content the caller made its change from (`absent`: no such path).
# Each build checks origin's tip: a path whose blob there is another one is REFUSED (exit 2) and nothing lands, so
# a change made on a stale clone never overwrites a newer origin. Page: old-pipeline:design/specs/2026-12-11-stage-act-lands-on-its-base/boundary.md.
set -eu
die() { echo "REFUSED: $*" >&2; exit 2; }
cnl() { echo "COULD NOT LOOK: $*" >&2; exit 5; }
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=${LAND_REPO:-$(git rev-parse --show-toplevel 2>/dev/null)} || true
[ -n "$REPO" ] || die "not inside a git clone and LAND_REPO is unset"
REM=${LAND_REMOTE:-origin}; BR=${LAND_BRANCH:-main}
[ $# -ge 1 ] || die "no sha. usage: land.sh <sha> <path>...  |  land.sh -m <msg> <path>..."
cd "$REPO"
MODE=sha; MSG=
if [ "$1" = "-m" ]; then
  [ $# -ge 3 ] || die "-m needs a message and at least one path"
  MODE=paths; MSG=$2; shift 2
else
  SHA=$1; shift
  [ $# -ge 1 ] || die "no paths listed; list every path the commit may change"
  C=$(git rev-parse --verify -q "$SHA^{commit}") || die "'$SHA' is not a commit"
fi
covered() {
  p=$1; shift
  # git quotes a path holding a newline, tab, quote or backslash: that line is not the path, so it can match no
  # listed path (a caller listing the quoted spelling would otherwise pass it); such a path is refused by name
  case $p in \"*) die "'$p' holds a character git quotes; land.sh cannot check it against the list: use ./publish";; esac
  for a in "$@"; do
    a=${a%/}
    [ "$p" = "$a" ] && return 0
    case $p in "$a"/*) return 0;; esac
  done
  return 1
}

TMPB="${TMPDIR:-/tmp}/land.$$"; IDX="$TMPB.idx"
trap 'rm -f "$TMPB" "$TMPB.push" "$TMPB.door" "$TMPB.hits" "$TMPB.expect" "$TMPB.add" "$TMPB.rm" "$IDX"' EXIT

# a helper run lands no path that ./publish checks at its door: refuse it and name ./publish
door() {
  [ -n "${RM_ROLE_UNIT:-}" ] || return 0
  # -z: a path git would quote (a tab, a newline, a double quote) reaches land_door.py as it is, and matches its glob
  git -c core.quotePath=false diff-tree -z --no-commit-id --name-only -r "$UP" "$T" > "$TMPB.door" \
    || cnl "cannot list the paths this landing changes; nothing landed"
  # land_door.py reads the landing tree's pipeline_tests.d (one file per row) with git; no list there: exit 0
  rc=0; python3 "$HERE/land_door.py" "$T" < "$TMPB.door" > "$TMPB.hits" || rc=$?
  case $rc in
    0) return 0;;
    3) die "this helper run ($RM_ROLE_UNIT) lands pipeline paths, which ./publish checks at its door and land.sh does not: \
$(head -n 5 "$TMPB.hits" | paste -sd ' ' -)$([ "$(wc -l < "$TMPB.hits")" -gt 5 ] && echo ' ...'). Land them with ./publish -m \"<msg>\" <paths>";;
    *) cnl "land_door.py exited $rc (see above): which paths are pipeline paths is unknown; nothing landed";;
  esac
}

# LAND_EXPECT: each "<blob> <path>" line names the content the caller made its change from; origin's tip UP must still
# hold it (`absent`: no such path there), checked on every build, so a push that lost a race is checked again
expect_base() {
  [ -n "${LAND_EXPECT:-}" ] || return 0
  printf '%s\n' "$LAND_EXPECT" > "$TMPB.expect"
  while IFS= read -r line; do
    [ -n "$line" ] || continue
    want=${line%% *}; p=${line#* }
    [ "$p" != "$line" ] && [ -n "$p" ] || die "LAND_EXPECT line '$line' is not '<blob> <path>': nothing landed"
    have=$(git rev-parse -q --verify "$UP:$p" 2>/dev/null) || have=absent
    [ "$have" = "$want" ] || die "$REM/$BR changed '$p' since the base this landing was made from ($REM holds $have, the base was $want): nothing landed"
  done < "$TMPB.expect"
}

# fetch origin and build N on top of it (re-run when the push loses a race)
build() {
  # a peer's fetch in the same clone can win the ref update ("incorrect old value provided"): that fetch is tried
  # again; three failures in a row are a real fetch fault
  git fetch -q "$REM" "$BR" || { sleep 1; git fetch -q "$REM" "$BR"; } || { sleep 2; git fetch -q "$REM" "$BR"; } \
    || die "git fetch $REM $BR failed three times"
  # --verify -q: a failed bare rev-parse echoes its argument to stdout, which then sat in UP above the real sha
  UP=$(git rev-parse --verify -q "$REM/$BR^{commit}" || git rev-parse --verify -q "FETCH_HEAD^{commit}") \
    || die "cannot read $REM/$BR after the fetch"
  expect_base

  if [ "$MODE" = sha ]; then
    [ "$(git rev-list --parents -n1 "$C" | wc -w)" -eq 2 ] || die "$C is a root or merge commit"
    if git merge-base --is-ancestor "$C" "$UP"; then die "$C is already an ancestor of $REM/$BR"; fi
    git cherry "$UP" "$C" "$C^" 2>/dev/null | grep -q '^-' && die "$C is already on $REM/$BR (patch-equivalent)"
    # one path per line: git quotes a path holding a newline (or a quote or backslash), so it never reads as a
    # listed one; never -z through tr, which split such a path into two listed-looking names
    git -c core.quotePath=false diff-tree --no-commit-id --name-only -r "$C^" "$C" > "$TMPB"
    [ -s "$TMPB" ] || die "$C changes no paths"
    while IFS= read -r f; do
      covered "$f" "$@" || die "$C changes '$f', outside the listed paths"
    done < "$TMPB"
    T=$(git merge-tree --write-tree --merge-base="$C^" "$UP" "$C") || die "conflict replaying $C onto $UP"
    # the merge detects renames: our edit to a listed path can land on upstream's new, unlisted name; check what
    # the published commit itself changes, not only what $C changed
    git -c core.quotePath=false diff-tree --no-commit-id --name-only -r "$UP" "$T" > "$TMPB"
    while IFS= read -r f; do
      covered "$f" "$@" || die "replaying $C onto $UP changes '$f', outside the listed paths (an upstream rename?)"
    done < "$TMPB"
    # the GIT_AUTHOR_* prefixes belong on commit-tree: on the left of the pipe they reached only git show
    AN=$(git show -s --format=%an "$C"); AE=$(git show -s --format=%ae "$C"); AD=$(git show -s --format=%aI "$C")
    N=$(git show -s --format=%B "$C" | GIT_AUTHOR_NAME=$AN GIT_AUTHOR_EMAIL=$AE GIT_AUTHOR_DATE=$AD \
        git commit-tree "$T" -p "$UP" -F -)
  else
    rm -f "$IDX"
    GIT_INDEX_FILE=$IDX git read-tree "$UP"
    # one rm and one add for all paths: each index call rewrites the whole index (~84k entries in this repo), so one
    # call per path cost ~75 ms each on the Mac (waste read 122). NUL lists keep spaces, newlines and a leading '-'.
    : > "$TMPB.add"; : > "$TMPB.rm"
    for p in "$@"; do
      # --literal-pathspecs: a listed path is that path, never a glob ('a[1].txt' also matched a1.txt)
      [ -e "$p" ] || [ -n "$(git --literal-pathspecs ls-tree "$UP" -- "$p")" ] || die "path '$p' not in worktree or origin"
      if [ -e "$p" ]; then printf '%s\0' "$p" >> "$TMPB.add"; else printf '%s\0' "$p" >> "$TMPB.rm"; fi
    done
    # rm first: after `add -A <folder>` drops a deleted path under that folder, an rm of that path matches nothing and dies
    if [ -s "$TMPB.rm" ]; then
      GIT_INDEX_FILE=$IDX git --literal-pathspecs rm -q -r --cached --pathspec-from-file="$TMPB.rm" --pathspec-file-nul
    fi
    if [ -s "$TMPB.add" ]; then
      GIT_INDEX_FILE=$IDX git --literal-pathspecs add -A --pathspec-from-file="$TMPB.add" --pathspec-file-nul
    fi
    T=$(GIT_INDEX_FILE=$IDX git write-tree)
    [ "$T" != "$(git rev-parse "$UP^{tree}")" ] || die "nothing to land: paths already identical on $REM/$BR"
    N=$(printf '%s\n' "$MSG" | git commit-tree "$T" -p "$UP" -F -)
  fi
}

# For a guarded landing, even a rewind to an ancestor must rebuild and check that tip's bytes.
# N is a child of UP, so a push with this explicit lease is still fast-forward.
push_landing() {
  if [ -n "${LAND_EXPECT:-}" ]; then
    git push -q --force-with-lease="refs/heads/$BR:$UP" "$REM" "$N:refs/heads/$BR"
  else
    git push -q "$REM" "$N:refs/heads/$BR"
  fi
}

PAUSE_MAX=${LAND_RACE_PAUSE_MAX_S:-4}
UNCONFIRMED_MAX=${LAND_UNCONFIRMED_MAX:-5}
TRY=0
UNCONFIRMED=0
while :; do
  build "$@"
  door
  push_landing 2>"$TMPB.push" && break
  # the race also comes in a pre-push hook's words (the ledger lint's NOT_APPEND against the newer tip): any refusal
  # while origin moved off UP is the race, whatever it says; a refusal with origin standing still is a verdict
  NOW=$(git ls-remote "$REM" "refs/heads/$BR" 2>/dev/null | awk 'NR==1 {print $1}')
  MOVED=0
  if [ -n "$NOW" ] && [ "$NOW" != "$UP" ]; then
    MOVED=1
  fi
  if [ "$MOVED" -eq 0 ] && ! grep -q -e rejected -e non-fast-forward -e "fetch first" -e "stale info" "$TMPB.push"; then
    cat "$TMPB.push" >&2; die "push failed"
  fi
  TRY=$((TRY + 1))
  if [ "$MOVED" -eq 1 ]; then
    # confirmed race (origin advanced past UP): retry while origin makes progress, matching publish.py (MAX_TRIES
    # bounds only rejections with no observed advance; Ignition's walk look lost 5 races in 26 s on 2026-12-13)
    UNCONFIRMED=0
    echo "land.sh: origin moved during the push; rebuilding on the new tip (try $((TRY + 1)))" >&2
  else
    # rejection without an observed advance of origin (e.g. protected branch or remote hook): bound retries so a
    # permanent refusal never loops forever
    UNCONFIRMED=$((UNCONFIRMED + 1))
    [ "$UNCONFIRMED" -lt "$UNCONFIRMED_MAX" ] || { cat "$TMPB.push" >&2; die "push rejected $UNCONFIRMED times without origin moving"; }
    echo "land.sh: push rejected without a readable move of origin; retrying (try $((TRY + 1)))" >&2
  fi
  PAUSE=$TRY
  if [ "$PAUSE" -gt "$PAUSE_MAX" ]; then PAUSE=$PAUSE_MAX; fi
  if [ "$PAUSE" -gt 0 ]; then sleep "$PAUSE"; fi
done
git update-ref "refs/remotes/$REM/$BR" "$N" 2>/dev/null || true
if [ "${LAND_SYNC:-1}" != 0 ] && [ "$REM" = origin ] && [ "$BR" = main ] && [ -f "$HERE/seat_sync.py" ]; then
  # sha mode: $C is the commit this run just published as $N, a proof seat_sync's landed_twin cannot always rebuild (a
  # union shard plus a file origin changed since: RIMMANDRAKE_TRACE_DESIGNER_ROLE_CLONE_VANISHED_OPERATIONS_FAILS)
  SUP=; [ "$MODE" = sha ] && SUP="--superseded $C"
  # shellcheck disable=SC2086
  python3 "$HERE/seat_sync.py" --no-fetch --repo "$REPO" $SUP >&2 || echo "land.sh: clone left as is (see above); ./sync once it is safe" >&2
fi
echo "PUBLISHED $N"
