#!/usr/bin/env bash
# A successful hostname query can be followed by a failed audit query. Stub every remote call.
set -uo pipefail
verify=$(dirname "${BASH_SOURCE[0]}")/verify_from_archmagi.sh

probe() (
    export STEVE_USER=stub
    scenario=$1
    ssh() {
        case "${!#}" in
            hostname) echo SteveDesktop ;;
            'uname -r; systemctl is-system-running') printf 'microsoft\nrunning\n' ;;
            'wsl.exe -d Ubuntu -- uname -r') echo microsoft ;;
            *LastBootUpTime*)
                if [ "$scenario" = disconnected ]; then
                    echo 'ssh: connection reset' >&2
                    return 255
                fi
                echo '1.00:00 since 2026-12-27 09:00'
                ;;
            *'df -P -BG /'*)
                case "$scenario" in
                    disconnected) echo 'ssh: connection reset' >&2; return 255 ;;
                    malformed) echo 'Filesystem 1G-blocks Used Available Capacity Mounted on' ;;
                    *) echo '/dev/sda 60G 20G 40G 34% /' ;;
                esac
                ;;
            *) return 1 ;;
        esac
    }
    tailscale() {
        case "$1" in
            ip) echo 100.64.0.1 ;;
            status) echo '{}' ;;
        esac
    }
    powershell.exe() { return 1; }
    wslpath() { return 1; }
    timeout() { return 1; }
    # Source through a subshell so the audit's exit is observed and all commands stay local.
    source "$verify"
)

check() {
    local scenario=$1 uptime=$2 disk=$3 count rc=0 out
    out=$(probe "$scenario") || rc=$?
    count=$(awk '/^FAIL[[:space:]]/ {n++} END {print n+0}' <<< "$out")
    if ! grep -Eq "$uptime" <<< "$out" || ! grep -Eq "$disk" <<< "$out" || [ "$rc" -ne "$count" ]; then
        printf 'FAIL %s (exit %s, %s FAIL lines)\n%s\n' "$scenario" "$rc" "$count" "$out"
        return 1
    fi
    printf 'PASS %s\n' "$scenario"
}

failed=0
check healthy '^PASS +uptime +1\.00:00 since' '^PASS +disk_wsl +40G free of 60G on /$' || failed=1
check disconnected '^FAIL +uptime .*connection reset' '^FAIL +disk_wsl .*connection reset' || failed=1
check malformed '^PASS +uptime +1\.00:00 since' '^FAIL +disk_wsl ' || failed=1
exit "$failed"
