# account_reset_page.ps1: read ONE page of his signed-in Chrome as text, through Windows accessibility. Read only.
# Called by account_resets.py page (design/specs/2026-12-22-account-resets/boundary.md). It opens one new Chrome window on
# the page, puts it behind his windows, prints the page's text lines, and closes that window. It clicks nothing, types
# nothing, sends no script to the page and saves no picture.
param([string]$Prof, [string]$Url, [int]$Wait = 25)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type @"
using System;using System.Text;using System.Collections.Generic;using System.Runtime.InteropServices;
public class W{
 public delegate bool P(IntPtr h,IntPtr l);
 [DllImport("user32.dll")]public static extern bool EnumWindows(P p,IntPtr l);
 [DllImport("user32.dll")]public static extern int GetClassName(IntPtr h,StringBuilder s,int n);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)]public static extern int GetWindowText(IntPtr h,StringBuilder s,int n);
 [DllImport("user32.dll")]public static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")]public static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")]public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")]public static extern bool SetWindowPos(IntPtr h,IntPtr a,int x,int y,int cx,int cy,uint f);
 [DllImport("user32.dll")]public static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);
 [DllImport("user32.dll")]public static extern bool IsWindow(IntPtr h);
 public static List<long> All(){var o=new List<long>();EnumWindows((h,l)=>{var s=new StringBuilder(64);GetClassName(h,s,64);
  if(s.ToString()=="Chrome_WidgetWin_1"&&IsWindowVisible(h)){var t=new StringBuilder(400);GetWindowText(h,t,400);
  if(t.ToString().EndsWith("Google Chrome"))o.Add(h.ToInt64());}return true;},IntPtr.Zero);return o;}
}
"@
$chrome = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
if (-not (Test-Path $chrome)) { 'PAGE-ERROR no Chrome at its usual path'; exit 3 }
$prev = [W]::GetForegroundWindow(); $before = [W]::All()
if ($before.Count -eq 0) { 'PAGE-ERROR his Chrome is not running, and this program does not start it'; exit 3 }
Start-Process $chrome -ArgumentList "--profile-directory=`"$Prof`"", '--new-window', $Url
$h = 0
for ($i = 0; $i -lt 60 -and $h -eq 0; $i++) { Start-Sleep -Milliseconds 150; foreach ($x in [W]::All()) { if (-not $before.Contains($x)) { $h = $x } } }
if ($h -eq 0) { 'PAGE-ERROR no new Chrome window came'; exit 3 }
$hp = [IntPtr]$h
[void][W]::SetWindowPos($hp, [IntPtr]1, 0, 0, 1300, 1500, 0x10)
[void][W]::SetForegroundWindow($prev)
try {
  $root = [System.Windows.Automation.AutomationElement]::FromHandle($hp)
  $isDoc = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Document)
  $t0 = Get-Date; $txt = ''; $same = 0
  while (((Get-Date) - $t0).TotalSeconds -lt $Wait) {
    Start-Sleep -Milliseconds 1500
    $d = $root.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $isDoc); if ($d -eq $null) { continue }
    $n = ''
    foreach ($e in $d.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition)) {
      $c = $e.Current; if ($c.Name) { $n += ("[{0}] {1}`n" -f $c.ControlType.ProgrammaticName.Replace('ControlType.', ''), $c.Name) } }
    if ($n -eq $txt -and $n.Length -gt 400) { $same++ } else { $same = 0 }
    $txt = $n; if ($same -ge 3) { break }
  }
  $txt
} finally {
  [void][W]::PostMessage($hp, 0x10, [IntPtr]::Zero, [IntPtr]::Zero); Start-Sleep -Milliseconds 900
  if ([W]::IsWindow($hp)) { 'PAGE-LEFT-OPEN the window this program opened did not close' }
}
