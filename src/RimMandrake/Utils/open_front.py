#!/usr/bin/env python3
r"""open_front.py - open a picture, page or folder for the owner, with its window IN FRONT.

The owner, 2026-12-05: "Oddu art approved, but please from now on when showing art to look at, do not force it to the
background. That is only for the Rimworld game itself during auto-testing." (RIMMANDRAKE_MAKE_EVERY_OPENER_OF_A_PICTURE_OR_PAGE_FOR)

THE CAUSE (read 2026-12-05). The Oddu pictures were opened with `powershell.exe Start-Process '<png>'` from WSL. No game
guard (launch_behind.py) was alive at that minute, and a guard acts only on game and Steam windows. A process that WSL
starts is not the foreground process and has no recent input, so Windows' foreground lock lets the viewer's window
appear behind the window that he is in (the taskbar button flashes). Measured on SteveDesktop: `--no-raise` below.

ONE SHARED OPENER. Every opener of a thing for him calls this: show.sh (Explorer), messenger.py `open` (Typora,
chrome.exe, show.sh), pages_open.py --show (Chrome), art/review_queue.py (a review sheet). One PowerShell process:
  1. records every top-level window;
  2. starts the target (Start-Process: the default viewer, chrome.exe --new-window, Typora, or explorer.exe /select);
  3. waits for the target's window: a new window on screen whose title holds the hint (the file name, or the folder
     name for Explorer) or whose process is the opener's, or an old window whose title took the hint (a viewer that
     reuses its window); when none comes, a window already on screen with the hint (the same thing shown again);
  4. brings that window to the front: the plain call, then an Alt tap (which gives this process the right to set the
     foreground), then a thread attach - the same three steps that launch_behind.py measured;
  5. reads the foreground, the window's rectangle and the work area of its screen, in real pixels, and prints one
     JSON line.
A window that stands partly outside that work area, or covers less than half of its height, is then moved by a second
PowerShell run: to the right half of the work area (the Conductor's terminal stands at the lower left), or the whole
work area when a half is narrower than HALF_MIN_W. It is measured again. A window that stands well is not touched.
(2026-12-30: Chrome put a page almost wholly below the screen and the answer still said IN FRONT.)

    open_front.py [--with default|chrome|typora|explorer] [--no-raise] TARGET...
        TARGET: a WSL path, a Windows path (D:\...), or a web address.
        default opener: .md -> Typora, .html/.htm/web address -> chrome.exe, a folder -> Explorer, another file -> its
        Windows default viewer. --with explorer on a file opens its folder with the file selected.
        --no-raise: start it as a bare Start-Process does and only measure where its window lands (the cause); it
        moves nothing.

Exit (the worst over the targets): 0 opened, wholly on a screen and in front; 1 opened, and measured NOT in front or
NOT WHOLLY ON THE SCREEN; 2 could not open (no such path, no Windows path, the start failed); 3 COULD NOT LOOK (no
window of it seen, the window could not be measured, PowerShell gave no answer).

WAIT_S 30: danger, an opener that waits for ever for a window that never comes (a viewer that fails to start). The
slowest start measured was a cold viewer of a few seconds; 30 s is past 10 x that. The poll ends at the window.
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WAIT_S = 30
POWERSHELL = shutil.which("powershell.exe") or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
TYPORA = r"C:\Program Files\Typora\Typora.exe"
MARKDOWN = (".md", ".markdown")
HTML = (".html", ".htm")
URL = re.compile(r"https?://[^\s'\"`<>]+\Z", re.I)
APPS = ("default", "chrome", "typora", "explorer")
# The process that owns each opener's window. The default viewer is any process: its window is found by its title.
PROCS = {"chrome": ["chrome"], "typora": ["Typora"], "explorer": ["explorer"], "default": []}
IN_FRONT = ("already", "plain", "alt", "attach")
# The least width, in real pixels, of a half of the work area that a page is put in; a narrower half reads badly, so the
# window then takes the whole work area. Both screens of Archmagi (3840 and 2560 wide) take the half.
HALF_MIN_W = 1280

# C# 5: Windows PowerShell 5.1 compiles Add-Type with the old compiler (no interpolation, no => members).
CS = r'''
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

public static class RmFront {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern bool IsWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint cmd);
  [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint flags);
  [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h, int a, out int v, int sz);
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
  [DllImport("user32.dll")] static extern bool AttachThreadInput(uint a, uint b, bool at);
  [DllImport("user32.dll")] static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();

  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int l, t, r, b; }
  [StructLayout(LayoutKind.Sequential)] public struct MONITORINFO { public int cb; public RECT mon; public RECT work; public uint flags; }
  [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr c);
  [DllImport("user32.dll")] static extern bool IsZoomed(IntPtr h);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h, int a, out RECT v, int sz);
  [DllImport("user32.dll")] static extern IntPtr MonitorFromWindow(IntPtr h, uint flags);
  [DllImport("user32.dll")] static extern bool GetMonitorInfo(IntPtr m, ref MONITORINFO i);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);

  // Real pixels on every screen. SetProcessDPIAware alone reads a screen scaled unlike the first one in the first
  // one's units (measured on Archmagi 2026-12-30), so the per-monitor call comes first.
  public static void Aware() {
    bool ok = false;
    try { ok = SetProcessDpiAwarenessContext(new IntPtr(-4)); } catch { }
    if (!ok) SetProcessDPIAware();
  }
  // What he sees of a window: GetWindowRect adds an unseen resize border of some pixels on three sides.
  static bool Seen(IntPtr h, out RECT v) {
    try { if (DwmGetWindowAttribute(h, 9, out v, 16) == 0 && v.r > v.l) return true; } catch { }
    return GetWindowRect(h, out v);
  }
  static string Box(RECT r) { return "[" + r.l + "," + r.t + "," + r.r + "," + r.b + "]"; }
  // The window's rectangle and the work area of its screen (the nearest one when it is off every screen).
  public static string Place(IntPtr h) {
    RECT v; MONITORINFO mi = new MONITORINFO(); mi.cb = Marshal.SizeOf(typeof(MONITORINFO));
    if (h == IntPtr.Zero || !IsWindow(h) || !Seen(h, out v) || !GetMonitorInfo(MonitorFromWindow(h, 2), ref mi))
      return ",\"rect\":null,\"work\":null,\"zoomed\":false";
    return ",\"rect\":" + Box(v) + ",\"work\":" + Box(mi.work) + ",\"zoomed\":" + (IsZoomed(h) ? "true" : "false");
  }
  // Puts what he sees of h at l,t,r,b, without taking or changing the focus or the z-order.
  public static void Move(IntPtr h, int l, int t, int r, int b) {
    if (IsIconic(h) || IsZoomed(h)) { ShowWindow(h, 9); Thread.Sleep(300); }
    RECT w, v;
    if (!GetWindowRect(h, out w) || !Seen(h, out v)) return;
    SetWindowPos(h, IntPtr.Zero, l - (v.l - w.l), t - (v.t - w.t),
      (r - l) + (v.l - w.l) + (w.r - v.r), (b - t) + (v.t - w.t) + (w.b - v.b), 0x14);
  }

  static string Title(IntPtr h) { StringBuilder s = new StringBuilder(512); GetWindowText(h, s, 512); return s.ToString(); }
  static uint Pid(IntPtr h) { uint p; GetWindowThreadProcessId(h, out p); return p; }
  static string Name(uint pid) { try { return Process.GetProcessById((int)pid).ProcessName; } catch { return "?"; } }
  static bool Cloaked(IntPtr h) { int v = 0; try { DwmGetWindowAttribute(h, 14, out v, 4); } catch { } return v != 0; }
  static string Esc(string s) {
    StringBuilder b = new StringBuilder();
    foreach (char c in s ?? "") { if (c == '"' || c == '\\') { b.Append('\\'); b.Append(c); } else if (c < ' ') b.Append(' '); else b.Append(c); }
    return b.ToString();
  }
  public static string Win(IntPtr h) {
    if (h == IntPtr.Zero) return "null";
    uint p = Pid(h);
    return "{\"h\":" + h.ToInt64() + ",\"pid\":" + p + ",\"name\":\"" + Esc(Name(p)) + "\",\"title\":\"" + Esc(Title(h)) + "\"}";
  }
  static List<IntPtr> All() {
    List<IntPtr> all = new List<IntPtr>();
    EnumWindows(delegate(IntPtr h, IntPtr l) { all.Add(h); return true; }, IntPtr.Zero);
    return all;
  }
  // Every top-level window before the start, and those whose title already held the hint: a viewer that reuses its
  // window for the new file changes that window's title, and the changed window counts as the new one.
  static HashSet<long> hinted = new HashSet<long>();
  public static HashSet<long> Snapshot(string hint) {
    HashSet<long> s = new HashSet<long>();
    foreach (IntPtr h in All()) { s.Add(h.ToInt64()); if (HintIn(h, hint)) hinted.Add(h.ToInt64()); }
    return s;
  }
  // A window that he could look at: visible, not cloaked, titled, unowned (not a tool window of another).
  static bool Shown(IntPtr h) {
    return IsWindowVisible(h) && !Cloaked(h) && Title(h).Length > 0 && GetWindow(h, 4) == IntPtr.Zero;
  }
  static bool HintIn(IntPtr h, string hint) {
    return hint.Length > 0 && Title(h).IndexOf(hint, StringComparison.OrdinalIgnoreCase) >= 0;
  }
  static bool ProcIn(IntPtr h, string[] procs) {
    string n = Name(Pid(h));
    foreach (string p in procs) if (p.Length > 0 && string.Equals(n, p, StringComparison.OrdinalIgnoreCase)) return true;
    return false;
  }
  // The target's window. A new window (or a reused one whose title took the hint) that carries the hint wins at once; a new window of the opener's process wins
  // at once when there is no hint; with neither, the first new window wins after SETTLE_MS more with no hint match.
  // When no new window comes in waitMs, a window already on screen with the hint (a viewer that reuses its window).
  public static IntPtr Find(HashSet<long> before, string hint, string procCsv, int waitMs, out bool isNew, out long waited) {
    string[] procs = procCsv.Split(',');
    bool anyProc = procCsv.Length == 0;
    Stopwatch sw = Stopwatch.StartNew();
    IntPtr first = IntPtr.Zero; long firstAt = 0;
    isNew = true;
    while (sw.ElapsedMilliseconds < waitMs) {
      foreach (IntPtr h in All()) {
        long k = h.ToInt64();
        bool fresh = !before.Contains(k) || (hint.Length > 0 && !hinted.Contains(k) && HintIn(h, hint));
        if (!fresh || !Shown(h)) continue;
        bool hit = HintIn(h, hint), proc = anyProc || ProcIn(h, procs);
        if (hit && proc) { waited = sw.ElapsedMilliseconds; return h; }
        if (proc && hint.Length == 0) { waited = sw.ElapsedMilliseconds; return h; }
        if (proc && first == IntPtr.Zero) { first = h; firstAt = sw.ElapsedMilliseconds; }
      }
      if (first != IntPtr.Zero && IsWindow(first) && sw.ElapsedMilliseconds - firstAt > 3000) { waited = sw.ElapsedMilliseconds; return first; }
      Thread.Sleep(100);
    }
    waited = sw.ElapsedMilliseconds;
    isNew = false;
    if (hint.Length > 0)
      foreach (IntPtr h in All())
        if (Shown(h) && HintIn(h, hint) && (anyProc || ProcIn(h, procs))) return h;
    return IntPtr.Zero;
  }
  static bool IsTargetForeground(IntPtr h, IntPtr fg) {
    return h != IntPtr.Zero && (fg == h || GetAncestor(fg, 3) == h);
  }
  static bool Front(IntPtr h) { return IsTargetForeground(h, GetForegroundWindow()); }
  // Brings h to the front: the plain call, the Alt tap, the thread attach (launch_behind.py's measured three steps).
  public static string Raise(IntPtr h) {
    if (IsIconic(h)) ShowWindow(h, 9);
    if (Front(h)) return "already";
    if (SetForegroundWindow(h) && Front(h)) return "plain";
    keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);
    if (SetForegroundWindow(h) && Front(h)) return "alt";
    uint d; uint tidFg = GetWindowThreadProcessId(GetForegroundWindow(), out d), tidMe = GetCurrentThreadId();
    AttachThreadInput(tidMe, tidFg, true);
    BringWindowToTop(h); SetForegroundWindow(h);
    AttachThreadInput(tidMe, tidFg, false);
    Thread.Sleep(50);
    return Front(h) ? "attach" : "failed";
  }
  public static string Fg() { return Win(GetForegroundWindow()); }
  public static string Measure(IntPtr h) {
    IntPtr fg = GetForegroundWindow();
    return ",\"fg\":" + Win(fg) + ",\"front\":" + (IsTargetForeground(h, fg) ? "true" : "false");
  }
}
'''


def _ps_str(s):
    return "'" + s.replace("'", "''") + "'"


# The head of each PowerShell text: UTF-8 output, the class, then real pixels before any window is read.
def _head():
    return ["$ProgressPreference = 'SilentlyContinue'; $ErrorActionPreference = 'Stop'",
            "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)",
            "Add-Type -TypeDefinition @'\n%s\n'@" % CS,
            "[RmFront]::Aware()"]


def move_script(h, to):
    """-> the PowerShell text that moves window h to `to` (left, top, right, bottom) and measures it again."""
    return "\n".join(_head() + [
        "[RmFront]::Move([IntPtr]%d, %d, %d, %d, %d)" % ((h,) + tuple(to)),
        "Start-Sleep -Milliseconds 500",
        "$h = [IntPtr]%d" % h,
        "'{\"moved\":true' + [RmFront]::Place($h) + [RmFront]::Measure($h) + '}'",
    ])


def reuse_script(h, reload_):
    """-> the PowerShell text that brings window h, which shows the page already, to the front; reload_: it presses the
    window's own reload button first, so no key is typed. The answer has the form of script()'s."""
    press = ("Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes; "
             "$e = [System.Windows.Automation.AutomationElement]::FromHandle($h).FindFirst("
             "[System.Windows.Automation.TreeScope]::Descendants, (New-Object System.Windows.Automation.PropertyCondition("
             "[System.Windows.Automation.AutomationElement]::ClassNameProperty, 'ReloadButton'))); "
             "$e.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke(); $did = 'true'")
    return "\n".join(_head() + [
        "$h = [IntPtr]%d; $fg0 = [RmFront]::Fg(); $did = 'false'" % h,
        "try { %s } catch { }" % press if reload_ else "",
        "$how = [RmFront]::Raise($h)",
        "Start-Sleep -Milliseconds 300",
        "'{\"started\":true,\"reused\":true,\"reloaded\":' + $did + ',\"window\":' + [RmFront]::Win($h) + ',\"new\":false,"
        "\"raise\":\"' + $how + '\",\"waited_ms\":0,\"fg_before\":' + $fg0 + [RmFront]::Measure($h) + [RmFront]::Place($h) + '}'",
    ])


def script(file, args, hint, procs, raise_=True, wait_s=WAIT_S):
    """-> the PowerShell text of one opening. file: what Start-Process starts; args: its argument list (a string, or
    ''); hint: text in the window's title ('' for none); procs: process names that own its window ([] for any)."""
    start = "Start-Process -FilePath %s" % _ps_str(file) + (" -ArgumentList %s" % _ps_str(args) if args else "")
    return "\n".join(_head() + [
        "$before = [RmFront]::Snapshot(%s); $fg0 = [RmFront]::Fg()" % _ps_str(hint or ""),
        "try { %s } catch { '{\"started\":false,\"error\":\"' + ($_.Exception.Message -replace '[\"\\\\]', ' ') + '\"}'; exit 0 }"
        % start,
        "$isNew = $false; $waited = [long]0",
        "$h = [RmFront]::Find($before, %s, %s, %d, [ref]$isNew, [ref]$waited)" % (
            _ps_str(hint or ""), _ps_str(",".join(procs)), int(wait_s * 1000)),
        "if ($h -eq [IntPtr]::Zero) { $how = 'none' } elseif (%s) { $how = [RmFront]::Raise($h) } else { $how = 'not raised' }"
        % ("$true" if raise_ else "$false"),
        "Start-Sleep -Milliseconds 300",
        "'{\"started\":true,\"window\":' + [RmFront]::Win($h) + ',\"new\":' + $isNew.ToString().ToLower() + "
        "',\"raise\":\"' + $how + '\",\"waited_ms\":' + $waited + ',\"fg_before\":' + $fg0 + [RmFront]::Measure($h) "
        "+ [RmFront]::Place($h) + '}'",
    ])


def ps_argv(text):
    """-> the argv of one PowerShell script, as -EncodedCommand, so no path or word is parsed by a shell."""
    return [POWERSHELL, "-NoProfile", "-NonInteractive", "-EncodedCommand",
            base64.b64encode(text.encode("utf-16-le")).decode("ascii")]


def win_path(p, run=subprocess.run):
    """WSL path -> Windows path, or None. /mnt/<d>/x by hand; any other path through wslpath -w."""
    m = re.match(r"^/mnt/([a-zA-Z])(/.*)?$", p)
    if m:
        return m.group(1).upper() + ":" + (m.group(2) or "/").replace("/", "\\")
    try:
        r = run(["wslpath", "-w", p], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    out = (r.stdout or "").strip()
    return out if r.returncode == 0 and out and "\ufffd" not in out else None


def wsl_path(p):
    """A Windows path (D:\\x) -> /mnt/d/x; anything else unchanged."""
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p


def plan_win(app, win, folder=False):
    """-> the plan of one opening from a Windows path (or, for chrome, a web address): {"app", "file", "args", "hint",
    "procs", "shown"}. app: default, chrome, typora or explorer (explorer on a file selects it in its folder)."""
    leaf = re.split(r"[\\/]", win.rstrip("\\/"))[-1]
    if app == "explorer":
        # The window's title is the folder's name; a drive root has no plain name, so no hint (the process decides).
        shown_dir = win if folder else re.sub(r"[\\/][^\\/]*$", "", win)
        hint = "" if re.match(r"^[A-Za-z]:[\\/]?$", shown_dir) else re.split(r"[\\/]", shown_dir.rstrip("\\/"))[-1]
        return {"app": app, "file": "explorer.exe", "args": win if folder else '/select,"%s"' % win, "hint": hint,
                "procs": PROCS["explorer"], "shown": win}
    if app == "chrome":
        return {"app": app, "file": "chrome.exe", "args": '--new-window "%s"' % win, "hint": "",
                "procs": PROCS["chrome"], "shown": win, "page": None if URL.match(win) else win}
    if app == "typora":
        return {"app": app, "file": TYPORA, "args": '"%s"' % win, "hint": leaf, "procs": PROCS["typora"], "shown": win}
    return {"app": "default", "file": win, "args": "", "hint": leaf, "procs": [], "shown": win}


def plan(target, app=None, run=subprocess.run, exists=os.path.exists, isdir=os.path.isdir):
    """-> the plan of one target (a WSL path, a Windows path or a web address), or {"error": why}. Starts nothing."""
    if app and app not in APPS:
        return {"error": "unknown opener %r (one of %s)" % (app, ", ".join(APPS))}
    if URL.match(target):
        if (app or "chrome") != "chrome":
            return {"error": "a web address opens only in chrome.exe, not %s" % app}
        return plan_win("chrome", target)
    wsl = wsl_path(target)
    if not exists(wsl):
        return {"error": "COULD NOT FIND %s" % wsl}
    win = win_path(os.path.abspath(wsl), run)
    if not win or '"' in win:
        return {"error": "no Windows path for %s" % wsl}
    ext = os.path.splitext(wsl)[1].lower()
    folder = isdir(wsl)
    app = app or ("explorer" if folder else "typora" if ext in MARKDOWN else "chrome" if ext in HTML else "default")
    if folder and app != "explorer":
        return {"error": "%s is a folder: it opens only in Explorer" % win}
    return plan_win(app, win, folder)


FAKE_ENV = "OPEN_FRONT_FAKE"
# What the recorder answers in a test: an opening that came to the front.
FAKE_ANSWER = json.dumps({"started": True, "window": {"h": 1, "pid": 1, "name": "fake", "title": "fake"}, "new": True,
                          "raise": "plain", "waited_ms": 0, "fg_before": None, "fg": {"h": 1, "title": "fake"},
                          "rect": [960, 0, 1920, 1040], "work": [0, 0, 1920, 1040], "zoomed": False})


def recorder(path):
    """A fake PowerShell for tests: appends each argv as one JSON line to `path` and answers FAKE_ANSWER."""
    def record(argv, **kw):
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(argv) + "\n")
        return subprocess.CompletedProcess(argv, 0, stdout=FAKE_ANSWER + "\n", stderr="")
    return record


def _runner(run):
    """The real PowerShell; in a test process (test_process.under_test) the recorder of the file in OPEN_FRONT_FAKE, or
    a refusal when no file is named: no test ever opens a window on his screen."""
    if run is not None:
        return run
    sys.path.insert(0, os.path.join(HERE, "..", "rimflow"))
    import test_process
    if not test_process.under_test():
        return subprocess.run
    if os.environ.get(FAKE_ENV):
        return recorder(os.environ[FAKE_ENV])

    def refuse(argv, **kw):
        raise test_process.TestLiveEffect("a test process never opens a window on his screen; name a file in %s to "
                                          "record the call (open_front)" % FAKE_ENV)
    return refuse


def script_of(argv):
    """-> the PowerShell text of an argv made by ps_argv, or None (for tests and the recorder's readers)."""
    if not argv or "-EncodedCommand" not in argv:
        return None
    return base64.b64decode(argv[argv.index("-EncodedCommand") + 1]).decode("utf-16-le")


def answer_of(stdout):
    """-> the JSON answer of a PowerShell run (the last line that starts with a brace), or None."""
    line = next((ln for ln in reversed((stdout or "").splitlines()) if ln.strip().startswith("{")), "")
    try:
        d = json.loads(line)
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def inside(rect, work):
    return rect[0] >= work[0] and rect[1] >= work[1] and rect[2] <= work[2] and rect[3] <= work[3]


def stands_well(rect, work):
    """Wholly inside the work area, and at least half of its height."""
    return inside(rect, work) and 2 * (rect[3] - rect[1]) >= work[3] - work[1]


def home(work):
    """-> where a badly placed window goes: the right half of the work area, or all of it when a half is too narrow."""
    left, top, right, bottom = work
    half = (right - left) // 2
    return [left + half if half >= HALF_MIN_W else left, top, right, bottom]


def _at(rect):
    return "%d,%d %dx%d" % (rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1])


def verdict(p, rc, stdout, stderr=""):
    """-> (exit, line) from the PowerShell answer. Four answers: in front, not in front, could not open, could not
    look."""
    what = "%s in %s" % (p["shown"], "its default viewer" if p["app"] == "default" else p["app"])
    if p.get("again"):
        what += " (%s)" % p["again"]
    if rc is None:
        return 3, "COULD NOT LOOK: %s: PowerShell did not run (%s)" % (what, stdout)
    d = answer_of(stdout)
    if d is None:
        output = "\n".join(filter(None, ((stdout or "").strip(), (stderr or "").strip())))
        return 3, "COULD NOT LOOK: %s: no answer from PowerShell (exit %s): %s" % (what, rc, output)
    if not d.get("started"):
        return 2, "COULD NOT OPEN %s: %s" % (what, d.get("error", "the start failed"))
    w, how, fg = d.get("window"), d.get("raise"), d.get("fg") or {}
    if not w:
        return 3, "OPENED %s; COULD NOT LOOK: no window of it seen in %d s, so it was not raised" % (
            what, d.get("waited_ms", 0) // 1000)
    title = w.get("title", "")
    front = d.get("front", fg.get("h") == w.get("h"))
    rect, work, was = d.get("rect"), d.get("work"), d.get("moved_from")
    moved = ""
    if was:
        moved = "; a move was tried from %s" % _at(was) if not rect else (
            "; a move from %s did not take" % _at(was) if rect == was else
            "; moved from %s to %s" % (_at(was), _at(rect)))
    if not rect or not work:
        return 3, "OPENED %s; COULD NOT LOOK: its window %r could not be measured, so whether it stands on a screen is "\
            "not known%s%s" % (what, title, moved, d.get("move_error", ""))
    # A maximized window is on its screen by Windows' own fit, whatever its frame reads.
    if not d.get("zoomed") and not inside(rect, work):
        return 1, "OPENED %s; NOT WHOLLY ON THE SCREEN: window %r stands at %s, the work area is %s%s" % (
            what, title, _at(rect), _at(work), moved)
    if how == "not raised":
        return (0 if front else 1), "OPENED %s; not raised (--no-raise): its window %r is %s; in front: %r" % (
            what, title, "IN FRONT" if front else "NOT IN FRONT", fg.get("title", ""))
    if front:
        route = how if how in IN_FRONT else "measured"
        return 0, "OPENED %s; IN FRONT (%s, window %r)%s" % (what, route, title, moved)
    return 1, "OPENED %s; NOT IN FRONT: window %r; in front: %r%s" % (what, title, fg.get("title", ""), moved)


def open_front(target, app=None, raise_=True, run=None, wait_s=WAIT_S):
    """Open one target for him with its window in front. -> (exit, line); see the module text for the exits."""
    p = plan(target, app)
    if "error" in p:
        return 2, "COULD NOT OPEN %s: %s" % (target, p["error"])
    return open_planned(p, raise_, run, wait_s)


def _show_again(p, runner, ps):
    """A page that stands open already comes to the front in its own window. -> the PowerShell run, or None: the page is not
    open, or its window could not be read or was gone, and the caller opens a new one. The note goes to p["again"]."""
    import review_pages
    p.pop("again", None)
    try:
        found = review_pages.find_open(p["page"], runner)
        if not found:
            return None
        w, reload_, note = found
        r = ps(reuse_script(int(w["h"]), reload_))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return None
    d = answer_of(r.stdout)
    if not d or not d.get("rect"):
        return None
    p["again"] = note if not reload_ or d.get("reloaded") else "it was open already, and it could NOT be loaded again: press F5"
    return r


def _note_shown(d, page, at):
    import review_pages
    try:
        review_pages.note_shown(d["window"]["h"], page, at, loaded=not d.get("reused") or d.get("reloaded"))
    except OSError:
        pass            # the page is shown; the next pass of review_pages.py sees the window for itself


def open_planned(p, raise_=True, run=None, wait_s=WAIT_S):
    """Open a plan made by plan() or by hand ({"app", "file", "args", "hint", "procs", "shown"})."""
    runner = _runner(run)

    def ps(text):
        return runner(ps_argv(text), capture_output=True, text=True, encoding="utf-8", errors="replace",
                      timeout=wait_s + 60, cwd="/mnt/c" if os.path.isdir("/mnt/c") else None)
    t0 = time.time()
    r = _show_again(p, runner, ps) if raise_ and p.get("page") else None
    try:
        r = r or ps(script(p["file"], p["args"], p["hint"], p["procs"], raise_, wait_s))
    except (OSError, subprocess.SubprocessError) as e:
        return verdict(p, None, "%s: %s" % (type(e).__name__, e))
    d = answer_of(r.stdout)
    if p.get("page") and (d or {}).get("window"):
        _note_shown(d, p["page"], t0)
    w, rect, work = (d or {}).get("window"), (d or {}).get("rect"), (d or {}).get("work")
    if not (raise_ and w and rect and work) or d.get("zoomed") or stands_well(rect, work):
        return verdict(p, r.returncode, r.stdout, r.stderr)
    move_err = ""
    try:
        r2 = ps(move_script(int(w["h"]), home(work)))
    except (OSError, subprocess.SubprocessError) as e:
        after = {}
        move_err = "; PowerShell did not run (%s: %s)" % (type(e).__name__, e)
    else:
        after = answer_of(r2.stdout)
        if after is None:
            after = {}
            out2 = "\n".join(filter(None, ((r2.stdout or "").strip(), (r2.stderr or "").strip())))
            move_err = "; no answer from PowerShell (exit %s): %s" % (r2.returncode, out2)
    # After a move only the new reading counts: with none, the window is not measured.
    d.update({"moved_from": rect, "rect": None, "work": None})
    if move_err:
        d["move_error"] = move_err
    d.update({k: after[k] for k in ("rect", "work", "zoomed", "fg", "front") if k in after})
    return verdict(p, r.returncode, json.dumps(d), r.stderr)


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if a else 2
    app, raise_, targets = None, True, []
    while a:
        x = a.pop(0)
        if x == "--with" and a:
            app = a.pop(0)
        elif x == "--no-raise":
            raise_ = False
        else:
            targets.append(x)
    worst = 0
    for t in targets:
        rc, line = open_front(t, app, raise_)
        print(line)
        worst = max(worst, rc)
    return worst


if __name__ == "__main__":
    sys.exit(main())
