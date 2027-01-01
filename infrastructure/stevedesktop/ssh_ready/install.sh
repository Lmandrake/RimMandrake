#!/bin/bash
# install.sh - an ssh login on Guardian never waits for the hard disk. In force at once and at every later boot; restarts
# neither Linux nor tailscaled. Rerunnable. Run in Guardian's WSL as mandrake (uses sudo):
#   bash infrastructure/stevedesktop/ssh_ready/install.sh
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
for s in tailscaled.service systemd-logind.service dbus.service; do
    s=$(systemctl show "$s" -p Id --value)      # dbus.service is an alias on some releases
    sudo install -D -m 0644 "$H/50-rm-stay-in-memory.conf" "/etc/systemd/system/$s.d/50-rm-stay-in-memory.conf"
done
sudo install -D -m 0644 "$H/50-rm-ssh-room.conf" /etc/systemd/system/system.slice.d/50-rm-ssh-room.conf
sudo install -D -m 0755 "$H/hold_files.py" /usr/local/lib/rm-ssh-ready/hold_files.py
sudo install -m 0644 "$H/rm-ssh-ready.service" /etc/systemd/system/rm-ssh-ready.service
sudo systemctl daemon-reload
sudo systemctl enable rm-ssh-ready.service
sudo systemctl restart rm-ssh-ready.service
for f in system.slice/memory.min system.slice/tailscaled.service/memory.min; do
    got=$(cat "/sys/fs/cgroup/$f")
    [ "$got" -gt 0 ] || { echo "NOT IN FORCE: the kernel reads $f = $got" >&2; exit 1; }
    echo "in force: $f = $((got / 1048576)) MB"
done
for _ in $(seq 60); do          # the first read of the files is from the hard disk
    kb=$(awk '/VmLck/{print $2}' "/proc/$(systemctl show rm-ssh-ready.service -p MainPID --value)/status" 2>/dev/null || echo 0)
    [ "${kb:-0}" -gt 50000 ] && { echo "in force: $((kb / 1024)) MB of login files held"; exit 0; }
    sleep 2
done
echo "NOT IN FORCE: rm-ssh-ready.service holds ${kb:-0} kB" >&2
exit 1
