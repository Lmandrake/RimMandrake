#!/usr/bin/env python3
r"""review_pages.py - close the pages that he has settled, and the older window of a page that stands open twice.

Pages made for him to judge (local pages under D:\ClaudeWork, opened by open_front.py) stayed open in Chrome after he
settled them: 25 windows on 2026-12-30, 12 of them settled or second copies. Page of promises:
design/specs/2026-12-30-archmagi-upkeep/pages_boundary.md.

    review_pages.py list            each Chrome window that shows a local page, and what a pass would do and why; closes nothing
    review_pages.py run --apply     one pass: close what may be closed (upkeep.py starts it each 5 minutes)

A window is closed only when all of these hold; any doubt keeps it open, with the doubt named:
  - it is a Chrome window with exactly one tab, whose address is a file under D:\ClaudeWork that exists;
  - it is not the window in front, and he has touched neither the keyboard nor the mouse for 60 s;
  - no typed text can be lost: the page has no text field, or every text in its fields was read, and each one stands in the
    page's own file or in a .json file beside it;
  - he settled it after it was opened and after its file last changed (a `./ops done` of an item that names this page, or a
    closed line that names the page and carries his words or his card answer), or the same address is open in a newer
    window, and this is the older one.
Each closed page is one line in closed_pages.log (its path opens it again: open_front.py <path>).

How the windows are read: UI Automation, from one PowerShell process (about 2 s for 25 windows). No window is moved, raised
or typed into, and no pass takes the focus: the window in front is left, and so is a page that could answer the close with a
"Leave site?" question. Texts of fields are read only on pages under D:\ClaudeWork, and are never written anywhere.

Exit: 0 read; 1 a window that should have closed did not; 3 COULD NOT LOOK.
"""
import argparse
import base64
import glob
import html
import json
import os
import re
import subprocess
import sys
import time
from urllib.parse import unquote

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (os.path.join(HERE, "..", "rimflow"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

ROOT_WIN = "D:\\ClaudeWork\\"
INFORM = os.path.expanduser("~/dev/Ops/data/inform.json")
# budget: danger=a powershell.exe that never returns keeps the unit's name, so no later pass starts; longest=2.1 s
CALL_S = 120
AT_REST_S = 60          # no window closes while he works: his last key or mouse move must be at least so long ago
CLOSE_WAIT_S = 6        # how long one closed window may take to go; a "Leave site?" question keeps it, and it is said
SURE_CHARS = 12         # a text of a field is taken for saved only when it is at least so long
SHOWN_KEEP = 400        # lines of shown.jsonl that a pass keeps
BLIND = "COULD NOT LOOK"

# Every Chrome window, front to back, as one JSON line each. Texts are read only when the address is under D:\ClaudeWork.
PS_HEAD = r"""
$ProgressPreference = 'SilentlyContinue'; $ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public static class RmPages {
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [StructLayout(LayoutKind.Sequential)] struct LII { public uint cb; public uint t; }
  [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref LII l);
  public static double IdleS() {
    LII l = new LII(); l.cb = 8;
    return GetLastInputInfo(ref l) ? unchecked((uint)Environment.TickCount - l.t) / 1000.0 : 0;
  }
  [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
}
'@
$AE = [System.Windows.Automation.AutomationElement]; $TS = [System.Windows.Automation.TreeScope]
$CT = [System.Windows.Automation.ControlType]; $VP = [System.Windows.Automation.ValuePattern]::Pattern
function Cond($p, $v) { New-Object System.Windows.Automation.PropertyCondition($p, $v) }
function Val($e) { $o = $null; if ($e.TryGetCurrentPattern($VP, [ref]$o)) { [string]$o.Current.Value } else { $null } }
$isText = New-Object System.Windows.Automation.OrCondition((Cond $AE::ControlTypeProperty $CT::Edit), (Cond $AE::ControlTypeProperty $CT::ComboBox), (Cond $AE::ControlTypeProperty $CT::Spinner))
function ReadWin($w) {
  $h = $w.Current.NativeWindowHandle
  $r = [ordered]@{ h = $h; title = $w.Current.Name; front = ([RmPages]::GetForegroundWindow().ToInt64() -eq $h) }
  $tabs = 0; foreach ($t in $w.FindAll($TS::Descendants, (Cond $AE::ControlTypeProperty $CT::TabItem))) { $tabs++ }
  $r.tabs = $tabs
  $r.groups = $w.FindAll($TS::Descendants, (Cond $AE::ClassNameProperty 'TabGroupHeader')).Count
  $o = $w.FindFirst($TS::Descendants, (Cond $AE::ClassNameProperty 'OmniboxViewViews'))
  $r.address = $(if ($o) { Val $o } else { $null })
  $doc = $w.FindFirst($TS::Descendants, (Cond $AE::AutomationIdProperty 'RootWebArea'))
  $r.url = $(if ($doc) { Val $doc } else { $null })
  $r.texts = $null
  if ($doc -and $r.url -like 'file:///D:/ClaudeWork/*') {
    $r.texts = @(foreach ($e in $doc.FindAll($TS::Descendants, $isText)) { $v = Val $e; if ($v) { $v } })
  }
  $r
}
function ChromeWindows() {
  foreach ($w in $AE::RootElement.FindAll($TS::Children, (Cond $AE::ClassNameProperty 'Chrome_WidgetWin_1'))) {
    try { $n = (Get-Process -Id $w.Current.ProcessId).ProcessName } catch { continue }
    if ($n -eq 'chrome') { $w }
  }
}
"""
PS_READ = PS_HEAD + r"""
foreach ($w in @(ChromeWindows)) {
  try { $r = ReadWin $w } catch { $r = @{ h = 0; error = $_.Exception.Message } }    # a window can close while it is read
  'WIN ' + (ConvertTo-Json -Compress -Depth 4 $r)
}
'END'
"""
# Closes window $want.h when it still reads as it did and he has not touched the keyboard or the mouse for a while.
PS_CLOSE = PS_HEAD + r"""
$want = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('%s')) | ConvertFrom-Json
$out = 'GONE'
$w = $null; foreach ($x in @(ChromeWindows)) { if ($x.Current.NativeWindowHandle -eq $want.h) { $w = $x } }
if ($w) {
  $r = ReadWin $w
  $same = $r.tabs -eq 1 -and $r.groups -eq 0 -and -not $r.front -and $r.address -ceq $want.address -and
          ($null -eq $r.url -or $null -eq $want.url -or $r.url -ceq $want.url) -and
          ((@($r.texts) -join "`n") -ceq (@($want.texts) -join "`n"))
  if (-not $same) { $out = 'CHANGED' } elseif ([RmPages]::IdleS() -lt %d) { $out = 'BUSY' } else {
    $front = [RmPages]::GetForegroundWindow()
    $p = [IntPtr][long]$want.h
    [void][RmPages]::PostMessage($p, 0x10, [IntPtr]::Zero, [IntPtr]::Zero)
    $sw = [Diagnostics.Stopwatch]::StartNew()
    while ([RmPages]::IsWindow($p) -and $sw.Elapsed.TotalSeconds -lt %d) { Start-Sleep -Milliseconds 100 }
    $out = $(if ([RmPages]::IsWindow($p)) { 'STAYED' } else { 'CLOSED' })
    if ([RmPages]::GetForegroundWindow() -ne $front) { 'FOCUS MOVED' }
  }
}
'SAID ' + $out
"""


def powershell(script, run=None):
    """-> the text of one PowerShell run, or raises OSError with the cause. In a test process only a given `run` runs."""
    env = None
    if run is None:
        import test_process
        if test_process.under_test():
            raise test_process.TestLiveEffect("a test process never reads or closes his windows (review_pages)")
        sys.path.insert(0, os.path.join(REPO, "infrastructure", "stevedesktop", "rm_ssd"))
        from rm_ssd_check import interop_env    # a systemd unit has no WSL_INTEROP
        run, env = subprocess.run, interop_env()
    import open_front
    try:
        r = run(open_front.ps_argv(script), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=CALL_S,
                stdin=subprocess.DEVNULL, env=env, cwd="/mnt/c" if os.path.isdir("/mnt/c") else None)
    except (OSError, subprocess.SubprocessError) as e:
        if type(e).__name__ == "TestLiveEffect":
            raise
        raise OSError("powershell.exe: %s: %s" % (type(e).__name__, e))
    if r.returncode:
        raise OSError("powershell.exe exit %s: %s" % (r.returncode, ((r.stderr or "") + (r.stdout or "")).strip()))
    return r.stdout or ""


def parse(text):
    """The answer of PS_READ -> [window], front to back. Raises OSError when it did not come whole."""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if not lines or lines[-1] != "END":
        raise OSError("the window list did not come whole: %r" % text)
    out, errors = [], []
    for ln in lines[:-1]:
        if not ln.startswith("WIN "):
            continue
        w = json.loads(ln[4:])
        if w.get("error"):
            errors.append(w["error"])
            continue
        t = w.get("texts")          # None: not read; []: read, and no field holds a text
        w["texts"] = t if t is None or isinstance(t, list) else [t]
        out.append(w)
    if errors and len(errors) >= len(out):      # one window that went away is no fault; most of them unread is
        raise OSError("%d of %d windows could not be read: %s" % (len(errors), len(errors) + len(out), errors[0]))
    return out


def read_windows(run=None):
    return parse(powershell(PS_READ, run))


def page_of(w):
    r"""-> (the page's Windows path, its whole address with ? and # parts), or (None, None) for anything but a file on a
    drive. The page's own address wins; the address box answers for a window whose page Chrome does not show to a reader."""
    raw = w.get("url") or w.get("address") or ""
    m = re.match(r"^(?:file:///)?([A-Za-z]:/[^?#]*)([?#].*)?$", raw)
    if not m:
        return None, None
    path = unquote(m.group(1)).replace("/", "\\")
    return path, path.lower() + (m.group(2) or "")


def wsl(path):
    """D:\\x -> /mnt/d/x"""
    import open_front
    return open_front.wsl_path(path)


def _read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


# What can give a page a text field: one of these in its file, or a script from elsewhere, which this program does not read.
FIELD = re.compile(r"<input|<textarea|<select|['\"`](?:input|textarea|select)['\"`]|<script[^>]*\ssrc\s*=|<iframe|import\s*\(", re.I)
LEAVE = re.compile(r"beforeunload|<script[^>]*\ssrc\s*=", re.I)
EDITABLE = re.compile(r"contenteditable|designMode", re.I)
TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
INPUT = re.compile(r"""<input\b(?:[^>"']|"[^"]*"|'[^']*')*>""", re.I)
CHOICE = re.compile(r"""\stype\s*=\s*["']?(?:radio|checkbox|button|submit|reset|hidden|image)\b""", re.I)


def text_doubt(w, path):
    """-> why typed text could be lost with this window, or None when none can."""
    try:
        page = _read(wsl(path))
    except OSError as e:
        return "its file cannot be read (%s)" % e
    if LEAVE.search(page):
        return "it can answer a close with a question, which would come to the front of what he does"
    if EDITABLE.search(page):
        return "a part of the page can be typed into, and this program cannot tell what was typed"
    if w.get("texts") is None:
        if FIELD.search(page):
            return "it has text fields, and Chrome shows no page to read them from"
        m = TITLE.search(page)
        if not m or not (w.get("title") or "").startswith(" ".join(html.unescape(m.group(1)).split())):
            return "Chrome shows no page to read, and the window's title is not the page's"
        return None
    if not w["texts"]:
        return None
    # Only a text field shows its own first text: the value= of a radio button or an option says nothing of what was typed.
    fields = " ".join(x for x in INPUT.findall(page) if not CHOICE.search(x))
    beside = ""
    for p in glob.glob(os.path.join(glob.escape(os.path.dirname(wsl(path))), "*.json")):
        try:
            beside += "\n" + _read(p)
        except OSError:
            pass
    for t in w["texts"]:
        # The page's own first text of a field, or the whole text as one string of a saved file. A short text ("yes") can
        # stand in a file as the answer to another question, so it proves nothing.
        own = any('value="%s"' % x in fields or "value='%s'" % x in fields or ">%s</textarea>" % x in page
                  for x in (t, html.escape(t), html.escape(t, quote=False)))
        if not own and not (len(t) >= SURE_CHARS and any(json.dumps(t, ensure_ascii=a) in beside for a in (True, False))):
            return "it holds typed text that is not saved in its folder"
    return None


def key(path):
    """One spelling for the paths of a page: D:\\x, D:/x and /mnt/d/x are one page."""
    m = re.match(r"^/mnt/([a-z])/(.*)$", path)
    return (("%s:\\%s" % m.groups()) if m else path).replace("/", "\\").lower()


def ops_settled(text):
    """Ops' told state -> {page key: when he settled it}. An item that was asked again after its `done` settles nothing."""
    told, out = json.loads(text), {}
    for i, d in (told.get("done") or {}).items():
        item = (told.get("also") or {}).get(i) or {}
        page = (item.get("open") or {}).get("page") or (d.get("item") or {}).get("page")
        if not page or item.get("at", 0) > d.get("revision", 0):
            continue
        out[key(page)] = max(d["at"], out.get(key(page), 0))
    return out


def ops_asked(text):
    """Ops' told state -> {page key: the newest question about it that is not done}. A settling from before it is void."""
    told, out = json.loads(text), {}
    for i, item in (told.get("also") or {}).items():
        page, asked = (item.get("open") or {}).get("page"), item.get("at", 0)
        done = (told.get("done") or {}).get(i)
        if page and (done is None or asked > done.get("revision", 0)):
            out[key(page)] = max(asked, out.get(key(page), 0))
    return out


def ledger_settled(shards, since):
    """Closed lines after `since` that carry his words or his card answer -> [(when, the line's whole text)]."""
    out = []
    for p in shards:
        with open(p, "rb") as f:
            f.seek(0, 2)
            end, buf = f.tell(), b""
            while end > 0:              # from the end back, until a line is older than every open page
                step = min(end, 1 << 20)
                end -= step
                f.seek(end)
                buf = f.read(step) + buf
                lines = buf.split(b"\n")
                buf = lines.pop(0) if end else b""
                old = False
                for ln in reversed(lines):
                    if not ln.strip():
                        continue
                    try:
                        e = json.loads(ln)
                        at = e["tsn"] / 1e9
                    except (ValueError, KeyError, TypeError):
                        continue
                    if at < since:
                        old = True
                        break
                    if e.get("event") == "close" and (e.get("ownerSaid") or e.get("byCard")):
                        said = " ".join(str(e.get(k) or "") for k in ("noCode", "text", "why", "reason", "ownerSaid", "byCard"))
                        out.append((at, said.replace("/mnt/d/", "D:\\").replace("/", "\\").lower()))
                if old:
                    break
    return out


def names_page(said, k):
    return re.search(re.escape(k) + r"(?![\w.-]*\w)", said) is not None


def decide(windows, known, ops, closed_lines, mtime, doubt=text_doubt, asked=None):
    """-> [{h, path, act: close|keep, why}] for the windows that show a page under D:\\ClaudeWork, front to back.
    known(w, address) -> since when that window is known to show that address; mtime(path) -> its file's last change, or None."""
    rows, copies = [], {}
    for w in windows:
        path, addr = page_of(w)
        if not path or not path.lower().startswith(ROOT_WIN.lower()):
            continue
        row = {"h": w["h"], "path": path, "addr": addr, "w": w, "act": "keep", "why": "he has not settled it", "known": known(w, addr)}
        rows.append(row)
        box = page_of(dict(w, url=None))[1]
        row["bar"] = ("its window holds more than this one tab" if w.get("tabs") != 1 or w.get("groups") else
                      "its address box does not name the page it shows" if box != addr else
                      "it is the window in front" if w.get("front") else
                      "its file is not there" if mtime(path) is None else None)
        if w.get("tabs") == 1 and box == addr:
            copies.setdefault(addr, []).append(row)
    for same in copies.values():
        # Newest first; two first seen by one pass are told apart by the order on the screen (the front one was used last).
        order = sorted(range(len(same)), key=lambda i: (-same[i]["known"], i))
        for i in order[1:]:
            same[i]["cause"] = "an older window of a page that stands open twice"
    for row in rows:
        k, at = key(row["path"]), None
        if k in ops:
            at, by = ops[k], "`ops done`"
        for t, said in closed_lines:
            if names_page(said, k) and (at is None or t > at):
                at, by = t, "a closed line with his answer"
        if at is not None and not row.get("cause"):
            changed = mtime(row["path"])
            if row["known"] > at:
                row["why"] = "it was opened after he settled it"
            elif (asked or {}).get(k, 0) > at:
                row["why"] = "it was asked about again after he settled it"
            elif changed is not None and changed > at:
                row["why"] = "its file changed after he settled it"
            else:
                row["cause"] = "settled at %s by %s" % (stamp(at), by)
        if row.get("cause"):
            stop = row["bar"] or doubt(row["w"], row["path"])
            row["act"], row["why"] = ("keep", "%s, but %s" % (row["cause"], stop)) if stop else ("close", row["cause"])
    return rows


def stamp(t):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t))


def folder(d=None):
    import upkeep
    return os.path.join(d or upkeep.udir(), "review_pages")


def note_shown(h, path, now=None, loaded=True, d=None):
    """open_front.py tells which window it showed for a page, when, and whether the page was loaded then."""
    import shared_append
    import test_process
    if d is None and test_process.under_test() and not os.environ.get("RM_UPKEEP_DIR"):
        return
    os.makedirs(folder(d), exist_ok=True)
    shared_append.append(os.path.join(folder(d), "shown.jsonl"),
                         json.dumps({"h": h, "page": key(path), "at": now or time.time(), "loaded": bool(loaded)}) + "\n")


def shown(d=None):
    """-> {(window, page key): (when open_front.py last showed it there, when it last loaded it there or 0)}."""
    out = {}
    try:
        text = _read(os.path.join(folder(d), "shown.jsonl"))
    except FileNotFoundError:
        return out
    for ln in text.splitlines():
        try:
            e = json.loads(ln)
            k = (e["h"], e["page"])
            out[k] = (e["at"], e["at"] if e["loaded"] else out.get(k, (0, 0))[1])
        except (ValueError, KeyError, TypeError):
            continue
    return out


def find_open(path, run=None, d=None):
    """For open_front.py: the front window that shows this page now. -> (window, load it again?, a note for the line), or None.
    A page whose folder changed since the window loaded it is loaded again, unless typed text would be lost by it."""
    for w in read_windows(run):
        p, addr = page_of(w)
        if not p or addr != key(path):
            continue
        loaded = shown(d).get((w["h"], addr), (0, 0))[1]
        with os.scandir(os.path.dirname(wsl(p))) as it:
            newest = max((e.stat().st_mtime for e in it if e.is_file()), default=0)
        if newest <= loaded:
            return w, False, "it was open already"
        doubt = text_doubt(w, p)
        if doubt:
            return w, False, "it was open already and was NOT loaded again, because %s" % doubt
        return w, True, "it was open already and was loaded again"
    return None


def _mtime(path):
    try:
        return os.stat(wsl(path)).st_mtime
    except OSError:
        return None


def look(now, d=None, run=None, inform=INFORM, shards=None):
    """One reading and its decisions. -> (rows, the new record of first sights)."""
    windows = read_windows(run)
    try:
        last = json.loads(_read(os.path.join(folder(d), "seen.json")))
        before, last_at = last["windows"], last["at"]
    except (OSError, ValueError, KeyError, TypeError):
        before, last_at = {}, now
    by_us, seen = shown(d), {}

    def known(w, addr):
        """When open_front.py last showed it; for a window that somebody else opened, the first pass that saw it. A record
        of a showing that the last pass should have seen and did not is of an earlier window with the same number."""
        k = "%s|%s" % (w["h"], addr)
        seen[k] = before.get(k, now)
        at = by_us.get((w["h"], addr), (None, 0))[0]
        return at if at and (k in before or at >= last_at) else seen[k]
    pages = [w for w in windows if (page_of(w)[0] or "").lower().startswith(ROOT_WIN.lower())]
    since = min([known(w, page_of(w)[1]) for w in pages], default=now)
    told = _read(inform) if os.path.exists(inform) else "{}"
    if shards is None:
        shards = glob.glob(os.path.join(REPO, "infrastructure/state/ledger/events/*.jsonl"))
    lines = ledger_settled(shards, since) if pages else []
    return decide(windows, known, ops_settled(told), lines, _mtime, asked=ops_asked(told)), seen


def close(row, run=None):
    """-> (CLOSED, STAYED (Chrome asked a question, or is slow), CHANGED (it no longer reads as it did), BUSY (he is at work: a
    later pass closes it) or GONE; did another window come to the front meanwhile)."""
    want = {k: row["w"].get(k) for k in ("h", "address", "url", "texts")}
    b = base64.b64encode(json.dumps(want).encode("utf-8")).decode("ascii")
    text = powershell(PS_CLOSE % (b, AT_REST_S, CLOSE_WAIT_S), run)
    said = re.search(r"^SAID (\w+)\s*$", text, re.M)
    if not said:
        raise OSError("the close gave no answer")
    return said.group(1), "FOCUS MOVED" in text


def run_pass(apply, now=None, d=None, run=None, inform=INFORM, shards=None):
    """One pass. -> (exit, [line])."""
    now = now or time.time()
    rows, seen = look(now, d, run, inform, shards)
    out, rc = [], 0
    for row in rows:
        said = "would close" if row["act"] == "close" else "keep"
        if row["act"] == "close" and apply:
            said, moved = close(row, run)
            if moved:
                rc, row["why"] = 1, row["why"] + "; ANOTHER WINDOW CAME TO THE FRONT meanwhile"
            if said == "CLOSED":
                import shared_append
                os.makedirs(folder(d), exist_ok=True)
                shared_append.append(os.path.join(folder(d), "closed_pages.log"), "%s  %s  (%s)\n" % (stamp(time.time()), row["path"], row["why"]))
            elif said == "STAYED":
                rc = 1
        out.append("%-11s %s: %s" % (said, row["path"], row["why"]))
    if apply:
        import upkeep
        upkeep._write(os.path.join(folder(d), "seen.json"), {"at": now, "windows": seen})
        p = os.path.join(folder(d), "shown.jsonl")
        if os.path.exists(p) and len(_read(p).splitlines()) > 2 * SHOWN_KEEP:
            import shared_append
            shared_append.rewrite(p, lambda data: b"".join(data.splitlines(True)[-SHOWN_KEEP:]))
        upkeep._write(os.path.join(folder(d), "reading.json"), {"at": now, "pages": len(rows), "lines": out})
    return rc, out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("list", "run"))
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    try:
        rc, out = run_pass(a.cmd == "run" and a.apply)
    except (OSError, ValueError) as e:
        print("%s: %s" % (BLIND, e))
        return 3
    print("\n".join(out) or "no page under %s is open in Chrome" % ROOT_WIN)
    return rc


if __name__ == "__main__":
    sys.exit(main())
