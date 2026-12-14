$os = Get-CimInstance Win32_OperatingSystem
"WIN_FREE_GB=" + [math]::Round($os.FreePhysicalMemory/1MB,1) + " TOTAL_GB=" + [math]::Round($os.TotalVisibleMemorySize/1MB,1)
$gpu = @{}
$gpuAvailable = $false
try { (Get-Counter '\GPU Process Memory(*)\Dedicated Usage' -ErrorAction Stop).CounterSamples | ForEach-Object { if ($_.InstanceName -match 'pid_(\d+)_') { $p=[int]$matches[1]; $gpu[$p] = [double]($gpu[$p]) + $_.CookedValue } }; $gpuAvailable = $true } catch { "GPU_COUNTER_ERR " + $_ }
Get-Process | Where-Object { $_.ProcessName -match 'RimWorld|vmmem' } | ForEach-Object {
    $dedicatedMB = if ($gpuAvailable) { [math]::Round($gpu[$_.Id]/1MB,0) } else { "unavailable" }
    "PROC {0} pid={1} priv_GB={2} ws_GB={3} gpu_ded_MB={4} start={5} path={6}" -f $_.ProcessName,$_.Id,[math]::Round($_.PrivateMemorySize64/1GB,2),[math]::Round($_.WorkingSet64/1GB,2),$dedicatedMB,$_.StartTime,$_.Path
}
if ($gpuAvailable) {
    $tot = 0; $gpu.Values | ForEach-Object { $tot += $_ }
    "GPU_DED_ALL_MB=" + [math]::Round($tot/1MB,0)
} else {
    "GPU_DED_ALL_MB=unavailable"
}
