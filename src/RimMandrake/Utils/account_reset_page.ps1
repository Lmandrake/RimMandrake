# account_reset_page.ps1: read ONE signed-in account page as text, through Windows accessibility. Read only.
# Called by account_resets.py (design/specs/2026-12-22-account-resets/boundary.md). It opens one new Chrome window on the
# page, prints the page's text lines, and closes that window. It clicks nothing, types nothing, sends no script to the page
# and saves no picture.
#   -Prof <folder>   a profile of his running Chrome; the window goes behind his windows
#   -Dir <folder>    a Chrome data folder that belongs to the tracker; the window opens outside every screen
#   -MinIdle <s>     opens nothing (PAGE-WAIT) while his last key or mouse move is nearer than this
#   -SignIn          with -Dir: opens that folder's window on his screen, for him to sign in, and leaves it to him
param([string]$Prof, [string]$Dir, [string]$Url, [int]$Wait = 25, [int]$MinIdle = 0, [switch]$SignIn)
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
 [DllImport("user32.dll")]public static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
 [StructLayout(LayoutKind.Sequential)]struct LII{public uint cb;public uint t;}
 [DllImport("user32.dll")]static extern bool GetLastInputInfo(ref LII l);
 // Seconds since his last input; 0 when it cannot be read, so an unread clock opens no window
 public static double IdleS(){var l=new LII();l.cb=8;return GetLastInputInfo(ref l)?unchecked((uint)Environment.TickCount-l.t)/1000.0:0;}
 public static List<long> All(uint pid){var o=new List<long>();EnumWindows((h,l)=>{var s=new StringBuilder(64);GetClassName(h,s,64);
  uint p;GetWindowThreadProcessId(h,out p);
  if(s.ToString()=="Chrome_WidgetWin_1"&&IsWindowVisible(h)&&(pid==0||p==pid)){var t=new StringBuilder(400);GetWindowText(h,t,400);
  if(t.ToString().EndsWith("Google Chrome"))o.Add(h.ToInt64());}return true;},IntPtr.Zero);return o;}
}
"@
$chrome = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
if (-not (Test-Path $chrome)) { 'PAGE-ERROR no Chrome at its usual path'; exit 3 }
$own = '--no-first-run', '--no-default-browser-check'
if ($SignIn) { Start-Process $chrome -ArgumentList (@("--user-data-dir=`"$Dir`"") + $own + @('--new-window', $Url)); 'SIGN-IN window opened'; exit 0 }
$idle = [W]::IdleS()
if ($idle -lt $MinIdle) { 'PAGE-WAIT the keyboard was used {0:N0} s ago' -f $idle; exit 4 }
$prev = [W]::GetForegroundWindow(); $before = @(); $mine = 0
if ($Dir) {
  # A Chrome that already runs on this folder takes the new window into its own process, where $mine never finds it
  $named = '--user-data-dir="?' + [regex]::Escape($Dir) + '(?=["\s]|$)'
  if (@(Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" | Where-Object { $_.CommandLine -match $named }).Count) {
    'PAGE-ERROR the Chrome of this folder is still running; close its window, or its icon by the clock'; exit 3 }
  # Outside every screen; the switches keep Chrome drawing a window that nobody can see
  $flags = @("--user-data-dir=`"$Dir`"") + $own + @('--disable-features=CalculateNativeWinOcclusion', '--disable-backgrounding-occluded-windows',
    '--disable-renderer-backgrounding', '--force-renderer-accessibility', '--window-position=-20000,-20000', '--window-size=1300,1500', '--new-window', $Url)
  $mine = (Start-Process $chrome -PassThru -ArgumentList $flags).Id
} else {
  $before = [W]::All(0)
  if ($before.Count -eq 0) { 'PAGE-ERROR his Chrome is not running, and this program does not start it'; exit 3 }
  Start-Process $chrome -ArgumentList "--profile-directory=`"$Prof`"", '--new-window', $Url
}
$h = 0
for ($i = 0; $i -lt 60 -and $h -eq 0; $i++) { Start-Sleep -Milliseconds 150; foreach ($x in [W]::All($mine)) { if (-not ($before -contains $x)) { $h = $x } } }
if ($h -eq 0) { 'PAGE-ERROR no new Chrome window came'; exit 3 }
$hp = [IntPtr]$h
if (-not $Dir) { [void][W]::SetWindowPos($hp, [IntPtr]1, 0, 0, 1300, 1500, 0x10) }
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
