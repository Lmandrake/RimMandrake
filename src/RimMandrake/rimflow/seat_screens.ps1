# seat_screens.ps1 -Want 'CONDUCTOR|MESSENGER': the visible screen of each Windows Terminal window with one of these
# titles, read through UI Automation. It changes no focus, sends no key and works on a minimized window. Caller:
# seat_draft.py. Output: one JSON line {"windows": [{"name", "text", "bright", "error"}]}.
#   bright  true: a letter of the input box is in full colour (typed text). false: every letter after the first is
#           faint (Claude Code's grey suggested prompt; the first letter can carry the cursor). null: not known.
param([string]$Want = '')
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$A = [System.Windows.Automation.AutomationElement]
$TP = [System.Windows.Automation.TextPattern]
$TU = [System.Windows.Automation.Text.TextUnit]
$FAINT = 0x80      # WT halves the colour of faint text: 0xff -> 0x7f. Typed text on the dark profiles is 0xc0 or more

function Get-Bright($doc) {
    # From the last line that starts with the prompt mark, down to the rule under the box.
    $line = $doc.Clone()
    $line.MoveEndpointByRange('End', $line, 'Start')
    [void]$line.ExpandToEnclosingUnit($TU::Line)
    $box = @()
    while ($true) {
        $s = $line.GetText(-1)
        if ($s -match "^$([char]0x276F)") { $box = @($line.Clone()) }
        elseif ($s -match "^$([char]0x2500){10}") { if ($box.Count) { $last = $box }; $box = @() }
        elseif ($box.Count) { $box += $line.Clone() }
        if ($line.Move($TU::Line, 1) -eq 0) { break }
    }
    if (-not $last) { return $null }
    $seen = 0
    foreach ($l in $last) {
        $ch = $l.Clone()
        $ch.MoveEndpointByRange('End', $ch, 'Start')
        [void]$ch.ExpandToEnclosingUnit($TU::Character)
        while ($ch.CompareEndpoints('Start', $l, 'End') -lt 0) {
            $c = $ch.GetText(1)
            if ($c.Trim() -and $c -ne [string][char]0x276F) {
                $seen++
                if ($seen -gt 1) {
                    $f = $ch.GetAttributeValue($TP::ForegroundColorAttribute)
                    $b = $ch.GetAttributeValue($TP::BackgroundColorAttribute)
                    if ($f -isnot [int] -or $b -isnot [int]) { return $null }
                    foreach ($k in 0, 8, 16) {
                        if ((($b -shr $k) -band 255) -ge 0x60) { return $null }     # a light background: not judged
                    }
                    foreach ($k in 0, 8, 16) {
                        if ((($f -shr $k) -band 255) -ge $FAINT) { return $true }
                    }
                }
            }
            if ($ch.Move($TU::Character, 1) -eq 0) { break }
        }
    }
    if ($seen -gt 1) { return $false }
    return $null
}

$names = @($Want -split '\|' | Where-Object { $_ })
$isWt = New-Object System.Windows.Automation.PropertyCondition($A::ClassNameProperty, 'CASCADIA_HOSTING_WINDOW_CLASS')
$isTerm = New-Object System.Windows.Automation.PropertyCondition($A::ClassNameProperty, 'TermControl')
$out = @()
foreach ($w in $A::RootElement.FindAll('Children', $isWt)) {
    $title = $w.Current.Name
    if (-not ($names | Where-Object { $title -eq $_ -or $title.StartsWith("$_ ") })) { continue }
    try {
        $controls = $w.FindAll('Descendants', $isTerm)
        if ($controls.Count -eq 0) {
            $out += @{ name = $title; text = $null; bright = $null; error = 'the window has no terminal control' }
        }
        foreach ($t in $controls) {
            $doc = $t.GetCurrentPattern($TP::Pattern).DocumentRange
            $bright = $null
            try { $bright = Get-Bright $doc } catch { $bright = $null }
            $out += @{ name = $title; text = $doc.GetText(-1); bright = $bright; error = $null }
        }
    } catch { $out += @{ name = $title; text = $null; bright = $null; error = "$_" } }
}
ConvertTo-Json -Compress -Depth 4 @{ windows = @($out) }
