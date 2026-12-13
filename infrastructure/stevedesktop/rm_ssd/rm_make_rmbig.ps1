# rm_make_rmbig.ps1 - make C:\WSL\rmssd\rmbig.vhdx, a 300 GB fixed VHDX, with diskpart (stage 2, row 2.1 of
# RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A; design/specs/2026-12-12-machine-disk-layout/study.md section 6).
# Started elevated, once, by rm_ssd_attach.ps1 (task \RM SSD Attach) while C:\SteveDesktop\make_rmbig.flag exists and the
# disk file does not. It makes the disk under a temporary name and renames it when diskpart reports success, so the
# attach beats never see a half-made disk. It only creates: it attaches nothing and formats nothing.
# Log: C:\SteveDesktop\rm_make_rmbig.log
$dir = 'C:\WSL\rmssd'
$tmp = "$dir\rmbig_making.vhdx"
$big = "$dir\rmbig.vhdx"
$log = 'C:\SteveDesktop\rm_make_rmbig.log'
function Say($m) { Add-Content -Path $log -Value ('{0:yyyy-MM-dd HH:mm:ss} {1}' -f (Get-Date), $m) }
if (Test-Path $big) { Say "rmbig.vhdx exists; nothing to do"; exit 0 }
$free = (Get-PSDrive C).Free
if ($free -lt 320GB) { Say "C: free $([math]::Round($free/1GB,1)) GB is under 320 GB; not making the disk"; exit 1 }
if (Test-Path $tmp) { Say "a leftover $tmp is deleted (a failed earlier make)"; Remove-Item -LiteralPath $tmp -Force }
$script = "$env:TEMP\rm_make_rmbig_diskpart.txt"
Set-Content -Path $script -Value "create vdisk file=`"$tmp`" maximum=307200 type=fixed" -Encoding ASCII
Say "diskpart: create vdisk $tmp maximum=307200 MB type=fixed (C: free $([math]::Round($free/1GB,1)) GB)"
$t0 = Get-Date
$out = (& diskpart.exe /s $script 2>&1 | Out-String).Trim()
$rc = $LASTEXITCODE
Say ("diskpart rc={0} after {1:n0} s: {2}" -f $rc, ((Get-Date) - $t0).TotalSeconds, (($out -replace '(\d+ percent completed\s*)+', ' ') -replace '\s+', ' '))
Remove-Item -LiteralPath $script -Force -ErrorAction SilentlyContinue
if ($rc -eq 0 -and (Test-Path $tmp)) {
    $len = (Get-Item $tmp).Length
    if ($len -ge 307200MB) { Rename-Item -LiteralPath $tmp -NewName 'rmbig.vhdx'; Say "made $big, $len bytes" }
    else { Say "FAILED: $tmp is $len bytes, under 300 GB; left in place" }
} else { Say "FAILED: no disk file made; $tmp left for a person to read" }
