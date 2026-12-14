$c = Get-Counter '\Processor(_Total)\% Processor Time','\System\Processor Queue Length' -SampleInterval 5 -MaxSamples 6
$c.CounterSamples | Group-Object Path | ForEach-Object { "{0} mean={1}" -f $_.Name, [math]::Round(($_.Group | Measure-Object CookedValue -Average).Average,1) }
Get-Process RimWorld | ForEach-Object { "RW pid={0} cpu_s={1}" -f $_.Id,[math]::Round($_.CPU,0) }
