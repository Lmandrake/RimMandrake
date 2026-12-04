A systemd unit that fetches git in ExecStartPre gets the 90 s default start limit unless TimeoutStartSec is set; a catch-up fetch after days of uptime is then killed on every restart and each kill leaves about 1 GB of tmp_pack garbage (rm-artpiped, 2026-12-04: 27 kills, 22 GB). Set the start limit above the fetch's own guard.
item: OPS_INGAME_VISIT_NO_PROGRESS_FYQL
