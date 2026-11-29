#!/bin/bash
# install.sh - install rm-clone-return (the stray pool clone sweep) as a user timer on SteveDesktop. Rerunnable.
# Run on SteveDesktop from a checkout of this repo: bash infrastructure/stevedesktop/clone_return/install.sh
set -euo pipefail
H="$(cd "$(dirname "$0")" && pwd)"
install -D -m 0644 "$H/rm-clone-return.service" "$HOME/.config/systemd/user/rm-clone-return.service"
install -D -m 0644 "$H/rm-clone-return.timer" "$HOME/.config/systemd/user/rm-clone-return.timer"
systemctl --user daemon-reload
systemctl --user enable --now rm-clone-return.timer
echo "installed: rm-clone-return.timer (user, hourly); reading: journalctl --user -u rm-clone-return.service"
