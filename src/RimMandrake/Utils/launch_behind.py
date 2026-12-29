#!/usr/bin/env python3
r"""launch_behind.py - a game that we launch opens behind his windows and takes no focus.

The owner, 2026-11-27: "When you launch Rimworld for testing, can you launch it not as the most foreground window? It's
very distracting to have it steal focus and be in front all the time." (RIMMANDRAKE_LAUNCH_GAME_BEHIND_HIS_WINDOWS_IT_STEALS_FOCUS)

ONE SHARED FUNCTION. Every start of a game on Archmagi (game_instance.py: the Steam URL, the direct start of ArchBig, the
start of a named game) calls `guarded(fire, ...)`. No launch path has its own copy; selftest_launch_behind.py turns red on
a start that skips it.

    guarded(fire, player_log, front=None)   start the guard, wait for its READY, then fire() the launch
    start_script(exe, cwd, args, ...)        the PowerShell of a direct start: through WMI, first window not activated

WHAT TOOK THE FOREGROUND (focus_probe.py, MEASURED 2026-11-27 on both games, parent code):
  - the game's first window, at its process start (about 5 s after the command), kept until the run ended;
  - Steam's "Launching..." window, when the Steam URL fires; and when it closes, Windows hands the foreground to a game
    window (the new one, or the other game), with no foreground event;
  - the new game's window sat above all his windows for the whole run.
A map load took no focus.

THE DIRECT START (start_script) runs RimWorldWin64.exe through WMI (Win32_Process.Create) with SW_SHOWNOACTIVATE, so
the game is not a child of a shell that WSL started (such a shell can count as started by his terminal's process, and so
may give the game the right to take the foreground). It removes most of the steal; Windows still fires one foreground
event for the new window, which the guard undoes. Steam's own start of ArchBig cannot be shaped: there the guard alone
acts.

THE GUARD is one hidden Windows process (started through WMI, no window) that starts BEFORE the launch. At its start it
records the foreground window, every top-level window, and his windows (those on screen). Its hooks run on their own
thread (EVENT_SYSTEM_FOREGROUND, EVENT_OBJECT_SHOW, EVENT_OBJECT_HIDE); its polling thread reads the foreground and the
z-order every 10 ms, and nothing that costs more than a fraction of a millisecond: a listing of the machine's processes (13 to
36 ms on Guardian, MEASURED 2026-12-22) is made every 2 s until its game is seen and every 10 s after. It acts on a NEW window (one that did not exist at its start) of a watched process
(RimWorldWin64, RimWorld, steam, steamwebhelper), and on a watched window of before the launch that comes forward with no input of
his in the last second or in the 400 ms after a new watched window hid:
  - such a window in the foreground: the previous foreground window goes back in front (plain call, then an Alt tap,
    then a thread attach; nothing waits on the game's own thread);
  - a new window above one of his windows: it goes to the bottom (asynchronous HWND_BOTTOM), and each of his windows
    below it is lifted to just above it, in their own order.
A HELD GAME IS HIS WINDOW. While a game is held for him, the guard never pushes that game's window, never takes the
foreground from it, and lifts it with his other windows above a new game: a hold is per game window, and the guard keeps
working on every other game and on Steam (the owner, 2026-12-22: "[Please make testing non-walk games be in the
background again, they're appearing over my windows]"; before, one hold turned every guard off).
A foreground change to any other window (his own click) becomes the new "previous" window. The game is never minimised:
"behind" answers his words, and a game behind his windows was measured to draw (a bridge screenshot after the map load,
taken behind, has content). Run in background (Prefs.xml runInBackground, game_instance._seed_prefs, and the bridge's
own setting) keeps the game advancing while it has no focus.

The guard ends when: the game's Player.log has the bridge's start line (the main menu comes with it) and GRACE_S have
passed; each new process of its own game has exited (told by the install folder; another game has a guard of its own); no new
process of its game came in NO_GAME_S; or BOUND_S passed. Its end line carries life_ms, cpu_ms and the
first_5s_cpu_ms part of it (-1: it lived under 5 s).
  - NO_GAME_S 1200: danger, a guard left running for a launch that never started a game. Steam's slowest measured start
    was 29 s (STEAM_SEEN_S 120 in game_instance.py); 1200 is 10 x that bound.
  - BOUND_S 3600: danger, a guard that keeps pushing a game that he wants in front, when the start line never comes (a
    list with no bridge). It equals game_instance.WAIT_S, which is past the slowest measured cold load (about 25 min).
  - GRACE_S 120: the main menu and its first dialogs come after the start line. Danger without it: a dialog at the main
    menu that takes the foreground after the guard ended.

AN EXPLICIT FLAG. A launch for a named reason that must come to the front (an owner sitting) passes front="<reason>"
(game_instance.py launch --front "<reason>", or RM_LAUNCH_FRONT="<reason>" in the environment). Nothing else does.

THE SOUND of a game follows its window (the user, 2026-12-29: "Same rules as foreground vs. background for game windows. But
always keep game music off."). It is on from the moment that the window of a game that is held for him is in front, and off
at every start, at the end of the hold and at the next claim (§the sound, below).

The guard's log is a JSON-lines file under the agent storage root: scratch/launch_behind/guard_<stamp>.jsonl. Each act
is one line; its last line says why it ended.
"""
import argparse
import atexit
import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

FRONT_ENV = "RM_LAUNCH_FRONT"
WATCH = ("RimWorldWin64", "RimWorld", "steam", "steamwebhelper")     # RimWorld: the 1.7 exe (RimWorld.exe)
DONE_MARKER = "[RimBridge] STARTUP_TIMING phase=bridge-start.total"
GRACE_S = 120
NO_GAME_S = 1200
BOUND_S = 3600
# The wait for the guard's READY line. Danger: a launch that never starts because the guard never answers. A cold
# PowerShell with Add-Type took about 3 s (MEASURED on Archmagi 2026-11-27); 60 s is past 10 x that.
READY_S = 60

# C# 5 (Windows PowerShell 5.1 compiles Add-Type with the old compiler): no string interpolation, no => members.
CS = r'''
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;

public static class RmWin {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  public delegate void WinEventProc(IntPtr hook, uint ev, IntPtr h, int obj, int child, uint thread, uint time);
  [StructLayout(LayoutKind.Sequential)] public struct MSG { public IntPtr hwnd; public uint message; public IntPtr w; public IntPtr l; public uint time; public int x; public int y; }
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L; public int T; public int R; public int B; }
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern bool IsWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h, int a, out int v, int sz);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool BringWindowToTop(IntPtr h);
  [DllImport("user32.dll")] static extern bool AttachThreadInput(uint a, uint b, bool at);
  [DllImport("user32.dll")] static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
  [DllImport("user32.dll")] static extern IntPtr SetWinEventHook(uint min, uint max, IntPtr mod, WinEventProc cb, uint pid, uint tid, uint flags);
  [DllImport("user32.dll")] static extern bool UnhookWinEvent(IntPtr h);
  [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint flags);
  [DllImport("user32.dll")] static extern bool IsHungAppWindow(IntPtr h);
  [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h, int idx);
  [DllImport("user32.dll")] static extern int GetMessage(out MSG m, IntPtr h, uint a, uint b);
  [DllImport("user32.dll")] static extern bool PostThreadMessage(uint tid, uint msg, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] static extern bool PeekMessage(out MSG m, IntPtr h, uint a, uint b, uint r);
  [DllImport("user32.dll")] static extern bool TranslateMessage(ref MSG m);
  [DllImport("user32.dll")] static extern IntPtr DispatchMessage(ref MSG m);

  [DllImport("user32.dll")] static extern uint MsgWaitForMultipleObjects(uint n, IntPtr[] handles, bool all, uint ms, uint mask);

  // Waits `ms`, and runs each window event the moment it comes (QS_ALLINPUT wakes the wait), so the probe's event
  // lines carry the time that each event came, not the time of its next sample.
  public static void PumpWait(int ms) {
    long end = Now() + ms;
    while (true) {
      MSG m;
      while (PeekMessage(out m, IntPtr.Zero, 0, 0, 1)) { TranslateMessage(ref m); DispatchMessage(ref m); }
      long left = end - Now();
      if (left <= 0) return;
      MsgWaitForMultipleObjects(0, null, false, (uint)left, 0x04FF);
    }
  }

  static Dictionary<uint, string> names = new Dictionary<uint, string>();
  public static string Name(uint pid) {
    string n;
    lock (names) { if (names.TryGetValue(pid, out n)) return n; }
    try { n = Process.GetProcessById((int)pid).ProcessName; } catch { n = "?"; }
    lock (names) names[pid] = n;
    return n;
  }
  public static string Esc(string s) {
    if (s == null) return "";
    StringBuilder b = new StringBuilder();
    foreach (char c in s) {
      if (c == '"' || c == '\\') { b.Append('\\'); b.Append(c); }
      else if (c < ' ') b.Append(' ');
      else b.Append(c);
    }
    return b.ToString();
  }
  public static long Now() { return (long)(DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalMilliseconds; }
  public static string Title(IntPtr h) { StringBuilder s = new StringBuilder(256); GetWindowText(h, s, 256); return s.ToString(); }
  public static string Cls(IntPtr h) { StringBuilder s = new StringBuilder(128); GetClassName(h, s, 128); return s.ToString(); }
  public static uint Pid(IntPtr h) { uint p; GetWindowThreadProcessId(h, out p); return p; }
  public static bool Cloaked(IntPtr h) { int v = 0; try { DwmGetWindowAttribute(h, 14, out v, 4); } catch { } return v != 0; }
  public static bool IsTopmost(IntPtr h) { return (GetWindowLong(h, -20) & 0x00000008) != 0; }

  // A window that a person can see: visible, not minimised, not cloaked, titled, not the desktop.
  public static bool OnScreen(IntPtr h) {
    if (!IsWindowVisible(h) || IsIconic(h) || Cloaked(h)) return false;
    string c = Cls(h);
    if (c == "Progman" || c == "WorkerW" || c == "Shell_TrayWnd" || c == "Shell_SecondaryTrayWnd") return false;
    RECT r; if (!GetWindowRect(h, out r) || r.R - r.L <= 0 || r.B - r.T <= 0) return false;
    return Title(h).Length > 0;
  }
  // Top-level windows, front first (EnumWindows walks the z-order from the top).
  public static List<IntPtr> ZOrder() {
    List<IntPtr> all = new List<IntPtr>();
    EnumWindows(delegate(IntPtr h, IntPtr l) { all.Add(h); return true; }, IntPtr.Zero);
    return all;
  }
  // A window of a watched process, or one titled as the game: Windows' "Not Responding" ghost of a loading game is a
  // dwm window with the game's title (MEASURED 2026-11-27: it took the foreground 2.3 s after the game's own window).
  // The ids of the game processes: the watched names that are not Steam's. One listing of the machine's processes costs 13 to
  // 27 ms of processor on Guardian (MEASURED 2026-12-22), so only the guard's start and ListOwn's gate make one.
  static List<int> GameProcs() {
    List<int> all = new List<int>();
    foreach (Process p in Process.GetProcesses()) {
      try {
        foreach (string n in gwatch)
          if (!n.StartsWith("steam", StringComparison.OrdinalIgnoreCase) && string.Equals(p.ProcessName, n, StringComparison.OrdinalIgnoreCase)) all.Add(p.Id);
      } catch (InvalidOperationException) { }
      p.Dispose();
    }
    return all;
  }
  public static bool Watched(IntPtr h, string[] watch) {
    string n = Name(Pid(h));
    foreach (string w in watch) if (string.Equals(n, w, StringComparison.OrdinalIgnoreCase)) return true;
    return Title(h).StartsWith("RimWorld by Ludeon", StringComparison.OrdinalIgnoreCase);
  }
  // ---- which game a window is of ----
  [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
  [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
  [DllImport("kernel32.dll", CharSet=CharSet.Unicode)] static extern bool QueryFullProcessImageName(IntPtr p, uint flags, StringBuilder s, ref uint n);
  [DllImport("user32.dll")] static extern IntPtr HungWindowFromGhostWindow(IntPtr h);
  static List<KeyValuePair<string, string>> gameDirs = new List<KeyValuePair<string, string>>();   // install folder -> letter
  static Dictionary<uint, string> letters = new Dictionary<uint, string>();
  // "a=C:\...\RimWorld|b=D:\...\b\game": the install folder of each game of this machine.
  public static void SetGames(string map) {
    foreach (string part in (map ?? "").Split('|')) {
      int eq = part.IndexOf('=');
      if (eq > 0) gameDirs.Add(new KeyValuePair<string, string>(part.Substring(eq + 1).TrimEnd('\\') + "\\", part.Substring(0, eq)));
    }
  }
  static string ImagePath(uint pid) {
    IntPtr p = OpenProcess(0x1000, false, pid);      // PROCESS_QUERY_LIMITED_INFORMATION
    if (p == IntPtr.Zero) return null;
    try { StringBuilder s = new StringBuilder(1024); uint n = 1024; return QueryFullProcessImageName(p, 0, s, ref n) ? s.ToString() : null; }
    finally { CloseHandle(p); }
  }
  // The letter of the game that a watched window is of: "" for a window of no game (Steam's), "?" for a game's window
  // whose game could not be told (no path, or a folder of no known game). A hung game's ghost window is dwm's; the
  // window behind it names the game.
  public static string Letter(IntPtr h) {
    uint pid = Pid(h);
    if (Name(pid).StartsWith("steam", StringComparison.OrdinalIgnoreCase)) return "";
    if (string.Equals(Name(pid), "dwm", StringComparison.OrdinalIgnoreCase)) {
      IntPtr real = IntPtr.Zero;
      try { real = HungWindowFromGhostWindow(h); } catch (EntryPointNotFoundException) { }
      if (real == IntPtr.Zero) return "?";
      pid = Pid(real);
    }
    string l;
    lock (letters) { if (letters.TryGetValue(pid, out l)) return l; }
    string path = ImagePath(pid);
    if (path == null) return "?";
    l = "?";
    foreach (KeyValuePair<string, string> g in gameDirs) if (path.StartsWith(g.Key, StringComparison.OrdinalIgnoreCase)) l = g.Value;
    lock (letters) letters[pid] = l;
    return l;
  }
  // ---- the processes of the guard's own game ----
  // A guard lives as long as the game that it was started for, not as long as any game: each launch has a guard of its
  // own, and guards that waited for each other's games were six for three games (MEASURED on Guardian 2026-12-22).
  static string ownLetter = "";                                                 // "": every new game process is its own
  static readonly Dictionary<int, IntPtr> ownProcs = new Dictionary<int, IntPtr>();      // id -> a handle that waits on its exit
  static readonly Dictionary<uint, int> unread = new Dictionary<uint, int>();
  [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr h, uint ms);
  // A process in the folder of another known game is not its own. One whose path does not read three listings in a row, or
  // whose folder is of no known game, cannot be told apart and counts as its own: the guard then lives longer, never shorter.
  static bool OwnGame(uint pid) {
    if (ownLetter.Length == 0) return true;
    string path = ImagePath(pid);
    if (path == null) { int n; unread.TryGetValue(pid, out n); unread[pid] = ++n; return n >= 3; }
    foreach (KeyValuePair<string, string> g in gameDirs) if (path.StartsWith(g.Key, StringComparison.OrdinalIgnoreCase)) return g.Value == ownLetter;
    return true;
  }
  static void ListOwn(HashSet<int> startPids) {
    foreach (int id in GameProcs()) {
      if (startPids.Contains(id) || ownProcs.ContainsKey(id)) continue;
      if (!OwnGame((uint)id)) continue;
      IntPtr p = OpenProcess(0x00100000, false, (uint)id);      // SYNCHRONIZE; the open handle also keeps the id from reuse
      if (p != IntPtr.Zero) ownProcs[id] = p;                   // refused: it has just ended, or the next listing asks again
    }
  }
  static bool OwnAlive() {
    foreach (IntPtr p in ownProcs.Values) if (WaitForSingleObject(p, 0) == 0x102) return true;     // WAIT_TIMEOUT: it runs
    return false;
  }
  // The start line in the game's log, looked for only in what the log gained since the last look (the log grows for as long
  // as the game runs, and a 1.7 game never writes the line). A log that became shorter is read from its start.
  static long markerAt = 0;
  static bool MarkerIn(string path, string marker) {
    using (FileStream fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) {
      if (fs.Length < markerAt) markerAt = 0;
      fs.Seek(markerAt, SeekOrigin.Begin);
      byte[] buf = new byte[65536];
      string tail = "";
      int n;
      while ((n = fs.Read(buf, 0, buf.Length)) > 0) {
        string text = tail + Encoding.ASCII.GetString(buf, 0, n);
        if (text.Contains(marker)) return true;
        markerAt += n;
        tail = text.Substring(Math.Max(0, text.Length - marker.Length));
      }
      markerAt = Math.Max(0, markerAt - marker.Length);         // a line that was half written is read again
    }
    return false;
  }
  public static string Win(IntPtr h) {
    uint p = Pid(h);
    return "{\"h\":" + h.ToInt64() + ",\"pid\":" + p + ",\"name\":\"" + Esc(Name(p)) + "\",\"title\":\"" + Esc(Title(h)) + "\"}";
  }

  // ---- the probe: what is in front, and where each watched window sits ----
  // His windows (on screen at the start) below the highest new visible watched window; 0 when none is above any.
  static int AboveCount(HashSet<long> start, HashSet<long> existed, string[] watch) {
    List<IntPtr> z = ZOrder();
    int below = 0, worst = 0;
    for (int j = z.Count - 1; j >= 0; j--) {
      IntPtr h = z[j];
      if (start.Contains(h.ToInt64())) { if (OnScreen(h)) below++; continue; }
      if (!existed.Contains(h.ToInt64()) && IsWindowVisible(h) && !IsIconic(h) && Watched(h, watch) && Title(h).Length > 0) worst = below;
    }
    return worst;
  }

  public static int Probe(string outPath, int seconds, int periodMs, string stopFile, string watchCsv) {
    string[] watch = watchCsv.Split(',');
    HashSet<long> start = new HashSet<long>();      // on screen at the start
    HashSet<long> existed = new HashSet<long>();    // every top-level window at the start: "new" is not in this set
    List<IntPtr> z0 = ZOrder();
    StringBuilder sb0 = new StringBuilder(), all0 = new StringBuilder();
    foreach (IntPtr h in z0) {
      existed.Add(h.ToInt64()); if (all0.Length > 0) all0.Append(','); all0.Append(h.ToInt64());
      if (OnScreen(h)) { start.Add(h.ToInt64()); if (sb0.Length > 0) sb0.Append(','); sb0.Append(Win(h)); }
    }
    using (StreamWriter w = new StreamWriter(outPath, false, new UTF8Encoding(false))) {
      w.AutoFlush = true;
      w.WriteLine("{\"k\":\"start\",\"t\":" + Now() + ",\"fg\":" + Win(GetForegroundWindow()) + ",\"onscreen\":[" + sb0 + "],\"existed\":[" + all0 + "]}");
      // Each foreground event is logged with what GetForegroundWindow says at that moment ("now"), and so is each
      // new watched window that is shown ("show"). Both start a burst: every 5 ms (about 16 ms: the Windows timer) for
      // 300 ms, a "b" line holds the foreground and "above", the count of his windows below the highest new watched
      // window. So the length of a short steal, in front or in the z-order, is measured, not only bounded by the next
      // 100 ms sample.
      long burstUntil = 0;
      WinEventProc cb = delegate(IntPtr hook, uint ev, IntPtr h, int obj, int child, uint thread, uint time) {
        try {
          w.WriteLine("{\"k\":\"event\",\"t\":" + Now() + ",\"fg\":" + Win(h) + ",\"now\":" + Win(GetForegroundWindow()) + "}");
          burstUntil = Now() + 300;
        } catch { }
      };
      IntPtr hk = SetWinEventHook(3, 3, IntPtr.Zero, cb, 0, 0, 2);
      WinEventProc showCb = delegate(IntPtr hook, uint ev, IntPtr h, int obj, int child, uint thread, uint time) {
        try {
          if (obj != 0 || h == IntPtr.Zero || GetAncestor(h, 2) != h || existed.Contains(h.ToInt64()) || !Watched(h, watch)) return;
          w.WriteLine("{\"k\":\"show\",\"t\":" + Now() + ",\"win\":" + Win(h) + "}");
          burstUntil = Now() + 300;
        } catch { }
      };
      IntPtr hkShow = SetWinEventHook(0x8002, 0x8002, IntPtr.Zero, showCb, 0, 0, 2);
      long end = Now() + seconds * 1000L;
      while (Now() < end && !File.Exists(stopFile)) {
        MSG m;
        while (PeekMessage(out m, IntPtr.Zero, 0, 0, 1)) { TranslateMessage(ref m); DispatchMessage(ref m); }
        IntPtr fg = GetForegroundWindow();
        List<IntPtr> z = ZOrder();
        int i = 0;
        StringBuilder ws = new StringBuilder();
        int[] below = new int[z.Count + 1];      // below[i]: windows on screen at the start that sit below z[i - 1]
        for (int j = z.Count - 1; j >= 0; j--) below[j] = below[j + 1] + ((start.Contains(z[j].ToInt64()) && OnScreen(z[j])) ? 1 : 0);
        foreach (IntPtr h in z) {
          if (Watched(h, watch) && IsWindowVisible(h) && Title(h).Length > 0) {
            int above = below[i + 1];   // windows that existed at the start, on screen, below this one
            if (ws.Length > 0) ws.Append(',');
            ws.Append("{\"h\":" + h.ToInt64() + ",\"pid\":" + Pid(h) + ",\"title\":\"" + Esc(Title(h)) + "\",\"z\":" + i +
                      ",\"new\":" + (existed.Contains(h.ToInt64()) ? "false" : "true") + ",\"iconic\":" + (IsIconic(h) ? "true" : "false") +
                      ",\"start_below\":" + above + "}");
          }
          i++;
        }
        w.WriteLine("{\"k\":\"s\",\"t\":" + Now() + ",\"fg\":" + Win(fg) + ",\"idle\":" + SinceInput() + ",\"watched\":[" + ws + "]}");
        long sampled = Now();
        while (Now() - sampled < periodMs) {
          if (Now() < burstUntil) {
            PumpWait(5);
            w.WriteLine("{\"k\":\"b\",\"t\":" + Now() + ",\"fg\":" + Win(GetForegroundWindow()) + ",\"above\":" + AboveCount(start, existed, watch) + "}");
          }
          else PumpWait((int)Math.Max(1, periodMs - (Now() - sampled)));
        }
      }
      UnhookWinEvent(hk); UnhookWinEvent(hkShow);
      w.WriteLine("{\"k\":\"end\",\"t\":" + Now() + "}");
      GC.KeepAlive(cb); GC.KeepAlive(showCb);
    }
    return 0;
  }

  // ---- the guard: keep the previous window in front and new watched windows at the bottom ----
  static readonly object gate = new object();
  static StreamWriter glog;
  static void G(string kind, string rest) { lock (gate) try { glog.WriteLine("{\"k\":\"" + kind + "\",\"t\":" + Now() + (rest.Length > 0 ? "," + rest : "") + "}"); } catch { } }
  static IntPtr prev;
  static HashSet<long> startWins = new HashSet<long>();
  static HashSet<long> shownNew = new HashSet<long>();      // new watched windows that the guard saw shown
  static HashSet<long> startOn = new HashSet<long>();       // his windows: on screen when the guard started
  static long hideUntil = 0;                                // the 400 ms after a new watched window hid
  static string[] gwatch;
  static int restores = 0, pushes = 0;
  // HOLD, per game window. His hold file names the games that are held for him (he is looking at them). The window of a
  // held game is one of his windows: never pushed, never made to give the foreground back, and lifted with the others
  // above a new game. The guard goes on keeping every other game and Steam's windows behind. "*" holds everything: a hold
  // file that is there and could not be read. Each change is a log line that names the held games (the acknowledgement
  // that the Python side reads back).
  static volatile HashSet<string> held = new HashSet<string>();
  static string holdPath = "";
  static int badReads = 0;
  // -> the games in the hold file; "*" alone when it holds no readable list; null when it is not there or not readable now.
  static HashSet<string> ReadHold() {
    string text;
    try {
      using (FileStream fs = new FileStream(holdPath, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
        text = new StreamReader(fs).ReadToEnd();
    } catch (IOException) { return null; } catch (UnauthorizedAccessException) { return null; }
    HashSet<string> got = new HashSet<string>();
    Match m = Regex.Match(text, "\"games\"\\s*:\\s*\\[([^\\]]*)\\]");
    foreach (Match g in Regex.Matches(m.Success ? m.Groups[1].Value : "", "\"([^\"]+)\"")) got.Add(g.Groups[1].Value);
    if (got.Count == 0) got.Add("*");
    return got;
  }
  static void CheckHold(bool first) {
    if (holdPath.Length == 0) return;
    HashSet<string> now = new HashSet<string>();
    if (File.Exists(holdPath)) {
      now = ReadHold();
      // A file that is being replaced reads as nothing for a moment: the set stays for four more polls (about 0.3 s).
      if (now == null) { if (!first && ++badReads < 5) return; now = new HashSet<string>(); now.Add("*"); }
      else badReads = 0;
    } else badReads = 0;
    if (now.SetEquals(held)) return;
    IntPtr f = GetForegroundWindow();
    lock (gate) {
      held = now;
      if (f != IntPtr.Zero && (!Watched(f, gwatch) || LeftAlone(f))) prev = f;
    }
    StringBuilder b = new StringBuilder();
    foreach (string g in now) { if (b.Length > 0) b.Append(','); b.Append("\"" + Esc(g) + "\""); }
    G(now.Count > 0 ? "pause" : "resume", "\"games\":[" + b + "],\"fg\":" + Win(f));
  }
  // The window of a game that is held for him. A game window that cannot be told apart is left alone while any hold
  // stands: "could not look" is never "not his".
  static bool LeftAlone(IntPtr h) {
    HashSet<string> s = held;
    if (s.Count == 0) return false;
    if (s.Contains("*")) return true;
    if (!Watched(h, gwatch)) return false;
    string l = Letter(h);
    return s.Contains(l) || l == "?";
  }
  // His windows: those on screen when the guard started, and the window of a held game, whenever it came.
  static bool His(IntPtr h) {
    return startOn.Contains(h.ToInt64()) || (held.Count > 0 && IsWindowVisible(h) && Watched(h, gwatch) && LeftAlone(h));
  }

  static bool IsNewWatched(IntPtr h) { return h != IntPtr.Zero && !startWins.Contains(h.ToInt64()) && Watched(h, gwatch) && !LeftAlone(h); }

  // Puts the previous window back in front and the thief at the bottom. Nothing here waits on the thief's thread: a
  // loading game does not pump messages, and a synchronous SetWindowPos or AttachThreadInput on it blocked the guard
  // for 0.7 s (MEASURED 2026-11-27). So: an asynchronous move, then the plain call, then an Alt tap (which gives this
  // process the right to set the foreground), and the thread attach last.
  // His highest window on screen that is no game or Steam window: the one to keep in front when the previous one has closed.
  static IntPtr TopPlain() {
    foreach (IntPtr h in ZOrder()) if (OnScreen(h) && !IsTopmost(h) && !IsHungAppWindow(h) && !Watched(h, gwatch)) return h;
    return IntPtr.Zero;
  }
  static string PutBack(IntPtr thief) {
    if (prev == IntPtr.Zero || !IsWindow(prev)) prev = TopPlain();
    if (prev == IntPtr.Zero) return "no previous window";
    // The foreground first; the z-order is ZCheck's, on the polling thread, so this never waits on a window's thread.
    if (!startWins.Contains(thief.ToInt64())) SetWindowPos(thief, new IntPtr(1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x4000);
    if (SetForegroundWindow(prev) && GetForegroundWindow() == prev) return "plain";
    keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);
    if (SetForegroundWindow(prev) && GetForegroundWindow() == prev) return "alt";
    uint tidFg = GetWindowThreadProcessId(GetForegroundWindow(), out _dummy), tidMe = GetCurrentThreadId();
    AttachThreadInput(tidMe, tidFg, true);
    SetForegroundWindow(prev); BringWindowToTop(prev);
    AttachThreadInput(tidMe, tidFg, false);
    return GetForegroundWindow() == prev ? "attach" : "failed";
  }
  static uint _dummy;

  // A non-topmost anchor above `game`, or HWND_TOP (IntPtr.Zero) when every window above it is WS_EX_TOPMOST.
  // Passing a topmost window (e.g. Shell_TrayWnd or a hidden system/overlay window) as hWndInsertAfter in SetWindowPos
  // promotes a non-topmost window into the topmost band (sets WS_EX_TOPMOST), which pinned his CONDUCTOR terminal
  // always-on-top (measured 2026-12-06/07).
  static IntPtr LiftAnchor(List<IntPtr> z, int gi) {
    for (int k = gi - 1; k >= 0; k--) {
      if (!IsTopmost(z[k])) return z[k];
    }
    return IntPtr.Zero;    // HWND_TOP: top of the non-topmost band for a non-topmost window
  }

  // Puts a new game window below his windows. The game's own move (HWND_BOTTOM) is asynchronous and waits for the
  // game's thread, which is busy for about 0.65 s after its first window shows (MEASURED 2026-11-27). So each of his
  // windows that sits below the game, top first, is also lifted to just above it: his windows answer at once, and
  // their order among themselves is kept. A hung window of his is left where it is (the call would wait on it).
  static void Sink(IntPtr game, string how) {
    SetWindowPos(game, new IntPtr(1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x4000); pushes++;
    List<IntPtr> z = ZOrder();
    int gi = z.IndexOf(game);
    if (gi < 0) return;
    IntPtr after = LiftAnchor(z, gi);
    int lifted = 0;
    for (int j = gi + 1; j < z.Count; j++) {
      IntPtr w = z[j];
      if (!His(w) || !OnScreen(w) || IsHungAppWindow(w) || IsTopmost(w)) continue;
      SetWindowPos(w, after, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010);
      if (IsTopmost(w)) SetWindowPos(w, new IntPtr(-2), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010);
      after = IsTopmost(w) ? IntPtr.Zero : w;
      lifted++;
    }
    G("bottom", "\"how\":\"" + how + "\",\"lifted\":" + lifted + ",\"win\":" + Win(game));
  }

  [StructLayout(LayoutKind.Sequential)] public struct LASTINPUTINFO { public uint cbSize; public uint dwTime; }
  [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref LASTINPUTINFO li);
  // Milliseconds since his last key or mouse input (system-wide), or a large number when it cannot be read.
  public static long Idle() { return SinceInput(); }
  static long SinceInput() {
    LASTINPUTINFO li = new LASTINPUTINFO(); li.cbSize = (uint)Marshal.SizeOf(li);
    if (!GetLastInputInfo(ref li)) return long.MaxValue;
    return (long)unchecked((uint)Environment.TickCount - li.dwTime);
  }

  // A new watched window above one of his windows goes down (Sink). The scan runs outside `gate`, so a hook never
  // waits on it (a hook that waited on a 50 to 100 ms scan acted 90 ms late, MEASURED 2026-11-27). It reads only the state of
  // his windows below a new game window, so it is cheap enough to run every 10 ms.
  static void ZCheck() {
    List<IntPtr> z = ZOrder();
    // The highest new window of a game first: only what lies below it matters, and a game that is behind has almost nothing
    // below it (reading all of his windows each pass was most of a guard's cost, MEASURED 2026-12-22).
    int first = 0;
    while (first < z.Count && !(IsWindowVisible(z[first]) && IsNewWatched(z[first]))) first++;
    int lowest = -1, lowestPlain = -1;      // the lowest window of his; the lowest that is no game's
    for (int i = first + 1; i < z.Count; i++) {
      if (His(z[i]) && OnScreen(z[i])) lowest = i;
      if (lowest == i && !GameWin(z[i])) lowestPlain = i;
    }
    for (int i = first; i < lowest; i++) {
      if (IsNewWatched(z[i]) && IsWindowVisible(z[i]) && (i < lowestPlain || !SinkMayWait(z[i]))) { Sink(z[i], "poll"); return; }
    }
  }
  static bool GameWin(IntPtr h) { return Watched(h, gwatch) && !Name(Pid(h)).StartsWith("steam", StringComparison.OrdinalIgnoreCase); }
  // Two guards can each count the other's game window as his (one read a hold that the other did not): each then lifts it
  // above its own game, without end (8765 sinks in 5 min, MEASURED on Archmagi 2026-12-22). So a game window that is above
  // other game windows only, and above no other window of his, waits 1 s after its 20th sink in a row.
  static readonly Dictionary<long, long[]> sinks = new Dictionary<long, long[]>();     // window -> last sink, sinks in a row, wait until
  static bool SinkMayWait(IntPtr h) {
    long now = Now(); long[] s;
    if (!sinks.TryGetValue(h.ToInt64(), out s)) sinks[h.ToInt64()] = s = new long[3];
    if (now < s[2]) return true;
    s[1] = now - s[0] < 3000 ? s[1] + 1 : 1;
    s[0] = now;
    if (s[1] >= 20) s[2] = now + 1000;
    return false;
  }

  // A restore that fails for half a second (a locked screen, no window of his to go back to) is tried once a second from
  // then on. Danger: each try taps Alt and writes a log line, and at every 10 ms poll that made logs of 17 MB.
  [DllImport("winmm.dll")] static extern uint timeBeginPeriod(uint ms);
  [DllImport("winmm.dll")] static extern uint timeEndPeriod(uint ms);
  static IntPtr failWin; static long failSince = 0, failUntil = 0;
  static void OnFg(IntPtr h, string how) {
    if (h == IntPtr.Zero) return;
    if (h == prev) { failWin = IntPtr.Zero; return; }
    // A game or Steam window that was open before the launch, brought forward in the 400 ms after a new watched
    // window hid, or with no input of his in the last second, is the launch's doing too: MEASURED 2026-11-27, when
    // Steam's "Launching..." closed, Windows handed the foreground to the other game (ArchSmall), and the guard then
    // kept it as his window.
    // The window of a held game is never a thief.
    bool thief = !LeftAlone(h) && (IsNewWatched(h) || (Watched(h, gwatch) && (Now() < hideUntil || SinceInput() > 1000)));
    if (thief) {
      long t = Now();
      if (h == failWin && t < failUntil) return;
      string route = PutBack(h); restores++;
      bool ok = route != "failed" && route != "no previous window";
      if (ok) failWin = IntPtr.Zero;
      else { if (h != failWin) { failWin = h; failSince = t; } failUntil = t - failSince < 500 ? 0 : t + 1000; }
      G("restore", "\"how\":\"" + how + "\",\"thief\":" + Win(h) + ",\"prev\":" + Win(prev) + ",\"route\":\"" + route +
        "\",\"ok\":" + (ok ? "true" : "false") + ",\"ms\":" + (Now() - t));
    } else {
      failWin = IntPtr.Zero;
      prev = h;                        // his own move to another window: that window is now the one to keep
      G("prev", "\"fg\":" + Win(h));
    }
  }

  static double CpuMs() { return Process.GetCurrentProcess().TotalProcessorTime.TotalMilliseconds; }

  public static int Guard(string logPath, string playerLog, string marker, int graceS, int noGameS, int boundS, string watchCsv, string readyPath, string holdFile, string games, string ownGame) {
    gwatch = watchCsv.Split(',');
    holdPath = holdFile ?? "";
    ownLetter = ownGame ?? "";
    SetGames(games);
    glog = new StreamWriter(logPath, true, new UTF8Encoding(false)); glog.AutoFlush = true;
    prev = GetForegroundWindow();
    foreach (IntPtr h in ZOrder()) { startWins.Add(h.ToInt64()); if (OnScreen(h)) startOn.Add(h.ToInt64()); }
    HashSet<int> startPids = new HashSet<int>(GameProcs());
    DateTime startUtc = DateTime.UtcNow;
    CheckHold(true);                  // the hold file is made before the guard, so its first act already leaves a held game alone
    G("ready", "\"prev\":" + Win(prev) + ",\"games\":\"" + Esc(games) + "\",\"own\":\"" + Esc(ownLetter) + "\",\"windows\":" + startWins.Count + ",\"pid\":" + Process.GetCurrentProcess().Id);
    // The hooks live on their own thread, which does nothing but run them, so an event is acted on the moment it
    // comes. On the polling thread the window scan held events back: the guard acted 88 to 118 ms after a new game
    // window showed (MEASURED 2026-11-27). Both threads take `gate` before they touch the shared state.
    uint hookTid = 0;
    ManualResetEvent hooked = new ManualResetEvent(false);
    WinEventProc cb = delegate(IntPtr hook, uint ev, IntPtr h, int obj, int child, uint thread, uint time) {
      try { lock (gate) { OnFg(h, "event"); } } catch { }
    };
    // A new window of the game that is shown is remembered, so that its hiding (below) can be watched. Its move to the
    // bottom is ZCheck's: lifting his windows waits on their threads (90 ms for eight, MEASURED 2026-11-27), and on
    // this thread that wait held back the foreground events.
    WinEventProc showCb = delegate(IntPtr hook, uint ev, IntPtr h, int obj, int child, uint thread, uint time) {
      try { if (obj == 0 && h != IntPtr.Zero && GetAncestor(h, 2) == h && IsNewWatched(h)) lock (gate) shownNew.Add(h.ToInt64()); } catch { }
    };
    // When a new window of a watched process hides (Steam's "Launching..." closes), the foreground is read every
    // millisecond for 400 ms: MEASURED 2026-11-27, the game took the foreground at that moment with no foreground event, and
    // a 10 ms poll still left a steal of 10 to 30 ms that a probe sample caught.
    WinEventProc hideCb = delegate(IntPtr hook, uint ev, IntPtr h, int obj, int child, uint thread, uint time) {
      try {
        if (obj != 0 || h == IntPtr.Zero) return;
        lock (gate) { if (!shownNew.Remove(h.ToInt64())) return; }     // only a window that the guard saw shown
        long until = Now() + 400;
        hideUntil = until;
        timeBeginPeriod(1);            // Sleep(1) is then about 1 ms, not 16; a spin used a whole core at each Steam notification
        try { while (Now() < until) { lock (gate) OnFg(GetForegroundWindow(), "hide"); Thread.Sleep(1); } }
        finally { timeEndPeriod(1); }
      } catch { }
    };
    Thread hookThread = new Thread(delegate() {
      hookTid = GetCurrentThreadId();
      IntPtr hk = SetWinEventHook(3, 3, IntPtr.Zero, cb, 0, 0, 2);
      IntPtr hkShow = SetWinEventHook(0x8002, 0x8002, IntPtr.Zero, showCb, 0, 0, 2);
      IntPtr hkHide = SetWinEventHook(0x8003, 0x8003, IntPtr.Zero, hideCb, 0, 0, 2);
      MSG hm;
      PeekMessage(out hm, IntPtr.Zero, 0, 0, 0);    // makes this thread's message queue before the poller can post to it
      hooked.Set();
      while (GetMessage(out hm, IntPtr.Zero, 0, 0) > 0) { TranslateMessage(ref hm); DispatchMessage(ref hm); }
      UnhookWinEvent(hk); UnhookWinEvent(hkShow); UnhookWinEvent(hkHide);
    });
    hookThread.IsBackground = true;
    hookThread.Start();
    hooked.WaitOne(10000);
    File.WriteAllText(readyPath, "READY");
    double cpu0 = CpuMs(), startCpu = -1;      // the end line gives the first 5 s (the runtime compiles the loop) and the rest apart
    long t0 = Now(), doneAt = -1, lastLogCheck = 0, firstSeen = -1, nextList = 0, nextHold = 0; string why = "bound";
    // Each pass reads the foreground and the z-order (about 0.2 ms): a steal can come with no foreground event (MEASURED
    // 2026-11-27: when Steam's "Launching..." window closed, the game took the foreground and no hook saw it; a 100 ms
    // scan put it back after 55 to 160 ms). What costs more has a gate of its own.
    while (true) {
      long now = Now();
      if (now >= nextHold) { CheckHold(false); nextHold = now + 60; }
      lock (gate) OnFg(GetForegroundWindow(), "poll");
      ZCheck();
      if (now >= nextList) { ListOwn(startPids); nextList = now + (ownProcs.Count > 0 ? 10000 : 2000); }
      if (ownProcs.Count > 0) {
        if (!OwnAlive()) { ListOwn(startPids); if (OwnAlive()) continue; why = "the game exited"; break; }    // Steam can start a game twice
      } else if (now - t0 > noGameS * 1000L) { why = "no new game in " + noGameS + " s"; break; }
      // The log is read only from 5 s after the new game appeared: by then Unity has moved the last session's log aside
      // (Player-prev.log), so its old start line cannot end the guard early.
      if (firstSeen < 0 && ownProcs.Count > 0) firstSeen = now;
      if (doneAt < 0 && firstSeen >= 0 && now - firstSeen > 5000 && now - lastLogCheck > 2000 && playerLog.Length > 0) {
        lastLogCheck = now;
        try {
          if (File.Exists(playerLog) && File.GetLastWriteTimeUtc(playerLog) > startUtc && MarkerIn(playerLog, marker)) {
            doneAt = now; G("marker", "\"grace_s\":" + graceS);
          }
        } catch { }
      }
      if (doneAt >= 0 && now - doneAt > graceS * 1000L) { why = "main menu + " + graceS + " s"; break; }
      if (now - t0 > boundS * 1000L) { why = "bound " + boundS + " s"; break; }
      if (startCpu < 0 && now - t0 >= 5000) startCpu = CpuMs() - cpu0;
      Thread.Sleep(10);
    }
    PostThreadMessage(hookTid, 0x0012, IntPtr.Zero, IntPtr.Zero);   // WM_QUIT: the hook thread unhooks and ends
    hookThread.Join(5000);
    G("end", "\"why\":\"" + Esc(why) + "\",\"restores\":" + restores + ",\"pushes\":" + pushes + ",\"life_ms\":" + (Now() - t0) +
      ",\"cpu_ms\":" + (long)(CpuMs() - cpu0) + ",\"first_5s_cpu_ms\":" + (long)startCpu);
    GC.KeepAlive(cb); GC.KeepAlive(showCb); GC.KeepAlive(hideCb);
    glog.Close();
    return 0;
  }
}
'''

PS1 = r'''
param([string]$Mode, [string]$A1, [string]$A2, [string]$A3, [string]$A4, [string]$A5, [string]$A6, [string]$A7, [string]$A8, [string]$A9, [string]$A10, [string]$A11)
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition (Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot '@CS@'))
if ($Mode -eq 'probe') { [void][RmWin]::Probe($A1, [int]$A2, [int]$A3, $A4, $A5) }
elseif ($Mode -eq 'guard') { [void][RmWin]::Guard($A1, $A2, $A3, [int]$A4, [int]$A5, [int]$A6, $A7, $A11, $A10, $A9, $A8) }
'''


def _under_test():
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow")
    if here not in sys.path:
        sys.path.insert(0, here)
    import test_process
    return test_process.under_test()


_TEST_DIR = []


def _storage():
    """The guards' folder. A test process gets a folder of its own. Danger: a selftest that holds a game in its own store
    or lock (`pipe off game:b`, an OWNER claim) reaches pause() through the hooks, and it turned the live guards off for
    both games at each landing (MEASURED 2026-12-22: six selftests)."""
    if _under_test():
        if not _TEST_DIR:
            _TEST_DIR.append(tempfile.mkdtemp(prefix="launch_behind_test_"))
            atexit.register(shutil.rmtree, _TEST_DIR[0], ignore_errors=True)
        return _TEST_DIR[0]
    try:
        out = subprocess.run([sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")],
                             capture_output=True, text=True, timeout=30)
        root = out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        root = ""
    if not root:
        raise RuntimeError("agent_storage.py printed no root")
    return os.path.join(root, "scratch", "launch_behind")


def win_path(p):
    import game_instance
    return game_instance.win_path(p)


def _exe(name):
    import game_instance
    return game_instance._exe(name)


def scripts():
    """Write the guard's C# and its PowerShell into the scratch folder (derived files) -> (that folder, the .ps1's name).

    The names carry the text's hash. Danger: every clone and every frozen tools snapshot writes this one folder, so with
    one name another build overwrites the file between this write and the start, and the guard runs the other code."""
    d = _storage()
    os.makedirs(d, exist_ok=True)
    tag = hashlib.sha256((CS + PS1).encode("utf-8")).hexdigest()[:12]
    cs, ps1 = "rmwin_%s.cs" % tag, "rmwin_%s.ps1" % tag
    for fn, text in ((cs, CS), (ps1, PS1.replace("@CS@", cs))):
        p = os.path.join(d, fn)
        try:
            with open(p, encoding="utf-8") as f:
                if f.read() == text:
                    os.utime(p)         # in use: the 30-day expiry of scratch reads the file's time
                    continue
        except OSError:
            pass
        tmp = "%s.%d.tmp" % (p, os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, p)
    return d, ps1


def ps_argv(mode, *args):
    d, ps1 = scripts()
    return [_exe("powershell.exe"), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
            win_path(os.path.join(d, ps1)), mode] + [str(a) for a in args]


def _spawn_hidden(argv):
    """Start a Windows process with no window, outliving this call -> its pid or None.
    Through WMI (Win32_Process.Create, ShowWindow 0; WMI refuses CREATE_NO_WINDOW with 21): the process is WMI's child, outside this
    shell's interop job. MEASURED 2026-11-27: a .NET Process.Start child held this call open for the child's whole life
    (16.3 s for a 15 s probe), even with its own pipes; Start-Process -WindowStyle Hidden opens a console host, which
    can flash, and a flash takes the foreground."""
    exe, rest = argv[0], argv[1:]
    win_exe = "powershell.exe" if exe.lower().endswith("powershell.exe") else exe
    cmd = " ".join([win_exe] + ['"%s"' % a.replace('"', '\\"') for a in rest]).replace("'", "''")
    script = ("$su = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}; "
              "$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments "
              "@{CommandLine='%s'; ProcessStartupInformation=$su}; 'PID|' + $r.ProcessId + '|' + $r.ReturnValue" % cmd)
    r = subprocess.run([_exe("powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", script],
                       capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    for ln in (r.stdout or "").splitlines():
        parts = ln.strip().split("|")
        if len(parts) == 3 and parts[0] == "PID" and parts[2] == "0" and parts[1].isdigit():
            return int(parts[1])
    return None


SW_SHOWNOACTIVATE = 4


SW_SHOWNORMAL = 1


def start_script(exe, cwd, args, env_set=(), env_remove=(), front=None, show=None):
    """PowerShell that starts exe (Windows paths) and prints 'PID|<pid>|0', or 'PID||<WMI error>' when it could not.

    Through WMI (Win32_Process.Create), so the game is WMI's child, not a child of this shell: a shell that WSL started
    can count as started by the foreground window's process (his terminal), and a process with that lineage may take
    the foreground. Its first window is shown with `show` (default SW_SHOWNOACTIVATE; SW_SHOWNORMAL with a front
    reason). WMI gives the process only the environment that it is handed (MEASURED 2026-11-27: EnvironmentVariables
    replaces the whole block), so the script hands it this shell's own environment, less env_remove, plus env_set.
    Single quotes only: double quotes do not survive the WSL interop command line ($q makes them in PowerShell)."""
    q = lambda v: "'%s'" % str(v).replace("'", "''")      # noqa: E731
    if show is None:
        show = SW_SHOWNORMAL if front_reason(front) else SW_SHOWNOACTIVATE
    drop = [n.upper() for n, _ in env_set] + [n.upper() for n in env_remove]
    words = ["$q + %s + $q" % q(exe)] + [("$q + %s + $q" % q(a)) if (not a or " " in a) else q(a) for a in args]
    return ("$q = [string][char]34; "
            "$e = @(Get-ChildItem Env: | Where-Object { @(%s) -notcontains $_.Name.ToUpper() } | "
            "ForEach-Object { $_.Name + '=' + $_.Value }) + @(%s); "
            "$su = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]%d; "
            "EnvironmentVariables=[string[]]$e}; "
            "$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=(%s); "
            "CurrentDirectory=%s; ProcessStartupInformation=$su}; "
            "'PID|' + $r.ProcessId + '|' + $r.ReturnValue; if ($r.ReturnValue -ne 0) { exit 1 }"
            % (",".join(q(n) for n in drop) or "''", ",".join(q("%s=%s" % (n, v)) for n, v in env_set) or "",
               show, " + ' ' + ".join(words), q(cwd)))


def test_window_script(exe, args):
    """start_script for a test window of our own (focus_probe.py windows); a game's exe is refused: every start of a game
    goes through guarded."""
    name = os.path.basename(exe.replace("\\", "/")).lower()
    if name[:-4] in [w.lower() for w in WATCH]:
        raise ValueError("%s is a game or Steam, not a test window" % exe)
    return start_script(exe, exe.rsplit("\\", 1)[0], args)


def _local_games(game=None):
    """-> ordered unique letters of every game on this machine (a guard watches all of them), plus `game` if given."""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow")
    if here not in sys.path:
        sys.path.insert(0, here)
    import game_names
    mach = game_names.machine()
    out = [l for _n, _k, m, l in game_names.GAMES if m == mach]
    if game:
        try:
            g = _letter(game)
            if g not in out:
                out.append(g)
        except Exception:       # noqa: BLE001
            out.append(str(game))
    return out


def _hold_state(game, hold_state=None):
    return (hold_state or hold_state_of)(game)


def _game_map(game=None):
    """-> "a=<install folder>|b=<install folder>" (Windows paths) of this machine's games: how the guard tells whose
    window it sees. A game whose folder cannot be named is left out; the guard then reads its window as "could not tell"
    and leaves it alone while any hold stands."""
    import game_instance
    out = []
    for g in _local_games(game):
        try:
            out.append("%s=%s" % (g, win_path(game_instance.game_dir(g))))
        except Exception:       # noqa: BLE001
            continue
    return "|".join(out)


def _held_games(game=None, hold_state=None):
    """-> (held_letters, unknown_letters) across all local games on this machine. A guard watches every game's windows
    (RimWorldWin64, RimWorld, steam, steamwebhelper), so it must know each game that is held, not only its own."""
    held, unknown = [], []
    for g in _local_games(game):
        hs = _hold_state(g, hold_state)
        if hs == "held":
            held.append(g)
        elif hs != "free":
            unknown.append(g)
    return held, unknown


def start_guard(player_log, sleep=time.sleep, clock=time.time, game=None, hold_state=None):
    """Start the guard and wait for its READY -> (ok, text). Never raises: a launch never fails on its guard.
    A guard watches every game on this machine. The games held for him (hold_state == "held") are in its hold file before
    it starts, and in the file of each live guard: it leaves their windows alone and keeps every other game behind. A
    hold that cannot be read is not in the file, and the note says COULD NOT LOOK."""
    try:
        d = scripts()[0]
        stamp = time.strftime("%Y%m%dT%H%M%S") + "_%d" % os.getpid()
        log = os.path.join(d, "guard_%s.jsonl" % stamp)
        ready = os.path.join(d, "guard_%s.ready" % stamp)
        hold = os.path.join(d, "guard_%s.hold" % stamp)
        held_note = ""
        if game:
            held, unknown = _held_games(game, hold_state)
            if held:
                for hg in held:
                    pause(hg, d=d)
                _write_hold(hold, set(held))
                names = ", ".join(_show(g) for g in held)
                if _letter(game) in held:
                    held_note = "; guard OFF for %s: held for him, it resumes at the release" % names
                else:
                    held_note = "; guard ON for %s, and it leaves %s alone: held for him" % (_show(game), names)
            if unknown:
                held_note += "; COULD NOT LOOK at the hold on %s: the guard is ON for it" % ", ".join(
                    _show(g) for g in unknown)
        try:
            own = _letter(game) if game else ""
        except Exception:       # noqa: BLE001
            own = ""            # not told apart: every new game counts as its own, and the guard lives longer, never shorter
        pid = _spawn_hidden(ps_argv("guard", win_path(log), win_path(player_log) if player_log else "", DONE_MARKER,
                                    GRACE_S, NO_GAME_S, BOUND_S, ",".join(WATCH), own, _game_map(game), win_path(hold), win_path(ready)))
        if pid is None:
            return False, "guard: COULD NOT START (no pid from the hidden start)"
        t0 = clock()
        while clock() - t0 < READY_S:
            if os.path.exists(ready):
                return True, "guard pid %d, log %s%s" % (pid, win_path(log), held_note)
            sleep(0.2)
        return False, "guard: no READY in %d s (pid %d, log %s)" % (READY_S, pid, win_path(log))
    except Exception as e:      # noqa: BLE001
        return False, "guard: COULD NOT START (%s: %s)" % (type(e).__name__, e)


# ---- the hold: a guard leaves a game alone while it is held for him, and is back when the game is released ----------
# The owner, 2026-12-05, at his walk of ArchBig and ArchSmall (two guards kept both windows behind for 47 min): "I like
# that you made the background guard. Just please update the machinery to understand a human walk review needs it off,
# and it should resume once the walk is complete and the game is released, ok?"
#
# A guard's hold file (guard_<stamp>.hold, JSON {"games": [letters]}) names the games it leaves alone. The guard reads it
# about every 60 to 100 ms and logs one line per change of the set: `pause` with the held games, `resume` when none is
# left. That line is the proof, read back by guard_state; a file whose set no line names is a pause still pending.
# A guard of a build before 2026-12-22 (a frozen tools snapshot runs one) logs no "games": it is off for every game
# while the file is there. Both kinds lie in one folder, and each build reads the other's files and lines.
#   pause(game)    walk_stage, for his game: every live guard (a guard watches both games' windows, so a guard of the
#                  other game sees his window too: seen 2026-12-05) gets the game in its set.
#   resume(game)   `pipe on game:<g>` (control.switch) and the release of his OWNER lock (driver_lock.release): the game
#                  leaves every set only when hold_state(game) reads "free"; "held" and "unknown" change nothing.
# What a reading may say: guard_state is one of ended (its own end line), gone (its process is not there, read with
# tasklist), paused (hold file and a `pause` line for its set), running, unknown (the log or the process could not be read).
# "unknown" is never "gone" and never "paused"; hold_state "unknown" is never "free" and never "held".
HOLD_ACK_S = 5          # the guard polls its hold file every 60 to 100 ms; 5 s is 50 polls. Danger: a guard that is slow to
#                         answer reads "running" and the walk says NOT READY (a fault shown, not hidden).
LIVE_S = BOUND_S + 600  # a guard whose READY is older than its own bound plus 10 min has ended by itself


def _letter(game):
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow")
    if here not in sys.path:
        sys.path.insert(0, here)
    import game_names
    return game_names.letter(game)


def _show(game):
    try:
        import game_names
        return game_names.show(_letter(game))
    except Exception:       # noqa: BLE001
        return str(game)


def _query(letter):
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow")
    if here not in sys.path:
        sys.path.insert(0, here)
    import game_lock
    return game_lock.query(letter)


def hold_state_of(game, query=None):
    """-> "held" (`pipe off game:<g>` or his OWNER lock on it), "free", or "unknown" (the store or the lock could not be
    read, or the name is no game): the one reading of whether the game is held for him (game_lock.query)."""
    try:
        r = (query or _query)(_letter(game))
    except Exception:       # noqa: BLE001
        return "unknown"
    if not isinstance(r, dict):
        return "unknown"
    if r.get("pipe_hold") or r.get("owner_hold") or r.get("state") == "HIS_HOLD":
        return "held"
    if r.get("cause") or r.get("state") == "UNKNOWN":
        return "unknown"
    return "free"


def _read_hold(path):
    """-> the set of games in a hold file, or None when there is no file. A file that does not read raises ValueError."""
    try:
        with open(path, encoding="utf-8") as f:
            return set(json.load(f)["games"])
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ValueError("hold file %s does not read: %s" % (path, e))


def _write_hold(path, games):
    """The file holds `games`; an empty set removes it. Written whole, then renamed, so the guard never reads half."""
    if not games:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"games": sorted(games)}, f)
    os.replace(tmp, path)


def proc_state(pid, run=subprocess.run):
    """-> "alive" (a powershell.exe with that pid), "gone" (tasklist says no such process, or another program has the
    pid) or "unknown" (tasklist did not run, failed, or said something else). Empty output is "unknown", never "gone"."""
    try:
        r = run([_exe("tasklist.exe"), "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"], capture_output=True, text=True,
                timeout=30, stdin=subprocess.DEVNULL)
    except Exception:       # noqa: BLE001
        return "unknown"
    if r.returncode != 0:
        return "unknown"
    for ln in (r.stdout or "").splitlines():
        cols = [c.strip().strip('"') for c in ln.split('","')]
        if len(cols) >= 2 and cols[1] == str(pid):
            return "alive" if cols[0].lower().startswith("powershell") else "gone"
    if "no tasks" in (r.stdout or "").lower():
        return "gone"
    return "unknown"


def list_guards(d=None, now=None):
    """-> [{stamp, log, hold}] of the guards whose READY is newer than LIVE_S, newest last. Raises OSError."""
    d = d or _storage()
    now = time.time() if now is None else now
    out = []
    for fn in sorted(os.listdir(d)):
        if fn.startswith("guard_") and fn.endswith(".ready"):
            stem = fn[:-len(".ready")]
            try:
                if now - os.path.getmtime(os.path.join(d, fn)) > LIVE_S:
                    continue
            except OSError:
                continue
            out.append({"stamp": stem, "log": os.path.join(d, stem + ".jsonl"), "hold": os.path.join(d, stem + ".hold")})
    return out


def guard_state(g, look=proc_state):
    """-> (state, detail) of one guard from list_guards: ended, gone, paused (hold file AND the guard's `pause` line for
    the games in it; the guard still keeps every other game behind, unless it is of an older build),
    running (no file, and no `pause` line left unanswered), pausing / resuming (the file and the guard's last line
    disagree: it has not answered yet) or unknown. Only the guard's own line says it is off or on again."""
    try:
        recs = []
        with open(g["log"], encoding="utf-8") as f:
            for ln in f:
                try:
                    recs.append(json.loads(ln))
                except ValueError:
                    pass                # a half-written last line
    except OSError as e:
        return "unknown", "its log does not read: %s" % e
    if not recs or recs[0].get("k") not in ("ready", "pause", "resume"):
        return "unknown", "its log has no ready line"
    if recs[-1].get("k") == "end":
        return "ended", recs[-1].get("why", "")
    pid = next((r.get("pid") for r in recs if r.get("k") == "ready"), None)
    if not isinstance(pid, int):
        return "unknown", "its ready line has no pid"
    alive = look(pid)
    if alive == "gone":
        return "gone", "pid %d is not a running guard" % pid
    if alive != "alive":
        return "unknown", "pid %d could not be looked at" % pid
    acks = [r for r in recs if r.get("k") in ("pause", "resume")]
    try:
        want = _read_hold(g["hold"])
    except ValueError:
        return "unknown", "its hold file does not read"
    has_file = want is not None
    acked_pause = bool(acks) and acks[-1]["k"] == "pause"
    if has_file and acked_pause and "games" in acks[-1] and set(acks[-1]["games"]) != want:
        return "pausing", "pid %d answered for %s, its hold file names %s" % (
            pid, ",".join(sorted(acks[-1]["games"])), ",".join(sorted(want)))
    if has_file and acked_pause:
        return "paused", "pid %d" % pid
    if has_file:
        return "pausing", "pid %d has not answered the hold file (an older guard does not read it)" % pid
    if acked_pause:
        return "resuming", "pid %d has not answered the removed hold file" % pid
    return "running", "pid %d" % pid


def _back_for(g, game):
    """True when a paused guard of this build answered a hold that `game` is no longer in: it keeps game behind again."""
    try:
        with open(g["log"], encoding="utf-8") as f:
            acks = [ln for ln in f if '"k":"pause"' in ln.replace(" ", "") or '"k":"resume"' in ln.replace(" ", "")]
        games = json.loads(acks[-1]).get("games")
    except (OSError, ValueError, IndexError):
        return False
    return games is not None and game not in games and "*" not in games


def _change(game, add, d=None, look=proc_state, sleep=time.sleep, clock=time.time, ack_s=HOLD_ACK_S):
    """Add (or take out) `game` in the hold set of each live guard, then wait for each guard's answer -> list of
    (stamp, state, detail), or raises OSError when the guard folder cannot be read. A guard that is back for `game` and
    still leaves another held game alone reads "running" at a release."""
    import fcntl
    d = d or _storage()
    gs = list_guards(d)
    with open(os.path.join(d, "guards.lock"), "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        for g in gs:
            if guard_state(g, look)[0] in ("ended", "gone"):
                continue
            try:
                cur = _read_hold(g["hold"]) or set()
            except ValueError:
                cur = set()
            _write_hold(g["hold"], (cur | {game}) if add else (cur - {game}))
    t0 = clock()
    while True:
        rows = []
        for g in gs:
            st, why = guard_state(g, look)
            if st == "paused" and not add and _back_for(g, game):
                st, why = "running", why + ", another game is still held"
            rows.append((g["stamp"], st, why))
        want = "paused" if add else "running"
        settled = all(st in ("ended", "gone", want) or (st == "paused" and not add and _still_held(g))
                      for (stamp, st, why), g in zip(rows, gs))
        if settled or clock() - t0 >= ack_s:
            return rows
        sleep(0.2)


def _still_held(g):
    try:
        return bool(_read_hold(g["hold"]))
    except ValueError:
        return False


def pause(game, d=None, look=proc_state, sleep=time.sleep, clock=time.time, ack_s=HOLD_ACK_S):
    """The guards go OFF for game (a walk staged for him; they go on keeping every other game behind)
    -> {"off": bool, "unknown": bool, "line": str}. off is True only when every guard read is paused, ended or gone, each
    by the guard's own line or a looked-at process."""
    try:
        g = _letter(game)
        rows = _change(g, True, d, look, sleep, clock, ack_s)
    except Exception as e:      # noqa: BLE001
        return {"off": False, "unknown": True, "line": "guard: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)}
    return _verdict(rows, _show(game), "OFF")


def _verdict(rows, shown, word):
    n = {k: sum(1 for r in rows if r[1] == k) for k in ("paused", "ended", "gone", "unknown")}
    bad = [r for r in rows if r[1] not in ("paused", "ended", "gone")]    # running, pausing, resuming, unknown
    off = not bad
    if off:
        line = "guard %s for %s (%d paused, %d ended, %d gone)" % (word, shown, n["paused"], n["ended"], n["gone"])
    else:
        line = "guard NOT %s for %s: %s" % (word, shown, "; ".join("%s %s (%s)" % (r[0], r[1], r[2]) for r in bad))
    return {"off": off, "unknown": n["unknown"] > 0, "line": line, "rows": rows}


def resume(game, hold_state=None, d=None, look=proc_state, sleep=time.sleep, clock=time.time, ack_s=HOLD_ACK_S):
    """The game is released: its guards come back, when the game is free by hold_state and a guard still lives
    -> {"resumed": bool, "line": str}. "held" and "unknown" change nothing (and say which)."""
    try:
        g = _letter(game)
    except Exception as e:      # noqa: BLE001
        return {"resumed": False, "line": "guard: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)}
    hs = (hold_state or hold_state_of)(game)
    if hs == "held":
        return {"resumed": False, "line": "guard stays OFF: %s is still held for him" % _show(game)}
    if hs != "free":
        return {"resumed": False, "line": "guard: COULD NOT LOOK at the hold on %s; the guard stays as it is" % _show(game)}
    try:
        rows = _change(g, False, d, look, sleep, clock, ack_s)
        r = _resumed(rows, _show(game))
    except Exception as e:      # noqa: BLE001
        r = {"resumed": False, "line": "guard: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)}
    sound = silence(g)["line"]          # the walk is over: the sound follows the window
    return dict(r, line=r["line"] + "; " + sound) if sound else r


def _resumed(rows, shown_name):
    back = [r for r in rows if r[1] == "running"]
    if any(r[1] == "unknown" for r in rows):
        return {"resumed": False, "line": "guard: COULD NOT LOOK at %s" % ", ".join(r[0] for r in rows if r[1] == "unknown")}
    if any(r[1] in ("pausing", "resuming") for r in rows):
        return {"resumed": False, "line": "guard NOT resumed: no answer from %s" % ", ".join(
            "%s (%s)" % (r[0], r[2]) for r in rows if r[1] in ("pausing", "resuming"))}
    return {"resumed": bool(back), "line": "guard ON again for %s (%d resumed, %d still held by another game, %d ended or gone)" % (
        shown_name, len(back), sum(1 for r in rows if r[1] == "paused"), sum(1 for r in rows if r[1] in ("ended", "gone")))}


def front_reason(front=None):
    return (front or os.environ.get(FRONT_ENV, "") or "").strip()


def guarded(fire, player_log=None, front=None, game=None, hold_state=None, windowless=False):
    """THE shared function: every start of a game calls this with the start as `fire` -> (fire()'s result, note).

    With no front reason, the guard is up before fire() runs, so the game's first window already meets it. With
    front="<reason>" (or RM_LAUNCH_FRONT), no guard starts and the note names the reason. When `game` itself is held
    for his look (`pipe off game:<g>` or his OWNER hold), no new guard starts and every already-running live guard is
    paused for `game` (walk.md: a held game has no background launch guard). When only ANOTHER game is held, the guard
    starts and keeps `game` behind, and leaves the held one alone (start_guard). Every start is silent (silent_start). A windowless start (a headless game,
    game_names.HEADLESS) has no window to keep behind, so it starts no guard and pauses none."""
    silent = silent_start(game) if game else ""
    if windowless:
        return fire(), "headless: no window, no pictures" + silent
    why = front_reason(front)
    if why:
        return fire(), "in front on purpose: %s" % why + silent
    if game and _hold_state(game, hold_state) == "held":
        p = pause(game)
        return fire(), "guard OFF: %s is held for him (%s)%s" % (_show(game), p["line"], silent)
    ok, note = start_guard(player_log, game=game, hold_state=hold_state)
    return fire(), (("behind his windows, %s" % note) if ok else note) + silent


# ---- the sound: a game is heard only while it is shown to him; its music never ----------------------------------------
# The user, 2026-12-29: "Please enable game sound when walks are being shown to the human, then disable it again when
# automated testing is in place please. Same rules as foreground vs. background for game windows. But always keep game
# music off."
#   follow(game)    walk.py's holder and walk_stage's READY run it (`launch_behind.py sound-follow <game>`): when the window of
#                   the held game comes to the front, shown(game). A walk behind another window stays silent until then.
#   shown(game)     game_sound.py on: master, game, ambient and UI on, music 0. Only for a game that hold_state says is held.
#   silence(game)   game_sound.py off: master 0, music 0. The holder's end, resume (the release) and the next claim call it.
#   silent_start    Prefs.xml reads master 0 and music 0 before each start (guarded): the game's options window writes the volumes of a
#                   walk into that file, and a game that died in a walk never came to its silence.
# The mark `<driver lock>.sound` stands from before the sound goes on until the silence has read back, so whoever comes
# next knows that this game may still be loud, whatever ended the walk.
SOUND_MARK = ".sound"
# budget: danger=a game that does not answer holds the release or the claim that silences it for ever; the ten calls take
# budget: about 2 s in all, and the client gives each its own limit, which is shorter than this
SOUND_CALL_S = 240
FRONT_SLICE_S = 60          # one wait of game_sound.py front; then the hold is read again. A cadence, not a limit
FOLLOW_POLL_S = 15          # between two looks when there is nothing to wait for (no game, a bridge that is not up). A cadence


def _sound_mark(game):
    """-> the path of the mark of `game`, or None when it has no lock file here. A test process has its own folder."""
    g = _letter(game)
    if _under_test():
        return os.path.join(_storage(), "game_%s%s" % (g, SOUND_MARK))
    import game_lock
    lock = game_lock.lock_path(g)
    return lock + SOUND_MARK if lock else None


@contextlib.contextmanager
def _sound_turn(mark):
    """One act on the sound of a game at a time. Danger: a walk that ends while its sound is going on: the silence reads back 0
    and takes the mark away, and the master opens after it."""
    import fcntl
    with open(mark + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        yield


def _sound_env(game):
    """The environment of a Windows Python that talks to `game`, whatever game this shell names."""
    import game_instance
    env = game_instance.child_env(game)
    if game == game_instance.DEFAULT and game_instance.current() != game:
        for n in ("RM_GAME_USERDATA", "RM_GAME_LOGDIR"):
            env.pop(n, None)
            kept = env.get(n.replace("RM_GAME_", "RM_GAME_A_"))
            if kept:
                env[n] = kept
        env.pop("GABP_SERVER_PORT", None)
        env.pop("GABP_TOKEN", None)
    env.update(game_instance.env(game))
    import rmpaths
    env["RM_DATA_ROOT"] = env.get("RM_DATA_ROOT") or str(rmpaths.rm_data_root())
    # the walk holds the game's lock, and its own end or the next holder silences it: a deliberate crossing
    env["RM_BRIDGE_CROSS_WHY"] = "the sound of the game follows its window (launch_behind.py)"
    have = [v for v in env.get("WSLENV", "").split(":") if v]
    env["WSLENV"] = ":".join(have + [v for v in game_instance._WSLENV + ("RM_BRIDGE_CROSS_WHY",) if v not in have])
    return env


def _sound_argv(*args):
    import walk_stage
    exe = walk_stage.windows_python()[0]
    if not exe:
        raise OSError("no Windows python.exe on this machine's paths")
    return [exe, "game_sound.py"] + [str(a) for a in args]


def _sound_call(game, mode):
    """game_sound.py <mode> on `game` -> its JSON object. A call that could not run answers ok False with the cause."""
    if _under_test():
        raise RuntimeError("a test brings its own game")
    try:
        p = subprocess.run(_sound_argv(mode), cwd=os.path.dirname(os.path.abspath(__file__)), env=_sound_env(game),
                           capture_output=True, text=True, timeout=SOUND_CALL_S, stdin=subprocess.DEVNULL)
        return json.loads(p.stdout.strip().splitlines()[-1])
    except Exception as e:      # noqa: BLE001 - said in the line, never raised into a release, a claim or a walk
        return {"ok": False, "why": "COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)}


def _game_pid(game):
    import game_instance
    return game_instance.pid(game)


def _volumes(doc):
    now = doc.get("after")
    return ", ".join("%s %g" % (n, now[n]) for n in ("Master", "Game", "Ambient", "UI", "Music")) if now else "volumes not read"


def shown(game, hold_state=None, call=None):
    """The window of `game` is in front for him: its sound goes on, its music stays 0 -> {"on": bool, "line": str}. A
    game that is not held for him, or whose hold could not be read, stays silent."""
    try:
        g = _letter(game)
        mark = _sound_mark(g)
        if mark is None:
            return {"on": False, "line": "sound stays OFF: %s has no lock file on this machine" % _show(g)}
        with _sound_turn(mark):
            hs = _hold_state(g, hold_state)
            if hs != "held":
                return {"on": False, "line": "sound stays OFF: %s" % (
                    "%s is not held for him" % _show(g) if hs == "free" else "COULD NOT LOOK at the hold on %s" % _show(g))}
            with open(mark, "w", encoding="utf-8") as f:
                json.dump({"since": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, f)
            doc = (call or _sound_call)(g, "on")
    except Exception as e:      # noqa: BLE001
        return {"on": False, "line": "sound: COULD NOT SET (%s: %s)" % (type(e).__name__, e)}
    return {"on": bool(doc.get("ok")), "line": _sound_line("ON", g, doc)}


def _sound_line(word, g, doc):
    return "sound %s for %s (%s)%s" % (word if doc.get("ok") else "NOT " + word, _show(g), _volumes(doc),
                                       "; " + doc["why"] if doc.get("why") else "")


def silence(game, call=None, pid=None):
    """The sound of `game` goes off -> {"off": bool, "line": str or None}. No mark: nothing turned it on, and no call is
    made (line None). The mark goes only when the volumes read back 0, or when the game does not run (its next start is
    silent); a game that could not be asked keeps it, and the next release or claim tries again."""
    try:
        g = _letter(game)
        mark = _sound_mark(g)
        if mark is None or not os.path.exists(mark):
            return {"off": True, "line": None}
        with _sound_turn(mark):
            if (pid or _game_pid)(g) is None:
                doc = None
            else:
                doc = (call or _sound_call)(g, "off")
            if (doc is None or doc.get("ok")) and os.path.exists(mark):
                os.remove(mark)
    except Exception as e:      # noqa: BLE001
        return {"off": False, "line": "sound: COULD NOT SILENCE (%s: %s)" % (type(e).__name__, e)}
    if doc is None:
        return {"off": True, "line": "sound: %s does not run, and its next start is silent" % _show(g)}
    return {"off": bool(doc.get("ok")), "line": _sound_line("OFF", g, doc)}


def silence_unheld(game, hold_state=None, call=None, pid=None):
    """silence, for a claim or a release: only when `game` is free of every hold for him. His pipe hold outlives a claim
    of a fixer who works on the game that he looks at. -> the line to show, or None when there is nothing to say."""
    try:
        mark = _sound_mark(game)
        if mark is None or not os.path.exists(mark):
            return None
        hs = _hold_state(game, hold_state)
    except Exception as e:      # noqa: BLE001
        return "sound: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)
    if hs == "held":
        return None
    if hs != "free":
        return "sound: COULD NOT LOOK at the hold on %s; its sound stays as it is" % _show(game)
    return silence(game, call, pid)["line"]


def silent_start(game, path=None):
    """Write master 0 and music 0 into the Prefs.xml that the next start of `game` reads -> the note for the launch, "" when
    the file reads so already. Never raises: a launch never fails on its sound."""
    try:
        import game_instance
        g = _letter(game)
        path = path or os.path.join(os.path.dirname(game_instance.mods_config(g)), "Prefs.xml")
        if _under_test() and not os.path.abspath(path).startswith(os.path.abspath(tempfile.gettempdir()) + os.sep):
            return ""           # a test never writes the options of a live game
        done = game_instance.silence_prefs(path)
        mark = _sound_mark(g)
        if mark and os.path.exists(mark):
            os.remove(mark)
        return "; master and music volume 0 written in its Prefs.xml" if done else ""
    except Exception as e:      # noqa: BLE001
        return "; its silent start COULD NOT BE WRITTEN (%s: %s): it may start with sound" % (type(e).__name__, e)


def _front(pid, stop, slice_s=FRONT_SLICE_S):
    """Wait up to slice_s until a window of `pid` is in front -> FRONT, NOT YET, GONE, or COULD NOT LOOK."""
    try:
        p = subprocess.Popen(_sound_argv("front", pid, slice_s), cwd=os.path.dirname(os.path.abspath(__file__)),
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True)
        while p.poll() is None and not stop():
            time.sleep(0.2)
        if p.poll() is None:
            p.kill()            # its Windows half ends with its slice
            return "NOT YET"
        return json.loads(p.stdout.read().strip().splitlines()[-1])["front"]
    except Exception:           # noqa: BLE001
        return "COULD NOT LOOK"


def follow(game, stop=lambda: False, say=print, hold_state=None, pid=None, front=None, turn_on=None, sleep=time.sleep):
    """While `game` is held for him: its sound goes on when its window comes to the front, once for each process of the
    game. Returns when the game is free again, or when stop() says so. It never turns a sound off (silence does)."""
    done, last = None, None
    while not stop():
        hs = _hold_state(game, hold_state)
        if hs == "free":
            say("sound: %s is not held for him any more" % _show(game))
            return
        try:
            now = (pid or _game_pid)(game) if hs == "held" else None
        except Exception:       # noqa: BLE001 - the process list did not answer: look again
            now = None
        if now and now != done:
            got = (front or _front)(now, stop)
            if got == "FRONT" and not stop():
                r = (turn_on or shown)(game)
                if r["line"] != last:
                    say(r["line"])
                    last = r["line"]
                if r["on"]:
                    done = now
                    continue
            elif got == "NOT YET":
                continue
        for _ in range(FOLLOW_POLL_S):
            if stop():
                return
            sleep(1)


def start_follower(game, log=None):
    """`follow` as a process of its own, for a caller that ends before the walk does (walk_stage's READY) -> the line."""
    if _under_test():
        return "sound: a test starts no follower"
    try:
        log = log or os.path.join(_storage(), "sound_%s.log" % _letter(game))
        with open(log, "a", encoding="utf-8") as fh:
            p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "sound-follow", _letter(game)], stdout=fh,
                                 stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        return "its sound goes on when its window comes to the front (pid %d, log %s)" % (p.pid, log)
    except Exception as e:      # noqa: BLE001
        return "sound: COULD NOT START the follower (%s: %s): the walk is silent" % (type(e).__name__, e)


def main(argv):
    ap = argparse.ArgumentParser(prog="launch_behind.py", description="a game that we launch opens behind his windows; its "
                                 "sound follows its window. With no act: print the guard scripts and the front reason.")
    acts = ap.add_subparsers(dest="act")
    for act, says in (("sound", "read the volumes of the running game"),
                      ("sound-on", "turn the sound on now, if the game is held for him"),
                      ("sound-off", "turn the sound off"),
                      ("sound-follow", "turn the sound on when the window is in front; ends at the end of his hold")):
        acts.add_parser(act, help=says).add_argument("game")
    a = ap.parse_args(argv)
    if a.act is None:
        print(json.dumps({"scripts": scripts()[0], "front": front_reason()}))
        return 0
    if a.act == "sound-follow":
        import signal
        ended = []
        signal.signal(signal.SIGTERM, lambda *_: ended.append(1))
        follow(a.game, stop=lambda: bool(ended), say=lambda t: print(t, flush=True))
        return 0
    g = _letter(a.game)
    if a.act == "sound":
        print(json.dumps(_sound_call(g, "read")))
        return 0
    r = shown(g) if a.act == "sound-on" else silence(g)
    print(r["line"] or "sound: nothing turned it on")
    return 0 if r.get("on", r.get("off")) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
