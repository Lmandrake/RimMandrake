#!/bin/bash
# install.sh - bound the memory of all of mandrake's units on Guardian, live and for every later boot. Rerunnable.
# Run in Guardian's WSL as mandrake (uses sudo): bash infrastructure/stevedesktop/user_bound/install.sh
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
U=user@$(id -u).service
sudo install -D -m 0644 "$H/50-rm-user-bound.conf" "/etc/systemd/system/$U.d/50-rm-user-bound.conf"
sudo systemctl daemon-reload
got=$(cat "/sys/fs/cgroup/user.slice/user-$(id -u).slice/$U/memory.max")
want=$(systemctl show "$U" -p MemoryMax --value)
[ "$got" = "$want" ] && [ "$got" != max ] || { echo "NOT IN FORCE: the kernel reads $got, systemd reads $want" >&2; exit 1; }
echo "in force: $U may take $((got / 1073741824)) GB"
