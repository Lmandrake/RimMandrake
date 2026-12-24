# SteveDesktop test-centre environment, sourced at the TOP of ~/.bashrc in SteveDesktop's WSL
# (before the "not interactive -> return" line, so ssh commands get it too):
#
#     [ -f ~/rm/runner/infrastructure/stevedesktop/testcentre_env.sh ] && . ~/rm/runner/infrastructure/stevedesktop/testcentre_env.sh
#
# GAME_PATHS_REWIRE_ONE_ENV_PER_MACHINE (2026-10-25). game_paths.py reads these, so every tool
# in the runner clone resolves SteveDesktop's install (D:\SteamLibrary) and the Windows user
# sjlewis's LocalLow instead of Archmagi's C:\ paths. The game there is ours outright (owner,
# 2026-10-25: "this game is ours to play with"): it runs with its normal save-data folder, and the
# runner owns ModsConfig.xml, Prefs.xml and Saves in it. Player.log is written to the same folder.
#
# WSLENV /p hands Windows python.exe (the only process that reaches the bridge on Windows
# loopback) the D:\ form of each path, and hands it back to `wsl.exe python3` children.

export RM_STEAMAPPS=/mnt/d/SteamLibrary/steamapps
export RM_GAME_USERDATA="/mnt/c/Users/sjlewis/AppData/LocalLow/Ludeon Studios/RimWorld by Ludeon Studios"
export RM_GAME_LOGDIR="$RM_GAME_USERDATA"
export RM_DATA_ROOT=/mnt/d/RimTest/data
export RM_INSTANCES_ROOT=/mnt/d/ClaudeWork/rimmandrake/instances   # game_instance.py: where games b's and c's data folders live
# Augur's folder on this machine (augur.service sets the same value). Without it augur_snapshot.py looks beside RM_DATA_ROOT, in
# /mnt/d/RimTest, where there is no Augur, and `./acct can-use agy` reads Gemini as UNMEASURED (2026-12-23).
export AUGUR_HOME=/mnt/d/ClaudeWork/augur
# No RM_GAME_INSTANCES here: game_instance.instances reads this machine's games from game_names.GAMES, the one list. The
# unset clears an old list that a shell started before 2026-12-22 still carries (a,b,c left Steve4 out).
unset RM_GAME_INSTANCES

for _v in RM_STEAMAPPS/p RM_GAME_USERDATA/p RM_GAME_LOGDIR/p RM_DATA_ROOT/p RM_INSTANCES_ROOT/p; do
    case ":${WSLENV:-}:" in *":$_v:"*) ;; *) WSLENV=${WSLENV:+$WSLENV:}$_v ;; esac
done
export WSLENV
unset _v

# A Tailscale SSH session has no Windows dirs on PATH; under WSL 3.0.5.0 (2026-12-13) it also has
# WSL_INTEROP unset, causing Windows .exe calls to fail with "Invalid argument" while /run/WSL/1_interop
# -> 2_interop hangs on the Session-0 boot init. Export the oldest live Session-1 /run/WSL/<pid>_interop
# socket (pid > 2, /proc/<pid> alive) when WSL_INTEROP is unset or dead, falling back to 1_interop last.
for _d in /mnt/c/Windows/System32 /mnt/c/Windows /mnt/c/Windows/System32/WindowsPowerShell/v1.0 \
          "/mnt/c/Program Files/Python313"; do
    case ":$PATH:" in *":$_d:"*) ;; *) [ -d "$_d" ] && PATH=$PATH:$_d ;; esac
done
export PATH
unset _d

_rm_wsl_flag=${RM_WSL_INTEROP_FLAG:-/proc/sys/fs/binfmt_misc/WSLInterop}
_rm_wsl_dir=${RM_WSL_DIR:-/run/WSL}
_rm_proc_dir=${RM_PROC_DIR:-/proc}
_rm_inherited=${WSL_INTEROP:-}
case "$_rm_inherited" in
    "$_rm_wsl_dir"/*_interop)
        _rm_pid=${_rm_inherited#"$_rm_wsl_dir"/}
        _rm_pid=${_rm_pid%_interop}
        case "$_rm_pid" in
            ''|*[!0-9]*) ;;
            *) if [ "$_rm_pid" -gt 2 ] && [ ! -d "$_rm_proc_dir/$_rm_pid" ]; then
                   _rm_inherited=""
               fi ;;
        esac ;;
esac
if [ -f "$_rm_wsl_flag" ] && [ ! -S "$_rm_inherited" ]; then
    _rm_best=""
    _rm_best_pid=0
    for _rm_s in "$_rm_wsl_dir"/*_interop; do
        [ -S "$_rm_s" ] && [ ! -L "$_rm_s" ] || continue
        _rm_b=${_rm_s##*/}
        _rm_pid=${_rm_b%_interop}
        case "$_rm_pid" in ''|*[!0-9]*) continue ;; esac
        [ "$_rm_pid" -gt 2 ] && [ -d "$_rm_proc_dir/$_rm_pid" ] || continue
        if [ -z "$_rm_best" ] || [ "$_rm_pid" -lt "$_rm_best_pid" ]; then
            _rm_best=$_rm_s
            _rm_best_pid=$_rm_pid
        fi
    done
    [ -z "$_rm_best" ] && [ -S "$_rm_wsl_dir/1_interop" ] && _rm_best="$_rm_wsl_dir/1_interop"
    [ -n "$_rm_best" ] && export WSL_INTEROP="$_rm_best"
    unset _rm_best _rm_best_pid _rm_s _rm_b _rm_pid
fi
unset _rm_wsl_flag _rm_wsl_dir _rm_proc_dir _rm_inherited _rm_pid

# RIMMANDRAKE_MOVE_STEVEDESKTOP_CLONES_TO_SSD_LINUX_DRIVE_SITS_ON_HARD_DISK (2026-11-25): ~/rm here is its own 80 GiB disk on
# the NVMe (infrastructure/stevedesktop/rm_ssd/), not the WSL volume. The pool's disk floor in slot_rules.json
# (ops.disk_brake_free_gb, 210 GB: one worst day of scratch growth on Archmagi's volume) is larger than this whole disk and
# would refuse every new pool clone. The danger here is the ~/rm disk filling mid-run, which breaks every run on it, so the
# floor keeps one run's worst growth free beyond the largest clone: a 4.8 GB fresh check tree (a red re-run's base tree
# while the machine's one kept tree in ~/rm/treecheck-kept is held; HEAD's commit re-runs in the checks' own tree)
# plus a 7 GB Saves backup seen in one pool clone (2026-11-22). Not covered: two red re-runs that need a fresh base tree
# at once (9.6 GB). The machine's one kept tree (5.2 GB) is made once and stays; rm-pool-room.timer reads the room each
# hour.
export RM_POOL_FLOOR_GB=12
# One check tree on this machine, by the owner's card of 2026-11-29 ("One check tree, and repack"): three trees of 5.2 GB
# (two slot trees and the text tree) filled 15 GB of the 80 GB disk. RM_TREECHECK_SLOTS=1: one publish at a time runs its
# door checks (treecheck_slots.py), on one kept tree (publish.py kept_n). PUBLISH_TEXT_IN_SLOT=1: a text-only publish takes
# that slot and tree too, so no text tree is made (design/specs/2026-11-24-treecheck-slots/boundary.md,
# a-one-tree-machine-checks-text-in-its-slot). Cost he accepted: publishes here check one at a time.
# RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT (the Conductor's order of 2026-12-03 on the owner's words "this
# must never happen again. It's not even CPU bound"): six publishes waited at the one slot for up to 2 hours while the
# processors stood mostly idle. The check trees move to the 1 TB disk at / (921 GB free; dd 1.1 GB/s write against the
# 80 GB volume's 320 MB/s), so the disk that set one tree no longer bounds the count: two slots, as a controlled trial
# (design/specs/2026-12-03-publish-gate-cost/trial_two_slots.md). Each tree is about 5.5 GB; two slot trees, the text tree,
# the verifier's tree and a red re-run's fresh tree are under 30 GB there.
# Undo (the setting before):  export RM_TREECHECK_SLOTS=1, and delete the RM_TREECHECK_KEPT_ROOT line.
export RM_TREECHECK_SLOTS=2
export PUBLISH_TEXT_IN_SLOT=1
export RM_TREECHECK_KEPT_ROOT=/home/mandrake/rmbig/treecheck-kept
# RIMMANDRAKE_STEVEDESKTOP_TWO_DISKS_MEASURE_THEN_PLACE (the owner, 2026-12-11: "large Linux disk, test it, then enable
# only the job types on it that tolerate non-SSD placement"). work_disk.py is the one decider: a job kind named in
# RM_BIG_KINDS puts its trees under RM_BIG_ROOT, on the 1 TB volume at / (the 14 TB hard disk); every other kind stays on
# ~/rm. The readings that decided each kind: design/specs/2026-12-11-stevedesktop-two-disks/measurements.md. `mod` (a
# full clone: a build, a deploy, an in-game visit) stays off: a cold read of one mod folder took 53-66 s there against
# 3.1-3.7 s on ~/rm. Switch a kind on or off here only; a clone already made on the volume stays seen either way.
# Undo: delete these two lines.
export RM_BIG_ROOT=/home/mandrake/rmbig
export RM_BIG_KINDS=scratch,helper,mod
# The door's checks write their temp files on ~/rm, not in the seat temp on the hard disk (publish.door_env): one sqlite-heavy
# check took 129-198 s with TMPDIR on the hard disk and 30-33 s on ~/rm (measurements.md above). Under ~/rm/scratch, so
# rm-scratch-reap ages out what a killed check leaves. Undo: delete this line.
export RM_CHECK_TMPDIR=/home/mandrake/rmbig/check-tmp
# RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A, stage 2 (Pick A of design/specs/2026-12-12-machine-disk-layout/study.md):
# /home/mandrake/rmbig is now its own 300 GB fixed disk on the NVMe (C:\WSL\rmssd\rmbig.vhdx, label rmbig, mounted by
# rm-ssd-mount-big.service), not a folder on the hard disk. So the three lines above changed together: RM_BIG_KINDS adds `mod`
# (a mod run's full clone: the cold-read cost that kept it off, 53-66 s, was the hard disk's), RM_TREECHECK_KEPT_ROOT and
# RM_CHECK_TMPDIR sit on it, and a seat launched from now on keeps its temp folder there (claude_bounded.sh reads
# SEAT_TMP_ROOT; claude-seat-tmp.conf ages it out like ~/.seat-tmp). A seat already running keeps ~/.seat-tmp.
# Undo: RM_BIG_KINDS=scratch,helper; RM_TREECHECK_KEPT_ROOT=/home/mandrake/rm-trees/treecheck-kept;
# RM_CHECK_TMPDIR=/home/mandrake/rm/scratch/check-tmp; delete the SEAT_TMP_ROOT line.
export SEAT_TMP_ROOT=/home/mandrake/rmbig/seat-tmp
# Row 0.3 of the same item: a publish makes its selection tree (821 MB, 18,672 files) and style tree (90 MB) in RAM, not in its
# clone's .git (publish.tree_room): 4.4 s on the NVMe and 22 to 32 s on the stalled hard disk against 3.7 s in RAM (study
# 2026-12-12). A tree that a killed publish leaves there is removed a day later. Undo: delete this line.
export RM_PUBLISH_TREE_DIR=/dev/shm/rm-publish
