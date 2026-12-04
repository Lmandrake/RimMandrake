$ErrorActionPreference='Stop'
$r='D:\ClaudeWork\scratch\logs17\jt'; if (Test-Path $r) { cmd /c rmdir /s /q $r }
New-Item -ItemType Directory "$r\root","$r\A","$r\B" | Out-Null
cmd /c mklink /J "$r\root\Logs" "$r\A" | Out-Null
$fa=[IO.FileStream]::new("$r\root\Logs\Player.log",[IO.FileMode]::Create,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite)
$wa=[IO.StreamWriter]::new($fa); $wa.WriteLine("a1"); $wa.Flush()
# retarget while A's log is open through the junction
cmd /c rmdir "$r\root\Logs"; "rmdir junction rc=$LASTEXITCODE"
cmd /c mklink /J "$r\root\Logs" "$r\B" | Out-Null; "mklink rc=$LASTEXITCODE"
# game b's start as Waylith does it: delete prev, try move, open Create
if (Test-Path "$r\root\Logs\Player-prev.log") { Remove-Item "$r\root\Logs\Player-prev.log" }
"b-start sees Player.log in root\Logs: " + (Test-Path "$r\root\Logs\Player.log")
$fb=[IO.FileStream]::new("$r\root\Logs\Player.log",[IO.FileMode]::Create,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite)
$wb=[IO.StreamWriter]::new($fb); $wb.WriteLine("b1"); $wb.Flush()
cmd /c rmdir "$r\root\Logs"; cmd /c mklink /J "$r\root\Logs" "$r\A" | Out-Null; "back to A rc=$LASTEXITCODE"
$wa.WriteLine("a2"); $wa.Flush(); $wb.WriteLine("b2"); $wb.Flush()
"A: " + ((Get-Content "$r\A\Player.log") -join ',')
"B: " + ((Get-Content "$r\B\Player.log") -join ',')
"via junction: " + ((Get-Content "$r\root\Logs\Player.log") -join ',')
# can a real dir holding an open file be renamed? (the conversion question)
New-Item -ItemType Directory "$r\real" | Out-Null
$fr=[IO.FileStream]::new("$r\real\Player.log",[IO.FileMode]::Create,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite)
try { Rename-Item "$r\real" "real2"; "rename real dir with open file: OK" } catch { "rename real dir with open file: REFUSED " + $_.Exception.Message }
$wa.Close(); $wb.Close(); $fr.Close()
