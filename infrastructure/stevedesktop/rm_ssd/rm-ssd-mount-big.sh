#!/bin/bash
# rm-ssd-mount-big.sh - mount SteveDesktop's second work disk at /home/mandrake/rmbig (stage 2 of
# RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A; study 2026-12-12-machine-disk-layout, configuration A).
# The disk is C:\WSL\rmssd\rmbig.vhdx (300 GB, fixed, ext4 label rmbig) on the NVMe. Windows attaches it (the \RM SSD Attach
# task, as for rm.vhdx); this mounts it by label. Run as root by rm-ssd-mount-big.service at every boot of the distro.
# Like rm-ssd-mount.sh: no time limit on the wait, and the empty folder under the mount is immutable (chattr +i), so a
# tool that runs before the mount fails instead of writing the hard disk.
LABEL=rmbig
MP=/home/mandrake/rmbig
TASK='\RM SSD Attach'
n=0
while ! mountpoint -q "$MP"; do
    dev=$(blkid -L "$LABEL" 2>/dev/null)
    if [ -n "$dev" ]; then
        if mount -o noatime "$dev" "$MP"; then echo "mounted $dev at $MP"; break; fi
        echo "mount of $dev at $MP failed; retrying"
    elif [ $((n % 6)) -eq 0 ]; then
        if /mnt/c/Windows/System32/schtasks.exe /run /tn "$TASK" >/dev/null 2>&1; then echo "disk $LABEL absent: asked Windows to run $TASK"
        else echo "disk $LABEL absent and schtasks.exe could not run $TASK (interop?); the task's own beat will attach it"; fi
    fi
    n=$((n + 1))
    sleep 10
done
mountpoint -q "$MP" && echo "$MP is $(findmnt -n -o SOURCE,UUID --mountpoint "$MP")"
