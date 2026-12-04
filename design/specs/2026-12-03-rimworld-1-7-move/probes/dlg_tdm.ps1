param([int]$hwnd, [int]$id)
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class W { [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l); }
"@
$r = [W]::SendMessage([IntPtr]$hwnd, 0x466, [IntPtr]$id, [IntPtr]0)
"sent TDM_CLICK_BUTTON id=$id to hwnd=$hwnd -> $r"
