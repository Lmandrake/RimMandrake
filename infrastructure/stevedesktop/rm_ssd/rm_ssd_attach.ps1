# rm_ssd_attach.ps1 - attach SteveDesktop's ~/rm disk (C:\WSL\rmssd\rm.vhdx, the NVMe) to the WSL VM when the VM is up
# and the disk is not attached (RIMMANDRAKE_MOVE_STEVEDESKTOP_CLONES_TO_SSD_LINUX_DRIVE_SITS_ON_HARD_DISK).
# Run by the task \RM SSD Attach (sjlewis, highest: `wsl --mount` needs administrator) at logon and every 2 min, through
# rm_ssd_attach.vbs (no console window, so no focus is taken from a game). WSL's rm-ssd-mount.service mounts it at ~/rm.
# Log C:\SteveDesktop\rm_ssd_attach.log: actions and failures only.
# Stage 2 of RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A (2026-12-12): the same task also makes (once) and
# attaches C:\WSL\rmssd\rmbig.vhdx, the 300 GB fixed second work disk (WSL's rm-ssd-mount-big.service mounts it at
# ~/rmbig). It is made only while the flag file C:\SteveDesktop\make_rmbig.flag exists and the disk file does not.
$vhd = 'C:\WSL\rmssd\rm.vhdx'
$big = 'C:\WSL\rmssd\rmbig.vhdx'
$bigflag = 'C:\SteveDesktop\make_rmbig.flag'
$log = 'C:\SteveDesktop\rm_ssd_attach.log'
$env:WSL_UTF8 = '1'
function Say($m) { Add-Content -Path $log -Value ('{0:yyyy-MM-dd HH:mm:ss} {1}' -f (Get-Date), $m) }
if ((Test-Path $log) -and (Get-Item $log).Length -gt 1MB) { Move-Item $log "$log.old" -Force }
# Stand aside while wsl.exe exports, imports, unregisters or stops the distro (as seats_watch.ps1 does).
$busy = Get-CimInstance Win32_Process -Filter "Name='wsl.exe'" |
    Where-Object { $_.CommandLine -match '--(export|import|unregister|shutdown|terminate)' }
if ($busy) { exit 0 }
# Make rmbig.vhdx once, when the flag asks for it. diskpart writes a fixed disk for minutes, longer than this task's time
# limit, so it runs in a child that WMI starts outside the task (rm_make_rmbig.ps1 makes it under a temporary name and
# renames it when done, so no beat ever attaches a half-made disk).
if ((Test-Path $bigflag) -and -not (Test-Path $big)) {
    $making = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'rm_make_rmbig' -or $_.Name -eq 'diskpart.exe' }
    if (-not $making) {
        $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\SteveDesktop\rm_make_rmbig.ps1"' }
        Say "make rmbig.vhdx: started child pid=$($r.ProcessId) rc=$($r.ReturnValue)"
    }
}
# No VM, nothing to attach to: the keepalive starts WSL and the next beat attaches. Never start WSL from here.
$running = ((& wsl.exe --list --running --quiet) -join ' ') -replace "`0", ''
if ($running -notmatch 'Ubuntu') { exit 0 }
$out = ((& wsl.exe --mount --vhd $vhd --bare 2>&1 | Out-String) -replace "`0", '').Trim()
$rc = $LASTEXITCODE
if ($rc -eq 0) { Say "attached $vhd" }
elseif ($out -notmatch 'ALREADY_ATTACHED') { Say "attach FAILED rc=$rc $out" }
# The second work disk: attach it bare too, once the file exists (WSL mounts it by its label).
if (Test-Path $big) {
    $out = ((& wsl.exe --mount --vhd $big --bare 2>&1 | Out-String) -replace "`0", '').Trim()
    $rc = $LASTEXITCODE
    if ($rc -eq 0) { Say "attached $big" }
    elseif ($out -notmatch 'ALREADY_ATTACHED') { Say "attach FAILED $big rc=$rc $out" }
}
