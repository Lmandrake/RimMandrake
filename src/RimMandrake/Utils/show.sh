#!/usr/bin/env bash
# show.sh — open a path in Windows File Explorer, from WSL.
#
#   ./src/RimMandrake/Utils/show.sh agents                          # repo-relative dir
#   ./src/RimMandrake/Utils/show.sh design/Jawa/worldbuilding/roster_v2.md      # repo-relative file
#   ./src/RimMandrake/Utils/show.sh /mnt/c/Users/Mandrake           # absolute WSL path
#   ./src/RimMandrake/Utils/show.sh 'file:///D:/Luke/dev/a%20b.md'  # file:/// URL, %20 decoded
#   ./src/RimMandrake/Utils/show.sh a b c                           # several, one window each
#
# FILE -> opens the containing folder with the file SELECTED.
# DIR  -> opens the folder itself.
#
# Terminal hyperlinks (OSC 8) and markdown links are inert in this setup, so a
# report cannot be clicked. Reports give plain native paths (never file:/// or %20,
# global CLAUDE.md "Full paths"), and this is what runs when the owner says "show me".
#
# The window comes to the FRONT (owner, 2026-12-05: a picture shown to him is never sent behind his windows):
# open_front.py starts Explorer and raises its window. Exit 0 opened in front; 1 opened, not seen in front;
# 2 a path refused. (explorer.exe itself exits 1 on success; open_front.py never reads its status.)
#
# A path that does not exist is refused by name. It never silently opens the
# parent — "here is the folder, your file is not in it" is the wrong answer to
# "show me the file".

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"

usage() {
    echo "usage: $0 <path> [path...]" >&2
    echo "  path: repo-relative | /mnt/... | C:\\... | file:///... (%20 ok)" >&2
    echo "  file -> folder opened with it selected;  dir -> opened directly" >&2
}

# --- %XX -> byte. Only real hex pairs; a bare % passes through untouched.
# printf -v, not a subshell, so a decoded newline is not eaten.
pct_decode() {
    local s=$1 out= hex
    while [[ $s == *%* ]]; do
        out+=${s%%\%*}; s=${s#*%}; hex=${s:0:2}
        if [[ $hex =~ ^[0-9A-Fa-f]{2}$ ]]; then
            printf -v hex '%b' "\\x$hex"; out+=$hex; s=${s:2}
        else
            out+='%'
        fi
    done
    printf '%s' "$out$s"
}

# --- anything -> WSL path. Existence is checked on this side.
to_wsl() {
    local p=$1
    case $p in
        file://*)
            p=$(pct_decode "${p#file://}")
            # file:///D:/x -> /D:/x ; drop the leading slash off the drive
            [[ $p =~ ^/[A-Za-z][:|] ]] && p=${p#/}
            ;;
    esac
    p=${p//|/:}                                  # legacy D|/ drive form
    case $p in
        /*) printf '%s' "$p"; return ;;          # already WSL-absolute
        [A-Za-z]:[/\\]*)                         # Windows path
            if command -v wslpath >/dev/null 2>&1; then
                wslpath -u "$p" 2>/dev/null && return
            fi
            local drive
            drive=$(printf '%s' "${p:0:1}" | tr '[:upper:]' '[:lower:]')
            printf '/mnt/%s/%s' "$drive" "$(printf '%s' "${p:3}" | tr '\\' '/')"
            return ;;
    esac
    printf '%s/%s' "$REPO_ROOT" "$p"             # repo-relative
}

# --- WSL path -> Windows path. wslpath when present, manual otherwise.
to_win() {
    local p=$1
    if command -v wslpath >/dev/null 2>&1; then
        wslpath -w "$p" 2>/dev/null && return
    fi
    # /mnt/d/a/b -> D:\a\b
    if [[ $p =~ ^/mnt/([A-Za-z])(/.*)?$ ]]; then
        local drive rest=${BASH_REMATCH[2]:-/}
        drive=$(printf '%s' "${BASH_REMATCH[1]}" | tr '[:lower:]' '[:upper:]')
        printf '%s:%s' "$drive" "$(printf '%s' "$rest" | tr '/' '\\')"
        return
    fi
    echo "$0: not reachable from Windows: $p" >&2
    return 1
}

case "${1:-}" in
    -h|--help) usage; exit 0 ;;
    "")        usage; exit 2 ;;
esac

rc=0
for arg in "$@"; do
    wsl=$(to_wsl "$arg")
    if [ ! -e "$wsl" ]; then
        echo "$0: no such path: $wsl" >&2
        rc=2
        continue
    fi
    win=$(to_win "$wsl") || { rc=2; continue; }

    # open_front.py starts Explorer (a file: its folder with the file selected) and brings the window to the front:
    # a start from WSL alone opens it behind his windows (measured 2026-12-05). Its line says IN FRONT, NOT IN FRONT
    # or COULD NOT LOOK; its exit 1 or 3 (opened, not seen in front) is exit 1 here, its exit 2 is exit 2.
    python3 "$REPO_ROOT/src/RimMandrake/Utils/open_front.py" --with explorer "$wsl"
    case $? in
        0) ;;
        2) rc=2 ;;
        *) [ "$rc" -eq 2 ] || rc=1 ;;
    esac
done
exit $rc
